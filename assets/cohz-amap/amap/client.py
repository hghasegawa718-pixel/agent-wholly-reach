"""Async-free, stdlib-only client for the 高德 (Amap) app protocol.

Primary path is the app's own signed request against ``m5-x.amap.com``:

* search: ``GET /ws/mapapi/poi/infolite/?ent=2&in=<XXTEA+Base64>&csid=<uuid>``
* detail: ``POST /ws/shield/dsp/valueadded/deepinfo/poilite`` (body also encoded)
* reviews: ``GET /ws/info_bff/commentList`` (see :mod:`amap.comment`)

``m5.amap.com`` started answering those requests with an Alibaba
SecurityGuard ``punish``/RGV587 page, so it is only used as a fallback.
The PC web endpoint ``www.amap.com/service/poiInfoPlan`` is used as the
search fallback (no anti-bot challenge).
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any

from . import comment, params
from .comment import Comment, CommentApi, CommentPage
from .errors import AmapBlockedError, AmapError
from .models import (
    Photo,
    Poi,
    PoiDetail,
    Point,
    ResultCode,
    SearchPage,
    unique_photos,
)
from .xxtea import amap_encode

__all__ = [
    "AmapBlockedError",
    "AmapClient",
    "AmapError",
    "comment_page",
    "comments",
    "detail",
    "photos",
    "search",
    "search_deep",
    "search_list",
]


def _as_pos(pos: Sequence[str] | None) -> tuple[str, str]:
    if isinstance(pos, str) or not pos or len(pos) < 2:
        raise ValueError("pos must be a (lng, lat) sequence")
    return str(pos[0]), str(pos[1])


def _as_locale(
    locale: Sequence[str] | None, pos: Sequence[str]
) -> tuple[str, str, str, str]:
    if locale:
        if isinstance(locale, str) or len(locale) != 4:
            raise ValueError("locale must be (lng1, lat1, lng2, lat2)")
        return tuple(str(v) for v in locale)  # type: ignore[return-value]
    lng, lat = _as_pos(pos)
    return (lng, lat, lng, lat)


def _check_page(page: int, page_size: int) -> None:
    if page < 1:
        raise ValueError("page must be >= 1")
    if not 1 <= page_size <= params.MAX_PAGE_SIZE:
        raise ValueError(f"page_size must be 1..{params.MAX_PAGE_SIZE}")


def _check_blocked(result: Any) -> None:
    if isinstance(result, dict) and "rgv587_flag" in result:
        raise AmapBlockedError("request blocked by risk control (RGV587)")


def _user_loc_of(poi: Mapping[str, Any]) -> tuple[str, str]:
    """A ``poi_list`` item's own ("lng,lat", adcode) location context, or ("", "").

    A detail request must carry ``user_loc`` and ``user_adcode`` together or not
    at all: a location without a matching adcode makes the server answer with an
    empty body (code 3). So both are returned, or neither.
    """
    lng, lat, adcode = poi.get("longitude"), poi.get("latitude"), poi.get("adcode")
    if lng and lat and adcode:
        return f"{lng},{lat}", str(adcode)
    return "", ""


def _all_photos(
    place: str | Poi, detail: PoiDetail, reviews: Iterable[Comment]
) -> tuple[Photo, ...]:
    """The place's own photos, then the search preview, then review photos."""
    found = list(detail.photos)
    if isinstance(place, Poi):
        found.append(Photo(place.thumbnail, "search"))
    found += (Photo(url, "review") for review in reviews for url in review.images)
    return unique_photos(found)


class AmapClient(CommentApi):
    """Small synchronous client using only the standard library."""

    def __init__(
        self,
        timeout: float = 20.0,
        user_agent: str = params.DEFAULT_UA,
    ) -> None:
        self.timeout = timeout
        self.user_agent = user_agent

    # ------------------------------------------------------------------ HTTP
    def _request(
        self,
        method: str,
        url: str,
        data: bytes | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> bytes:
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("User-Agent", self.user_agent)
        for key, value in (headers or {}).items():
            request.add_header(key, value)
        try:
            with urllib.request.urlopen(
                request, timeout=timeout or self.timeout
            ) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read()[:200]
            except (OSError, http.client.HTTPException):
                body = b""  # the status code is still worth reporting
            raise AmapError(f"HTTP {exc.code} for {url}: {body!r}") from exc
        except urllib.error.URLError as exc:
            raise AmapError(f"request to {url} failed: {exc.reason}") from exc
        except (OSError, http.client.HTTPException) as exc:
            # Raised while reading the body: timeout, reset, truncated response.
            raise AmapError(f"request to {url} failed: {exc!r}") from exc

    @staticmethod
    def _json(body: bytes) -> Any:
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            snippet = body[:200].decode("utf-8", "replace")
            raise AmapError(f"non-JSON response: {snippet!r}") from exc

    # ---------------------------------------------------------------- search
    def search_list_app(
        self,
        pos: Sequence[str],
        keyword: str,
        locale: Sequence[str] | None = None,
        *,
        page: int = 1,
        page_size: int = 10,
    ) -> dict[str, Any]:
        """App-packet search (``m5-x.amap.com``)."""
        _check_page(page, page_size)
        lng, lat = _as_pos(pos)
        box = _as_locale(locale, (lng, lat))
        result = self._infolite(
            params.search_list_in(
                (lng, lat), keyword, box, page=page, page_size=page_size
            )
        )
        if not isinstance(result.get("poi_list"), list):
            raise AmapError(f"unexpected app search response: {str(result)[:200]}")
        return result

    def search_radius(
        self,
        center: Point,
        keyword: str,
        radius_m: int,
        *,
        page: int = 1,
        page_size: int = params.MAX_PAGE_SIZE,
    ) -> SearchPage:
        """One page of the places within ``radius_m`` of ``center``.

        The server returns roughly 600 results at most, whatever ``total`` is.
        """
        _check_page(page, page_size)
        if radius_m < 1:
            raise ValueError("radius_m must be >= 1")
        pos = (f"{center.lng:.6f}", f"{center.lat:.6f}")
        result = self._infolite(
            params.search_list_in(
                pos, keyword, pos + pos, page=page, page_size=page_size, radius=radius_m
            )
        )
        code = result.get("code")
        if code == ResultCode.NOT_FOUND:
            return SearchPage(total=0, pois=())
        items = result.get("poi_list")
        try:
            total = int(result["total"])
        except (KeyError, TypeError, ValueError):
            total = -1
        if items is None and (total == 0 or page > 1):
            items = []  # the server leaves the list out when it has nothing
        if code != ResultCode.OK or total < 0 or not isinstance(items, list):
            raise AmapError(
                f"unexpected radius search response: code={code!r} "
                f"message={result.get('message')!r}"
            )
        pois = (Poi.from_api(item) for item in items if isinstance(item, dict))
        return SearchPage(total=total, pois=tuple(p for p in pois if p is not None))

    def _infolite(self, plain_in: str) -> dict[str, Any]:
        query = urllib.parse.urlencode(
            {
                "ent": params.ENT,
                "in": amap_encode(plain_in),
                "csid": params.new_csid(),
            }
        )
        url = f"{params.APP_HOST}/ws/mapapi/poi/infolite/?{query}"
        body = self._request("GET", url, headers={"Referer": f"{params.APP_HOST}/"})
        result = self._json(body)
        _check_blocked(result)
        if not isinstance(result, dict):
            raise AmapError(f"unexpected app search response: {str(result)[:200]}")
        return result

    def search_list_web(
        self,
        pos: Sequence[str],
        keyword: str,
        locale: Sequence[str] | None = None,  # noqa: ARG002 - not used here
        *,
        page: int = 1,
    ) -> dict[str, Any]:
        """Fallback PC web search (``poiInfoPlan``), same ``poi_list`` shape.

        Always 10 results per page: larger pages time out on this endpoint.
        """
        _check_page(page, 10)
        lng, lat = _as_pos(pos)
        query = urllib.parse.urlencode(
            {
                "query_type": "TQUERY",
                "keywords": keyword,
                "user_loc": f"{lng},{lat}",
                "pagesize": "10",
                "pagenum": str(page),
            }
        )
        url = f"{params.WEB_SEARCH_URL}?{query}"
        body = self._request(
            "GET",
            url,
            headers={
                "Referer": "https://www.amap.com/",
                "Accept": "application/json, text/plain, */*",
            },
        )
        payload = self._json(body)
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or not isinstance(data.get("poi_list"), list):
            raise AmapError(f"unexpected web search response: {str(payload)[:200]}")
        return data

    def search_list(
        self,
        pos: Sequence[str],
        keyword: str,
        locale: Sequence[str] | None = None,
        *,
        page: int = 1,
        page_size: int = 10,
    ) -> dict[str, Any]:
        """Search POIs. Tries the app gateway first, then the PC web endpoint.

        The web endpoint only has pages of 10, so other page sizes raise the
        app error instead of returning a page that does not line up.
        """
        try:
            return self.search_list_app(
                pos, keyword, locale, page=page, page_size=page_size
            )
        except AmapError:
            if page_size != 10:
                raise
            return self.search_list_web(pos, keyword, locale, page=page)

    # ---------------------------------------------------------------- detail
    def _deep(
        self, host: str, poi_id: str, user_loc: str = "", user_adcode: str = ""
    ) -> dict[str, Any]:
        query = urllib.parse.urlencode(
            {
                "ent": params.ENT,
                "in": amap_encode(params.deep_in()),
                "csid": params.new_csid(),
            }
        )
        url = f"{host}/ws/shield/dsp/valueadded/deepinfo/poilite?{query}"
        body = amap_encode(params.deep_body(poi_id, user_loc, user_adcode)).encode("ascii")
        raw = self._request(
            "POST",
            url,
            data=body,
            headers={
                "Referer": f"{host}/",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        result = self._json(raw)
        if not isinstance(result, dict):
            raise AmapError(f"unexpected detail response: {str(result)[:200]}")
        return result

    def search_deep(
        self, poi_id: str, user_loc: str = "", user_adcode: str = ""
    ) -> dict[str, Any]:
        """Fetch POI detail. Retries/falls back when RGV587 risk control hits.

        ``user_loc`` ("lng,lat") and ``user_adcode`` are optional location
        context; empty by default. Raises :class:`AmapBlockedError` if every
        attempt is blocked.
        """
        for host in (params.APP_HOST, params.APP_HOST, params.APP_HOST_FALLBACK):
            result = self._deep(host, poi_id, user_loc, user_adcode)
            if "rgv587_flag" not in result:
                return result
        raise AmapBlockedError(f"detail request for {poi_id} blocked (RGV587)")

    def detail(
        self, poi_id: str, user_loc: str = "", user_adcode: str = ""
    ) -> PoiDetail:
        """POI detail as a ready :class:`PoiDetail`.

        Convenience over :meth:`search_deep`, which returns the raw response:
        this parses its ``poiinfo`` into assembled, de-duplicated values. The
        review *text* is a separate request -- see :meth:`comments`; this
        carries only :attr:`PoiDetail.review_count`.
        """
        poiinfo = self.search_deep(poi_id, user_loc, user_adcode).get("poiinfo")
        return PoiDetail.from_api(poiinfo if isinstance(poiinfo, Mapping) else {})

    def photos(
        self, place: str | Poi, *, review_limit: int | None = None
    ) -> tuple[Photo, ...]:
        """Every photo of a place that can be reached, each with its source.

        A detail holds about five photos of the full album. This adds those
        attached to reviews, reading ``review_limit`` reviews (default: all, one
        request per page). Pass a :class:`Poi` from a search to include its
        preview photo as well.
        """
        poi_id = place.id if isinstance(place, Poi) else place
        reviews = self.comments(poi_id, limit=review_limit)
        return _all_photos(place, self.detail(poi_id), reviews)

    # ----------------------------------------------------------------- combo
    def search(
        self,
        pos: Sequence[str],
        keyword: str,
        locale: Sequence[str] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search and attach each POI's detail under ``details``.

        ``limit`` caps how many POIs are returned, and so how many detail
        requests are sent. If one detail request fails, that POI is kept with
        ``details=None`` and the :class:`AmapError` under ``details_error``.
        """
        if limit is not None and limit < 0:
            raise ValueError("limit must be >= 0")
        payload = self.search_list(pos, keyword, locale)
        results = [p for p in payload.get("poi_list", []) if isinstance(p, dict)]
        kept: list[dict[str, Any]] = []
        for poi in results:
            if limit is not None and len(kept) >= limit:
                break
            poi_id = poi.get("id")
            if not poi_id:
                continue
            loc, adcode = _user_loc_of(poi)
            try:
                poi["details"] = self.search_deep(
                    str(poi_id), loc, adcode
                ).get("poiinfo")
            except AmapError as exc:
                poi["details"] = None
                poi["details_error"] = exc
            kept.append(poi)
        return kept


_default_client = AmapClient()


def search_list(
    pos: Sequence[str],
    keyword: str,
    locale: Sequence[str] | None = None,
    *,
    page: int = 1,
    page_size: int = 10,
) -> dict[str, Any]:
    """Module-level convenience wrapper around :meth:`AmapClient.search_list`."""
    return _default_client.search_list(
        pos, keyword, locale, page=page, page_size=page_size
    )


def search_deep(poi_id: str) -> dict[str, Any]:
    """Module-level convenience wrapper around :meth:`AmapClient.search_deep`."""
    return _default_client.search_deep(poi_id)


def detail(poi_id: str) -> PoiDetail:
    """Module-level convenience wrapper around :meth:`AmapClient.detail`."""
    return _default_client.detail(poi_id)


def photos(place: str | Poi, *, review_limit: int | None = None) -> tuple[Photo, ...]:
    """Module-level convenience wrapper around :meth:`AmapClient.photos`."""
    return _default_client.photos(place, review_limit=review_limit)


def search(
    pos: Sequence[str],
    keyword: str,
    locale: Sequence[str] | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Module-level convenience wrapper around :meth:`AmapClient.search`."""
    return _default_client.search(pos, keyword, locale, limit)


def comment_page(
    poi_id: str,
    *,
    page: int = 1,
    page_size: int = comment.COMMENT_PAGE_SIZE,
    page_pvid: str = "",
    tag: str = "",
    sort: int | None = None,
    folded: bool = False,
) -> CommentPage:
    """Module-level convenience wrapper around :meth:`AmapClient.comment_page`."""
    return _default_client.comment_page(
        poi_id,
        page=page,
        page_size=page_size,
        page_pvid=page_pvid,
        tag=tag,
        sort=sort,
        folded=folded,
    )


def comments(
    poi_id: str,
    *,
    limit: int | None = None,
    tag: str = "",
    sort: int | None = None,
    page_size: int = 2 * comment.COMMENT_PAGE_SIZE,
    folded: bool = False,
) -> Iterator[Comment]:
    """Module-level convenience wrapper around :meth:`AmapClient.comments`."""
    return _default_client.comments(
        poi_id, limit=limit, tag=tag, sort=sort, page_size=page_size, folded=folded
    )
