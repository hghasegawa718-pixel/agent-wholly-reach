"""Self-expanding search: every result decides what to look for next.

Nothing but the starting points is fixed. Each place found feeds three queues:

* its name and type give new search words for its region,
* its position opens that region and the regions around it,
* place ids inside its data (parent, main building, ...) are fetched directly.

A search that hits the server's ~600 result limit is repeated on four smaller
cells, for that word only. Work is ordered by how many new places it is expected
to give per request; every other turn goes to the longest-waiting item, so no
region starves. A region ends once it has tried every seed word and ``patience`` words
in a row (more in regions with many places) were useless. Words that did well in one region are tried in all.

All state comes from a log of events, so replaying the log resumes a run.
"""

from __future__ import annotations

import asyncio
import heapq
import json
import math
import re
import time
from collections import Counter, deque
from collections.abc import Awaitable, Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple, TextIO, TypeVar

from .aio import AsyncAmapClient
from .client import AmapBlockedError, AmapError
from .comment import COMMENT_PAGE_SIZE, Comment, _Walk
from .crawler import MAX_PAGES, PAGE_PROBE, USELESS_PAGE_PATIENCE, ReadableCap, backoff_delay
from .models import CHINA, BBox, Category, Poi, Point
from .params import MAX_PAGE_SIZE

T = TypeVar("T")

MIN_ZOOM = 12  # cells of about 9 km; totals are unreliable for much larger ones
PROVEN_RATE = 3  # new places per request that make a word worth trying anywhere
MAX_ZOOM = 21  # cells of about 19 m; smaller ones no longer separate places
DETAIL_BACKLOG = 200
_PLACE_ID = re.compile(r"B[0-9A-Z]{9}")


class Tile(NamedTuple):
    """Cell of a fixed world grid; each zoom level halves the cell size."""

    z: int
    x: int
    y: int

    @classmethod
    def at(cls, point: Point, zoom: int) -> Tile:
        size = 360 / 2**zoom
        return cls(zoom, int((point.lng + 180) / size), int((point.lat + 90) / size))

    @property
    def box(self) -> BBox:
        size = 360 / 2**self.z
        west, south = self.x * size - 180, self.y * size - 90
        return BBox(west, south, west + size, south + size)

    def ancestor(self, zoom: int) -> Tile:
        shift = self.z - zoom
        return Tile(zoom, self.x >> shift, self.y >> shift)

    def children(self) -> list[Tile]:
        z, x, y = self.z + 1, self.x * 2, self.y * 2
        return [Tile(z, x + i, y + j) for i in (0, 1) for j in (0, 1)]

    def neighbours(self) -> list[Tile]:
        steps = (-1, 0, 1)
        return [Tile(self.z, self.x + i, self.y + j) for i in steps for j in steps if i or j]


class Task(NamedTuple):
    """Search ``word`` in ``tile``; without a word, let the region pick one."""

    tile: Tile
    word: str | None = None


def words_in(text: str) -> set[str]:
    """Pieces usable as search words: pairs of Chinese characters, Latin words."""
    words = {word.lower() for word in re.findall(r"[A-Za-z]{2,}", text)}
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        words.update(run[i : i + 2] for i in range(len(run) - 1))
    return words


def ending_of(name: str) -> str | None:
    """The last two Chinese characters of a name, which usually say what kind of
    place it is: 诊所 in 金龙诊所(东门店). A bracketed branch name is ignored."""
    runs = re.findall(r"[\u4e00-\u9fff]{2,}", re.sub(r"[(（].*", "", name))
    return runs[-1][-2:] if runs else None


def place_ids_in(value: Any) -> Iterator[str]:
    """Every value in a response that is a place id."""
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from place_ids_in(item)
    elif isinstance(value, str) and _PLACE_ID.fullmatch(value):
        yield value


@dataclass(frozen=True)
class ExploreConfig:
    starts: tuple[Point, ...]
    # A short, high-yield set. The explorer mines more words from the names it
    # finds, so a long seed list (e.g. amap.CATEGORY_NAMES) is usually slower
    # under a request budget: measured ~1973 vs ~910 places for 200 requests in
    # one dense cell. Pass CATEGORY_NAMES only when breadth matters more.
    seed_words: tuple[str, ...] = tuple(w for c in Category for w in c.keywords)
    within_km: float | None = None  # distance from a start; None: all of China
    details: bool = True
    reviews: int = 0  # reviews to read per place; 0: none
    patience: int = 20
    empty_patience: int = 6  # for regions where nothing was found at all
    max_retries: int = 3
    retry_delay_s: float = 2.0
    max_blocks_in_a_row: int = 5

    def __post_init__(self) -> None:
        if not self.starts or not self.seed_words:
            raise ValueError("starts and seed_words must not be empty")
        if self.within_km is not None and self.within_km <= 0:
            raise ValueError("within_km must be > 0")
        if self.reviews < 0:
            raise ValueError("reviews must be >= 0")
        if self.patience < 1 or self.empty_patience < 1:
            raise ValueError("patience must be >= 1")

    @property
    def zoom(self) -> int:
        """Region size: smaller regions when the allowed area is small."""
        if self.within_km is None:
            return MIN_ZOOM
        fitting = math.ceil(math.log2(360 * 111.32 / self.within_km))
        return max(MIN_ZOOM, min(MAX_ZOOM, fitting))

    def allows(self, tile: Tile) -> bool:
        box = tile.box
        if not CHINA.contains(box.center):
            return False
        if self.within_km is None:
            return True
        reach = self.within_km * 1000 + box.radius_m
        return any(start.distance_to(box.center) <= reach for start in self.starts)


@dataclass
class Region:
    """What is known about one top-level tile."""

    words: Counter[str] = field(default_factory=Counter)
    endings: Counter[str] = field(default_factory=Counter)  # kinds of place seen here
    tried: set[str] = field(default_factory=set)
    places: int = 0
    misses: int = 0
    rate: float = float(MAX_PAGE_SIZE)  # recent new places per request


@dataclass
class WordStats:
    requests: int = 0
    found: int = 0


@dataclass(frozen=True)
class SearchDone:
    tile: Tile
    word: str
    total: int
    received: int
    new: list[Poi]
    split: bool


@dataclass(frozen=True)
class Summary:
    places: int
    details: int
    regions: int
    regions_finished: int
    waiting: int
    ids_waiting: int
    words_used: int
    linked: int  # places other places point to
    linked_found: int  # of those, the ones a search also returned

    @property
    def search_recall(self) -> float | None:
        """Share of linked places that searches found: how complete searching is."""
        return self.linked_found / self.linked if self.linked else None


class ExplorerEvents:
    """Override what you need."""

    def on_search(self, done: SearchDone) -> None: ...

    def on_detail(self, poi_id: str, name: str, detail: dict[str, Any]) -> None: ...

    def on_reviews(self, poi_id: str, reviews: list[Comment]) -> None: ...

    def on_retry(self, what: str, wait_s: float, error: AmapError) -> None: ...

    def on_failure(self, what: str, error: AmapError) -> None: ...


class Explorer:
    def __init__(
        self,
        client: AsyncAmapClient,
        config: ExploreConfig,
        events: ExplorerEvents | None = None,
        log_path: Path | None = None,
    ) -> None:
        self.config = config
        self.blocked = False
        self._client = client
        self._events = events or ExplorerEvents()
        self._zoom = config.zoom
        # Places
        self._names: dict[str, str] = {}
        self._found_by: dict[str, set[str]] = {}  # id -> words that returned it
        self._linked: set[str] = set()
        self._fetched: set[str] = set()
        self._ids: deque[str] = deque()  # ids to fetch
        self._ids_queued: set[str] = set()
        # Searching
        self._regions: dict[Tile, Region] = {}
        self._finished: set[Tile] = set()
        self._word_stats: dict[str, WordStats] = {}
        self._proven: dict[str, None] = {}  # ordered set
        self._waiting: dict[Task, float] = {}  # task -> expected gain per request
        self._best: list[tuple[float, int, Task]] = []
        self._oldest: deque[Task] = deque()
        self._counter = 0
        self._best_turn = False
        self._id_turn = False
        # Requests
        self._cap = ReadableCap()
        self._active = 0
        self._blocks = 0
        self._paused_at = 0.0
        self._resume_at = 0.0

        self._log: TextIO | None = None
        records = self._read_log(log_path) if log_path else []
        self._open_start_regions()
        for record in records:
            self._apply(record)
        if log_path:
            self._log = log_path.open("a", encoding="utf-8")
            self._log.write("\n")  # keeps a half-written last line separate
            if not records:
                self._write({"zoom": self._zoom})

    # --------------------------------------------------------------- event log
    def _read_log(self, path: Path) -> list[dict[str, Any]]:
        records = []
        if path.exists():
            with path.open(encoding="utf-8", errors="replace") as file:
                for line in file:
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue  # blank or half-written: that work is redone
                    if "zoom" in record:
                        self._zoom = record["zoom"]
                    records.append(record)
        return records

    def _write(self, record: dict[str, Any]) -> None:
        if self._log:
            text = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
            self._log.write(text + "\n")
            self._log.flush()

    def _record(self, record: dict[str, Any]) -> None:
        self._write(record)
        self._apply(record)

    def _apply(self, record: dict[str, Any]) -> None:
        if "word" in record:
            self._apply_search(record)
        elif "id" in record:
            self._apply_fetch(record)

    def close(self) -> None:
        if self._log:
            self._log.close()

    # ------------------------------------------------------------------- state
    def _apply_search(self, record: dict[str, Any]) -> None:
        tile, word = Tile(*record["tile"]), record["word"]
        self._waiting.pop(Task(tile, word), None)
        before = len(self._names)
        for place in record["new"]:
            self._add_place(*place)
        gained = len(self._names) - before
        for poi_id in record["hits"]:
            self._found_by.setdefault(poi_id, set()).add(word)
        self._add_links(record["links"])

        root = tile.ancestor(self._zoom)
        region = self._regions.setdefault(root, Region())
        stats = self._word_stats.setdefault(word, WordStats())
        if region.places:  # failing in an empty region says nothing about a word
            stats.requests += record["requests"]
            stats.found += gained
            if stats.found >= PROVEN_RATE * stats.requests:
                self._proven[word] = None
            else:
                self._proven.pop(word, None)

        region.rate = 0.7 * region.rate + 0.3 * gained / record["requests"]
        if gained:
            region.misses = 0
        if record["split"]:
            # Nothing new on the first page usually means nothing new below.
            for child in tile.children():
                if self.config.allows(child):
                    self._wait(Task(child, word), gained + 0.1)
        if tile == root:
            region.tried.add(word)
            if not gained:
                region.misses += 1
        if tile == root or gained:
            self._schedule_region(root)

    def _apply_fetch(self, record: dict[str, Any]) -> None:
        poi_id = record["id"]
        self._fetched.add(poi_id)
        self._ids_queued.discard(poi_id)
        if place := record.get("place"):
            self._add_place(*place)
            if place[2] is not None:
                root = Tile.at(Point(place[2], place[3]), self._zoom)
                if root in self._regions:
                    self._regions[root].words.update(record["words"])
        self._add_links(record["links"])

    def _add_place(
        self, poi_id: str, name: str, lng: float | None, lat: float | None
    ) -> None:
        if poi_id in self._names:
            return
        self._names[poi_id] = name
        if self.config.details:
            self._queue_id(poi_id)
        if lng is None or lat is None:
            return
        tile = Tile.at(Point(lng, lat), self._zoom)
        self._open_region(tile, score=10)
        region = self._regions.get(tile)
        if region is None:  # outside the allowed area
            return
        region.words.update(sorted(words_in(name)))  # same order in every run
        if ending := ending_of(name):
            region.endings[ending] += 1
        region.places += 1
        if region.places == 1:
            for neighbour in tile.neighbours():
                self._open_region(neighbour, score=5)

    def _add_links(self, ids: Iterable[str]) -> None:
        for poi_id in ids:
            self._linked.add(poi_id)
            if poi_id not in self._names:
                self._queue_id(poi_id)

    def _queue_id(self, poi_id: str) -> None:
        if poi_id not in self._fetched and poi_id not in self._ids_queued:
            self._ids_queued.add(poi_id)
            self._ids.append(poi_id)

    # -------------------------------------------------------------- scheduling
    def _open_start_regions(self) -> None:
        """Open the starts, then what surrounds them in case a start is empty."""
        starts = [Tile.at(start, self._zoom) for start in self.config.starts]
        for tile in starts:
            self._open_region(tile, score=1000)
        if self.config.within_km is None:
            for tile in starts:
                for neighbour in tile.neighbours():
                    self._open_region(neighbour, score=5)
            return
        # The area is bounded, so cover all of it, nearest regions first.
        ring = deque(starts)
        seen = set(starts)
        while ring:
            tile = ring.popleft()
            if self.config.allows(tile):
                self._open_region(tile, score=5)
                fresh = [t for t in tile.neighbours() if t not in seen]
                seen.update(fresh)
                ring.extend(fresh)

    def _open_region(self, tile: Tile, score: float) -> None:
        if tile not in self._regions and self.config.allows(tile):
            self._regions[tile] = Region()
            self._wait(Task(tile), score)

    def _schedule_region(self, tile: Tile) -> None:
        region = self._regions[tile]
        if self._next_word(region) is None:
            self._finished.add(tile)
            self._waiting.pop(Task(tile), None)
        else:
            self._finished.discard(tile)
            self._wait(Task(tile), region.rate)

    def _wait(self, task: Task, score: float) -> None:
        if task not in self._waiting:
            self._oldest.append(task)
        self._waiting[task] = score
        self._counter += 1
        heapq.heappush(self._best, (-score, self._counter, task))

    def _next_task(self) -> Task | None:
        """Alternate between the most promising and the longest-waiting task."""
        self._best_turn = not self._best_turn
        while self._waiting:
            if self._best_turn and self._best:
                score, _, task = heapq.heappop(self._best)
                valid = self._waiting.get(task) == -score
            else:
                task = self._oldest.popleft()
                valid = task in self._waiting
            if valid:
                del self._waiting[task]
                return task
        return None

    def _next_word(self, region: Region) -> str | None:
        """The untried word expected to give most new places per request.

        ``None`` when the region is finished.

        A word many known names share probably has many more; how it did in
        other regions gradually replaces that guess.
        """
        best, best_score = None, -1.0
        seeds = self.config.seed_words
        if not region.places and region.misses >= self.config.empty_patience:
            return None
        candidates: Iterable[str] = seeds
        # The more a region holds, the longer it is worth looking for the rest.
        limit = self.config.patience + math.isqrt(region.places)
        if region.misses < limit:
            candidates = (*seeds, *self._proven, *region.words)
        elif region.misses < limit + self.config.patience:
            # Words that worked elsewhere can use up the patience before a kind of
            # place found only here gets its turn, so try those kinds before ending.
            left = [word for word in region.endings if word not in region.tried]
            if left:
                return max(left, key=region.endings.__getitem__)
        for word in candidates:
            if word in region.tried:
                continue
            guess = min(MAX_PAGE_SIZE, region.words[word])
            if word in seeds:
                guess = max(guess, MAX_PAGE_SIZE // 2)
            stats = self._word_stats.get(word) or WordStats()
            score = (stats.found + 2 * guess) / (stats.requests + 2)
            if score > best_score:
                best, best_score = word, score
        return best

    # ----------------------------------------------------------------- running
    async def run(self) -> None:
        """Work until nothing is left. Cancel at any time to stop."""

        async def worker() -> None:
            while not self.blocked:
                job = self._next_job()
                if job:
                    self._active += 1
                    try:
                        await job
                    finally:
                        self._active -= 1
                elif self._active:
                    await asyncio.sleep(0.05)  # others may still create work
                else:
                    return

        await asyncio.gather(*(worker() for _ in range(self._client.concurrency)))

    def _next_job(self) -> Awaitable[None] | None:
        # Let some ids pile up so that searching goes on, but not without limit.
        self._id_turn = not self._id_turn
        if self._ids and (self._id_turn or len(self._ids) > DETAIL_BACKLOG):
            return self._fetch(self._ids.popleft())
        if task := self._next_task():
            return self._search(task)
        return self._fetch(self._ids.popleft()) if self._ids else None

    async def _search(self, task: Task) -> None:
        tile, word = task
        region = self._regions[tile.ancestor(self._zoom)]
        if word is None:
            word = self._next_word(region)
            if word is None:
                self._finished.add(tile)
                return
            region.tried.add(word)
        center, radius = tile.box.center, tile.box.search_radius_m
        places: dict[str, Poi] = {}
        total = requests = useless_pages = 0
        can_split = tile.z < MAX_ZOOM
        split = False
        at_end = False
        for page in range(1, MAX_PAGES + 1):
            result = await self._request(
                f"{word} @ {center.lng:.4f},{center.lat:.4f} r={radius} p={page}",
                lambda: self._client.search_radius(center, word, radius, page=page),
            )
            if result is None:  # not logged, so the next run searches it again
                if task.word is None:
                    self._schedule_region(tile)
                return
            requests += 1
            fresh = [p for p in result.pois if p.id not in self._names and p.id not in places]
            places.update((p.id, p) for p in result.pois)
            if page == 1:
                total = result.total
                # The server claims more than it will likely return: split now
                # instead of paging a cell we cannot read out anyway.
                split = can_split and self._cap.likely_exceeded(total)
            useless_pages = 0 if fresh else useless_pages + 1
            # Probe one page past the claimed end: the total is only an estimate,
            # so confirm nothing more is there before trusting it.
            covered = page * MAX_PAGE_SIZE >= result.total + MAX_PAGE_SIZE * PAGE_PROBE
            at_end = not result.pois or covered
            if split or at_end or useless_pages >= USELESS_PAGE_PATIENCE:
                break

        self._cap.observe(len(places))
        # We stopped before the natural end, yet the server claims more than we
        # read and we are at the ceiling: unread data remains, so look closer.
        if not split and not at_end and can_split and self._cap.capped(total, len(places)):
            split = True

        new = [p for p in places.values() if p.id not in self._names]
        done = SearchDone(tile, word, total, len(places), new, split)
        self._events.on_search(done)
        self._record(
            {
                "tile": list(tile),
                "word": word,
                "split": split,
                "requests": requests,
                "hits": list(places),
                "new": [
                    [
                        p.id,
                        p.name,
                        p.location.lng if p.location else None,
                        p.location.lat if p.location else None,
                    ]
                    for p in new
                ],
                "links": sorted(
                    {i for p in new for i in place_ids_in(p.raw) if i != p.id}
                ),
            }
        )

    async def _fetch(self, poi_id: str) -> None:
        if poi_id in self._fetched:  # a replayed queue entry that is already done
            return
        response = await self._request(
            f"detail {poi_id}", lambda: self._client.search_deep(poi_id)
        )
        if response is None:
            self._ids_queued.discard(poi_id)
            return
        detail = response.get("poiinfo") or {}
        base = detail.get("base") or {}
        record: dict[str, Any] = {"id": poi_id, "links": [], "words": []}
        if base.get("name"):  # ids of removed places have no data
            try:
                lng, lat = float(base["x"]), float(base["y"])
                Point(lng, lat)
            except (KeyError, TypeError, ValueError):
                lng = lat = None
            record["place"] = [poi_id, base["name"], lng, lat]
            types = f"{base.get('classify') or ''} {base.get('poi_tag') or ''}"
            record["words"] = sorted(words_in(types))
            record["links"] = sorted(set(place_ids_in(detail)) - {poi_id})
            # Reviews first, then both events back to back: nothing can print
            # between a place and its reviews.
            reviews = await self._reviews(poi_id) if self.config.reviews else []
            self._events.on_detail(poi_id, base["name"], detail)
            if reviews:
                self._events.on_reviews(poi_id, reviews)
        self._record(record)

    async def _reviews(self, poi_id: str) -> list[Comment]:
        """Up to ``config.reviews`` reviews.

        Each page is retried on its own. If one finally fails, the reviews read
        before it are kept.
        """
        walk = _Walk(self.config.reviews)
        reviews: list[Comment] = []
        more = True
        while more:
            page = await self._request(
                f"reviews {poi_id} page {walk.page}",
                lambda: self._client.comment_page(
                    poi_id,
                    page=walk.page,
                    page_size=2 * COMMENT_PAGE_SIZE,
                    page_pvid=walk.page_pvid,
                ),
            )
            if page is None:
                break
            fresh, more = walk.take(page)
            reviews += fresh
        return reviews

    async def _request(self, what: str, send: Callable[[], Awaitable[T]]) -> T | None:
        """Send with retries; ``None`` when it finally failed."""
        failures = 0
        while not self.blocked:
            while (delay := self._resume_at - time.monotonic()) > 0:
                await asyncio.sleep(delay)
            sent_at = time.monotonic()
            try:
                result = await send()
            except AmapBlockedError as exc:
                self._on_blocked(sent_at, exc)
            except AmapError as exc:
                failures += 1
                if failures > self.config.max_retries:
                    self._events.on_failure(what, exc)
                    return None
                wait = backoff_delay(self.config.retry_delay_s, failures - 1)
                self._events.on_retry(what, wait, exc)
                await asyncio.sleep(wait)
            else:
                self._blocks = 0
                return result
        return None

    def _on_blocked(self, sent_at: float, exc: AmapBlockedError) -> None:
        """Pause all work together; give up if pausing does not help."""
        if sent_at < self._paused_at:
            return  # answer to a request sent before the current pause
        self._blocks += 1
        if self._blocks >= self.config.max_blocks_in_a_row:
            self.blocked = True
            self._events.on_failure("blocked", exc)
            return
        wait = backoff_delay(self.config.retry_delay_s, self._blocks)
        self._paused_at = time.monotonic()
        self._resume_at = self._paused_at + wait
        self._events.on_retry("blocked", wait, exc)

    # ----------------------------------------------------------------- summary
    def summary(self) -> Summary:
        linked = self._linked & self._names.keys()  # ids that turned out to exist
        return Summary(
            places=len(self._names),
            details=len(self._fetched & self._names.keys()),
            regions=len(self._regions),
            regions_finished=len(self._finished),
            waiting=len(self._waiting),
            ids_waiting=len(self._ids),
            words_used=len(self._word_stats),
            linked=len(linked),
            linked_found=len(linked & self._found_by.keys()),
        )

    def best_words(self, count: int = 15) -> list[tuple[str, WordStats]]:
        ranked = sorted(self._word_stats.items(), key=lambda item: -item[1].found)
        return ranked[:count]
