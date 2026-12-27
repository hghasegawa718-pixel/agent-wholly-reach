"""Collect every searchable place in an area.

One search returns about 600 results at most. The area is therefore covered with
circles, and a circle that reports more than that is replaced by four smaller
ones, for each search word. Places are de-duplicated by id.

"Every place" means every place that some search word returns. Places no word
matches are not found, and ``CellStatus.SATURATED`` cells are known to be
incomplete.
"""

from __future__ import annotations

import asyncio
import math
import random
from collections.abc import Awaitable, Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import TypeVar

from . import params
from .aio import AsyncAmapClient
from .client import AmapBlockedError, AmapError
from .models import BBox, Category, Cell, CellStatus, Poi, SearchPage, StopReason
from .store import CrawlStore

T = TypeVar("T")

# The server lets you read only so many results per search (about 600 on the app
# gateway today, but that can change). Rather than hard-code it, the crawler
# learns the ceiling at run time: see ``ReadableCap``. ``SOFT_CAP`` is only the
# starting guess, kept low so early cells over-split, which is the safe side.
SOFT_CAP = 400
# Split when the claimed total is at least this fraction of the learned ceiling,
# or (after reading) exceeds what was actually read by this margin -- i.e. the
# server says there is more here than it let us see, so look closer.
SPLIT_TRIGGER = 0.85  # of the learned ceiling; a claim this big splits before paging
CEILING_FRAC = 0.9  # "we read right up to the ceiling" once the count is this close
CLAIM_MARGIN = 1.1  # and the server still claims clearly more than we actually read
MAX_PAGES = 25  # absolute runaway guard; the server itself stops at ~20 pages of 30
# Paging stops on its own before that guard: at an empty page, once the claimed
# total is covered (plus one probe page, since the total is only a claim), or once
# pages stop bringing places we have not already seen.
PAGE_PROBE = 1  # always read one page past the claimed end, to double-check
USELESS_PAGE_PATIENCE = 3  # stop paging after this many add no new places

# Transient errors and blocks back off exponentially, but smoothly: the wait is
# capped so it never runs away, and jittered so retries do not move in lockstep.
MAX_BACKOFF_S = 60.0
BACKOFF_JITTER = 0.25  # +/- this fraction of random spread


def backoff_delay(base: float, attempt: int) -> float:
    """A capped, jittered exponential backoff -- not a bare ``base * 2**attempt``."""
    capped = min(base * 2**attempt, MAX_BACKOFF_S)
    return capped * (1 + random.uniform(-BACKOFF_JITTER, BACKOFF_JITTER))


class ReadableCap:
    """A running estimate of how many results one search can actually return.

    It is the largest number of distinct places any single search has yielded so
    far. ``total`` from the server counts duplicates and is only a claim, so the
    count we really read is the honest signal, and taking the maximum means the
    estimate rises toward the true ceiling as busy cells are seen.
    """

    def __init__(self, start: float = SOFT_CAP) -> None:
        self._value = float(start)

    def __float__(self) -> float:
        return self._value

    @property
    def value(self) -> float:
        return self._value

    def observe(self, received: int) -> None:
        self._value = max(self._value, float(received))

    def likely_exceeded(self, total: int) -> bool:
        """True when a claimed ``total`` is near or above the learned ceiling,
        so the search probably cannot read it all: split before paging."""
        return total > self._value * SPLIT_TRIGGER

    def capped(self, total: int, received: int) -> bool:
        """True when a finished read hit the ceiling yet the server claims more,
        so this cell holds results no single search can reach."""
        at_ceiling = received >= self._value * CEILING_FRAC
        return at_ceiling and total > received * CLAIM_MARGIN


@dataclass(frozen=True, slots=True)
class CrawlConfig:
    keywords: tuple[str, ...] = tuple(w for c in Category for w in c.keywords)
    max_radius_m: float = 10_000  # totals are unreliable for much larger circles
    min_radius_m: float = 30  # cells are not split below this
    max_requests: int | None = None
    retries: int = 3
    backoff_s: float = 2.0
    max_blocks_in_a_row: int = 5
    max_failures_in_a_row: int = 10

    def __post_init__(self) -> None:
        if not self.keywords:
            raise ValueError("keywords must not be empty")
        if not 0 < self.min_radius_m <= self.max_radius_m:
            raise ValueError("need 0 < min_radius_m <= max_radius_m")
        if self.max_requests is not None and self.max_requests < 1:
            raise ValueError("max_requests must be >= 1")


@dataclass(frozen=True, slots=True)
class CrawlReport:
    reason: StopReason
    requests: int
    pois: int
    cells: dict[CellStatus, int]


class _Stop(Exception):
    def __init__(self, reason: StopReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


class AreaCrawler:
    """Runs the crawl stored in ``store``; call again to resume it.

    When the server blocks requests, all work pauses with growing delays, and
    the crawl stops if that does not help.
    """

    def __init__(
        self,
        client: AsyncAmapClient,
        store: CrawlStore,
        config: CrawlConfig = CrawlConfig(),
        on_progress: Callable[[CrawlReport], None] | None = None,
    ) -> None:
        self._client = client
        self._store = store
        self._config = config
        self._on_progress = on_progress
        self._reset()

    def _reset(self) -> None:
        self._stop: StopReason | None = None
        self._requests = 0
        self._blocks = 0
        self._failures = 0  # in a row
        self._any_failed = False
        self._cap = ReadableCap()
        self._resume_at = 0.0

    # ------------------------------------------------------------- public API
    async def crawl(self, area: BBox) -> CrawlReport:
        """Find the places in ``area`` and store them.

        Also finishes cells of other areas still queued in the same store.
        """
        self._reset()
        self._store.requeue_unfinished()
        for keyword in self._config.keywords:
            self._store.add_cells(keyword, area.tiles(self._config.max_radius_m))

        def jobs() -> Iterator[Awaitable[None] | None]:
            while True:
                cell = self._store.claim()
                yield self._crawl_cell(cell) if cell else None

        return await self._run(jobs())

    async def fetch_details(self) -> CrawlReport:
        """Fetch the detail of every stored place that has none yet."""
        self._reset()

        def jobs() -> Iterator[Awaitable[None] | None]:
            last = ""
            while ids := self._store.ids_without_detail(after=last):
                for poi_id in ids:
                    yield self._fetch_detail(poi_id)
                last = ids[-1]
            while True:
                yield None

        return await self._run(jobs())

    # -------------------------------------------------------------- scheduling
    async def _run(self, jobs: Iterator[Awaitable[None] | None]) -> CrawlReport:
        """Run jobs concurrently. ``None`` means nothing is queued right now."""
        tasks: set[asyncio.Future[None]] = set()
        try:
            while True:
                while self._stop is None and len(tasks) < self._client.concurrency:
                    job = next(jobs)
                    if job is None:
                        break
                    tasks.add(asyncio.ensure_future(job))
                if not tasks:
                    break
                done, tasks = await asyncio.wait(
                    tasks, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    task.result()  # surface bugs instead of hiding them
                if self._on_progress:
                    self._on_progress(self._report())
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        return self._report()

    def _report(self) -> CrawlReport:
        finished = StopReason.INCOMPLETE if self._any_failed else StopReason.COMPLETE
        return CrawlReport(
            reason=self._stop or finished,
            requests=self._requests,
            pois=self._store.count_pois(),
            cells=self._store.count_cells(),
        )

    async def _send(self, request: Callable[[], Awaitable[T]]) -> T:
        """Send one request with pausing, retries and the request limit."""
        loop = asyncio.get_running_loop()
        errors = 0
        while True:
            while (delay := self._resume_at - loop.time()) > 0 and not self._stop:
                await asyncio.sleep(delay)
            limit = self._config.max_requests
            if self._stop is None and limit is not None and self._requests >= limit:
                self._stop = StopReason.REQUEST_LIMIT
            if self._stop is not None:
                raise _Stop(self._stop)
            self._requests += 1
            try:
                result = await request()
            except AmapBlockedError:
                self._blocks += 1
                if self._blocks >= self._config.max_blocks_in_a_row:
                    self._stop = StopReason.BLOCKED
                pause = backoff_delay(self._config.backoff_s, self._blocks)
                self._resume_at = max(self._resume_at, loop.time() + pause)
            except AmapError:
                errors += 1
                if errors > self._config.retries:
                    raise
                await asyncio.sleep(backoff_delay(self._config.backoff_s, errors - 1))
            else:
                self._blocks = 0
                return result

    def _count_failure(self) -> None:
        self._any_failed = True
        self._failures += 1
        if self._failures >= self._config.max_failures_in_a_row and not self._stop:
            self._stop = StopReason.ERRORS

    # -------------------------------------------------------------------- jobs
    async def _crawl_cell(self, cell: Cell) -> None:
        try:
            status, total, pois = await self._read_cell(cell)
        except AmapError as exc:
            self._store.fail(cell, str(exc))
            self._count_failure()
        except _Stop:
            self._store.release(cell)
        except BaseException:  # cancelled: leave the cell for the next run
            self._store.release(cell)
            raise
        else:
            self._store.finish(cell, status, total, pois)
            self._failures = 0

    async def _read_cell(self, cell: Cell) -> tuple[CellStatus, int, list[Poi]]:
        center = cell.box.center
        radius = cell.box.search_radius_m

        def read(page: int) -> Awaitable[SearchPage]:
            return self._send(
                lambda: self._client.search_radius(
                    center, cell.keyword, radius, page=page
                )
            )

        can_split = cell.box.radius_m / 2 >= self._config.min_radius_m
        first = await read(1)
        pois = {p.id: p for p in first.pois}
        # Early exit: the server already claims more than it is likely to hand
        # over, so there is no point paging this cell -- split it right away.
        if can_split and self._cap.likely_exceeded(first.total):
            return CellStatus.SPLIT, first.total, list(pois.values())
        # Read on until the server runs out: a short page is not always the last,
        # so stop only at an empty page, once the claimed total is covered (plus a
        # probe page), or once pages bring nothing we have not already seen.
        claimed = math.ceil(first.total / params.MAX_PAGE_SIZE) + PAGE_PROBE
        useless = 0
        for number in range(2, min(claimed, MAX_PAGES) + 1):
            page = await read(number)
            if not page.pois:
                break
            fresh = any(p.id not in pois for p in page.pois)
            pois.update((p.id, p) for p in page.pois)
            useless = 0 if fresh else useless + 1
            if useless >= USELESS_PAGE_PATIENCE:
                break
        self._cap.observe(len(pois))
        # After reading: if we hit the ceiling and the claim still outruns what
        # we got, the cell holds more than one search can reach -- look closer.
        if self._cap.capped(first.total, len(pois)):
            if can_split:
                return CellStatus.SPLIT, first.total, list(pois.values())
            return CellStatus.SATURATED, first.total, list(pois.values())
        return CellStatus.DONE, first.total, list(pois.values())

    async def _fetch_detail(self, poi_id: str) -> None:
        try:
            result = await self._send(lambda: self._client.search_deep_once(poi_id))
            detail = result.get("poiinfo")
            if not isinstance(detail, dict) or not detail.get("base"):
                raise AmapError(f"no detail: code={result.get('code')!r}")
        except AmapError as exc:
            self._store.fail_detail(poi_id, str(exc))
            self._count_failure()
        except _Stop:
            pass
        else:
            self._store.save_detail(poi_id, detail)
            self._failures = 0


def keywords_for(categories: Iterable[Category]) -> tuple[str, ...]:
    return tuple(word for category in categories for word in category.keywords)
