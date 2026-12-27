"""Reviews of a place: the app's 全部评价 page.

``GET /ws/info_bff/commentList`` answers with a page layout. Under
``data.modules`` sit ``first_tab`` and ``second_tab``, the filter tabs, and
``review_list``, one page of reviews, each with its full text. The request is
signed over ``adiu`` alone, so the same device parameters serve every place.

Example::

    client = amap.AmapClient()
    for review in client.comments("B0FFH8WT8W", limit=5):
        print(review.author, review.score, review.text)

    page = client.comment_page("B0FFH8WT8W")
    with_pictures = next(t for t in page.tabs if t.tag)   # e.g. 带图
    client.comments("B0FFH8WT8W", tag=with_pictures.tag)
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from . import params
from .errors import AmapBlockedError, AmapError
from .models import clean_url
from .xxtea import amap_encode

__all__ = ["Comment", "CommentApi", "CommentPage", "CommentTab", "review_images"]

COMMENT_URL = "/ws/info_bff/commentList"
COMMENT_PAGE_SIZE = 10  # what the app asks for; up to params.MAX_COMMENT_PAGE_SIZE
_TAG = re.compile(r"<[^>]+>")


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _plain(markup: Any) -> str:
    """Replies arrive as small HTML fragments, e.g. ``<font>…</font>``."""
    return html.unescape(_TAG.sub("", _text(markup))).strip()


def _media(pic_info: Any) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Picture URLs and video URLs of a review, in the server's order."""
    images: list[str] = []
    videos: list[str] = []
    for pic in pic_info if isinstance(pic_info, list) else ():
        if not isinstance(pic, Mapping):
            continue
        if pic.get("mediaType") == "VIDEO":
            url = clean_url(pic.get("videoUrl") or pic.get("url"))
            if url:
                videos.append(url)
        else:
            url = clean_url(pic.get("url"))
            if url:
                images.append(url)
    return tuple(images), tuple(videos)


def _ratings(tabs: Any) -> tuple[tuple[str, str], ...]:
    """(aspect, answer) pairs from the structured rating a review may carry,
    e.g. 排队时长 → 不需排队."""
    if not isinstance(tabs, str) or not tabs:
        return ()
    try:
        groups = json.loads(tabs).get("defaultTabs")
    except ValueError:
        return ()
    pairs: list[tuple[str, str]] = []
    for group in groups or []:
        for item in (group or {}).get("items") or []:
            title = _text(item.get("title"))
            answers = [
                answer
                for answer in (_text(c.get("content")) for c in item.get("contents") or [])
                if answer
            ]
            if title and answers:
                pairs.append((title, " ".join(answers)))
    return tuple(pairs)


def review_images(reviews: Iterable[Comment]) -> tuple[str, ...]:
    """Every distinct picture URL across ``reviews``, in the order first seen.

    Each review carries its own photos, so gathering them is how to reach more
    pictures of a place than the few a detail response holds (``pic.gallery`` is
    a fixed handful). Videos are left out; see :attr:`Comment.videos` for those.

    Example::

        from amap import comments, review_images
        pics = review_images(comments("B0FFH8WT8W", limit=50))
    """
    urls: list[str] = []
    seen: set[str] = set()
    for review in reviews:
        for url in review.images:
            if url and url not in seen:
                seen.add(url)
                urls.append(url)
    return tuple(urls)


@dataclass(frozen=True, slots=True)
class Comment:
    """One review. ``text`` is the review body; ``images``/``videos`` the media."""

    id: str  # review_id
    text: str
    score: float | None
    score_desc: str = ""  # e.g. 超赞
    author: str = ""
    author_id: str = ""
    avatar: str = ""
    anonymous: bool = False
    created: str = ""  # day the review was written, e.g. 2025-08-28
    source: str = ""  # where the review was posted, e.g. 高德地图
    images: tuple[str, ...] = ()
    videos: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()  # what the review mentions, e.g. 出餐快
    ratings: tuple[tuple[str, str], ...] = ()  # aspect → answer
    likes: int | None = None
    views: int | None = None  # how many saw the review
    favorites: int | None = None  # 收藏 count
    author_level: int | None = None  # the author's contribution level (gumdamLevel)
    replies: tuple[str, ...] = ()  # replies to the review, HTML removed
    content_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_api(cls, data: Mapping[str, Any]) -> Comment | None:
        """Parse one ``review_list`` item's ``data``; ``None`` if it has no id."""
        comment_id = _text(data.get("review_id")) or _text(data.get("contentId"))
        if not comment_id:
            return None
        user = data.get("userInfo")
        user = user if isinstance(user, Mapping) else {}
        cp = data.get("cpInfo")
        cp = cp if isinstance(cp, Mapping) else {}
        action = data.get("actionInfo")
        action = action if isinstance(action, Mapping) else {}
        interaction = data.get("interactionInfo")
        interaction = interaction if isinstance(interaction, Mapping) else {}
        images, videos = _media(data.get("pic_info"))
        likes = _number(action.get("likeNum"))
        views = _number(action.get("viewNum"))
        favorites = _number(action.get("favorNum"))
        level = _number(user.get("gumdamLevel"))
        return cls(
            id=comment_id,
            text=_text(data.get("review")),
            score=_number(data.get("score")),
            score_desc=_text(data.get("scoreDesc")),
            author=_text(user.get("nickname")),
            author_id=_text(user.get("uid")),
            avatar=_text(user.get("avatar")),
            anonymous=data.get("isAnonymous") in (True, "True", "true", 1, "1")
            or user.get("isAnonymous") in (True, "True", "true", 1, "1"),
            created=_text(data.get("create_time")) or _text(data.get("relativeCreatTime")),
            source=_text(data.get("srcName")) or _text(cp.get("cpName")),
            images=images,
            videos=videos,
            tags=tuple(
                tag for tag in (_text(t.get("tag_name")) for t in data.get("tagList") or []) if tag
            ),
            ratings=_ratings(data.get("tabs")),
            likes=int(likes) if likes is not None else None,
            views=int(views) if views is not None else None,
            favorites=int(favorites) if favorites is not None else None,
            author_level=int(level) if level is not None else None,
            replies=tuple(
                text
                for text in (_plain(r.get("content")) for r in interaction.get("replayInfo") or [])
                if text
            ),
            content_id=_text(data.get("contentId")),
            raw=dict(data),
        )


@dataclass(frozen=True, slots=True)
class CommentTab:
    """A filter tab above the review list, e.g. 带图 (has pictures), 最新 (newest).

    To list a tab's reviews pass its ``tag`` and ``sort`` to
    :meth:`AmapClient.comments`. The first tab of all has neither and asks for
    the unfiltered list.
    """

    name: str
    tag: str = ""  # value for the ``tag`` argument
    count: int | None = None  # reviews behind the tab, when the server says
    sort: int | None = None  # ``sort`` argument when the tab reorders instead

    @classmethod
    def from_api(cls, entry: Mapping[str, Any]) -> CommentTab | None:
        name = _text(entry.get("tagName"))
        if not name:
            return None
        request = entry.get("params")
        request = request if isinstance(request, Mapping) else {}
        count = _number(entry.get("count"))
        sort = _number(request.get("sort"))
        return cls(
            name=name,
            tag=_text(request.get("tags")),
            count=int(count) if count is not None else None,
            sort=int(sort) if sort is not None else None,
        )


def _module_data(module: Any) -> Mapping[str, Any]:
    data = module.get("data") if isinstance(module, Mapping) else None
    return data if isinstance(data, Mapping) else {}


@dataclass(frozen=True, slots=True)
class CommentPage:
    """One page of a place's reviews.

    ``tabs`` are the filter tabs offered with the list; the folded list has
    none. ``page_pvid`` must travel with the request for every later page:
    without it pages repeat reviews and skip others.
    """

    comments: tuple[Comment, ...]
    has_more: bool
    page_pvid: str = ""
    tabs: tuple[CommentTab, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_api(cls, response: Mapping[str, Any]) -> CommentPage:
        data = response.get("data")
        modules = data.get("modules") if isinstance(data, Mapping) else None
        modules = modules if isinstance(modules, Mapping) else {}
        reviews = _module_data(modules.get("review_list"))
        items = reviews.get("list")
        comments: Iterable[Comment | None] = ()
        if isinstance(items, list):
            comments = (
                Comment.from_api(data)
                for item in items
                if isinstance(item, Mapping) and isinstance(data := item.get("data"), Mapping)
            )
        tabs: Iterable[CommentTab | None] = (
            CommentTab.from_api(entry)
            for name in ("first_tab", "second_tab")
            for entry in _module_data(modules.get(name)).get("content") or []
            if isinstance(entry, Mapping)
        )
        return cls(
            comments=tuple(comment for comment in comments if comment is not None),
            has_more=reviews.get("hasMore") is True,
            page_pvid=_text(reviews.get("pagePvid")),
            tabs=tuple(tab for tab in tabs if tab is not None),
            raw=dict(response),
        )


class _Walk:
    """State of one pass through the pages of a review list."""

    def __init__(self, limit: int | None) -> None:
        self.limit = limit
        self.page = 1
        self.page_pvid = ""
        self.count = 0
        self._seen: set[str] = set()

    def take(self, found: CommentPage) -> tuple[list[Comment], bool]:
        """The reviews of ``found`` not yielded before, and whether to go on.

        A page that repeats what an earlier one returned ends the walk, so a
        server that keeps saying ``hasMore`` cannot keep us requesting.
        """
        self.page_pvid = found.page_pvid or self.page_pvid
        fresh = [comment for comment in found.comments if comment.id not in self._seen]
        self._seen.update(comment.id for comment in found.comments)
        if self.limit is not None:
            fresh = fresh[: max(self.limit - self.count, 0)]
        self.count += len(fresh)
        more = found.has_more and bool(fresh)
        if self.limit is not None:
            more = more and self.count < self.limit
        self.page += 1
        return fresh, more


def _check_paging(limit: int | None, page_size: int) -> None:
    if limit is not None and limit < 0:
        raise ValueError("limit must be >= 0")
    if not 1 <= page_size <= params.MAX_COMMENT_PAGE_SIZE:
        raise ValueError(f"page_size must be 1..{params.MAX_COMMENT_PAGE_SIZE}")


class CommentApi:
    """Review requests; :class:`AmapClient` mixes this in."""

    if TYPE_CHECKING:  # the client class provides the transport
        _request: Callable[..., bytes]
        _json: Callable[[bytes], Any]

    def _comment_list(self, host: str, plain_in: str) -> dict[str, Any]:
        query = urllib.parse.urlencode(
            {"ent": params.ENT, "in": amap_encode(plain_in), "csid": params.new_csid()}
        )
        url = f"{host}{COMMENT_URL}?{query}"
        result = self._json(self._request("GET", url, headers={"Referer": f"{host}/"}))
        if not isinstance(result, dict):
            raise AmapError(f"unexpected comment response: {str(result)[:200]}")
        return result

    def _comment_page_from(self, host: str, poi_id: str, plain_in: str) -> CommentPage:
        """Fetch one page from ``host`` with exactly one request."""
        result = self._comment_list(host, plain_in)
        if "rgv587_flag" in result:
            raise AmapBlockedError(f"comment request for {poi_id} blocked (RGV587)")
        code = result.get("code")
        if str(code) != "1":
            raise AmapError(
                f"comment request for {poi_id} failed: code={code!r} "
                f"message={result.get('message')!r}"
            )
        return CommentPage.from_api(result)

    def comment_page(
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
        """Fetch one page of a place's reviews.

        ``page_pvid`` is the ``page_pvid`` of the first page and is needed for
        every later one. ``tag`` and ``sort`` come from a :class:`CommentTab`.
        ``folded`` returns the reviews the platform folded away instead of the
        usual list. Raises :class:`AmapBlockedError` if every attempt is blocked.
        """
        plain_in = params.comment_list_in(
            poi_id,
            page=page,
            page_size=page_size,
            page_pvid=page_pvid,
            tag=tag,
            sort=sort,
            folded=folded,
        )
        for host in (params.APP_HOST, params.APP_HOST):
            try:
                return self._comment_page_from(host, poi_id, plain_in)
            except AmapBlockedError:
                continue
        return self._comment_page_from(params.APP_HOST_FALLBACK, poi_id, plain_in)

    def comments(
        self,
        poi_id: str,
        *,
        limit: int | None = None,
        tag: str = "",
        sort: int | None = None,
        page_size: int = 2 * COMMENT_PAGE_SIZE,
        folded: bool = False,
    ) -> Iterator[Comment]:
        """Every review of a place, one request per page.

        ``limit`` stops after that many reviews. ``tag`` and ``sort`` pick a
        filter tab (:attr:`CommentPage.tabs`). A review the server repeats on
        another page is yielded once.
        """
        _check_paging(limit, page_size)
        if limit == 0:
            return iter(())
        return self._walk_comments(poi_id, limit, tag, sort, page_size, folded)

    def _walk_comments(
        self,
        poi_id: str,
        limit: int | None,
        tag: str,
        sort: int | None,
        page_size: int,
        folded: bool,
    ) -> Iterator[Comment]:
        walk = _Walk(limit)
        while True:
            found = self.comment_page(
                poi_id,
                page=walk.page,
                page_size=page_size,
                page_pvid=walk.page_pvid,
                tag=tag,
                sort=sort,
                folded=folded,
            )
            fresh, more = walk.take(found)
            yield from fresh
            if not more:
                return
