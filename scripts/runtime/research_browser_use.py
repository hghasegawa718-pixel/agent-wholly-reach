"""browser-use bridge: LLM-driven browser agent for interactive scraping tasks.

Runs the vendored browser-use 1.0 with an LLM API key (OpenAI-compatible or Anthropic).
The browser engine is the same vendored Chromium used by crawl4ai (CDP mode).
Without a key this tier reports NEED_SETUP with exact env vars to set.

Usage:
    python research_browser_use.py "task text" --url https://... --json
    python research_browser_use.py --health
    env: OPENAI_API_KEY / ANTHROPIC_API_KEY / GOOGLE_API_KEY, or --api-key

This tier is opt-in: it only activates when a key is present, and it never stores keys.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

for _sub in ("runtime/crawl4ai", "runtime/extract", "runtime/scrapling"):
    _sp = _SKILL_ROOT / "vendor" / _sub / "Lib" / "site-packages"
    if _sp.is_dir() and str(_sp) not in sys.path:
        sys.path.insert(0, str(_sp))
for _v in ("scrapling-runtime",):
    _p = _SKILL_ROOT / "vendor" / _v
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

SCHEMA = "research-browser-use-v1"


def chromium_path() -> Path | None:
    base = _SKILL_ROOT / "vendor" / "browser" / "chromium"
    if base.is_dir():
        for exe in base.rglob("chrome.exe"):
            return exe
    return None


def has_llm_key() -> tuple[bool, str]:
    for var in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        if os.environ.get(var, "").strip():
            return True, var
    return False, ""


def health() -> dict:
    out = {"ok": True, "runtime": str(_SKILL_ROOT / "vendor" / "runtime" / "crawl4ai"),
           "chromium": str(chromium_path()) if chromium_path() else None}
    keyed, var = has_llm_key()
    out["llm_ready"] = keyed
    if not keyed:
        out["hint"] = ("需要 LLM key：设置 OPENAI_API_KEY / ANTHROPIC_API_KEY / "
                       "GOOGLE_API_KEY 之一（--api-key 也可）")
    try:
        import browser_use
        out["browser_use_version"] = getattr(browser_use, "__version__", "1.0.x")
    except Exception as exc:  # noqa: BLE001
        out["ok"] = False
        out["error"] = f"browser_use import failed: {exc}"
    if not chromium_path():
        out["ok"] = False
        out["error"] = "vendored chromium not found"
    return out


def run_task(task: str, url: str | None = None, max_steps: int = 10) -> dict:
    h = health()
    if not h["ok"]:
        return {"ok": False, "error": h.get("error"), "health": h}
    if not h["llm_ready"]:
        return {"ok": False, "error": "NEED_SETUP", "hint": h.get("hint")}
    from browser_use import Agent, Browser, ChatOpenAI

    llm = ChatOpenAI(model=os.environ.get("BROWSER_USE_MODEL", "gpt-4.1-mini"))
    browser = Browser(executable_path=str(chromium_path()), headless=True)
    agent = Agent(
        task=task,
        llm=llm,
        browser=browser,
    )
    result = agent.run(max_steps=max_steps)
    final = getattr(result, "final_result", None) or str(result)
    return {"ok": True, "result": final,
            "history_chars": len(getattr(result, "history", "") or "")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("task", nargs="?", help="natural-language task")
    ap.add_argument("--url", default=None)
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--api-key", default=None, help="override LLM key (not stored)")
    ap.add_argument("--max-steps", type=int, default=10)
    args = ap.parse_args(argv)

    if args.api_key:
        os.environ["OPENAI_API_KEY"] = args.api_key
    if args.health:
        print(json.dumps(health(), ensure_ascii=False, indent=2))
        return 0 if health()["ok"] else 1
    if not args.task:
        ap.print_usage()
        return 2

    result = run_task(args.task, url=args.url, max_steps=args.max_steps)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("ok"):
        print(result["result"])
    else:
        print(f"error: {result.get('error')} {result.get('hint') or ''}",
              file=sys.stderr)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
