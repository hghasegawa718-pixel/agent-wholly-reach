"""高德 (Amap) app-protocol search/detail/review client.

What it does:

* search POIs with the app's signed ``poi/infolite`` request
* fetch POI detail from ``deepinfo/poilite``
* combine both with :func:`search`
* read a place's reviews with their text: :func:`comments`
* the same calls for asyncio: :class:`AsyncAmapClient`
* start anywhere and let results drive the search: :class:`Explorer`
* collect every place in an area: :class:`AreaCrawler` / ``python -m amap``

Example::

    import amap

    pos = ("121.628808", "31.204888")   # lng, lat
    for poi in amap.search(pos, "美食", limit=5):
        if poi["details"]:   # None if that detail request failed
            print(poi["name"], poi["details"]["base"]["address"])
    for review in amap.comments(poi["id"], limit=3):
        print(review.author, review.score, review.text)
"""

from .aio import AsyncAmapClient
from .categories import CATEGORY_NAMES
from .client import (
    AmapBlockedError,
    AmapClient,
    AmapError,
    comment_page,
    comments,
    detail,
    photos,
    search,
    search_deep,
    search_list,
)
from .comment import Comment, CommentPage, CommentTab, review_images
from .crawler import AreaCrawler, CrawlConfig, CrawlReport
from .explorer import (
    ExploreConfig,
    Explorer,
    ExplorerEvents,
    SearchDone,
    Summary,
)
from .models import (
    CHINA,
    IMAGE_BASE,
    BBox,
    Category,
    CellStatus,
    MenuItem,
    Photo,
    Poi,
    PoiDetail,
    Point,
    QueryType,
    SearchPage,
    StopReason,
    image_urls,
)
from .regions import (
    CHINA_ADCODE,
    Region,
    fetch_regions,
    resolve,
    start_points,
)
from .params import (
    APP_HOST,
    APP_HOST_FALLBACK,
    AOS_KEY,
    CHANNEL,
    WEB_SEARCH_URL,
    comment_list_in,
    deep_body,
    deep_in,
    search_list_in,
)
from .store import CrawlStore
from .xxtea import amap_decode, amap_encode

__version__ = "1.2.0"

__all__ = [
    "AreaCrawler",
    "AsyncAmapClient",
    "CATEGORY_NAMES",
    "BBox",
    "CHINA",
    "CHINA_ADCODE",
    "IMAGE_BASE",
    "Category",
    "CellStatus",
    "MenuItem",
    "CrawlConfig",
    "CrawlReport",
    "CrawlStore",
    "ExploreConfig",
    "Explorer",
    "ExplorerEvents",
    "SearchDone",
    "Summary",
    "Photo",
    "Poi",
    "PoiDetail",
    "Point",
    "QueryType",
    "image_urls",
    "Region",
    "fetch_regions",
    "resolve",
    "start_points",
    "SearchPage",
    "StopReason",
    "AmapBlockedError",
    "AmapClient",
    "AmapError",
    "APP_HOST",
    "APP_HOST_FALLBACK",
    "AOS_KEY",
    "CHANNEL",
    "WEB_SEARCH_URL",
    "amap_decode",
    "amap_encode",
    "comment_list_in",
    "deep_body",
    "deep_in",
    "detail",
    "photos",
    "search",
    "search_deep",
    "search_list",
    "search_list_in",
    "Comment",
    "CommentPage",
    "CommentTab",
    "comment_page",
    "comments",
    "review_images",
]
