"""One transport call that changes route inside itself instead of failing the adapter.

Adapters written with a bare ``urlopen`` die on the first wall (a 200 whose body is
"正在进行安全检测", a 412, an HTTP-200 error envelope). This shim keeps the caller's
own request first and identical — same UA, Referer, proxy, method, byte cap — and only
when that attempt is *provably* not a readable answer does it hand the same URL to
``research_fetch_fallback.fetch`` and return whichever rung of that ladder answered:

    caller request  ->  [direct | json_state | jina_reader | wayback | cors_proxy |
                         browser_render]

The ladder is whatever ``research_fetch_fallback.fetch`` currently offers, so a new
rung added there is inherited here without touching any caller.

Nothing is swallowed: the returned dict carries ``via``, the per-rung ``attempts`` of
both the caller's own request and the ladder, the ``reason`` the direct attempt was
rejected, and every wall signature that was seen. Callers are expected to copy
``fallback`` (at minimum ``fallback["via"]``) into their own receipt/JSON so a route
change is never silent.

Usage from an adapter that used to do ``urlopen(...)``:

    from research_fetch_shim import get_text

    got = get_text(url, timeout=timeout, want="html", headers=HEADERS, proxy=proxy)
    if not got["ok"]:
        return {"status": got["status"], "bytes": b"", "error": got["error"],
                "fallback": got["fallback"]}
    raw = got["raw"]                      # bytes, so existing decoders keep working
    receipt_fallback = got["fallback"]    # None when the caller's own request answered

Four things the shim deliberately refuses to do:

* ``api=True`` / ``want="json"`` never route through Jina Reader. Reader answers with
  markdown, which destroys a JSON envelope the caller still has to ``json.loads``.
* a caller that asked for the delivered bytes (``allow_jina=False``) never gets a
  projected rung: headless ``browser_render`` returns DOM text, not the HTML/XML that
  the caller's parser and link extractor need.
* a ``.gz`` body is never handed to the ladder: every rung decodes as UTF-8 text, so a
  gzip sitemap would come back as replacement characters.
* a 404/410 is not turned into a "wall": callers that treat a missing page as final keep
  that behaviour (``WALL_STATUSES`` is exported for exactly that gate).

An HTTP 200 error envelope counts as a wall too (``json_code:code=-412``): Bilibili and
several other anonymous APIs answer a block with 200 plus a negative code, which no
status-code check can see.

CLI:
    python scripts/research_fetch_shim.py URL [--want text|html|json] [--api] [--preview N]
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
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from research_egress_probe import _visible_text, blocking_walls, detect_walls  # noqa: E402
from research_egress import (  # noqa: E402
    classify_error,
    detect_proxy,
    proxy_label,
    retry_disabled,
    should_retry,
)
from research_fetch_fallback import THIN_BODY_CHARS, fetch as ladder_fetch  # noqa: E402

#: Only used when the caller passes no headers of its own; callers that set a UA keep it.
DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

#: Statuses that mean "the platform refused this client", not "this page does not exist".
#: 404/410 are deliberately absent: a missing page stays missing, and probing archives
#: for it only wastes a request.
WALL_STATUSES = frozenset({401, 402, 403, 412, 418, 429, 451, 500, 502, 503, 504})

#: Negative/blocking codes inside an HTTP-200 JSON envelope (bilibili/weibo style).
#: -101 未登录, -352 风控校验失败, -412 请求被拦截 — all three are answered with 200.
API_WALL_CODES = frozenset({-101, -352, -412, -429, 412, 429, 451})
API_WALL_KEYS = ("code", "retcode", "status_code", "errorCode", "error_code")

JSON_HINTS = (".json", "/api/", "/x/", "/ajax/", "/gql/", "graphql")


def _project(text: str, visible: str, want: str) -> str:
    """Answer in the shape the caller asked for, without re-parsing anything."""
    if want == "html":
        return text
    if want == "text":
        return visible
    return text  # "json"/"raw": the caller parses it itself


def _wall_family(hit: str) -> str:
    return hit.split(":", 1)[0]


def _accepted(hit: str, accept_walls: set[str]) -> bool:
    return bool(accept_walls) and (hit in accept_walls or _wall_family(hit) in accept_walls)


def _filtered_walls(hits: list[str], accept_walls: set[str]) -> list[str]:
    return [hit for hit in hits if not _accepted(hit, accept_walls)]


def json_wall_signals(text: str) -> list[str]:
    """Find an error code inside an HTTP-200 JSON body. Returns [] for real payloads."""
    head = (text or "").lstrip()[:1]
    if head not in ("{", "["):
        return []
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return []
    signals: list[str] = []

    def visit(node: Any, depth: int = 0) -> None:
        if depth > 4 or not isinstance(node, dict):
            return
        for key in API_WALL_KEYS:
            value = node.get(key)
            if isinstance(value, bool) or not isinstance(value, int):
                continue
            if value in API_WALL_CODES:
                signals.append(f"json_code:{key}={value}")
        for value in node.values():
            if isinstance(value, dict):
                visit(value, depth + 1)

    if isinstance(payload, list):
        for item in payload[:4]:
            visit(item)
    else:
        visit(payload)
    return signals


def looks_like_api(url: str) -> bool:
    """Heuristic only for choosing a transport policy, never for parsing."""
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    if host.startswith("api.") or host.startswith("api-"):
        return True
    if any(hint in path for hint in JSON_HINTS):
        return True
    return path.endswith(JSON_HINTS[0])


def _request(url: str, timeout: float, headers: dict[str, str] | None,
             proxy: str | None, method: str, data: bytes | None,
             max_bytes: int) -> dict[str, Any]:
    merged = {"User-Agent": DEFAULT_UA, "Accept": "*/*"}
    if headers:
        merged.update({str(k): str(v) for k, v in headers.items()})
    handlers: list[Any] = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, data=data, headers=merged, method=method)
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(max_bytes + 1)
            return {"status": getattr(response, "status", None) or response.getcode(),
                    "raw": body[:max_bytes], "final_url": response.geturl(), "error": None,
                    "truncated": len(body) > max_bytes}
    except urllib.error.HTTPError as exc:
        body = b""
        try:
            body = exc.read(max_bytes) if exc.fp else b""
        except OSError:
            body = b""
        return {"status": exc.code, "raw": body, "final_url": url,
                "error": f"http_{exc.code}", "truncated": False}
    except Exception as exc:  # noqa: BLE001 - transport failure is a recorded fact
        return {"status": None, "raw": b"", "final_url": url,
                "error": f"{type(exc).__name__}: {exc}"[:200], "truncated": False}


def _reject_reason(status: int | None, walls: list[str], thin: bool,
                   api: bool) -> str | None:
    """Why the caller's own request is not a readable answer. None means it is one."""
    if status is None or not 200 <= int(status) < 300:
        return f"http_{status}" if status else "transport_error"
    if walls:
        first = walls[0]
        return "api_json_error" if first.startswith("json_code:") else _wall_family(first)
    if thin and not api:
        return "thin_body"
    return None


def inspect_body(status: int | None, body: bytes | str, *, api: bool = False,
                 accept_walls: tuple[str, ...] | list[str] = (),
                 min_chars: int = THIN_BODY_CHARS) -> tuple[str | None, list[str], int]:
    """Shared judgement for callers that keep their own request: ``(reason, walls, chars)``.

    Exposed so adapters such as ``research_deep_crawl`` can apply exactly the rule
    ``get_text`` applies (2xx + no wall signature + not a blank shell) to bytes they
    already downloaded, instead of re-implementing a second, drifting wall check.
    """
    text = body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else (body or "")
    accept = {w.strip() for w in accept_walls if w and w.strip()}
    visible = "" if api else (_visible_text(text) if text else "")
    # Same soft-wall rule as the transport ladder: captcha/CF/security-check markers only
    # count when the visible body is thin, otherwise an article that merely mentions them
    # would be rejected. JSON responses keep the unconditional check.
    raw_hits = (detect_walls(text) if api else blocking_walls(text, len(visible))) if text else []
    hits = _filtered_walls(raw_hits, accept)
    if api and text:
        hits.extend(sig for sig in json_wall_signals(text) if not _accepted(sig, accept))
    thin = bool(isinstance(status, int) and status == 200 and not api
                and len(visible) < min_chars)
    return _reject_reason(status, hits, thin, api), hits, len(visible)


def _run_ladder(url: str, *, timeout: float, want: str, api: bool, allow_jina: bool,
                allow_wayback: bool, allow_cors: bool,
                allow_render: bool = False, proxy: str | None = None) -> dict[str, Any]:
    if url.split("?", 1)[0].lower().endswith(".gz"):
        return {"ok": False, "via": None, "text": "", "attempts": [
            {"via": "ladder", "ok": False, "reason": "gzip_body_not_text_transportable"}]}
    ladder_want = "text" if (want == "text" and not api) else "html"
    kwargs: dict[str, Any] = {"want": ladder_want, "timeout": timeout,
                              "use_jina": allow_jina and not api,
                              "use_wayback": allow_wayback, "use_cors": allow_cors}
    if proxy:
        # The ladder's own direct rung must leave through the same exit the caller's
        # request just failed on, otherwise it re-pays for the dead direct connection.
        kwargs["proxy"] = proxy
    render = "auto" if allow_render and not api else False
    variants = [dict(kwargs, use_browser=render), dict(kwargs)]
    if "proxy" in kwargs:
        stripped = {k: v for k, v in kwargs.items() if k != "proxy"}
        variants += [dict(stripped, use_browser=render), dict(stripped)]
    result: dict[str, Any] | None = None
    failure: TypeError | None = None
    for options in variants:
        try:
            result = ladder_fetch(url, **options)
            break
        except TypeError as exc:
            # An older/rewritten ladder without the headless rung (or without the proxy
            # kwarg) is still a valid ladder.
            failure = exc
    if result is None:
        raise failure if failure is not None else RuntimeError("ladder_unavailable")
    text = result.get("text") or ""
    if result.get("ok") and not text:
        return {"ok": False, "via": None, "text": "", "attempts": result.get("attempts") or [],
                "hint": "ladder reported success with an empty body"}
    return result


def get_text(url: str, *, timeout: float = 20, want: str = "text",
             headers: dict[str, str] | None = None, proxy: str | None = None,
             accept_walls: tuple[str, ...] | list[str] = (), allow_jina: bool = True,
             allow_wayback: bool = True, api: bool | None = None,
             method: str = "GET", data: bytes | None = None,
             max_bytes: int = 4_000_000, allow_cors: bool = False,
             allow_render: bool | None = None,
             follow_fallback: bool = True) -> dict[str, Any]:
    """Fetch ``url`` with the caller's own request first, changing route only on a wall.

    ``want``        "text" (visible text), "html" (body as delivered), "json"/"raw" (body as
                    delivered, caller parses). Only affects the caller's own request; a
                    ladder rung answers with its own projection (Reader returns markdown).
    ``accept_walls``wall families this caller expects legitimately ("captcha", "login_wall",
                    ... or an exact "family:sig"). An accepted signature is not a wall.
    ``api``         None derives it from the URL. True disables Jina, skips the thin-body
                    rule and adds the HTTP-200 JSON error envelope check.
    ``allow_render``None follows ``allow_jina``: rungs that project the page through
                    something that executes it (Reader markdown, headless DOM text) are
                    only offered to callers that want prose, never to callers that still
                    have to parse the delivered bytes.
    """
    accept = {w.strip() for w in accept_walls if w and w.strip()}
    if api is None:
        api = want in ("json", "raw") or looks_like_api(url)

    direct = _request(url, timeout, headers, proxy, method, data, max_bytes)
    raw = direct["raw"] or b""
    reason, walls, visible_chars = inspect_body(direct["status"], raw, api=bool(api),
                                               accept_walls=tuple(accept))
    text = raw.decode("utf-8", "replace") if raw else ""
    ok = reason is None
    direct_error = direct["error"]
    egress_used = "direct"
    egress_proxy: str | None = None

    attempts: list[dict[str, Any]] = [{
        "via": "direct", "ok": ok, "http_status": direct["status"],
        "visible_chars": visible_chars, "walls": walls, "error": direct["error"],
        "caller_headers": bool(headers), "proxy_used": bool(proxy), "egress": "direct",
    }]

    # A dead socket is not a wall. When the direct connection died in transport (TLS EOF /
    # reset / timeout / DNS) — and the caller did not pin an exit itself — the *same*
    # caller request is replayed once through the host's own proxy, headers and all.
    if (not ok and direct["status"] is None and not proxy and not retry_disabled()
            and should_retry(classify_error(direct_error or ""))):
        found = detect_proxy(None)
        if found["proxy"]:
            egress_proxy = found["proxy"]
            label = proxy_label(egress_proxy)
            proxied = _request(url, timeout, headers, egress_proxy, method, data, max_bytes)
            p_raw = proxied["raw"] or b""
            p_reason, p_walls, p_chars = inspect_body(proxied["status"], p_raw, api=bool(api),
                                                      accept_walls=tuple(accept))
            attempts.append({
                "via": "direct_via_proxy", "ok": p_reason is None,
                "http_status": proxied["status"], "egress": label,
                "proxy_source": found["source"], "visible_chars": p_chars, "walls": p_walls,
                "error": proxied["error"], "caller_headers": bool(headers),
                "proxy_used": True,
            })
            if p_reason is None:
                # Adopt the proxy's answer: same URL, same headers, different exit.
                direct = proxied
                raw, reason, walls, visible_chars = p_raw, None, p_walls, p_chars
                text = raw.decode("utf-8", "replace") if raw else ""
                ok = True
                egress_used = label
            elif proxied["status"] is not None:
                # The proxy reached the peer and it refused: that IS the platform verdict.
                direct = proxied
                raw, reason, walls, visible_chars = p_raw, p_reason, p_walls, p_chars
                text = raw.decode("utf-8", "replace") if raw else ""
                egress_used = label

    result: dict[str, Any] = {
        "ok": ok, "via": ("direct" if egress_used == "direct" else "direct_via_proxy") if ok else None,
        "url": url, "status": direct["status"], "raw": raw,
        "text": _project(text, "" if api else (_visible_text(text) if text else ""), want),
        "final_url": direct["final_url"], "error": direct["error"],
        "walls": walls, "visible_chars": visible_chars,
        "attempts": attempts, "fallback": None, "api": bool(api), "want": want,
        "truncated": direct["truncated"], "egress_used": egress_used,
        "direct_error": direct_error,
    }
    if ok:
        return result

    result["direct_rejected_at"] = reason
    if not follow_fallback:
        result["hint"] = ("直连未通过且调用方关闭了回退；把 fallback 透传出去，"
                          "不要把它当成'内容不存在'")
        return result

    ladder_proxy = proxy or egress_proxy
    ladder = _run_ladder(url, timeout=timeout, want=want, api=bool(api),
                         allow_jina=allow_jina, allow_wayback=allow_wayback,
                         allow_cors=allow_cors,
                         allow_render=allow_jina if allow_render is None else bool(allow_render),
                         proxy=ladder_proxy)
    ladder_attempts = ladder.get("attempts") or []
    attempts.extend({**entry, "ladder": True} for entry in ladder_attempts)
    fallback = {"via": ladder.get("via"), "attempts": ladder_attempts,
                "reason": result["direct_rejected_at"], "ladder_proxy": ladder_proxy,
                "egress_used": result.get("egress_used"),
                "note": None if not ladder_proxy else
                        f"直连传输层失败（{result.get('direct_error')}），"
                        f"回退阶梯与本级重试都走 {proxy_label(ladder_proxy)}"}
    if ladder.get("ok"):
        body = ladder.get("text") or ""
        result.update(ok=True, via=ladder.get("via"), status=200, error=None,
                      text=body, raw=body.encode("utf-8"),
                      visible_chars=len(_visible_text(body)),
                      walls=result["walls"], fallback=fallback)
        if ladder.get("snapshot"):
            fallback["snapshot"] = ladder["snapshot"]
        if ladder.get("reader"):
            fallback["reader"] = ladder["reader"]
        return result

    result.update(ok=False, via=None, error=direct["error"] or result["direct_rejected_at"],
                  text="", raw=b"", visible_chars=0, fallback=fallback,
                  hint=ladder.get("hint") or "全部通道失败：按 references/anti-wall-3.2.md "
                                              "记 snippet_only + quote + about")
    return result


def fallback_brief(result: dict[str, Any] | None) -> dict[str, Any] | None:
    """Compact, JSON-safe fallback block for a caller's receipt (None = no route change)."""
    if not result:
        return None
    block = result.get("fallback")
    if not block:
        return None
    return {"via": block.get("via"), "reason": block.get("reason"),
            "egress_used": block.get("egress_used"),
            "ladder_proxy": block.get("ladder_proxy"),
            "attempts": [{"via": a.get("via"), "ok": a.get("ok"),
                          "http_status": a.get("http_status"), "egress": a.get("egress"),
                          "chars": a.get("chars", a.get("visible_chars"))}
                         for a in (block.get("attempts") or [])]}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url")
    parser.add_argument("--want", choices=("text", "html", "json"), default="text")
    parser.add_argument("--api", action="store_true", help="treat as a JSON endpoint")
    parser.add_argument("--accept-wall", action="append", default=None,
                        help="wall family this page legitimately contains (repeatable)")
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--proxy", default=None,
                        help="explicit exit proxy; when given, no automatic proxy retry is added")
    parser.add_argument("--no-proxy-retry", action="store_true")
    parser.add_argument("--preview", type=int, default=400)
    parser.add_argument("--save", default=None)
    args = parser.parse_args(argv)

    if args.no_proxy_retry:
        os.environ["DRL_NO_EGRESS_RETRY"] = "1"
    started = time.time()
    result = get_text(args.url, timeout=args.timeout, want=args.want,
                      proxy=args.proxy, api=True if args.api else None,
                      accept_walls=tuple(args.accept_wall or ()))
    if args.save and result.get("text"):
        path = Path(args.save)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result["text"], encoding="utf-8")
    report = {"ok": result["ok"], "via": result["via"], "status": result["status"],
              "url": args.url, "chars": len(result.get("text") or ""),
              "walls": result["walls"], "direct_rejected_at": result.get("direct_rejected_at"),
              "egress_used": result.get("egress_used"),
              "direct_error": result.get("direct_error"),
              "attempts": [a.get("via") for a in result["attempts"]],
              "fallback": fallback_brief(result),
              "error": result.get("error"), "hint": result.get("hint"),
              "elapsed_ms": int((time.time() - started) * 1000),
              "preview": (result.get("text") or "")[: args.preview]}
    if args.save:
        report["saved"] = args.save
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
