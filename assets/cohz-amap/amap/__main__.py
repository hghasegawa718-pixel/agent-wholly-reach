"""Command line crawler: ``python -m amap --help``."""

from __future__ import annotations

import argparse
import asyncio
import sys
import time

from .aio import AsyncAmapClient
from .crawler import AreaCrawler, CrawlConfig, CrawlReport, keywords_for
from .models import CHINA, BBox, Category, CellStatus, StopReason
from .store import CrawlStore


def _bbox(text: str) -> BBox:
    try:
        west, south, east, north = map(float, text.split(","))
        return BBox(west, south, east, north)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected west,south,east,north: {exc}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m amap", description="Collect every place in an area into SQLite."
    )
    area = parser.add_mutually_exclusive_group(required=True)
    area.add_argument("--bbox", type=_bbox, help="west,south,east,north (GCJ-02)")
    area.add_argument("--china", action="store_true", help="all of China")
    parser.add_argument("--db", default="amap.db", help="output file (rerun to resume)")
    parser.add_argument(
        "--category",
        nargs="+",
        choices=[c.name.lower() for c in Category],
        help="categories (default: all)",
    )
    parser.add_argument("--keyword", nargs="+", help="search words instead of categories")
    parser.add_argument("--details", action="store_true", help="also collect per-place detail")
    parser.add_argument("--max-requests", type=int, help="max requests per stage")
    parser.add_argument("--concurrency", type=int, default=4, help="concurrent requests")
    parser.add_argument("--rps", type=float, default=3.0, help="requests per second")
    return parser.parse_args(argv)


class _Progress:
    def __init__(self, label: str) -> None:
        self._label = label
        self._next = 0.0

    def __call__(self, report: CrawlReport) -> None:
        if time.monotonic() >= self._next:
            self._next = time.monotonic() + 5
            print(f"[{self._label}] {_describe(report)}", file=sys.stderr)


def _describe(report: CrawlReport) -> str:
    cells = " ".join(
        f"{status.name.lower()}={report.cells[status]}"
        for status in CellStatus
        if status in report.cells
    )
    return f"places {report.pois:,} | requests {report.requests:,} | cells {cells}"


async def run(args: argparse.Namespace) -> int:
    if args.keyword:
        keywords = tuple(args.keyword)
    elif args.category:
        keywords = keywords_for(Category[name.upper()] for name in args.category)
    else:
        keywords = keywords_for(Category)
    config = CrawlConfig(keywords=keywords, max_requests=args.max_requests)
    client = AsyncAmapClient(concurrency=args.concurrency, requests_per_second=args.rps)
    with CrawlStore(args.db) as store:
        async with client:
            report = await AreaCrawler(client, store, config, _Progress("search")).crawl(
                CHINA if args.china else args.bbox
            )
            print(f"search done ({report.reason.value}): {_describe(report)}")
            finished = (StopReason.COMPLETE, StopReason.INCOMPLETE)
            if args.details and report.reason in finished:
                crawler = AreaCrawler(client, store, config, _Progress("detail"))
                details = await crawler.fetch_details()
                print(f"detail done ({details.reason.value}): {_describe(details)}")
                if details.reason is not StopReason.COMPLETE:
                    return 1
    return 0 if report.reason is StopReason.COMPLETE else 1


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        return asyncio.run(run(parse_args()))
    except KeyboardInterrupt:
        print("Stopped. Rerun the same command to resume.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
