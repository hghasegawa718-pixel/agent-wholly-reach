"""Typed values shared by the clients and the area crawler."""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Any

EARTH_RADIUS_M = 6_378_137.0
_M_PER_DEG = math.pi * EARTH_RADIUS_M / 180


class QueryType(str, Enum):
    """``query_type`` of the app search."""

    KEYWORD = "TQUERY"  # ranked around a position, no hard boundary
    RADIUS = "RQBXY"  # limited to ``range`` metres around ``user_loc``


class ResultCode(str, Enum):
    """``code`` of a search response."""

    OK = "1"
    BAD_SIGNATURE = "4"
    NOT_FOUND = "7"


class Category(Enum):
    """Search words per kind of place.

    The server matches words, not type codes, and official type names such as
    ``汽车服务`` often return nothing, so these are words that do return results.
    """

    FOOD = ("美食", "咖啡")
    SHOPPING = ("购物", "超市", "商场")
    LODGING = ("酒店",)
    COMPANY = ("公司", "工厂")
    BUILDING = ("写字楼", "小区")
    EDUCATION = ("学校", "培训")
    MEDICAL = ("医院", "药店", "诊所")
    FINANCE = ("银行",)
    TRANSPORT = ("停车场", "地铁站", "公交站")
    CAR = ("加油站", "充电站", "汽车")
    LIFE_SERVICE = ("维修", "美容美发", "生活", "快递", "厕所")
    LEISURE = ("健身", "KTV", "娱乐")
    SCENERY = ("景点", "公园")
    GOVERNMENT = ("政府", "派出所")
    ADDRESS = ("路口", "出入口")

    @property
    def keywords(self) -> tuple[str, ...]:
        return self.value


class CellStatus(IntEnum):
    PENDING = 0
    RUNNING = 1
    DONE = 2  # every result page was read
    SPLIT = 3  # too many results: replaced by four children
    SATURATED = 4  # still too many at the smallest size: results are incomplete
    FAILED = 5  # gave up after retries; retried on the next run


class StopReason(str, Enum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"  # some items failed: run again to retry them
    REQUEST_LIMIT = "request_limit"
    BLOCKED = "blocked"
    ERRORS = "errors"


@dataclass(frozen=True, slots=True)
class Point:
    """GCJ-02 position."""

    lng: float
    lat: float

    def __post_init__(self) -> None:
        if not (-180 <= self.lng <= 180 and -90 <= self.lat <= 90):
            raise ValueError(f"invalid position: lng={self.lng}, lat={self.lat}")

    def distance_to(self, other: Point) -> float:
        """Great-circle distance in metres."""
        lat1, lat2 = math.radians(self.lat), math.radians(other.lat)
        dlat, dlng = lat2 - lat1, math.radians(other.lng - self.lng)
        h = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
        )
        return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


@dataclass(frozen=True, slots=True)
class BBox:
    west: float
    south: float
    east: float
    north: float

    def __post_init__(self) -> None:
        Point(self.west, self.south)
        Point(self.east, self.north)
        if self.west >= self.east or self.south >= self.north:
            raise ValueError("bbox must satisfy west < east and south < north")

    @classmethod
    def around(cls, center: Point, half_size_m: float) -> BBox:
        """Square with sides of ``2 * half_size_m`` centred on ``center``."""
        dlat = half_size_m / _M_PER_DEG
        dlng = dlat / math.cos(math.radians(center.lat))
        return cls(
            center.lng - dlng, center.lat - dlat, center.lng + dlng, center.lat + dlat
        )

    @property
    def center(self) -> Point:
        return Point((self.west + self.east) / 2, (self.south + self.north) / 2)

    @property
    def radius_m(self) -> float:
        """Radius of a circle around ``center`` that covers the whole box."""
        c = self.center
        return max(
            c.distance_to(Point(self.west, self.south)),
            c.distance_to(Point(self.west, self.north)),
        )

    @property
    def search_radius_m(self) -> int:
        """``radius_m`` plus a margin for rounding and distance-formula differences."""
        return math.ceil(self.radius_m * 1.01) + 2

    def contains(self, p: Point) -> bool:
        return self.west <= p.lng <= self.east and self.south <= p.lat <= self.north

    def split(self) -> tuple[BBox, BBox, BBox, BBox]:
        c = self.center
        return (
            BBox(self.west, self.south, c.lng, c.lat),
            BBox(c.lng, self.south, self.east, c.lat),
            BBox(self.west, c.lat, c.lng, self.north),
            BBox(c.lng, c.lat, self.east, self.north),
        )

    def tiles(self, max_radius_m: float) -> Iterator[BBox]:
        """Split into roughly square boxes whose ``radius_m`` fits the limit."""
        side = max_radius_m * math.sqrt(2) * 0.99
        rows = math.ceil((self.north - self.south) * _M_PER_DEG / side)
        # A degree of longitude is widest at the latitude nearest the equator.
        low_lat = 0.0 if self.south <= 0 <= self.north else min(
            abs(self.south), abs(self.north)
        )
        width = (self.east - self.west) * _M_PER_DEG * math.cos(math.radians(low_lat))
        cols = math.ceil(width / side)
        xs = [self.west + (self.east - self.west) * i / cols for i in range(cols)]
        ys = [self.south + (self.north - self.south) * i / rows for i in range(rows)]
        xs.append(self.east)
        ys.append(self.north)
        for s, n in zip(ys, ys[1:]):
            for w, e in zip(xs, xs[1:]):
                yield BBox(w, s, e, n)


CHINA = BBox(73.4, 18.1, 135.1, 53.6)


@dataclass(frozen=True, slots=True)
class Poi:
    id: str
    name: str
    location: Point | None
    address: str
    typecode: str
    adcode: str
    raw: dict[str, Any] = field(repr=False, compare=False)
    # Values the search result already carries, so they need no detail request.
    rating: float | None = None
    review_count: int | None = None
    price: float | None = None  # 人均, per-person spend
    thumbnail: str = ""  # one preview photo URL from the search result
    distance: float | None = None  # metres from the search centre
    open_time: str = ""

    @classmethod
    def from_api(cls, data: Mapping[str, Any]) -> Poi | None:
        """Parse a ``poi_list`` item; ``None`` if it has no id."""
        poi_id = data.get("id")
        if not poi_id:
            return None
        try:
            location = Point(float(data["longitude"]), float(data["latitude"]))
        except (KeyError, TypeError, ValueError):
            location = None

        def text(key: str) -> str:
            value = data.get(key)
            return value if isinstance(value, str) else ""

        def number(source: Mapping[str, Any], key: str) -> float | None:
            try:
                return float(source[key])
            except (KeyError, TypeError, ValueError):
                return None

        item = data.get("item_info")
        item = item if isinstance(item, Mapping) else {}
        rating = number(item, "rating")
        if rating is None:
            rating = number(item, "score")
        reviews = number(item, "review_total")
        distance = number(data, "distance")
        if distance is None:
            distance = number(item, "distance")

        return cls(
            id=str(poi_id),
            name=text("name"),
            location=location,
            address=text("address"),
            typecode=text("typecode"),
            adcode=text("adcode"),
            raw=dict(data),
            rating=rating,
            review_count=int(reviews) if reviews is not None else None,
            price=number(item, "average_cost"),
            thumbnail=clean_url(item.get("pic_info")),
            distance=distance,
            open_time=text("opentime"),
        )


@dataclass(frozen=True, slots=True)
class SearchPage:
    """One page of a radius search.

    ``total`` is the server's estimate. It counts duplicates, so expect fewer
    distinct places than that.
    """

    total: int
    pois: tuple[Poi, ...]


# Amap serves photos under this prefix: the full URL is the prefix plus the
# picture id. Detail responses usually include a ready ``url`` too; when an item
# carries only a ``pic_id``, it is assembled here so callers never have to.
IMAGE_BASE = "https://store.is.autonavi.com/showpic/"


def clean_url(url: Any) -> str:
    """Drop a repeated query string. The server sometimes sends e.g.
    ``...?operate=original?operate=original?operate=original``; keep the base and
    the first query only, so the URL actually works."""
    if not isinstance(url, str) or not url:
        return ""
    parts = url.split("?")
    return parts[0] if len(parts) == 1 else f"{parts[0]}?{parts[1]}"


def _pic_url(pic: Mapping[str, Any]) -> str:
    url = clean_url(pic.get("url"))
    if url:
        return url
    pic_id = pic.get("pic_id")
    return f"{IMAGE_BASE}{pic_id}?operate=original" if pic_id else ""


@dataclass(frozen=True, slots=True)
class Photo:
    """One photo of a place and where it came from.

    ``source`` is the server's ``src_type`` for the place's own photos, such as
    ``cms_brand_pic`` (brand), ``cms_pic_batch`` (Amap) or ``hotel_ctrip_wireless_api``
    (booking site). It is ``search`` for the search result's preview and
    ``review`` for a photo attached to a review.
    """

    url: str
    source: str = ""
    category: str = ""  # the server's label for its own photos, e.g. 环境

    @property
    def from_review(self) -> bool:
        """Taken by a reviewer. Many of a place's own photos are, too."""
        return self.source in ("review", "amap_review_pic_info")


def unique_photos(photos: Iterable[Photo]) -> tuple[Photo, ...]:
    """Drop photos whose URL differs only in its query, keeping the order.

    The server can hold one picture under several ids. Those cannot be told
    apart by URL, so both stay.
    """
    kept: dict[str, Photo] = {}
    for photo in photos:
        key = photo.url.partition("?")[0]
        # The cover repeats a gallery photo without its category: keep the label.
        if key and (key not in kept or (photo.category and not kept[key].category)):
            kept[key] = photo
    return tuple(kept.values())


def official_photos(poiinfo: Mapping[str, Any]) -> tuple[Photo, ...]:
    """The photos in a detail's ``poiinfo``, de-duplicated: at most a handful.

    Combines the cover with the gallery (the cover is usually gallery[0]) and
    fills a URL in from ``pic_id`` when the item carries only that.
    """
    pic = poiinfo.get("pic") or {}
    gallery = pic.get("gallery")
    items = [pic.get("cover"), *(gallery if isinstance(gallery, list) else ())]

    def text(value: Any) -> str:
        return value if isinstance(value, str) else ""

    return unique_photos(
        Photo(_pic_url(item), text(item.get("src_type")), text(item.get("type")))
        for item in items
        if isinstance(item, Mapping)
    )


def image_urls(poiinfo: Mapping[str, Any]) -> tuple[str, ...]:
    """The URLs of :func:`official_photos`."""
    return tuple(photo.url for photo in official_photos(poiinfo))


@dataclass(frozen=True, slots=True)
class MenuItem:
    """One item from a place's menu/product list."""

    name: str
    image: str = ""


@dataclass(frozen=True, slots=True)
class PoiDetail:
    """A detail response reduced to ready-to-use values.

    Pieces the server splits apart are assembled here: ``location`` from ``x``/
    ``y``, ``images`` from the picture ids/urls (de-duplicated), ``menu`` from the
    product pictures, and ``highlights`` from the marketing tag string.
    ``from_api`` takes the ``poiinfo`` object -- ``search_deep(id)["poiinfo"]``.

    Note: this response has only ``review_count``. The review text comes from
    :func:`amap.comments`.
    """

    id: str
    name: str
    location: Point | None
    address: str = ""
    telephone: str = ""
    classify: str = ""
    poi_tag: str = ""  # a second, looser label, e.g. 奶茶/茶饮
    title: str = ""  # marketing subtitle, e.g. 美食畅饮
    category_path: str = ""
    typecode: str = ""  # Amap type code, e.g. 050500
    adcode: str = ""  # district code of the place, e.g. 110101
    city_adcode: str = ""  # city code, e.g. 110000
    brand: str = ""
    brand_code: str = ""
    city: str = ""
    business_area: str = ""  # 商圈, the landmark district, e.g. 王府井
    business: str = ""  # business line, e.g. dining
    navi_point: Point | None = None  # navigation entrance, differs from location
    open_time: str = ""
    workday_hours: tuple[str, ...] = ()  # structured hours, e.g. ("07:00-18:00",)
    holiday_hours: tuple[str, ...] = ()
    is_open: bool | None = None  # open right now
    is_24h: bool | None = None
    rating: float | None = None
    price: float | None = None  # 人均, per-person spend
    review_count: int | None = None
    pic_count: int | None = None  # total photos the server holds (images has a few)
    modules: tuple[str, ...] = ()  # detail modules present, e.g. media, trade
    highlights: tuple[str, ...] = ()
    menu: tuple[MenuItem, ...] = ()
    images: tuple[str, ...] = ()
    photos: tuple[Photo, ...] = ()  # the same pictures with their sources
    raw: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_api(cls, poiinfo: Mapping[str, Any]) -> PoiDetail:
        base = poiinfo.get("base") or {}
        rti = poiinfo.get("rti") or {}
        deep = poiinfo.get("deep")
        deep0 = (
            deep[0]
            if isinstance(deep, list) and deep and isinstance(deep[0], Mapping)
            else {}
        )
        try:
            location = Point(float(base["x"]), float(base["y"]))
        except (KeyError, TypeError, ValueError):
            location = None

        def text(source: Mapping[str, Any], key: str) -> str:
            value = source.get(key)
            return value if isinstance(value, str) else ""

        def number(source: Mapping[str, Any], key: str) -> float | None:
            try:
                return float(source[key])
            except (KeyError, TypeError, ValueError):
                return None

        def integer(source: Mapping[str, Any], key: str) -> int | None:
            value = number(source, key)
            return int(value) if value is not None else None

        def flag(source: Mapping[str, Any], key: str) -> bool | None:
            value = source.get(key)
            if value in ("1", 1, True):
                return True
            if value in ("0", 0, False):
                return False
            return None

        def point(value: Any) -> Point | None:
            if not isinstance(value, str) or "," not in value:
                return None
            lng, _, lat = value.partition(",")
            try:
                return Point(float(lng), float(lat))
            except ValueError:
                return None

        highlights: tuple[str, ...] = ()
        special = text(deep0, "tag_special") or text(base, "tag_poi_use")
        if special:
            seen: set[str] = set()
            tags: list[str] = []
            for token in special.replace("【", "").replace("】", "").split(","):
                token = token.strip()
                if token and token not in seen:
                    seen.add(token)
                    tags.append(token)
            highlights = tuple(tags)

        menu = tuple(
            MenuItem(text(item, "name"), clean_url(item.get("pic_cover")))
            for item in (deep0.get("menu_pic") or [])
            if isinstance(item, Mapping) and item.get("name")
        )

        modules = tuple(
            key[5:] if key.startswith("have_") else key
            for key, on in (rti.get("module_switch") or {}).items()
            if on in ("1", 1, True)
        )

        parsed = deep0.get("opentime_parsed")
        parsed = parsed if isinstance(parsed, Mapping) else {}

        def hours(key: str) -> tuple[str, ...]:
            value = parsed.get(key)
            if not isinstance(value, list):
                return ()
            return tuple(h for h in value if isinstance(h, str) and h)

        pic = poiinfo.get("pic") or {}
        photos = official_photos(poiinfo)

        reviews = integer(rti, "review_count")
        return cls(
            id=str(base.get("poiid") or poiinfo.get("poiid") or ""),
            name=text(base, "name"),
            location=location,
            address=text(base, "address"),
            telephone=text(base, "telephone"),
            classify=text(base, "classify"),
            poi_tag=text(base, "poi_tag"),
            title=text(base, "title"),
            category_path=text(base, "new_keytype"),
            typecode=text(base, "new_type"),
            adcode=text(base, "code"),
            city_adcode=text(base, "city_adcode"),
            brand=text(base, "brand_title"),
            brand_code=text(base, "brand_code"),
            city=text(base, "city_name"),
            business_area=text(base, "bcs"),
            business=text(base, "business") or text(deep0, "business"),
            navi_point=point(base.get("navi_geometry")),
            open_time=text(deep0, "opentime2") or text(deep0, "opentime"),
            workday_hours=hours("workdays"),
            holiday_hours=hours("holidays"),
            is_open=flag(deep0, "is_open"),
            is_24h=flag(deep0, "is_24h"),
            rating=number(deep0, "src_star"),
            price=number(deep0, "price"),
            review_count=reviews,
            pic_count=integer(pic, "pic_count"),
            modules=modules,
            highlights=highlights,
            menu=menu,
            images=tuple(photo.url for photo in photos),
            photos=photos,
            raw=dict(poiinfo),
        )


@dataclass(frozen=True, slots=True)
class Cell:
    """One unit of crawl work: a keyword within a box."""

    id: int
    keyword: str
    box: BBox
    depth: int
