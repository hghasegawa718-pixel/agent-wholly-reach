"""Request parameters for the 高德 (Amap) app protocol.

Builds the plain ``in`` payloads and their AOS signatures.
Values are captured from the Android app (v8.1.2.2216 era) and still accepted
by the ``m5-x.amap.com`` gateway.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Sequence
from urllib.parse import quote_plus

from .models import QueryType
from .xxtea import amap_encode

CHANNEL = "amap7a"
AOS_KEY = "xnaEwInMxaMQ2m0cw6Y1bDm7ns0YVxYS9v7JlC8I"
ENT = "2"

APP_HOST = "https://m5-x.amap.com"
APP_HOST_FALLBACK = "http://m5.amap.com"
WEB_SEARCH_URL = "https://www.amap.com/service/poiInfoPlan"

MAX_PAGE_SIZE = 30  # the app gateway silently clamps larger values
MAX_COMMENT_PAGE_SIZE = 50  # bigger pages come back with reviews missing

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# Device and session parameters that every app request carries, as captured
# with the detail request. The gateway verifies the signature only: the values
# need not be current, but the fields a signature names must be present.
COMMON = {
    "dip": "10880",
    "diu": "99000645711814",
    "session": "230675426",
    "aetraffic": "9",
    "appstartid": "230675426",
    "adiu": "75ad956e96004knjioier56181da4e",
    "cifa": (
        "3804800718EC3F0755E6DB01010702CC0100000000000000000000103600000F00"
        "0000D1330000000000001600000005004D3537314307006D32636E6F74650500"
        "4D65697A750A00382E312E322E32323136000000000000000000001D00"
    ),
    "diu2": "fbec258cebabffffffe8",
    "ajxversion": "v0005.0.080102.2160.0",
    "div": "ANDH080102",
    "output": "json",
    "siv": "ANDH080102",
    "dic": "C021100013426",
    "BID_F": "M010000",
    "stepid": "106",
    "diu3": (
        "b1cf2715c7a145f48fb9192a1a4b7326"
        "-c32b2bf3c86e2918809bca59633d7151"
    ),
    "tid": "V+jp9ns5lmMDAEP/B0uUXfKH",
    "spm": "0725486450776563",
    "dibv": "2216",
    "client_network_class": "4",
    "channel": CHANNEL,
}


def java_urlencode(value: str) -> str:
    """Match ``java.net.URLEncoder.encode`` (space -> ``+``, ``*`` kept)."""
    return quote_plus(value, safe="*").replace("~", "%7E")


def sign(text: str) -> str:
    """AOS signature: MD5(channel + text + "@" + aos_key), upper-case."""
    payload = (CHANNEL + text + "@" + AOS_KEY).encode("utf-8")
    return hashlib.md5(payload).hexdigest().upper()


def new_csid() -> str:
    return str(uuid.uuid4())


def _java_string_hash(key: str) -> int:
    value = 0
    for char in key:
        value = (31 * value + ord(char)) & 0xFFFFFFFF
    return (value ^ (value >> 16)) & 0xFFFFFFFF


def java_hashmap_order(keys: Sequence[str]) -> list[str]:
    """Iterate ``keys`` in the bucket order of a ``java.util.HashMap``.

    The app side splices its parameters by iterating a
    ``HashMap``, so this keeps that order. The server does not
    depend on the order once a request carries the frame that
    :func:`xxtea.pack` adds; the function stays so that existing payloads are
    unchanged. Capacity starts at 16 and doubles past a load factor of 0.75.
    """
    capacity = 16
    for size in range(1, len(keys) + 1):
        if size > capacity * 3 // 4:
            capacity *= 2
    buckets: dict[int, list[str]] = {}
    for key in keys:
        buckets.setdefault(_java_string_hash(key) & (capacity - 1), []).append(key)
    ordered: list[str] = []
    for index in range(capacity):
        ordered.extend(buckets.get(index, ()))
    return ordered


def splice(params: dict[str, str]) -> str:
    return "&".join(f"{java_urlencode(k)}={java_urlencode(v)}" for k, v in params.items())


def splice_hashmap(params: dict[str, str]) -> str:
    """``splice`` in Java HashMap iteration order."""
    order = java_hashmap_order(list(params.keys()))
    return splice({key: params[key] for key in order})


def search_list_in(
    pos: Sequence[str],
    keyword: str,
    locale: Sequence[str],
    *,
    page: int = 1,
    page_size: int = 10,
    radius: int | None = None,
) -> str:
    """Build the plain ``in`` payload for ``/ws/mapapi/poi/infolite/``.

    With ``radius`` (metres) results are limited to that circle around ``pos``.
    ``locale`` alone does not limit results to the box.
    """
    query_type = QueryType.KEYWORD if radius is None else QueryType.RADIUS
    params: dict[str, str] = {
        "search_operate": "1",
        "need_recommend": "1",
        "cifa": (
            "3804800717D83F07B42EDC01010702CC0100000000000000000000103600000F00"
            "0000FF310000000000001600000005004D3537314307006D32636E6F74650500"
            "4D65697A750A00382E312E322E32323136000000000000000000002F00"
        ),
        "utd_sceneid": "101000",
        "transfer_pdheatmap": "0",
        "user_loc": ",".join(pos),
        "siv": "ANDH080102",
        "dic": "C021100013426",
        "loc_strict": "false",
        "version": "2.19",
        "channel": CHANNEL,
        "session": "230397662",
        "transfer_nearby_time_opt": "",
        "transfer_nearby_bucket": "",
        "need_utd": "true",
        "geoobj_adjust": "",
        "query_type": query_type.value,
        "transfer_nearby_keyindex": "",
        "superid": "a_05",
        "need_magicbox": "true",
        "stepid": "49",
        "tid": "Vjp9ns5lmMDAEP/B0uUXfKH",
        "need_parkinfo": "true",
        "transparent": "",
        "transfer_filter_flag": "0",
        "cluster_state": "5",
        "scenario": "1",
        "aetraffic": "9",
        "appstartid": "230397663",
        "geoobj": "|".join(locale),
        "outputEnc": "json",
        "BID_F": "M010000",
        "diu3": (
            "0f85379929c44efeb897a4bd41d8cfec"
            "-11e41d7d7823e41ddd6c1447aeecf4be"
        ),
        "need_codepoint": "true",
        "spm": "15720513165958896454685448308770",
        "addr_poi_merge": "true",
        "pagesize": str(page_size),
        "keywords": keyword,
        "dip": "10880",
        "diu": "99000645711814",
        "query_mode": "normal",
        "adiu": "75ad956e96004knjioier56181da4e",
        "diu2": "fbec258cebabffffffe8",
        "div": "ANDH080102",
        "is_classify": "true",
        "pagenum": str(page),
        "citysuggestion": "true",
        "direct_jump": "true",
        "dibv": "2216",
        # Left empty on purpose: ``user_loc`` already carries the query point, and
        # a fixed city code suppresses results elsewhere (measured: a Beijing
        # search returns ~316 with a Shanghai code vs ~342 with none).
        "user_city": "",
        "log_center_id": "",
        "client_network_class": "4",
    }
    if radius is not None:
        params["range"] = str(radius)
    # Sign over the *decoded* keywords + geoobj.
    params["sign"] = sign(keyword + "|".join(locale))
    return splice_hashmap(params)


def deep_in() -> str:
    """Query of the detail request: the common parameters and their signature."""
    params = dict(COMMON)
    # MD5("amap7a" + diu + div + "@" + AOS_KEY) for the fixed diu/div above.
    params["sign"] = sign(params["diu"] + params["div"])
    return splice_hashmap(params)


def deep_body(poi_id: str, user_loc: str = "", user_adcode: str = "") -> str:
    """Detail request body. ``user_loc`` ("lng,lat") and ``user_adcode`` are the
    caller's location context; both default to empty (no fixed coordinate), and
    callers that know the target's point may pass it. They do not change which
    place is returned -- only minor address formatting."""
    params: dict[str, str] = {
        "user_loc": user_loc,
        "src": "poitip",
        "deepcount": "1",
        "mode": "511",
        "user_adcode": user_adcode,
        "poiid": poi_id,
        "typecode": "050100",
        "ajx_page_verison": "",
        "ver": "3",
    }
    return splice_hashmap(params)


def comment_list_in(
    poi_id: str,
    *,
    page: int = 1,
    page_size: int = 10,
    page_pvid: str = "",
    tag: str = "",
    sort: int | None = None,
    folded: bool = False,
) -> str:
    """Build the plain ``in`` payload for ``/ws/info_bff/commentList``.

    ``page_pvid`` is the ``page_pvid`` of the first page; without it later pages
    repeat some reviews and skip others (measured: 69 of 76). ``tag`` is a
    filter tab's ``tags`` value and ``sort`` the sort number of a tab such as
    最新 (newest first); both come from a :class:`~amap.CommentTab`. ``folded``
    asks for the reviews the platform folded away instead of the usual list.
    """
    if page < 1:
        raise ValueError("page must be >= 1")
    if not 1 <= page_size <= MAX_COMMENT_PAGE_SIZE:
        raise ValueError(f"page_size must be 1..{MAX_COMMENT_PAGE_SIZE}")
    params = dict(COMMON)
    params["poiid"] = poi_id
    params["pageNum"] = str(page)
    params["pageSize"] = str(page_size)
    if page_pvid:
        params["pagePvid"] = page_pvid
    if tag:
        params["tags"] = tag
    if sort is not None:
        params["sort"] = str(sort)
    if folded:
        params["scenario"] = "foldCommentList"
    # The app signs the device id, not the place: channel + adiu.
    params["sign"] = sign(params["adiu"])
    return splice_hashmap(params)


def encoded_search_in(pos: Sequence[str], keyword: str, locale: Sequence[str]) -> str:
    return amap_encode(search_list_in(pos, keyword, locale))


def encoded_deep_in() -> str:
    return amap_encode(deep_in())


def encoded_deep_body(poi_id: str, user_loc: str = "", user_adcode: str = "") -> str:
    return amap_encode(deep_body(poi_id, user_loc, user_adcode))
