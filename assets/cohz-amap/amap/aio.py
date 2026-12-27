"""asyncio client: rate limited, with reused connections.

Still standard library only. Blocking HTTP runs in a small thread pool, so the
event loop stays free and ``concurrency`` is the number of open connections.
"""

from __future__ import annotations

import asyncio
import http.client
import threading
import urllib.parse
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any, TypeVar

from . import params
from .client import (
    AmapBlockedError,
    AmapClient,
    AmapError,
    _all_photos,
    _check_blocked,
    _user_loc_of,
)
from .comment import COMMENT_PAGE_SIZE, Comment, CommentPage, _Walk, _check_paging
from .models import Photo, Poi, PoiDetail, Point, SearchPage

T = TypeVar("T")


class RateLimiter:
    """Spaces out request starts evenly."""

    def __init__(self, per_second: float) -> None:
        if per_second <= 0:
            raise ValueError("per_second must be > 0")
        self._interval = 1 / per_second
        self._next = 0.0

    async def wait(self) -> None:
        now = asyncio.get_running_loop().time()
        start = max(now, self._next)
        self._next = start + self._interval
        await asyncio.sleep(start - now)


class _KeepAliveClient(AmapClient):
    """Keeps one connection per thread and host. Ignores system proxies."""

    def __init__(self, timeout: float) -> None:
        super().__init__(timeout=timeout)
        self._local = threading.local()
        self._lock = threading.Lock()
        self._all: list[http.client.HTTPConnection] = []

    def _connection(self, scheme: str, netloc: str) -> http.client.HTTPConnection:
        connections = self._local.__dict__.setdefault("connections", {})
        if (scheme, netloc) not in connections:
            kind = (
                http.client.HTTPSConnection
                if scheme == "https"
                else http.client.HTTPConnection
            )
            conn = kind(netloc, timeout=self.timeout)
            connections[scheme, netloc] = conn
            with self._lock:
                self._all.append(conn)
        return connections[scheme, netloc]

    def _request(
        self,
        method: str,
        url: str,
        data: bytes | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> bytes:
        parts = urllib.parse.urlsplit(url)
        target = f"{parts.path or '/'}?{parts.query}" if parts.query else parts.path
        conn = self._connection(parts.scheme, parts.netloc)
        all_headers = {"User-Agent": self.user_agent, **(headers or {})}
        while True:
            reused = conn.sock is not None
            try:
                conn.request(method, target, body=data, headers=all_headers)
                response = conn.getresponse()
                body = response.read()
                break
            except (ConnectionError, http.client.RemoteDisconnected) as exc:
                conn.close()
                if reused:  # the server closed an idle connection: open a new one
                    continue
                raise AmapError(f"request to {parts.netloc} failed: {exc!r}") from exc
            except (OSError, http.client.HTTPException) as exc:
                conn.close()
                raise AmapError(f"request to {parts.netloc} failed: {exc!r}") from exc
        if response.status != 200:
            raise AmapError(f"HTTP {response.status} from {parts.netloc}: {body[:200]!r}")
        return body

    def close(self) -> None:
        with self._lock:
            for conn in self._all:
                conn.close()
            self._all.clear()


class AsyncAmapClient:
    """Async counterpart of :class:`AmapClient`.

    Example::

        async with AsyncAmapClient() as client:
            page = await client.search_radius(Point(121.47, 31.23), "美食", 500)
    """

    def __init__(
        self,
        *,
        concurrency: int = 4,
        requests_per_second: float = 3.0,
        timeout: float = 15.0,
    ) -> None:
        if concurrency < 1:
            raise ValueError("concurrency must be >= 1")
        self.concurrency = concurrency
        self.request_count = 0
        self._limiter = RateLimiter(requests_per_second)
        self._sync = _KeepAliveClient(timeout)
        self._executor = ThreadPoolExecutor(concurrency, thread_name_prefix="amap")

    async def __aenter__(self) -> AsyncAmapClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await asyncio.to_thread(self._executor.shutdown, cancel_futures=True)
        self._sync.close()

    async def _run(self, call: Callable[[], T]) -> T:
        """Run one blocking call that sends exactly one request."""
        await self._limiter.wait()
        self.request_count += 1
        return await asyncio.get_running_loop().run_in_executor(self._executor, call)

    async def search_radius(
        self,
        center: Point,
        keyword: str,
        radius_m: int,
        *,
        page: int = 1,
        page_size: int = params.MAX_PAGE_SIZE,
    ) -> SearchPage:
        """See :meth:`AmapClient.search_radius`."""
        return await self._run(
            partial(
                self._sync.search_radius,
                center,
                keyword,
                radius_m,
                page=page,
                page_size=page_size,
            )
        )

    async def search_list(
        self,
        pos: Sequence[str],
        keyword: str,
        locale: Sequence[str] | None = None,
        *,
        page: int = 1,
        page_size: int = 10,
    ) -> dict[str, Any]:
        """See :meth:`AmapClient.search_list`."""
        try:
            return await self._run(
                partial(
                    self._sync.search_list_app,
                    pos,
                    keyword,
                    locale,
                    page=page,
                    page_size=page_size,
                )
            )
        except AmapError:
            if page_size != 10:
                raise
            return await self._run(
                partial(self._sync.search_list_web, pos, keyword, locale, page=page)
            )

    async def search_deep_once(
        self, poi_id: str, user_loc: str = "", user_adcode: str = ""
    ) -> dict[str, Any]:
        """Fetch POI detail with a single request."""
        result = await self._run(
            partial(self._sync._deep, params.APP_HOST, poi_id, user_loc, user_adcode)
        )
        _check_blocked(result)
        return result

    async def search_deep(
        self, poi_id: str, user_loc: str = "", user_adcode: str = ""
    ) -> dict[str, Any]:
        """See :meth:`AmapClient.search_deep`."""
        for host in (params.APP_HOST, params.APP_HOST, params.APP_HOST_FALLBACK):
            result = await self._run(
                partial(self._sync._deep, host, poi_id, user_loc, user_adcode)
            )
            if "rgv587_flag" not in result:
                return result
        raise AmapBlockedError(f"detail request for {poi_id} blocked (RGV587)")

    async def detail(
        self, poi_id: str, user_loc: str = "", user_adcode: str = ""
    ) -> PoiDetail:
        """See :meth:`AmapClient.detail`."""
        poiinfo = (await self.search_deep(poi_id, user_loc, user_adcode)).get("poiinfo")
        return PoiDetail.from_api(poiinfo if isinstance(poiinfo, Mapping) else {})

    async def photos(
        self, place: str | Poi, *, review_limit: int | None = None
    ) -> tuple[Photo, ...]:
        """See :meth:`AmapClient.photos`."""
        poi_id = place.id if isinstance(place, Poi) else place
        found = self.comments(poi_id, limit=review_limit)
        detail = await self.detail(poi_id)
        return _all_photos(place, detail, [review async for review in found])

    async def search(
        self,
        pos: Sequence[str],
        keyword: str,
        locale: Sequence[str] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """See :meth:`AmapClient.search`; details are fetched concurrently."""
        if limit is not None and limit < 0:
            raise ValueError("limit must be >= 0")
        payload = await self.search_list(pos, keyword, locale)
        pois = [p for p in payload["poi_list"] if isinstance(p, dict) and p.get("id")]
        pois = pois[:limit]

        async def attach(poi: dict[str, Any]) -> None:
            loc, adcode = _user_loc_of(poi)
            try:
                poi["details"] = (
                    await self.search_deep(str(poi["id"]), loc, adcode)
                ).get("poiinfo")
            except AmapError as exc:
                poi["details"] = None
                poi["details_error"] = exc

        await asyncio.gather(*(attach(poi) for poi in pois))
        return pois

    async def comment_page(
        self,
        poi_id: str,
        *,
        page: int = 1,
        page_size: int = COMMENT_PAGE_SIZE,
        page_pvid: str = "",
        tag: str = "",
        sort: int | None = None,
        folded: bool = False,
    ) -> CommentPage:
        """See :meth:`AmapClient.comment_page`; every attempt is rate limited."""
        plain_in = params.comment_list_in(
            poi_id,
            page=page,
            page_size=page_size,
            page_pvid=page_pvid,
            tag=tag,
            sort=sort,
            folded=folded,
        )
        fetch = self._sync._comment_page_from
        for host in (params.APP_HOST, params.APP_HOST):
            try:
                return await self._run(partial(fetch, host, poi_id, plain_in))
            except AmapBlockedError:
                continue
        return await self._run(partial(fetch, params.APP_HOST_FALLBACK, poi_id, plain_in))

    def comments(
        self,
        poi_id: str,
        *,
        limit: int | None = None,
        tag: str = "",
        sort: int | None = None,
        page_size: int = 2 * COMMENT_PAGE_SIZE,
        folded: bool = False,
    ) -> AsyncIterator[Comment]:
        """See :meth:`AmapClient.comments`; every page is one rate-limited request."""
        _check_paging(limit, page_size)
        return self._walk_comments(poi_id, limit, tag, sort, page_size, folded)

    async def _walk_comments(
        self,
        poi_id: str,
        limit: int | None,
        tag: str,
        sort: int | None,
        page_size: int,
        folded: bool,
    ) -> AsyncIterator[Comment]:
        walk = _Walk(limit)
        if limit == 0:
            return
        while True:
            found = await self.comment_page(
                poi_id,
                page=walk.page,
                page_size=page_size,
                page_pvid=walk.page_pvid,
                tag=tag,
                sort=sort,
                folded=folded,
            )
            fresh, more = walk.take(found)
            for comment in fresh:
                yield comment
            if not more:
                return
