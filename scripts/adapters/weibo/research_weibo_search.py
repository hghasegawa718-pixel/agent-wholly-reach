"""Anonymous Weibo search: expand across mobile tabs and related topics.

Desktop s.weibo.com requires an account. The mobile search page renders real
public cards anonymously; tabs and topic links expose additional bounded sets.
No cookies, profile or login state is read.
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

import argparse, datetime, json, os
from pathlib import Path
import shutil, subprocess, sys, tempfile, zipfile
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))
PW_MJS = SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"
PW_ZIP = SKILL_ROOT / "assets" / "agent-reach" / "runtime-tools" / "playwright-node-modules.zip"
SCHEMA = "research-weibo-search-v2"
TABS = ("实时", "热门", "视频", "图片", "用户", "话题")

EXTRACT_JS = r'''(()=>{
  const items = [];
  for (const art of document.querySelectorAll('article.weibo-main')) {
    const card = art.closest('.card-wrap') || art.parentElement;
    const author = (card && card.querySelector('h3')?.innerText || '').trim();
    const text = (art.innerText || '').trim();
    const hrefs = card ? [...card.querySelectorAll('a')].map(a => a.href) : [];
    const url = hrefs.find(h => /weibo\.cn\/(detail|\d+\/)/.test(h)) || '';
    if (text) items.push({author, text, url});
  }
  return JSON.stringify({url: location.href, title: document.title, items: items.slice(0, 50)});
})()'''

TOPIC_JS = r'''(()=>JSON.stringify([...document.querySelectorAll('a')]
  .map(a => a.getAttribute('href') || '')
  .filter(h => /m\.weibo\.cn\/search\?containerid=231522/.test(h))
  .slice(0, 12)))()'''


def click_js(tab):
    return "(()=>{const e=[...document.querySelectorAll('span')].find(x=>x.children.length===0&&(x.innerText||'').trim()===" + json.dumps(tab, ensure_ascii=False) + ");if(!e)return 'none';e.click();return 'clicked';})()"


def node_exe() -> str:
    found = shutil.which("node")
    if found: return found
    for c in (r"C:/Program Files/nodejs/node.exe", r"C:/Program Files (x86)/nodejs/node.exe"):
        if Path(c).is_file(): return c
    raise RuntimeError("node_not_found")


def node_modules() -> Path:
    explicit = os.environ.get("PLAYWRIGHT_NODE_MODULES")
    if explicit and (Path(explicit) / "playwright" / "package.json").is_file(): return Path(explicit)
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("playwright-modules")
    modules = base / "node_modules"
    if not (modules / "playwright" / "package.json").is_file():
        safe_extract_zip(PW_ZIP, base, ready_marker="node_modules/playwright/package.json")
    return modules


def cloak_exe() -> Path:
    try:
        from research_agent_reach_setup import find_browser
        found = find_browser()
        if found: return Path(found)
    except Exception:
        pass
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("cloak-browser")
    candidate = base / "chrome.exe"
    if not candidate.is_file():
        safe_extract_zip(SKILL_ROOT / "assets" / "agent-reach" / "browser" / "cloakbrowser-windows-x64.zip",
                         base, ready_marker="chrome.exe")
    return candidate


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--query", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy")
    p.add_argument("--wait-ms", type=int, default=9000)
    p.add_argument("--tab-wait-ms", type=int, default=5000)
    p.add_argument("--max-topics", type=int, default=12)
    p.add_argument("--timeout", type=int, default=90)
    args = p.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    start = "https://m.weibo.cn/search?containerid=100103type%3D1%26q%3D" + quote(args.query, safe="")
    actions = [{"type": "wait", "ms": args.wait_ms},
               {"type": "evaluate", "js": EXTRACT_JS, "label": "source:comprehensive"},
               {"type": "evaluate", "js": TOPIC_JS, "label": "topics"}]
    for tab in TABS:
        actions += [{"type": "evaluate", "js": click_js(tab), "label": "click:" + tab},
                    {"type": "wait", "ms": args.tab_wait_ms},
                    {"type": "evaluate", "js": EXTRACT_JS, "label": "source:tab:" + tab}]
    # topic links are collected from the first evaluation; follow a bounded subset
    # by adding actions after a second navigation pass driven below.
    task = {"url": start, "persist": False, "headless": True,
            "timeout": args.timeout * 1000, "executablePath": str(cloak_exe()),
            "waitUntil": "domcontentloaded", "actions": actions,
            "extract": {"title": True, "url": True, "text": False}}
    if args.proxy: task["proxy"] = args.proxy
    env = os.environ.copy(); env["PLAYWRIGHT_NODE_MODULES"] = str(node_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run([node_exe(), str(PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                          text=True, encoding="utf-8", errors="replace", capture_output=True,
                          timeout=args.timeout * 3, env=env)
    (out / "browser-bridge-stdout.json").write_text(proc.stdout, encoding="utf-8", errors="replace")
    (out / "browser-bridge-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
    sources = {}
    topics = []
    try:
        browser = json.loads(proc.stdout.strip())
        for row in browser.get("results") or []:
            label, value = row.get("label"), row.get("value")
            if label == "topics" and isinstance(value, str):
                topics = json.loads(value)
            elif isinstance(label, str) and label.startswith("source:") and isinstance(value, str):
                data = json.loads(value)
                sources[label] = data.get("items") or []
    except (ValueError, TypeError):
        pass
    items, seen = [], set()
    for label, rows in sources.items():
        for row in rows:
            key = (row.get("text") or "")[:140]
            if not key or key in seen: continue
            seen.add(key); items.append({**row, "source": label})
    topic_urls, seen_topics = [], set()
    for href in topics:
        if "containerid=231522" not in href or href in seen_topics:
            continue
        seen_topics.add(href); topic_urls.append(href)
        if len(topic_urls) >= args.max_topics:
            break
    topic_actions = []
    for idx, href in enumerate(topic_urls):
        topic_actions += [{"type": "goto", "url": href},
                          {"type": "wait", "ms": 6000},
                          {"type": "evaluate", "js": EXTRACT_JS, "label": "source:topic:" + str(idx + 1)}]
    if topic_actions:
        topic_task = dict(task)
        topic_task["url"] = topic_urls[0]
        topic_task["actions"] = topic_actions
        topic_proc = subprocess.run([node_exe(), str(PW_MJS)],
                                    input=json.dumps(topic_task, ensure_ascii=False),
                                    text=True, encoding="utf-8", errors="replace",
                                    capture_output=True, timeout=args.timeout * len(topic_urls) + 90,
                                    env=env)
        (out / "browser-bridge-topics-stdout.json").write_text(topic_proc.stdout, encoding="utf-8", errors="replace")
        (out / "browser-bridge-topics-stderr.txt").write_text(topic_proc.stderr, encoding="utf-8", errors="replace")
        try:
            topic_browser = json.loads(topic_proc.stdout.strip())
            for row in topic_browser.get("results") or []:
                label, value = row.get("label"), row.get("value")
                if isinstance(label, str) and label.startswith("source:topic:") and isinstance(value, str):
                    data = json.loads(value)
                    sources[label] = data.get("items") or []
                    for item in sources[label]:
                        key = (item.get("text") or "")[:140]
                        if not key or key in seen:
                            continue
                        seen.add(key)
                        items.append({**item, "source": label})
        except (ValueError, TypeError):
            pass

    result = {"schema": SCHEMA,
              "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "query": args.query, "status": "native_results" if items else "no_results",
              "route": "m.weibo.cn/search anonymous tabs",
              "desktop_search_requires_login": True,
              "authentication": "none", "cookies_read": False, "profile_reused": False,
              "proxy_used": bool(args.proxy), "browser": str(cloak_exe()),
              "tabs_attempted": list(TABS), "sources": {k: len(v) for k, v in sources.items()},
              "topic_links_found": len(topics), "topic_links_followed": len(topic_urls),
              "items": items[:500], "items_returned": min(len(items), 500),
              "unique_items": len(items), "complete": False,
              "limitations": [
                  "Desktop s.weibo.com requires login; this route reads the public mobile DOM.",
                  "Tabs expand the anonymous window but pagination/infinite scroll still redirects to login.",
                  "Related topic pages were followed with a bounded count; pagination still requires login.",
                  "No user cookie, login state or browser profile is read; context is ephemeral.",
              ]}
    (out / "weibo-search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "query": args.query,
                      "unique_items": len(items), "sources": result["sources"]}, ensure_ascii=True))
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
