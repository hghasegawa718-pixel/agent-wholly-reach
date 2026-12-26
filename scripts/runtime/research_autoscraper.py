"""AutoScraper adapter - learn lightweight HTML extraction rules from a few wanted samples.

Runtime: vendor/runtime/autoscraper (package only) + shared deps in vendor/runtime/extract.
AutoScraper is a Python rules learner (MIT), not a browser: it works on static HTML. Give it a URL
and one or more literal sample values (--wanted) to learn selectors; reuse the saved model with
--model-in on similar pages. It cannot invent selectors without samples or execute JavaScript.

Usage:
    python research_autoscraper.py --url URL --wanted "text1" --wanted "text2" [--output-dir DIR] [--json]
    python research_autoscraper.py --url URL --model-in model.json --output-dir DIR [--save-model model.json]
    python research_autoscraper.py --health
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any

_SCHEMA = "research-autoscraper-v1"
_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent


def _skill_roots() -> list[Path]:
    roots = [_SKILL_ROOT]
    for c in (_SKILL_ROOT.parent / "deep-research-loop", Path.home() / ".codex" / "skills" / "deep-research-loop"):
        try:
            if c.exists() and c.resolve() not in [x.resolve() for x in roots]:
                roots.append(c)
        except OSError:
            pass
    return roots


def _runtime_paths() -> tuple[Path | None, list[Path]]:
    for base in _skill_roots():
        as_rt = base / "vendor/runtime/autoscraper/Lib/site-packages"
        ext_rt = base / "vendor/runtime/extract/Lib/site-packages"
        if (as_rt / "autoscraper").is_dir():
            paths = [as_rt]
            if ext_rt.is_dir():
                paths.append(ext_rt)
            return as_rt, paths
    return None, []


def _ensure_imports() -> tuple[Any, str]:
    rt, paths = _runtime_paths()
    if rt is None:
        raise RuntimeError("NEED_SETUP: vendor/runtime/autoscraper not installed")
    for p in reversed(paths):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import autoscraper as pkg  # type: ignore
    return pkg, "importlib.metadata"


def health() -> dict[str, Any]:
    try:
        pkg, _ = _ensure_imports()
        from importlib.metadata import version
        return {"ok": True, "runtime": str(_runtime_paths()[0]), "version": version("autoscraper")}
    except Exception as exc:
        return {"ok": False, "error": "NEED_SETUP", "detail": str(exc)[:160],
                "hint": "Install autoscraper into vendor/runtime/autoscraper/Lib/site-packages"}


def run(url: str, wanted: list[str] | None, model_in: str | None, save_model: str | None, timeout: float = 30.0) -> dict[str, Any]:
    pkg, _ = _ensure_imports()
    import requests
    from importlib.metadata import version
    scraper = pkg.AutoScraper()
    if model_in:
        scraper.load(model_in)
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}, timeout=timeout)
    resp.raise_for_status()
    html = resp.text
    if wanted:
        scraper.build(wanted_list=list(wanted), html=html, update=bool(model_in))
    if save_model:
        Path(save_model).parent.mkdir(parents=True, exist_ok=True)
        scraper.save(save_model)
    exact = scraper.get_result_exact(html=html) if scraper.stack_list else []
    similar = scraper.get_result_similar(html=html) if scraper.stack_list else []
    combined = []
    for v in list(exact) + list(similar):
        if v not in combined:
            combined.append(v)
    return {"ok": True, "status_code": resp.status_code, "url": resp.url, "version": version("autoscraper"),
            "values_exact": list(exact), "values_similar": list(similar), "values": combined,
            "rules": len(scraper.stack_list or [])}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=None)
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--wanted", action="append", default=[], help="sample literal value visible on the page (repeatable)")
    ap.add_argument("--model-in", default=None)
    ap.add_argument("--save-model", default=None, help="save learned rules JSON here (also --output-dir/model.json)")
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args(argv)

    if args.health:
        h = health()
        print(json.dumps(h, ensure_ascii=False, indent=2))
        return 0 if h.get("ok") else 1
    if not args.url or (not args.wanted and not args.model_in):
        ap.print_usage()
        return 2
    out = Path(args.output_dir) if args.output_dir else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    save_model = args.save_model or (str(out / "autoscraper-model.json") if out and args.wanted else None)
    try:
        info = run(args.url, args.wanted, args.model_in, save_model, timeout=args.timeout)
    except Exception as exc:
        info = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    items = [{"id": f"autoscraper:{i}", "kind": "value", "value": v} for i, v in enumerate(info.get("values", []))]
    result: dict[str, Any] = {
        "schema": _SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if info.get("ok") and items else "empty" if info.get("ok") else "error",
        "runtime": "autoscraper", "autoscraper_version": info.get("version", ""),
        "target": args.url, "wanted": args.wanted, "model_in": args.model_in, "model_out": save_model,
        "rules": info.get("rules", 0),
        "values_exact": info.get("values_exact", []), "values_similar": info.get("values_similar", []),
        "items": items, "rows_returned": len(items),
        "stop_reason": "OK" if items else "EMPTY" if info.get("ok") else "ERROR",
        "note": info.get("error", ""),
        "limitations": [
            "Needs sample values (--wanted) or a previously learned model; it is not a search engine.",
            "Static HTML only; JavaScript-rendered content is not visible.",
            "Rules may break when the site's DOM changes; verify values against source page.",
        ],
    }
    if out:
        (out / "autoscraper-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif items:
        for it in items:
            print(it["value"])
    else:
        print(f"error: {result['note']}", file=sys.stderr)
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
