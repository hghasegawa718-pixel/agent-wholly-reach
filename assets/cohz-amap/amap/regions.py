"""Starting points from Amap's own administrative-district data.

This replaces hard-coded city coordinates. The district tree is published,
keyless, by Aliyun DataV GeoAtlas -- Amap/Gaode boundary data in GCJ-02, the
same datum the app uses (verified against live search: a district centre lands
right in the middle of its POIs). One national file lists the provinces and
direct-governed municipalities; each node's file lists that node's children,
and every node carries a ``center`` usable straight away as a search start.

    import amap
    for region in amap.fetch_regions():            # 34 provinces / municipalities
        print(region.adcode, region.name, region.center)
    cities = amap.fetch_regions("440000")          # the cities of Guangdong

The default fetches are cached on disk, so the network is touched once per node.
No key, cookie or ``Referer`` is needed; the request carries no user identity.
"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .models import Point

# DataV GeoAtlas: ``{adcode}_full.json`` holds the children of ``adcode`` as
# features, each with its own adcode, name, level and GCJ-02 ``center``.
GEOATLAS_URL = "https://geo.datav.aliyun.com/areas_v3/bound/{adcode}_full.json"
CHINA_ADCODE = "100000"  # the whole country; its children are the provinces
DEFAULT_CACHE = Path.home() / ".cache" / "amap-regions"
# A generic agent, deliberately carrying no user or project identity.
_USER_AGENT = "amap-regions/1.0"


@dataclass(frozen=True, slots=True)
class Region:
    """One administrative area and the GCJ-02 point at its centre."""

    adcode: str
    name: str
    center: Point
    level: str = ""  # DataV level: country / province / city / district / street


def _download(adcode: str, timeout: float) -> dict:
    url = GEOATLAS_URL.format(adcode=adcode)
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        return json.loads(response.read().decode("utf-8"))


def _load_raw(adcode: str, cache_dir: Path | None, timeout: float) -> dict:
    if cache_dir is None:
        return _download(adcode, timeout)
    path = cache_dir / f"{adcode}_full.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = _download(adcode, timeout)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def fetch_regions(
    adcode: str = CHINA_ADCODE,
    *,
    cache_dir: Path | None = DEFAULT_CACHE,
    timeout: float = 30.0,
) -> list[Region]:
    """The immediate sub-regions of ``adcode`` (default: the whole country).

    Each carries a GCJ-02 ``center`` ready to use as a crawl start. The raw file
    is cached under ``cache_dir``; pass ``cache_dir=None`` to always fetch.
    Features without a centre (such as the dashed maritime-boundary line) are
    skipped.
    """
    data = _load_raw(str(adcode), cache_dir, timeout)
    regions: list[Region] = []
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        center, code, name = props.get("center"), props.get("adcode"), props.get("name")
        if not center or code is None or not name:
            continue
        try:
            point = Point(float(center[0]), float(center[1]))
        except (TypeError, ValueError, IndexError):
            continue
        regions.append(Region(str(code), str(name), point, str(props.get("level", ""))))
    return regions


def start_points(
    adcode: str = CHINA_ADCODE,
    *,
    cache_dir: Path | None = DEFAULT_CACHE,
    timeout: float = 30.0,
) -> list[Point]:
    """Just the centres from :func:`fetch_regions`, as crawl starting points."""
    return [r.center for r in fetch_regions(adcode, cache_dir=cache_dir, timeout=timeout)]


def resolve(name_or_adcode: str, *, cache_dir: Path | None = DEFAULT_CACHE) -> Region:
    """Find a top-level region by its adcode or by (part of) its Chinese name.

    Looks only at the national list, so it resolves a province or municipality
    such as ``"440000"``, ``"广东"`` or ``"北京"``. Raises ``KeyError`` if none
    or more than one match.
    """
    text = str(name_or_adcode).strip()
    national = fetch_regions(CHINA_ADCODE, cache_dir=cache_dir)
    exact = [r for r in national if r.adcode == text or r.name == text]
    matches = exact or [r for r in national if text and text in r.name]
    if len(matches) != 1:
        raise KeyError(f"no single region matches {name_or_adcode!r} ({len(matches)} found)")
    return matches[0]
