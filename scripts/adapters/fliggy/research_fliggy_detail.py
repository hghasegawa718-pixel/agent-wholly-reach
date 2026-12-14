"""Read public Fliggy travel-product detail and visible reviews anonymously.

Fliggy's traveldetail product page renders the item title, price, itinerary,
scoring breakdown and a bounded anonymous review window into the page DOM.
This adapter opens it in a fresh non-persistent browser, saves the rendered
text and a SHA-256 receipt, and extracts visible review text and seller
replies. No login, cookie, token or browser profile is read. A captcha shell
is recorded as a boundary and is never solved. All samples complete=false.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths


import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-fliggy-detail-v1"
ITEM_RE = re.compile(r"[?&]id=(\d+)")
DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})$")
CAPTCHA_MARKERS = ("验证码拦截", "验证码", "安全验证")


def item_id(value: str) -> str:
    match = ITEM_RE.search(value or "")
    if match:
        return match.group(1)
    if re.fullmatch(r"\d{6,20}", (value or "").strip()):
        return value.strip()
    raise SystemExit("provide a public Fliggy item URL or numeric item id")


def capture(item: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": f"https://traveldetail.fliggy.com/item.htm?id={item}",
        "persist": False, "headless": True, "waitUntil": "domcontentloaded",
        "timeout": timeout * 1000, "proxy": proxy,
        "actions": [{"type": "wait", "ms": 9000}],
        "extract": {"text": True, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run(
        [node_executable(), str(bridge_path())],
        input=json.dumps(task, ensure_ascii=False), text=True,
        encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout + 60, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "results" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}


def parse(text: str) -> dict[str, Any]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    title = ""
    for line in lines[:60]:
        if len(line) > 20 and ("游" in line or "店" in line) and "详情" not in line:
            title = line
            break
    count = None
    for line in lines:
        match = re.search(r"累计评价\s*(\d+)", line)
        if match:
            count = int(match.group(1))
            break
    start = next((i for i, line in enumerate(lines)
                  if line.startswith("按时间")), None)
    end = next((i for i, line in enumerate(lines)
                if line.startswith("<<上一页")), None)
    window = lines[start + 1:end] if start is not None and end is not None else []
    reviews: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in window:
        if DATE_RE.fullmatch(line):
            if current:
                reviews.append(current)
            current = {"date": line, "lines": []}
        elif current is not None:
            current["lines"].append(line)
    if current:
        reviews.append(current)
    skip = ("用户仅评价分数未填写评价内容", "初次评价", "当天")
    bodies = [row for row in reviews
              if any(x and not x.startswith(("套餐类型:", "出行人群:")) and
                     x not in skip for x in row["lines"])]
    seller = [row for row in reviews if any(x.startswith("卖家：") for x in row["lines"])]
    return {"title": title, "review_hint": count, "review_nodes": len(reviews),
            "reviews_with_text": len(bodies), "seller_replies": len(seller),
            "reviews": reviews[:200]}


def run(args: argparse.Namespace) -> int:
    iid = item_id(args.item_id or args.url)
    out = Path(args.output_dir).resolve()
    marker = out / "fliggy-detail-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(iid, args.proxy, args.timeout)
    text = browser.get("text") or ""
    title = browser.get("title") or ""
    raw = text.encode("utf-8")
    (out / "page.txt").write_bytes(raw)
    captcha = any(marker in title or marker in text for marker in CAPTCHA_MARKERS)
    parsed = parse(text) if not captcha else {
        "title": title, "review_hint": None, "review_nodes": 0,
        "reviews_with_text": 0, "seller_replies": 0, "reviews": []}
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "item_id": iid, "url": browser.get("url"), "page_title": title,
        "authentication": "none", "cookies_read": False, "automatic_retries": 0,
        "captcha_shell": captcha, "browser_error": browser.get("error"),
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "complete": False, "extracted": parsed,
        "receipts": [{"file": "page.txt", "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest()}],
        "limitations": [
            "One anonymous rendered window; repeat visits may hit the site captcha and are not retried.",
            "Review counts are hints; hidden, removed and paged-back reviews are not proven complete.",
            "No login, cookie, token, browser profile or challenge workaround is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "item_id", "captcha_shell",
                                             "bytes", "sha256", "complete")},
                     ensure_ascii=True))
    return 0 if not captcha and parsed.get("review_nodes", 0) else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="public traveldetail.fliggy.com item URL")
    parser.add_argument("--item-id", help="numeric Fliggy item id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()
    if not 15 <= args.timeout <= 180:
        parser.error("timeout 15-180 required")
    run(args)


if __name__ == "__main__":
    main()
