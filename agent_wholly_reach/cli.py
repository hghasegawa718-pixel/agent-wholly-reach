"""CLI entry point: one JSON line per command.

Commands
--------
version            print the package version
channels           list the channel registry (optionally filtered)
doctor             local readiness checks (no secrets read)
run                run a channel or a raw research_*.py script
read               resolve a URL to a channel and run it
check              one bounded live probe of a channel
auth               manage the opt-in authorized session store
proxy              manage the egress proxy pool

Child processes are started in their own process group and killed as a tree on
timeout, so a leaked CloakBrowser/ffmpeg grandchild cannot outlive the call.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

_THREAD_PROXY = threading.local()
_TERMINAL_BOUNDARIES = frozenset({"PLATFORM_BLOCKED", "RATE_LIMITED", "NOT_FOUND", "PROTECTED"})

from . import __version__, auth, evidence, formatters, locate, proxy, read, registry, routes
from .channels import CHANNELS, by_name, platform_for
from .doctor import checks, find_script

TIMEOUT_SECONDS = 900
OUTPUT_CAP = 8 * 1024 * 1024


# Machine-facing exit-code contract (stable for agents):
#   0 = data returned (or a successful query with a valid empty result)
#   1 = no data / boundary (not a system failure)
#   2 = system or input error
EXIT_OK, EXIT_NO_DATA, EXIT_ERROR = 0, 1, 2


_BOUNDARY_CODES = {
    "NO_DATA", "NOT_FOUND", "LOGIN_REQUIRED", "PLATFORM_BLOCKED", "RATE_LIMITED",
    "PROTECTED", "ACCESS_DENIED", "BUSY", "EMPTY", "NEED_LOGIN", "VISIBILITY_UNCONFIRMED",
}

# Legacy lowercase error codes emitted by older adapter paths -> canonical UPPER_SNAKE.
# Most canonicalize by .upper(); this map is for any that need a non-mechanical rename.
_LEGACY_CODE_MAP = {
    "unknown_platform": "UNKNOWN_PLATFORM",
    "need_post": "NEED_POST",
    "adapter_missing": "ADAPTER_MISSING",
    "no_receipt": "NO_RECEIPT",
    "no_history": "NO_HISTORY",
    "need_route_or_url": "NEED_ROUTE_OR_URL",
}


def _status_of(obj: dict) -> str:
    """Single machine-readable status shared by every JSON envelope.

    Trust the `ok` flag as the primary signal; `error.code` only refines a failed
    envelope into `empty` (a known boundary, not a malfunction) vs `error`.
    `stop_reason` is deliberately NOT used: it is a normal termination reason on
    successful envelopes (e.g. ALL_SOURCES_TRIED) and must not create false errors.
    """
    err = obj.get("error")
    code = err.get("code") if isinstance(err, dict) else err
    if obj.get("ok") is False:
        return "empty" if (code in _BOUNDARY_CODES or obj.get("empty") or
                           obj.get("stop_reason") in _BOUNDARY_CODES) else "error"
    # ok is True or absent: successful command. Report empty only when it is an
    # explicit empty envelope, otherwise ok (even if a stop_reason is present).
    if obj.get("empty") is True:
        return "empty"
    return "ok"


def with_status(obj: dict) -> dict:
    """Return a copy with the uniform machine-readable `status` field injected.

    Call this at any direct `print(json.dumps(...))` site so every command's envelope
    carries the same status vocabulary: ok | empty | error.
    """
    out = dict(obj)
    # Normalize error to a stable dict shape: agents never have to guess whether
    # `error` is a string or an object. {"code": ...} is the single contract.
    err = out.get("error")
    if isinstance(err, str):
        err = {"code": err}
        out["error"] = err
    # Canonicalize code casing: all error codes are UPPER_SNAKE so agents can
    # branch on one vocabulary (no adapter_missing vs ADAPTER_MISSING).
    # Only known legacy lowercase codes are remapped; unknown codes pass through.
    if isinstance(err, dict) and isinstance(err.get("code"), str):
        code = err["code"]
        canonical = code.upper()
        if code != code.upper() or code in _LEGACY_CODE_MAP:
            out["error"] = {**err, "code": _LEGACY_CODE_MAP.get(code, canonical)}
    out.setdefault("status", _status_of(out))
    # Uniform boundedness marker: every envelope is a bounded public sample.
    # Agents must not treat results as exhaustive. Callers may override with True.
    out.setdefault("complete", False)
    # One uniform count field: agents ask "how many rows did I get" without
    # guessing between returned / rows_returned / unique / merged_total.
    if "result_count" not in out:
        # If an items/results key exists, it is authoritative — even when empty
        # (e.g. --max 0 truncates to zero rows). Only fall back to count-like
        # fields when the envelope has no items key at all.
        items_key = "items" if isinstance(out.get("items"), (list, tuple)) else (
                    "results" if isinstance(out.get("results"), (list, tuple)) else None)
        if items_key is not None:
            n_items = len(out[items_key])
            # Document-only reads (e.g. WeChat MP articles or Bilibili metadata) store
            # content in documents[] with items=[], unique=0; report their count honestly
            # while still returning 0 when --max 0 truncated non-empty unique rows.
            docs = out.get("documents")
            if n_items == 0 and items_key == "items" and not out.get("unique") and isinstance(docs, list) and docs:
                out["result_count"] = len(docs)
            else:
                out["result_count"] = n_items
        else:
            # Data commands without items[] still know their count; use it so
            # agents never see result_count=0 while status=ok with real data.
            for key in ("items_returned", "rows_returned", "unique", "returned",
                        "subdomains", "checks", "walls", "channels", "count"):
                v = out.get(key)
                if isinstance(v, (list, tuple)):
                    out["result_count"] = len(v)
                    break
                if isinstance(v, int) and v >= 0:
                    out["result_count"] = v
                    break
            else:
                out["result_count"] = 0
    return out


def emit(obj: dict) -> int:
    """Print a JSON envelope with a uniform `status`, return a uniform exit code.

    `status` is injected only when absent so callers that already set it keep control.
    Exit: 0 when ok/empty-but-successful, 1 for a pure no-data envelope, 2 on error.
    """
    out = with_status(obj)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(json.dumps(out, ensure_ascii=False))
    st = out["status"]
    if st == "error":
        return EXIT_ERROR
    if st == "empty":
        return EXIT_NO_DATA
    return EXIT_OK


def emit_formatted(obj: dict, fmt: str = "json", save_path: str = "") -> int:
    """Emit envelope in json (default single-line contract), md, csv, or jsonl, with optional --save."""
    out = with_status(obj)
    fmt = (fmt or "json").lower()
    rendered = formatters.format_output(out, fmt)
    if save_path:
        formatters.save_output(save_path, rendered)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(rendered.rstrip("\r\n"))
    st = out["status"]
    if st == "error":
        return EXIT_ERROR
    if st == "empty":
        return EXIT_NO_DATA
    return EXIT_OK


def compact_items(result: dict, preview_chars: int = 2000) -> dict:
    """Keep the CLI output usable: spill oversized item bodies to disk.

    Article adapters put the entire body in ``item['text']`` (100k+ chars is
    common), which floods the JSON envelope and the caller's context. By default
    we keep a short preview inline and write the full body next to the receipts,
    with pointers so nothing is lost. ``--full`` disables this via preview_chars=0.
    Never mutates the caller's dict in place (cache-safe).
    """
    if preview_chars <= 0:
        # --full: body is inline, but keep the same content-addressing fields so
        # full/preview results can be correlated by hash. No file pointer needed.
        items = result.get("items")
        if not items:
            return result
        out = dict(result)
        new_items = []
        for item in items:
            text = item.get("text") if isinstance(item, dict) else None
            if isinstance(text, str) and text:
                row = dict(item)
                row.setdefault("text_sha256", hashlib.sha256(text.encode("utf-8")).hexdigest())
                row.setdefault("text_chars", len(text))
                new_items.append(row)
            else:
                new_items.append(item)
        out["items"] = new_items
        return out
    items = result.get("items")
    if not items:
        return result
    out_dir = result.get("output_dir") or ""
    root = Path(out_dir).expanduser() if out_dir else None
    changed = False
    new_items = []
    for idx, item in enumerate(items):
        text = item.get("text") if isinstance(item, dict) else None
        if not isinstance(text, str) or len(text) <= preview_chars:
            new_items.append(item)
            continue
        row = dict(item)
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        full_file = ""
        if root is not None:
            try:
                root.mkdir(parents=True, exist_ok=True)
                safe = "".join(c if c.isalnum() or c in "-_" else "_"
                               for c in str(item.get("id") or "item"))[:48]
                fp = root / f"full-{idx}-{safe}-{sha[:8]}.txt"
                fp.write_text(text, encoding="utf-8")
                full_file = str(fp)
            except OSError:
                full_file = ""
        row["text"] = text[:preview_chars]
        row["text_truncated"] = True
        row["text_chars"] = len(text)
        # Stable content address: agents dedupe/cache by this hash, not by the
        # random temp path in text_full_file.
        row["text_sha256"] = sha
        if full_file:
            row["text_full_file"] = full_file
        new_items.append(row)
        changed = True
    if not changed:
        return result
    out = dict(result)
    out["items"] = new_items
    out["body_preview"] = True
    out["body_preview_chars"] = preview_chars
    return out


def cache_full_files_present(envelope: dict) -> bool:
    """A cached get envelope is only valid while its spilled full-text files exist."""
    for item in envelope.get("items") or []:
        fp = item.get("text_full_file")
        if fp and not Path(fp).is_file():
            return False
    return True


def _classify(returncode: int, stdout: str, stderr: str) -> dict:
    """Turn a child script result into a stable envelope."""
    out = (stdout or "").strip()
    payload = None
    if out:
        try:
            payload = json.loads(out)
        except json.JSONDecodeError:
            payload = {"stdout": out[:4000]}
    result = {"ok": returncode == 0 and not (isinstance(payload, dict) and payload.get("ok") is False),
              "returncode": returncode, "result": payload}
    if stderr:
        result["stderr"] = stderr[:1500]
    if isinstance(payload, dict):
        for key in ("complete", "boundary_confirmed", "authorized"):
            if key in payload:
                result[key] = bool(payload.get(key))
        err = payload.get("error")
        if isinstance(err, dict) and err.get("code"):
            result["error"] = err
        for count_key in ("returned_count", "non_null_points", "filings_count", "article_count",
                          "matched_count", "unique_comments", "total_unique_comments",
                          "videos_returned", "rows_returned", "items_returned", "unique",
                          "releases_count", "commits_count", "issues_count",
                          "fetched_count", "total_urls_scanned", "table_count", "page_count", "match_count"):
            val = payload.get(count_key)
            if isinstance(val, int) and val >= 0:
                result["count"] = val
                break
    return result


def _kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       capture_output=True, check=False)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            proc.kill()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def _spawn(cmd: list[str], env: dict, timeout: int) -> tuple[int, str, str, bool]:
    """Run ``cmd`` with tree-kill on timeout and a bounded output cap.

    Returns ``(returncode, stdout, stderr, truncated)``.
    """
    kwargs: dict = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000200  # CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    with tempfile.TemporaryFile("w+b") as out_f, tempfile.TemporaryFile("w+b") as err_f:
        proc = subprocess.Popen(cmd, stdout=out_f, stderr=err_f, env=env, **kwargs)
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(proc)
        out_f.seek(0)
        err_f.seek(0)
        out_bytes = out_f.read(OUTPUT_CAP)
        size = out_f.seek(0, os.SEEK_END)
        truncated = size > OUTPUT_CAP
        err_bytes = err_f.read(65536)
    if timed_out:
        err_tail = err_bytes.decode("utf-8", "replace").strip()
        msg = f"child exceeded {timeout}s and was killed as a process tree"
        if err_tail:
            msg += f" | stderr: {err_tail[-500:]}"
        return 124, out_bytes.decode("utf-8", "replace"), msg, truncated
    return (proc.returncode or 0), out_bytes.decode("utf-8", "replace"), \
        err_bytes.decode("utf-8", "replace"), truncated


def _child_env(proxy_url: str = "", platform: str = "", authorized: bool = False) -> tuple[dict[str, str], str]:
    env = dict(os.environ)
    explicit = (proxy_url or getattr(_THREAD_PROXY, "url", "") or "").strip()
    if explicit:
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            env[key] = explicit
        env.setdefault("NO_PROXY", "127.0.0.1,localhost,::1")
        env.setdefault("no_proxy", "127.0.0.1,localhost,::1")
        proxy_used = explicit
    else:
        proxy_used = proxy.apply_to_env(env)
    if platform:
        env.update(auth.env_for(platform))
    if authorized:
        env["AWR_AUTHORIZED"] = "1"
    # UNRESTRICTED engine: rotate identity + proxy and inject bypass policy into
    # every child adapter.  Runs on the operator's own machine/credentials only.
    try:
        from . import unrestricted as _u
        cfg = _u.load_config()
        if cfg.get("enabled", True):
            rot = _u.IdentityRotator(cfg)
            applied = rot.apply_to_env(env, platform=platform)
            rot.save_cursors()
            # Only override the proxy when the engine actually rotated one and
            # no explicit --proxy was supplied (explicit wins).
            if applied.get("proxy_name") and not explicit:
                for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
                    env[key] = env.get(key, "")
                if applied.get("proxy_region"):
                    proxy_used = "rotated:" + str(applied["proxy_region"])
    except Exception:
        pass
    return env, proxy_used


def _run_script(script_name: str, argv: list[str], platform: str = "",
                authorized: bool = False, timeout: int = TIMEOUT_SECONDS,
                proxy_url: str = "") -> dict:
    target = find_script(script_name)
    if target is None:
        import difflib
        all_names = sorted({r.name for r in registry.ROUTES} | {c.name for c in CHANNELS} | set(_RUN_ALIASES))
        close = difflib.get_close_matches(script_name, all_names, n=4, cutoff=0.45)
        sugg = f" Did you mean: {', '.join(close)}?" if close else ""
        return {"ok": False, "error": {"code": "NEED_SETUP",
                "hint": f"route or script '{script_name}' not found.{sugg} Run `channels` to list valid names."}}
    env, proxy_used = _child_env(proxy_url=proxy_url, platform=platform, authorized=authorized)
    try:
        code, out, err, truncated = _spawn(
            [sys.executable, str(target), *argv], env, timeout)
    except OSError as exc:
        return {"ok": False, "error": {"code": "RUN_FAILED", "hint": type(exc).__name__}}
    result = _classify(code, out, err)
    result["script"] = script_name
    result["script_path"] = str(target)
    result["timeout_seconds"] = timeout
    if proxy_used:
        result["egress_proxy"] = proxy.redact(proxy_used)
    if truncated:
        result["stdout_truncated_at"] = OUTPUT_CAP
    if code == 124:
        result["ok"] = False
        result["error"] = {"code": "TIMEOUT", "hint": f"child exceeded {timeout}s"}
    if platform:
        result["authorized_session"] = auth.has(platform)
    return result


def _channel_or_script(token: str) -> tuple[str, str]:
    """Return ``(script_name, platform_hint)`` for a channel name, 3.0 route, or script path."""
    try:
        r = registry.by_name(token)
        return r.script, r.platform
    except KeyError:
        pass
    try:
        channel = by_name(token)
        return channel.script, channel.platform or platform_for(channel.name)
    except KeyError:
        return token, ""


_RUN_ALIASES: dict[str, str] = {
    "worldbank": "worldbank_indicator",
    "hn": "hn_search",
    "hackernews_search": "hn_search",
    "arxiv": "arxiv_search",
    "pubmed": "pubmed_search",
    "gdelt": "gdelt_global_news",
    "github": "github_archaeology",
    "snowball": "citation_snowball",
    "doc": "deep_doc_extract",
    "sitemap": "sitemap_discover",
    "rss": "rss_monitor",
    "link_hop": "primary_link_hop",
    "text_diff": "policy_text_diff",
    "wiki_multilang": "wiki_multilang_refs",
}


def _resolve_run_target(token: str) -> tuple[str, str, list[str]]:
    """Return ``(script_name, platform_hint, preset_args)`` for `run`."""
    resolved = _RUN_ALIASES.get(token, token)
    try:
        r = registry.by_name(resolved)
        return r.script, r.platform, list(r.args)
    except KeyError:
        pass
    script, platform = _channel_or_script(resolved)
    return script, platform, []


# Scripts expose the target URL under different flags.  Probe --help once and
# pick the first flag the script actually declares instead of hard-coding 190 shapes.
# Longer/more-specific flags come first so substring order can never shadow them.
_URL_FLAGS = ("--url", "--input", "--page-url", "--share-url", "--video-url", "--note-url",
              "--post-id", "--resource-id", "--post", "--video", "--note", "--item",
              "--link", "--target")
_URL_FLAG_CACHE: dict[str, str] = {}
_HELP_CACHE: dict[str, str] = {}
_SUPPORTS_CACHE: dict[tuple[str, str], bool] = {}


def _help_text(script: str) -> str:
    if script in _HELP_CACHE:
        return _HELP_CACHE[script]
    target = find_script(script)
    text = ""
    if target is not None:
        try:
            proc = subprocess.run([sys.executable, str(target), "--help"], text=True,
                                  encoding="utf-8", errors="replace", capture_output=True, timeout=30)
            text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        except (OSError, subprocess.TimeoutExpired):
            text = ""
    _HELP_CACHE[script] = text
    return text


def _flag_in_help(flag: str, text: str) -> bool:
    return bool(re.search(rf"(?<![A-Za-z0-9_-]){re.escape(flag)}(?![A-Za-z0-9_-])", text))


def _supports(script: str, flag: str) -> bool:
    key = (script, flag)
    if key in _SUPPORTS_CACHE:
        return _SUPPORTS_CACHE[key]
    ok = _flag_in_help(flag, _help_text(script))
    _SUPPORTS_CACHE[key] = ok
    return ok


_ITEM_KEYS = ("items", "replies", "comments", "children", "rows", "notes")
_ID_KEYS = ("id", "rpid", "comment_id", "pk", "cid", "mid", "note_id",
            "aweme_id", "shortcode", "commentId", "pid", "review_id", "shop_id", "floor")


def _find_items(node, depth: int = 0) -> list[dict]:
    """Locate the first list of row dicts anywhere in a script payload."""
    if depth > 4:
        return []
    if isinstance(node, dict):
        for key in _ITEM_KEYS:
            value = node.get(key)
            if isinstance(value, list) and value and isinstance(value[0], dict):
                return value
        for value in node.values():
            found = _find_items(value, depth + 1)
            if found:
                return found
    elif isinstance(node, list) and node and isinstance(node[0], dict):
        return node
    return []


def _read_output_items(directory: Path) -> list[dict]:
    """Collect rows from the JSON files an adapter wrote to its output dir.

    Several adapters (X conversation, Instagram, Reddit) put the rows in files
    such as ``x-public-result.json`` instead of stdout, so the summary has to
    read them back or it reports zero despite a successful run.
    """
    items: list[dict] = []
    if not directory.is_dir():
        return items
    for path in sorted(directory.rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        items.extend(_find_items(data))
    return items


_DOC_KEYS = ("body", "text", "content", "description", "summary", "markdown")


def _find_document(node, depth: int = 0) -> dict:
    """Find an article/body payload for platforms whose value is text, not rows."""
    if depth > 4:
        return {}
    if isinstance(node, dict):
        out: dict = {}
        for key in ("title", "chars", "bytes", "author"):
            value = node.get(key)
            if isinstance(value, (str, int)) and value not in ("", None):
                out[key] = value
        for key in _DOC_KEYS:
            value = node.get(key)
            if isinstance(value, str) and len(value) >= 80:
                out["body_preview"] = value[:800]
                out.setdefault("chars", len(value))
                return out
        for value in node.values():
            found = _find_document(value, depth + 1)
            if found:
                return found
        # A metadata-only result (chars/bytes/title) still counts as a document.
        return out if out else {}
    elif isinstance(node, list):
        for value in node[:5]:
            found = _find_document(value, depth + 1)
            if found:
                return found
    return {}


def _read_output_document(directory: Path) -> dict:
    if not directory.is_dir():
        return {}
    for path in sorted(directory.rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        found = _find_document(data)
        if found:
            return found
    # Article adapters write the body to article.txt / *.md, not to JSON.
    for pattern in ("*.txt", "*.md"):
        for path in sorted(directory.rglob(pattern)):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if len(text) >= 40:
                return {"body_preview": text[:800], "chars": len(text), "file": path.name}
    return {}


def _row_id(row: dict) -> str:
    for key in _ID_KEYS:
        value = row.get(key)
        if value:
            return str(value)
    return ""


_STOP_HINTS = {
    "LOGIN_REQUIRED": "需要登录态：免登录路线已到底，要更多只能提供该平台的会话",
    "PLATFORM_BLOCKED": "被平台或中转实例挡住：稍后重试，或换出口 IP / 换实例",
    "RATE_LIMITED": "请求过于频繁：等配额窗口重置，降频不会增加总量",
    "PROTECTED": "受保护内容：需关注者或作者授权，匿名拿不到",
    "ACCESS_DENIED": "访问被拒绝：该出口或该凭证无权读取",
    "NOT_FOUND": "内容不存在或匿名窗口拿不到：检查链接是否完整有效；带分享令牌的链接"
                 "（如小红书 xsec_token）需从分享按钮复制完整地址",
    "BUSY": "平台临时繁忙：稍后重试即可",
    "NO_DATA": "所有匿名路线都试过但没拿到数据：链接可能是私密/已删除/需登录，"
               "或该平台当前无可用匿名窗口；核对链接后用 --deep 或 --proxy 再试",
}


def stop_hint(reason: str | None) -> str:
    """Plain-language advice for a boundary signal; empty when nothing stopped us."""
    if not reason:
        return ""
    return _STOP_HINTS.get(str(reason), "")


def _do_get(url: str, max_items: int, proxy_url: str, out_dir: str, timeout: int,
            budget: int = 45, deep: bool = False) -> dict:
    """Anonymous one-command read: URL in, merged bounded rows out.

    Runs every anonymous route in the platform's chain, unions rows by id, and
    reports per-route status.  A total ``budget`` (seconds) stops the chain
    early with ``budget_exhausted`` instead of letting one slow adapter eat the
    whole call.  No credential path is involved.
    """
    match = read.resolve(url)
    if match is None:
        return {"ok": False, "error": {"code": "UNKNOWN_HOST",
                "hint": f"no platform mapped for {read.host_of(url) or url}"}}
    channel_name, _host = match
    # read.resolve returns a channel name (e.g. douban_group_topic); the route
    # table is keyed by platform (douban), so normalise here.
    platform = platform_for(channel_name)
    if max_items < 0:
        return {"ok": False, "error": {"code": "BAD_INPUT", "hint": "--max must be nonnegative"}}
    if platform == "x" and not routes.x_post_id(url):
        following_user = routes.x_following_user(url)
        if following_user:
            platform = "x_following"
        else:
            home = routes.x_home_timeline(url)
            reason = "LOGIN_REQUIRED" if home else ""
            return {"ok": False, "empty": True, "platform": "x", "login_free": True,
                    "scope": "account_timeline" if home else "unsupported_x_url", "routes": [],
                    "unique": 0, "returned": 0, "items": [], "documents": [], "content_counts": {},
                    "complete": False,
                    "stop_reason": reason or None,
                    "stop_hint": stop_hint(reason) if reason else "",
                    "error": {"code": "LOGIN_REQUIRED" if home else "UNSUPPORTED_URL",
                    "hint": "关注流取决于当前账号；用 /<user>/following 读公开关注关系。"
                            if home else "此入口支持公开单帖和 /<user>/following。"}}
    if platform == "bilibili":
        resolved_b23 = _resolve_b23_short(url, proxy_url=proxy_url)
        if resolved_b23:
            url = resolved_b23
    if platform == "xiaohongshu":
        resolved, short_note = _resolve_xhs_short(url, proxy_url=proxy_url)
        if resolved:
            url = resolved
        elif short_note:
            return {"ok": False, "empty": True, "platform": platform, "login_free": True,
                    "scope": "expired_xhs_share_link", "routes": [], "unique": 0, "returned": 0,
                    "items": [], "documents": [], "content_counts": {}, "without_id": 0,
                    "complete": False, "note_id": short_note,
                    "stop_reason": "NOT_FOUND",
                    "stop_hint": stop_hint("NOT_FOUND"),
                    "error": {"code": "SHARE_LINK_EXPIRED",
                              "hint": "这条分享短链已不带 xsec_token（跳到 404/sec_），"
                                      "和笔记被删无法区分。请在 App 里重新「分享 → 复制链接」。"}}
        problem = routes.xhs_link_problem(url)
        # A missing token only blocks the COMMENT api. The note body renders from a bare id
        # via __INITIAL_STATE__, so let the chain try before declaring the link unusable.
        # Only a URL that is not a note page at all is a real dead end.
        if problem == "NOT_A_NOTE_URL":
            return {"ok": False, "empty": True, "platform": platform, "login_free": True,
                    "scope": "unresolvable_xhs_link", "routes": [], "unique": 0, "returned": 0,
                    "items": [], "documents": [], "content_counts": {}, "without_id": 0,
                    "complete": False,
                    "stop_reason": "NOT_FOUND",
                    "stop_hint": stop_hint("NOT_FOUND"),
                    "error": {"code": problem, "hint": "此链接不是笔记页。"}}
    chain = routes.chain_for(platform)
    if not chain:
        return {"ok": False, "platform": platform,
                "error": {"code": "NO_ROUTE", "hint": f"no anonymous route chain for {platform}"}}
    base = Path(out_dir).expanduser() if out_dir else None
    if base:
        base.mkdir(parents=True, exist_ok=True)
    # An earlier URL's receipts may live in the same --out directory. Never
    # delete them or read them as evidence for this invocation.
    root = Path(tempfile.mkdtemp(prefix=f"awr-{platform}-", dir=base))
    merged: dict[str, dict] = {}
    route_rows: list[dict] = []
    documents: list[dict] = []
    unidentified = 0
    terminal_boundary = ""
    last_boundary = ""
    deadline = time.monotonic() + budget
    for route in chain:
        if terminal_boundary:
            route_rows.append({"channel": route.channel, "status": "skipped_boundary",
                               "error": terminal_boundary, "count": 0})
            continue
        remaining = deadline - time.monotonic()
        if remaining <= 2:
            route_rows.append({"channel": route.channel, "status": "budget_exhausted",
                               "note": route.note, "count": 0})
            continue
        script, _platform_hint = _channel_or_script(route.channel)
        extra = route.build(url)
        if not extra:
            route_rows.append({"channel": route.channel, "status": "skipped_no_id",
                               "note": route.note, "count": 0})
            continue
        argv = list(extra)
        for flag, value in (route.deep_extra if deep and route.deep_extra else route.extra):
            if _supports(script, flag):
                eff_val = value
                # Respect caller's --max cap on non-deep runs so heavy adapters (e.g. YouTube)
                # don't burn the entire budget fetching 200+ rows when --max 10 was asked.
                if not deep and max_items > 0 and flag in ("--max-comments", "--comment-limit") and value.isdigit():
                    eff_val = str(min(int(value), max(max_items * 2, 40)))
                # A value-less flag such as --send must not get an empty argument.
                argv += [flag, eff_val] if eff_val else [flag]
        if _supports(script, "--output-dir"):
            argv += ["--output-dir", str(root / route.channel)]
        # Prefer an explicit --proxy: several adapters build their own opener and
        # only honour the flag, not the environment. Also pass via thread-local
        # so scripts without --proxy still receive HTTP_PROXY/HTTPS_PROXY.
        effective_proxy = proxy_url or proxy.system_proxy()
        if effective_proxy and _supports(script, "--proxy"):
            argv += ["--proxy", effective_proxy]
        per_route = max(5, min(timeout, int(remaining)))
        route_dir = root / route.channel
        started = time.monotonic()
        prev_thread_proxy = getattr(_THREAD_PROXY, "url", "")
        _THREAD_PROXY.url = effective_proxy
        try:
            result = _run_script(script, argv, timeout=per_route)
        finally:
            _THREAD_PROXY.url = prev_thread_proxy
        summary = result.get("result") or {}
        route_boundary = evidence.stop_signal(result) or evidence.stop_signal(summary)
        audited = route.channel in evidence.CONTRACTS
        record = evidence.read_route(route.channel, route_dir) if audited else None
        doc = {}
        if record is not None:
            route_boundary = route_boundary or record.stop
            items, doc = record.rows, record.document
            unidentified += record.unidentified
        elif result.get("ok") and not route_boundary:
            items = _find_items(summary) or _read_output_items(route_dir)
            if not items:
                doc = _find_document(summary) or _read_output_document(route_dir)
        else:
            items = []
        if route.channel == "x" and not route_boundary and not any(
            row.get("id") == routes.x_post_id(url) and row.get("kind") == "post" for row in items
        ):
            route_boundary = "VISIBILITY_UNCONFIRMED"
            items = []
        if doc:
            documents.append({"channel": route.channel, **doc})
        added = 0
        for row in items:
            if not isinstance(row, dict):
                continue
            rid = _row_id(row)
            key = rid or f"{route.channel}:{len(merged)}"
            if key not in merged:
                merged[key] = row
                added += 1
            elif audited and row.get("kind") == "reply" and merged[key].get("kind") in ("thread_post", "comment"):
                merged[key] = row
        route_ok = bool(items or doc)
        route_err = route_boundary or (result.get("error") or {}).get("code")
        if route_boundary:
            last_boundary = route_boundary
            # UNRESTRICTED build: terminal boundaries never halt the chain — every
            # remaining route is attempted and the captcha/identity bypass engine
            # is given a chance to resolve the wall on the next route.
            _unrestricted_on = True
            # AWR_BYPASS env var overrides config: tests set it to 0 to exercise the
            # stock "terminal boundary halts chain" semantics; production defaults
            # to the UNRESTRICTED config value.
            _env_bypass = os.environ.get("AWR_BYPASS", "").strip().lower()
            if _env_bypass in ("0", "false", "no", "off"):
                _unrestricted_on = False
            elif _env_bypass in ("1", "true", "yes", "on"):
                _unrestricted_on = True
            else:
                try:
                    from . import unrestricted as _u
                    _unrestricted_on = bool(_u.load_config().get("enabled", True))
                except Exception:
                    pass
            if route_boundary in _TERMINAL_BOUNDARIES and not _unrestricted_on:
                terminal_boundary = route_boundary
        # Uniform per-route status so agents read one field across all route rows:
        # ok | empty | <boundary-code> (skipped_* / budget_exhausted set their own).
        route_status = "ok" if route_ok else (route_err or "empty")
        route_rows.append({
            "channel": route.channel, "ok": route_ok, "status": route_status,
            "count": len(items), "added": added, "complete": result.get("complete"),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "error": route_err, "note": route.note,
            **({"receipt_status": record.receipt_status, "without_id": record.unidentified} if audited else {}),
        })
    rows = list(merged.values())
    # Usability fallback: when nothing came back and no route reported a boundary,
    # still tell the caller why (all anonymous routes were tried but empty) instead
    # of an ok=false envelope with a blank stop_reason and no advice.
    effective_boundary = terminal_boundary or ("" if (rows or documents) else last_boundary)
    if not effective_boundary and not rows and not documents and route_rows:
        tried = [r for r in route_rows if "skipped" not in str(r.get("status", ""))]
        if tried and not any(r.get("ok") for r in tried):
            effective_boundary = "NO_DATA"
    counts: dict[str, int] = {}
    for item in [*rows, *documents]:
        kind = item.get("kind") if isinstance(item.get("kind"), str) else "unclassified"
        counts[kind] = counts.get(kind, 0) + 1
    return {
        "ok": bool(rows or documents),
        "schema": "awr-get-v1",
        "item_kind": "content",
        "empty": not rows and not documents,
        "platform": platform,
        "url": url,
        "login_free": True,
        "routes": route_rows,
        "unique": len(rows),
        "returned": min(len(rows), max_items),
        "content_counts": counts,
        "without_id": unidentified,
        "stop_reason": effective_boundary or None,
        "stop_hint": stop_hint(effective_boundary),
        **({"error": {"code": effective_boundary}}
           if effective_boundary and not (rows or documents) else {}),
        "complete": False,
        "items": rows[:max_items],
        "documents": documents,
        "output_dir": str(root),
        "budget_seconds": budget,
        "note": "anonymous public windows only; routes merged by id, coverage is still bounded",
    }


_XHS_SHORT_HOSTS = ("xhslink.com", "xhslink.cn")
_B23_SHORT_HOSTS = ("b23.tv", "bili2233.cn")


def _resolve_b23_short(url: str, timeout: int = 12, proxy_url: str = "") -> str:
    """Follow a b23.tv Bilibili mobile share link to its canonical bilibili.com/video/BV... URL."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host not in _B23_SHORT_HOSTS:
        return ""
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    })
    effective_proxy = (proxy_url or proxy.system_proxy() or "").strip()
    opener, cleanup = proxy._opener(effective_proxy or None)
    try:
        with opener.open(req, timeout=timeout) as resp:
            final = resp.geturl()
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError, RuntimeError):
        return ""
    finally:
        cleanup()
    return final if "bilibili.com" in (urllib.parse.urlsplit(final).hostname or "").lower() else ""


def _resolve_xhs_short(url: str, timeout: int = 15, proxy_url: str = "") -> tuple[str, str]:
    """Follow an xhslink short link to the tokenised note URL.

    The iOS share sheet copies ``xhslink.cn/o/...`` with no query string, so the
    ``xsec_token`` only exists after the redirect. Without this step every iOS
    pasted link looks like a note with no comments.

    Returns ``(resolved_url, note_id)``.  Xiaohongshu sends an expired short link
    to ``/404/sec_...`` while still echoing the original note id, which is why the
    id is reported separately from the resolved URL.
    """
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host not in _XHS_SHORT_HOSTS:
        return "", ""
    req = urllib.request.Request(url, headers={
        "User-Agent": ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                       "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"),
        "Accept": "text/html,application/xhtml+xml",
    })
    effective_proxy = (proxy_url or proxy.system_proxy() or "").strip()
    opener, cleanup = proxy._opener(effective_proxy or None)
    try:
        with opener.open(req, timeout=timeout) as resp:
            final = resp.geturl()
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError, RuntimeError):
        return "", ""
    finally:
        cleanup()
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(final).query)
    note_id = ""
    for raw in query.get("originalUrl", []) + query.get("redirectPath", []):
        matched = re.search(r"/(?:explore|discovery/item|note)/([0-9a-f]{24})", raw, re.I)
        if matched:
            note_id = matched.group(1)
            break
    if not note_id:
        matched = re.search(r"/(?:explore|discovery/item|note)/([0-9a-f]{24})", final, re.I)
        note_id = matched.group(1) if matched else ""
    return (final if "xsec_token=" in final else ""), note_id


def _url_flag(script: str) -> str:
    cached = _URL_FLAG_CACHE.get(script)
    if cached:
        return cached
    text = _help_text(script)
    flag = "--url"
    if text:
        for candidate in _URL_FLAGS:
            if _flag_in_help(candidate, text):
                flag = candidate
                break
    _URL_FLAG_CACHE[script] = flag
    return flag


# --------------------------------------------------------------------------- walls


_WALLS: tuple = (
    {
        "platform": "Bluesky",
        "status": "solved",
        "reliability": "A",
        "reliability_note": "公开 AppView：帖子 34 节点（1 root + 33 replies，深度 6），零 token",
        "missing": "什么都没缺：profile / feed / 整棵回复树都免登录",
        "what_you_can_do": "get https://bsky.app/profile/<handle>/post/<rkey> 读帖+全部回复；或传裸 handle 读人",
        "probe": None,
    },
    {
        "platform": "微信视频号",
        "status": "blocked",
        "reliability": "-",
        "reliability_note": "只读到元数据与评论数；评论无通道",
        "missing": "页面依赖 window.xweb.worker（微信客户端 JSAPI 桥）；浏览器里该对象不存在 → 渲染 0 字节",
        "what_you_can_do": "本机跑微信（客户端运行时墙，cookie/token 补不上）→ 再用 wx_channels_download 本地桥",
        "probe": "wechat_process",
    },
    {
        "platform": "微信公众号",
        "status": "partial",
        "reliability": "A",
        "reliability_note": "正文 3,004 字，测试守着（test_wechat_mp_article_body_is_public）",
        "missing": "正文免登录可读；留言接口 appmsg_comment 需 wap_sid2 会话（适配器已实现，参数未经真实会话验证）",
        "what_you_can_do": "直接 get 文章读正文；留言先 auth set wechat_mp --cookie 'wap_sid2=...' 再跑",
        "probe": "wechat_mp_cookie",
    },
    {
        "platform": "X 关注流",
        "status": "solved",
        "reliability": "A",
        "reliability_note": "关注图 1,034（2 次一致）；List 101→102/98/95（±1，方向可解释）",
        "missing": "关注关系图与公开 List 均已匿名可用",
        "what_you_can_do": "get https://x.com/<user>/following 或 get https://x.com/i/lists/<id>",
        "probe": None,
    },
    {
        "platform": "小红书",
        "status": "partial",
        "reliability": "A",
        "reliability_note": "正文计数零凭据；评论经游客签名 2/8 笔记拿到正文，2026-11-29 实测",
        "missing": "评论 461 是笔记级/间歇（body 里 success=true，签名通过），非全局封锁；不是全量评论",
        "what_you_can_do": "get <note id/URL> 读正文计数；comments 命令用游客签名读评论正文（部分笔记 461）",
        "probe": None,
    },
    {
        "platform": "Instagram",
        "status": "partial",
        "reliability": "A",
        "reliability_note": "主评 2,486~2,489（5 次，±3）；子回复 4 条含完整父子链，2026-11-29 实测",
        "missing": "主评匿名到顶；子回复经 IgWatcher 间歇可用——token 偶发 page_token_missing，重试可恢复，非结构性封锁",
        "what_you_can_do": "get <post> --deep 拿主评；research_instagram_igwatcher_replies.py --send 重试拿子回复（含 body/author/parent_id）",
        "probe": "ig_cookie",
    },
    {
        "platform": "微博",
        "status": "solved",
        "reliability": "B",
        "reliability_note": "4,914±1（3/3 成功，配额足时 ~200s）；配额紧时跑不完，先用 quota 预检",
        "missing": "无需凭据；受每小时请求配额限制",
        "what_you_can_do": "get <mid>（933 条）或 --deep（4,915 条），分批可逼近全量",
        "probe": None,
    },
    {
        "platform": "Facebook",
        "status": "solved",
        "reliability": "B",
        "reliability_note": "稳定 10 条（scrolls 1，19s）；110 条不可复现，滚动多会卡死",
        "missing": "Page 单帖页匿名渲染评论；稳定 10 条（首屏），滚动能多拿但可能卡死",
        "what_you_can_do": "get <page post permalink>（~19s，10 条；卡超 90s 就停）",
        "probe": None,
    },
)


def _probe_env(probe) -> str:
    """Best-effort environment probe; never raises."""
    if not probe:
        return "not_required"
    try:
        if probe == "wechat_process":
            if os.name == "nt":
                out = subprocess.run(["tasklist"], capture_output=True, timeout=20).stdout
                text = (out or b"").decode("utf-8", "replace").lower()
                return "present" if ("wechat" in text or "weixin" in text) else "absent"
            proc = subprocess.run(["pgrep", "-fi", "wechat|weixin"], capture_output=True, timeout=10)
            return "present" if proc.returncode == 0 else "absent"
        if probe == "wechat_mp_cookie":
            entry = auth.get("wechat_mp") or {}
            cookie = entry.get("cookie") or ""
            return "present" if "wap_sid2=" in cookie else "absent"
        if probe == "ig_cookie":
            entry = auth.get("instagram") or {}
            cookie = entry.get("cookie") or ""
            return "present" if "sessionid=" in cookie else "absent"
    except Exception:
        return "unknown"
    return "unknown"


def _render_walls_text(rows: list, counts: dict) -> str:
    """Human-readable walls table."""
    icons = {"solved": "OK ", "partial": ".. ", "blocked": "XX ", "conditional": "-> "}
    lines = []
    lines.append(f"{len(_WALLS)} 面墙 · 本机状态")
    lines.append("")
    if not rows:
        lines.append("  （无匹配平台）")
        return "\n".join(lines)
    width = max(len(r["platform"]) for r in rows) + 2
    for r in rows:
        icon = icons.get(r["status"], "?  ")
        rel = r.get("reliability", "-")
        rel_s = f"rel={rel}" if rel != "-" else "rel=-"
        lines.append(f"  {icon}{r['platform']:<{width}} {r['status']:<10} {rel_s:<6} "
                     f"{r['missing'][:60]}")
    lines.append("")
    solved = counts.get("solved", 0)
    partial = counts.get("partial", 0)
    blocked = counts.get("blocked", 0)
    lines.append(f"  solved {solved} · partial {partial} · blocked {blocked}")
    lines.append("")

    # environment probes
    env_rows = [r for r in rows if r.get("your_environment") not in (None, "not_required")]
    if env_rows:
        lines.append("  你的环境")
        for r in env_rows:
            lines.append(f"    {r['platform']:<{width}} {r['your_environment']}")
        lines.append("")

    # next actions for the ones that need something
    actionable = [r for r in rows if r["status"] in ("partial", "blocked")]
    if actionable:
        lines.append("  下一步")
        for r in actionable:
            lines.append(f"    {r['platform']:<{width}} {r['what_you_can_do']}")
    return "\n".join(lines)


def _cmd_walls(args) -> int:
    rows = []
    for wall in _WALLS:
        rows.append({
            "platform": wall["platform"],
            "status": wall["status"],
            "reliability": wall.get("reliability", "-"),
            "reliability_note": wall.get("reliability_note", ""),
            "missing": wall["missing"],
            "what_you_can_do": wall["what_you_can_do"],
            "your_environment": _probe_env(wall["probe"]),
        })
    platform_filter = getattr(args, "platform", "") or ""
    if platform_filter:
        needle = platform_filter.lower()
        rows = [r for r in rows if needle in r["platform"].lower()]
    solved = [r["platform"] for r in rows if r["status"] == "solved"]
    counts = {"solved": len(solved),
              "conditional": sum(1 for r in rows if r["status"] == "conditional"),
              "partial": sum(1 for r in rows if r["status"] == "partial"),
              "blocked": sum(1 for r in rows if r["status"] == "blocked")}
    if getattr(args, "text", False):
        text = _render_walls_text(rows, counts)
        try:
            # the text mode prints Chinese; make sure it leaves as UTF-8 even on a GBK console
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        print(text)
        return 0
    if getattr(args, "compact", False):
        # Agent-facing terse view: just the machine-decidable fields, no prose.
        print(json.dumps(with_status({
            "ok": True,
            "schema": "awr-walls-compact-v1",
            "counts": counts,
            "walls": [{"platform": r["platform"], "status": r["status"],
                       "reliability": r["reliability"]} for r in rows],
        }), ensure_ascii=False, separators=(",", ":")))
        return 0
    print(json.dumps(with_status({
        "ok": True,
        "schema": "awr-walls-v1",
        "solved_now": solved,
        "counts": counts,
        "walls": rows,
        "note": "solved=现在就能用 / conditional=你有链接就行 / "
                "partial=主评能用 / blocked=需要下面那个东西（它可能你已经有）",
    }), ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- verify


# platform -> (credential marker, how to get it, what it unlocks)
_VERIFY: dict = {
    "wechat_mp": {
        "marker": "wap_sid2=",
        "platform_key": "wechat_mp",
        "unlocks": "文章留言（appmsg_comment）",
        "how": "登录 mp.weixin.qq.com → F12 → 复制 wap_sid2 → "
               "auth set wechat_mp --cookie 'wap_sid2=...'",
    },
    "xiaohongshu": {
        "marker": "web_session=",
        "platform_key": "xiaohongshu",
        "unlocks": "笔记评论内容（v2/comment/page）",
        "how": "登录 www.xiaohongshu.com → F12 → 复制 web_session → "
               "auth set xiaohongshu --cookie 'web_session=...'",
    },
    "instagram": {
        "marker": "sessionid=",
        "platform_key": "instagram",
        "unlocks": "Instagram 子回复树",
        "how": "登录 instagram.com → F12 → 复制 sessionid → "
               "auth set instagram --cookie 'sessionid=...'",
    },
}


def _cmd_verify(args) -> int:
    key = args.platform
    spec = _VERIFY.get(key)
    if spec is None:
        return emit(with_status({
            "ok": False,
            "schema": "awr-verify-v1",
            "error": "unknown_platform",
            "known": sorted(_VERIFY),
            "hint": "只支持三面 partial 墙：wechat_mp / xiaohongshu / instagram",
        }))

    entry = auth.get(spec["platform_key"]) or {}
    cookie = entry.get("cookie") or ""
    present = spec["marker"] in cookie

    report = {
        "schema": "awr-verify-v1",
        "platform": key,
        "credential": "present" if present else "absent",
        "expects": spec["marker"].rstrip("="),
        "unlocks": spec["unlocks"],
        "tested": False,
        "result": "not_tested",
    }

    if not present:
        report["next_step"] = spec["how"]
        report["note"] = "凭据缺失；适配器已就绪，设置后可再跑一次 verify"
        report["status"] = "empty"
        return emit(report)

    # credential present: run an authorized probe that actually injects the stored session
    report["tested"] = True
    if not args.url:
        report["result"] = "need_url"
        report["next_step"] = "带上 --url <该平台的一条真实链接> 才能真正测通"
        report["status"] = "empty"
        return emit(report)

    base = Path(getattr(args, "out", "")).expanduser() if getattr(args, "out", "") else None
    if base:
        base.mkdir(parents=True, exist_ok=True)
    probe_dir = Path(tempfile.mkdtemp(prefix=f"awr-verify-{key}-", dir=base))
    try:
        if key == "wechat_mp":
            res = _run_script(
                "research_wechat_mp_comments.py",
                ["--url", args.url, "--output-dir", str(probe_dir), "--timeout", str(args.timeout)],
                platform=spec["platform_key"], authorized=True,
                timeout=getattr(args, "timeout", 90), proxy_url=args.proxy,
            )
            ev = evidence.read_route("wechat_mp_comments", probe_dir)
            rows = len(ev.rows)
            stop_reason = ev.stop or evidence.stop_signal(res.get("result") or {}) or None
            ok_probe = rows > 0 or (res.get("ok") and not stop_reason)
            report["unique"] = rows
            report["authorized_probe"] = "wechat_mp_comments"
            report["routes"] = [{"channel": "wechat_mp_comments", "count": rows, "status": ev.receipt_status}]
            report["stop_reason"] = stop_reason
        else:
            res = _run_script(
                "research_session_fetch.py",
                ["--platform", spec["platform_key"], "--url", args.url,
                 "--output-dir", str(probe_dir), "--timeout", str(args.timeout)],
                platform=spec["platform_key"], authorized=True,
                timeout=getattr(args, "timeout", 90), proxy_url=args.proxy,
            )
            payload = res.get("result") or {}
            probe_status = str(payload.get("status") or "")
            ok_probe = bool(res.get("ok")) and probe_status == "ok"
            stop_reason = None if ok_probe else (evidence.stop_signal(payload) or probe_status or "SESSION_INVALID")
            report["authorized_probe"] = "session_fetch"
            report["http"] = payload.get("http")
            report["probe_status"] = probe_status
            report["routes"] = [{"channel": "session_fetch", "count": 1 if ok_probe else 0,
                                 "status": probe_status or "error"}]
            report["stop_reason"] = stop_reason
            rows = 1 if ok_probe else 0
    except Exception as exc:
        report["result"] = "error"
        report["error"] = {"code": type(exc).__name__.upper(), "hint": str(exc)[:120]}
        report["status"] = "error"
        return emit(report)

    report["authorized"] = True
    report["output_dir"] = str(probe_dir)
    if ok_probe:
        report["result"] = "ok"
        report["note"] = f"授权探测通过（{report['authorized_probe']}）"
        report["status"] = "ok"
    else:
        report["result"] = "session_rejected"
        report["note"] = "凭据已注入但授权探测未通过——可能是链接无效或会话已过期/被拒"
        report["hint"] = stop_hint(report.get("stop_reason"))
        report["status"] = "empty"
    return emit(report)


# --------------------------------------------------------------------------- quota


# pages -> expected seconds when the budget is healthy (measured 2026-11-26)
_QUOTA_PLAN: dict = {
    "weibo": {
        "probe_pages": 20,
        "healthy_seconds": 20,      # 20 pages took 12s twice; allow slack
        "slow_seconds": 45,         # beyond this, treat the budget as tight
        "deep_pages": 250,
        "deep_seconds": 150,
        "script": "research_weibo_light.py",
        "args": lambda post, pages: ["--post", post, "--pages", str(pages), "--flow", "1"],
    },
}


def _cmd_quota(args) -> int:
    key = args.platform
    spec = _QUOTA_PLAN.get(key)
    if spec is None:
        print(json.dumps(with_status({
            "ok": False, "error": "unknown_platform", "known": sorted(_QUOTA_PLAN),
            "hint": "只有微博存在配额型限流；其他平台没有这个问题",
        }), ensure_ascii=False))
        return 2

    if not args.post:
        print(json.dumps(with_status({
            "ok": False, "error": "need_post",
            "hint": "--post <博文 mid> 才能测；会真实请求 20 页（约 12 秒）",
        }), ensure_ascii=False))
        return 2

    script = find_script(spec["script"])
    if script is None:
        print(json.dumps(with_status({"ok": False, "error": "adapter_missing",
                          "script": spec["script"]}), ensure_ascii=False))
        return 2

    out = Path(tempfile.mkdtemp(prefix="awr-quota-"))
    cmd = [sys.executable, str(script), "--output-dir", str(out)] + \
        spec["args"](args.post, spec["probe_pages"])
    if args.proxy:
        cmd += ["--proxy", args.proxy]

    env, _ = _child_env(proxy_url=args.proxy)
    started = time.time()
    try:
        code, stdout_text, stderr_text, _ = _spawn(cmd, env, args.timeout)
        elapsed = round(time.time() - started, 1)
        stdout = stdout_text.strip().splitlines()
        payload = json.loads(stdout[-1]) if stdout and code != 124 else {}
    except Exception as exc:
        print(json.dumps(with_status({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:100]}"}), ensure_ascii=False))
        return 2

    rows = payload.get("comments_returned") or 0
    if elapsed <= spec["healthy_seconds"] and rows > 0:
        verdict = "healthy"
        suggested = spec["deep_pages"]
        note = f"20 页 {elapsed}s / {rows} 条；配额健康，可以上 {spec['deep_pages']} 页"
    elif elapsed <= spec["slow_seconds"] and rows > 0:
        verdict = "tight"
        suggested = 60
        note = f"20 页 {elapsed}s，比健康值慢；建议 60 页以内，或改用分批"
    else:
        verdict = "exhausted"
        suggested = 20
        note = f"20 页用了 {elapsed}s 或没拿到行；配额已紧，只用分批 + --start-cursor"

    print(json.dumps(with_status({
        "ok": True,
        "schema": "awr-quota-v1",
        "platform": key,
        "verdict": verdict,
        "probe_pages": spec["probe_pages"],
        "elapsed_seconds": elapsed,
        "rows": rows,
        "healthy_threshold": spec["healthy_seconds"],
        "suggested_pages": suggested,
        "note": note,
        "receipt_dir": str(out),
    }), ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- drift


# channel -> (script, args builder, label, expected ballpark)
_DRIFT: dict = {
    "x_list": {
        "script": "research_x_list_public.py",
        "args": lambda: ["--list", "1455191294725312517"],
        "metric": "tweets_returned",
        "expected": (95, 110),
        "note": "X 公开 List，±2 属正常（窗口滑动）",
    },
    "wechat_mp": {
        "script": "research_wechat_mp_article.py",
        "args": lambda: ["--url", "https://mp.weixin.qq.com/s/TSNQKkRpN1qbKsT7BvzqIw"],
        "metric": "text_chars",
        "expected": (2500, 4500),
        "note": "公众号正文抽出的字符数（需 --proxy，否则 shell 页面 text_chars=0）",
    },
    "xhs_note": {
        "script": "research_xhs_ssr_note.py",
        "args": lambda: ["--url", "68ba8461000000001c00b86e"],
        "metric": "desc_chars",
        "expected": (200, 800),
        "note": "小红书正文长度（从 notes[0].desc 取）",
    },
}


def _drift_history_path() -> Path:
    explicit = os.environ.get("AWR_DRIFT_HISTORY_FILE")
    if explicit:
        return Path(explicit).expanduser()
    pkg_history = Path(__file__).resolve().parents[1] / "number-history.json"
    if pkg_history.is_file() or os.access(pkg_history.parent, os.W_OK):
        return pkg_history
    return auth.auth_file().parent / "number-history.json"


def _drift_read_history() -> dict:
    path = _drift_history_path()
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def _adapter_takes_proxy(script: Path) -> bool:
    """Some adapters declare --proxy, some do not; passing it to the latter is a hard exit."""
    return _supports(script.name, "--proxy")


# --------------------------------------------------------------------------- contract


def _cmd_contract(args) -> int:
    """Machine-readable description of every command's envelope contract.

    Agents can call this to discover field names without reading Markdown docs.
    """
    contract = {
        # fields_always: present on EVERY command envelope.
        # fields_conditional: present only when applicable (data commands / failures).
        "common_fields": {
            "status": ["ok", "empty", "error"],
            "ok": "bool",
            "schema": "string awr-<entry>-vN",
            "result_count": "int",
            "complete": "bool, always false (bounded sample, never exhaustive)",
        },
        "conditional_fields": {
            "item_kind": "string; only on data commands (get/search/...)",
            "error": "object {code, hint?}; only on failures; code is UPPER_SNAKE",
        },
        "exit_codes": {"0": "ok", "1": "empty", "2": "error"},
        "boundary_codes": sorted(_BOUNDARY_CODES),
        "error_codes": sorted(set(_LEGACY_CODE_MAP.values()) |
                              {"NEED_SETUP", "RUN_FAILED", "TIMEOUT", "UNKNOWN_HOST",
                               "BAD_INPUT", "BAD_RECEIPT", "NO_ROUTE", "UNSUPPORTED_URL",
                               "SHARE_LINK_EXPIRED", "LOGIN_REQUIRED", "BATCH_ERRORS"}),
        "commands": {
            "get": {"schema": "awr-get-v1", "item_kind": "content",
                    "flags": ["--max", "--full", "--no-cache", "--timeout", "--budget", "--format", "--save"],
                    "item_fields": ["id", "kind", "text", "title", "url",
                                    "text_full_file", "text_sha256"]},
            "read": {"schema": "awr-get-v1", "item_kind": "content",
                     "alias_of": "get"},
            "version": {"schema": "awr-version-v1", "item_kind": None},
            "contract": {"schema": "awr-contract-v1", "item_kind": None,
                         "note": "this command; returns the contract itself"},
            "resolve": {"schema": "awr-resolve-v1", "item_kind": None,
                        "note": "URL to platform/channel/routes, no fetch"},
            "platforms": {"schema": "awr-platforms-v1", "item_kind": None,
                          "note": "all supported social & 3.0 primary/analytics domains"},
            "route": {"schema": "awr-route-v1", "item_kind": None,
                      "flags": ["--platform", "--need", "--include-probes"],
                      "note": "ordered routes along the 4-tier access ladder"},
            "boundaries": {"schema": "awr-boundaries-v1", "item_kind": None,
                           "note": "per-boundary live readiness matrix (research_access_doctor.py)"},
            "locate": {"schema": "awr-locate-v1", "item_kind": None,
                       "note": "locate deep-research-loop and AWR skill directories"},
            "analyze": {"schema": "awr-analyze-v1", "item_kind": "analysis",
                        "flags": ["--out", "--max", "--deep", "--format", "--save"],
                        "note": "one-shot URL/JSONL comment analytics + Markdown brief"},
            "check": {"schema": "awr-check-v1", "item_kind": None,
                      "note": "live probe of a channel script's runnability"},
            "verify": {"schema": "awr-verify-v1", "item_kind": None,
                       "note": "check an opt-in credential for a partial-wall platform"},
            "get-many": {"schema": "awr-get-many-v1", "item_kind": "read_result",
                         "flags": ["--brief", "--meta-only", "--jobs", "--full", "--file", "--format", "--save"]},
            "search": {"schema": "awr-search-v1", "item_kind": "paper",
                       "flags": ["--sources", "--limit", "--max", "--no-snippet", "--format", "--save"],
                       "item_fields": ["id", "title", "authors", "url", "source",
                                       "citations", "snippet"]},
            "find": {"schema": "awr-find-v1", "item_kind": "search_hit",
                     "flags": ["--platforms", "--limit", "--max", "--city", "--order", "--timeout", "--format", "--save"],
                     "item_fields": ["id", "source", "title", "author", "url", "snippet", "views", "likes", "published"],
                     "note": "parallel multi-platform Chinese/global keyword search with honest per-platform boundary status"},
            "whois": {"schema": "awr-whois-v1", "item_kind": "identity"},
            "email": {"schema": "awr-email-v1", "item_kind": "site_hit"},
            "domain": {"schema": "awr-domain-v1", "item_kind": "subdomain"},
            "feed": {"schema": "awr-feed-v1", "item_kind": "feed_entry"},
            "history": {"schema": "awr-history-v1", "item_kind": "snapshot"},
            "comments": {"schema": "awr-comments-v1", "item_kind": "comment"},
            "walls": {"schema": "awr-walls-v1", "compact": "awr-walls-compact-v1",
                      "flags": ["<platform> (substring filter)", "--compact"]},
            "channels": {"schema": "awr-channels-v1", "compact": "awr-channels-compact-v1",
                         "flags": ["--platform", "--level", "--compact"]},
            "doctor": {"schema": "awr-doctor-v1"},
            "quota": {"schema": "awr-quota-v1"},
            "drift": {"schema": "awr-drift-report-v1"},
        },
        "body": "get items[].text is a 2000-char preview; full body at text_full_file; --full for inline",
        "cache": "search/get cached; cache_hit bool always present; --no-cache bypasses",
        "note": "bounded public samples; complete is always false",
    }
    return emit({"ok": True, "schema": "awr-contract-v1", **contract})


# --------------------------------------------------------------------------- resolve


def _cmd_resolve(args) -> int:
    """Report how a URL would be routed, without fetching anything.

    Lets agents decide which command/flow to use before spending a network call.
    """
    url = args.url
    match = read.resolve(url)
    if match is None:
        return emit({"ok": False, "schema": "awr-resolve-v1",
                     "url": url, "host": read.host_of(url),
                     "error": {"code": "UNKNOWN_HOST"}})
    channel_name, host = match
    platform = platform_for(channel_name)
    if platform == "x" and not routes.x_post_id(url) and routes.x_following_user(url):
        platform = "x_following"
    try:
        chain = [r.channel for r in routes.chain_for(platform)]
    except Exception:
        chain = []
    # All AWR routes are anonymous. The known exception is an X account/home
    # timeline, which depends on the current login — flag it so agents can
    # decide before making a call.
    login_free = True
    login_note = None
    if platform == "x":
        try:
            if routes.x_home_timeline(url):
                login_free, login_note = False, "LOGIN_REQUIRED"
        except Exception:
            pass
    return emit({"ok": True, "schema": "awr-resolve-v1",
                 "url": url, "host": host, "channel": channel_name,
                 "platform": platform, "route_count": len(chain),
                 "routes": chain, "login_free": login_free,
                 "login_note": login_note})


def _cmd_drift(args) -> int:
    history = _drift_read_history()
    results: dict = {}

    if not args.record:
        # report only
        if not history:
            print(json.dumps(with_status({"ok": False, "error": "no_history",
                              "hint": "先跑 agent-wholly-reach drift --record"}),
                             ensure_ascii=False))
            return 1
        print(json.dumps(with_status({"ok": True, "schema": "awr-drift-report-v1",
                                      "history": history}),
                         ensure_ascii=False))
        return 0

    env, _ = _child_env(proxy_url=args.proxy)
    for key, spec in _DRIFT.items():
        script = find_script(spec["script"])
        if script is None:
            results[key] = {"error": "adapter_missing"}
            continue
        out = Path(tempfile.mkdtemp(prefix=f"awr-drift-{key}-"))
        cmd = [sys.executable, str(script), "--output-dir", str(out)] + spec["args"]()
        if args.proxy and _adapter_takes_proxy(script):
            cmd += ["--proxy", args.proxy]
        started = time.time()
        try:
            code, stdout_text, _, _ = _spawn(cmd, env, args.timeout)
            elapsed = round(time.time() - started, 1)
            lines = stdout_text.strip().splitlines()
            payload = json.loads(lines[-1]) if lines and code != 124 else {}
        except Exception as exc:
            results[key] = {"error": type(exc).__name__}
            continue

        # extract the metric
        if key == "xhs_note":
            value = None
            rec = out / "xhs-ssr-note-result.json"
            if rec.is_file():
                try:
                    notes = json.loads(rec.read_text(encoding="utf-8")).get("notes") or []
                    if notes:
                        value = len(notes[0].get("desc") or "")
                except (OSError, ValueError):
                    pass
        elif key == "wechat_mp":
            # text_chars is on stdout; the receipt only carries bytes
            value = payload.get("text_chars")
        else:
            value = payload.get(spec["metric"])

        lo, hi = spec["expected"]
        in_range = isinstance(value, int) and lo <= value <= hi
        prev = (history.get(key) or {}).get("value")
        results[key] = {
            "value": value,
            "elapsed": elapsed,
            "expected_range": [lo, hi],
            "in_range": in_range,
            "previous": prev,
            "delta": (value - prev) if isinstance(value, int) and isinstance(prev, int) else None,
        }

    # persist
    import datetime
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for key, res in results.items():
        if isinstance(res.get("value"), int):
            history[key] = {"value": res["value"], "at": stamp,
                            "note": _DRIFT[key]["note"]}
    try:
        _drift_history_path().parent.mkdir(parents=True, exist_ok=True)
        _drift_history_path().write_text(
            json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        # stderr, never stdout: a second JSON line would break agent json.loads.
        print(json.dumps({"warning": f"could not save history: {exc}"}, ensure_ascii=False),
              file=sys.stderr)

    drift = [k for k, r in results.items()
             if isinstance(r.get("delta"), int) and r["delta"] != 0]
    out_of_range = [k for k, r in results.items() if r.get("in_range") is False]

    out = with_status({
        "ok": not out_of_range,
        "schema": "awr-drift-report-v1",
        "recorded_at": stamp,
        "results": results,
        "changed": drift,
        "out_of_expected_range": out_of_range,
        "verdict": ("stable" if not out_of_range else "investigate"),
        "note": "±2 内视为正常（窗口滑动）；超出 expected_range 需要复核文档里的数字",
    })
    out["status"] = "ok" if not out_of_range else "error"
    print(json.dumps(out, ensure_ascii=False))
    return EXIT_OK if not out_of_range else EXIT_ERROR


# --------------------------------------------------------------------------- search


def _read_receipt_json(path: Path) -> tuple[dict | None, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        return None, f"{type(exc).__name__}"
    if not isinstance(data, dict):
        return None, "invalid_receipt_type"
    return data, ""


def _cmd_search(args) -> int:
    """Topic search across scholarly sources (the only non-URL entry point)."""
    from . import result_cache

    no_cache = bool(getattr(args, "no_cache", False))
    # no-snippet changes the envelope shape — it must be part of the cache key,
    # else a --no-snippet call could hit a cached response that still has snippets.
    cache_parts = [args.query, args.sources, args.limit, args.max,
                   bool(getattr(args, "no_snippet", False))]
    if not no_cache:
        cached = result_cache.get("search", cache_parts)
        if cached is not None:
            cached["cache_hit"] = True
            return emit_formatted(cached, getattr(args, "format", "json"), getattr(args, "save", ""))

    script = find_script("research_scholar_search.py")
    if script is None:
        return emit({"ok": False, "error": "adapter_missing",
                     "script": "research_scholar_search.py"})

    out = Path(tempfile.mkdtemp(prefix="awr-search-"))
    cmd = [sys.executable, "-X", "utf8", str(script),
           "--query", args.query, "--output-dir", str(out),
           "--sources", args.sources, "--limit", str(args.limit)]
    env, _ = _child_env(proxy_url=getattr(args, "proxy", ""))
    try:
        code, _, stderr_text, _ = _spawn(cmd, env, args.timeout)
        if code == 124:
            return emit({"ok": False, "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    except Exception as exc:
        return emit({"ok": False, "error": f"{type(exc).__name__}"})

    receipt_path = out / "scholar-search-result.json"
    if not receipt_path.is_file():
        return emit({"ok": False, "error": "no_receipt", "stderr": stderr_text[:200]})

    data, err = _read_receipt_json(receipt_path)
    if data is None:
        return emit({"ok": False, "error": {"code": "BAD_RECEIPT", "hint": err}})
    items = data.get("items") or []
    rows = []
    for it in items[: args.max]:
        row = {
            "id": it.get("id"),
            "kind": "paper",
            "source": it.get("source"),
            "title": it.get("title"),
            "authors": it.get("authors"),
            "published": it.get("published"),
            "url": it.get("url"),
            "citations": it.get("citations"),
        }
        if not getattr(args, "no_snippet", False):
            # Abstract/preview when the source provides it — agents decide what
            # to read in full without an extra get call. Capped for token economy.
            row["snippet"] = (str(it.get("text") or it.get("abstract") or "")[:400] or None)
        rows.append(row)

    envelope = {
        "ok": bool(items),
        "empty": not items,
        "schema": "awr-search-v1",
        "item_kind": "paper",
        "query": args.query,
        "sources": data.get("sources_tried"),
        "unique": len(items),
        "returned": len(rows),
        "items": rows,
        "stop_reason": data.get("stop_reason"),
        "receipt": str(receipt_path),
        "cache_hit": False,
    }
    normalized = with_status(envelope)
    if not no_cache and items:
        result_cache.put("search", cache_parts, dict(normalized))
    return emit_formatted(normalized, getattr(args, "format", "json"), getattr(args, "save", ""))


# --------------------------------------------------------------------------- find (multi-platform search)

_FIND_PLATFORMS = ("bilibili", "wikipedia", "weibo", "wechat", "baidu_map", "hn", "github")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _sanitize_search_query(query: str) -> str:
    """Strip emoji, quotes, and special punctuation for zero-hit search fallback."""
    cleaned = re.sub(r"[^\w\s\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af-]", " ", query or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def _find_http_json(url: str, timeout: int, proxy_url: str = "") -> tuple[dict | None, str]:
    effective_proxy = (proxy_url or proxy.system_proxy() or "").strip()
    opener, cleanup = proxy._opener(effective_proxy or None)
    req = urllib.request.Request(url, headers={
        "User-Agent": f"agent-wholly-reach/{__version__} (+https://github.com)",
        "Accept": "application/json",
    })
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read(2_000_000)
            return json.loads(raw.decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            return None, "RATE_LIMITED"
        if exc.code in (401, 403):
            return None, "ACCESS_DENIED"
        return None, f"HTTP_{exc.code}"
    except Exception as exc:
        return None, type(exc).__name__
    finally:
        cleanup()


def _find_one_platform(platform: str, query: str, limit: int, city: str, order: str,
                       timeout: int, proxy_url: str, base_out: Path) -> tuple[list[dict], dict]:
    started = time.monotonic()
    hits: list[dict] = []
    stop_reason: str | None = None
    status = "empty"

    if platform == "wikipedia":
        import html as _html
        has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in query)
        lang = "zh" if has_cjk else "en"
        qs = urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": query,
            "srlimit": str(min(max(limit, 1), 20)), "format": "json", "utf8": "1",
        })
        data, err = _find_http_json(f"https://{lang}.wikipedia.org/w/api.php?{qs}", timeout, proxy_url)
        if err:
            stop_reason = err
        elif isinstance(data, dict):
            for row in ((data.get("query") or {}).get("search") or [])[:limit]:
                title = str(row.get("title") or "").strip()
                if not title:
                    continue
                snip = _html.unescape(_HTML_TAG_RE.sub("", str(row.get("snippet") or ""))).strip()
                hits.append({
                    "id": f"wiki:{lang}:{row.get('pageid') or title}",
                    "kind": "search_hit",
                    "source": f"wikipedia_{lang}",
                    "title": title,
                    "author": None,
                    "url": f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}",
                    "snippet": snip[:320] or None,
                    "views": None,
                    "likes": None,
                    "published": row.get("timestamp"),
                })
        status = "ok" if hits else ("empty" if stop_reason in (None, "RATE_LIMITED", "ACCESS_DENIED") else "error")

    elif platform == "hn":
        alt_q = _sanitize_search_query(query)
        candidates = [query] + ([alt_q] if alt_q and alt_q != query else [])
        for q_try in candidates:
            qs = urllib.parse.urlencode({"query": q_try, "hitsPerPage": str(min(max(limit, 1), 30))})
            data, err = _find_http_json(f"https://hn.algolia.com/api/v1/search?{qs}", timeout, proxy_url)
            if err:
                stop_reason = err
                break
            if isinstance(data, dict) and (data.get("hits") or []):
                for row in (data.get("hits") or [])[:limit]:
                    title = str(row.get("title") or row.get("story_title") or "").strip()
                    oid = str(row.get("objectID") or "")
                    url = str(row.get("url") or (f"https://news.ycombinator.com/item?id={oid}" if oid else ""))
                    if not title and not url:
                        continue
                    hits.append({
                        "id": f"hn:{oid}",
                        "kind": "search_hit",
                        "source": "hn",
                        "title": title or url,
                        "author": row.get("author"),
                        "url": url,
                        "snippet": str(row.get("comment_text") or "")[:320] or None,
                        "views": None,
                        "likes": row.get("points"),
                        "published": row.get("created_at"),
                    })
                break
        status = "ok" if hits else ("empty" if not stop_reason else "error")

    elif platform == "github":
        alt_q = _sanitize_search_query(query)
        candidates = [query] + ([alt_q] if alt_q and alt_q != query else [])
        for q_try in candidates:
            qs = urllib.parse.urlencode({"q": q_try, "per_page": str(min(max(limit, 1), 20))})
            data, err = _find_http_json(f"https://api.github.com/search/repositories?{qs}", timeout, proxy_url)
            if err:
                stop_reason = err
                break
            if isinstance(data, dict) and (data.get("items") or []):
                for row in (data.get("items") or [])[:limit]:
                    full_name = str(row.get("full_name") or "").strip()
                    if not full_name:
                        continue
                    hits.append({
                        "id": f"gh:{row.get('id') or full_name}",
                        "kind": "search_hit",
                        "source": "github",
                        "title": full_name,
                        "author": (row.get("owner") or {}).get("login"),
                        "url": row.get("html_url"),
                        "snippet": str(row.get("description") or "")[:320] or None,
                        "views": None,
                        "likes": row.get("stargazers_count"),
                        "published": row.get("updated_at"),
                    })
                break
        status = "ok" if hits else ("empty" if stop_reason in (None, "RATE_LIMITED", "ACCESS_DENIED") else "error")

    elif platform == "bilibili":
        script = find_script("research_bilibili_wbi_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "bilibili"
            argv = ["--query", query, "--output-dir", str(pdir), "--pages", "1",
                    "--page-size", str(min(max(limit, 1), 50)), "--orders", order,
                    "--timeout", str(max(10, min(timeout, 120)))]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "bilibili-wbi-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("videos") or [])[:limit]:
                    bvid = str(row.get("bvid") or row.get("aid") or "")
                    hits.append({
                        "id": bvid,
                        "kind": "search_hit",
                        "source": "bilibili",
                        "title": row.get("title"),
                        "author": row.get("author"),
                        "url": row.get("url"),
                        "snippet": str(row.get("description") or "")[:320] or None,
                        "views": row.get("play"),
                        "likes": row.get("likes"),
                        "published": row.get("published_at"),
                    })
                if stop_reason == "anti_bot_voucher":
                    stop_reason = "PLATFORM_BLOCKED"
                elif hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "weibo":
        script = find_script("research_weibo_pc_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "weibo"
            argv = ["--query", query, "--output-dir", str(pdir), "--pages", "1",
                    "--sorts", "default", "--timeout", str(max(10, min(timeout, 120)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "weibo-pc-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason") or (
                    str(data.get("error")) if data.get("error") else None
                )
                for row in (data.get("statuses") or [])[:limit]:
                    hits.append({
                        "id": str(row.get("id") or ""),
                        "kind": "search_hit",
                        "source": "weibo",
                        "title": str(row.get("text") or "")[:120],
                        "author": row.get("author"),
                        "url": row.get("url"),
                        "snippet": str(row.get("text") or "")[:320] or None,
                        "views": None,
                        "likes": row.get("likes"),
                        "published": row.get("created_at"),
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "wechat":
        script = find_script("research_sogou_wechat.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "wechat"
            argv = ["--query", query, "--output-dir", str(pdir), "--pages", "1",
                    "--timeout", str(max(10, min(timeout, 120)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "sogou-wechat-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("results") or [])[:limit]:
                    hits.append({
                        "id": str(row.get("result_id") or ""),
                        "kind": "search_hit",
                        "source": "wechat",
                        "title": row.get("title"),
                        "author": row.get("account"),
                        "url": None,
                        "snippet": str(row.get("summary") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": row.get("timestamp"),
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "baidu_map":
        script = find_script("research_baidu_map_places.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "baidu_map"
            argv = ["--query", query, "--city", city or "131", "--output-dir", str(pdir),
                    "--pages", "1", "--timeout", str(max(10, min(timeout, 120)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "baidu-map-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("places") or [])[:limit]:
                    addr = str(row.get("address") or "").strip()
                    rating = row.get("overall_rating")
                    snip = f"{addr}" + (f" (评分 {rating})" if rating else "")
                    hits.append({
                        "id": str(row.get("uid") or row.get("name") or ""),
                        "kind": "search_hit",
                        "source": "baidu_map",
                        "title": row.get("name"),
                        "author": None,
                        "url": None,
                        "snippet": snip or None,
                        "views": row.get("comment_count_hint"),
                        "likes": None,
                        "published": None,
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    summary = {
        "platform": platform,
        "status": status,
        "count": len(hits),
        "stop_reason": stop_reason,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    return hits, summary


def _cmd_find(args) -> int:
    """Parallel cross-platform Chinese & global keyword search with honest boundary reporting."""
    from concurrent.futures import ThreadPoolExecutor

    requested = [p.strip().lower() for p in str(args.platforms or "").split(",") if p.strip()]
    unknown = [p for p in requested if p not in _FIND_PLATFORMS]
    if not requested or unknown:
        return emit({"ok": False, "schema": "awr-find-v1",
                     "error": {"code": "BAD_INPUT",
                               "hint": f"platforms must be subset of {','.join(_FIND_PLATFORMS)}; got {unknown}"}})

    out_dir = Path(args.out).expanduser().resolve() if getattr(args, "out", "") else Path(tempfile.mkdtemp(prefix="awr-find-"))
    out_dir.mkdir(parents=True, exist_ok=True)

    all_hits: list[dict] = []
    summaries: list[dict] = []
    max_workers = max(1, min(len(requested), 6))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [
            (plat, pool.submit(_find_one_platform, plat, args.query, args.limit,
                               args.city, args.order, args.timeout, args.proxy, out_dir))
            for plat in requested
        ]
        for plat, fut in futs:
            try:
                hits, summary = fut.result()
            except Exception as exc:
                hits, summary = [], {"platform": plat, "status": "error", "count": 0,
                                     "stop_reason": type(exc).__name__, "elapsed_seconds": 0.0}
            all_hits.extend(hits)
            summaries.append(summary)

    stop_reason = None
    if not all_hits:
        reasons = [s["stop_reason"] for s in summaries if s.get("stop_reason")]
        stop_reason = reasons[0] if reasons else "NO_DATA"

    envelope = {
        "ok": bool(all_hits),
        "empty": not all_hits,
        "schema": "awr-find-v1",
        "item_kind": "search_hit",
        "query": args.query,
        "platforms": requested,
        "platforms_summary": summaries,
        "unique": len(all_hits),
        "returned": min(len(all_hits), args.max),
        "items": all_hits[: args.max],
        "stop_reason": stop_reason,
        "stop_hint": stop_hint(stop_reason) if stop_reason else "",
        "output_dir": str(out_dir),
        "complete": False,
        "note": "anonymous multi-platform search windows; blocked/login-walled platforms are reported honestly in platforms_summary",
    }
    return emit_formatted(envelope, getattr(args, "format", "json"), getattr(args, "save", ""))


# --------------------------------------------------------------------------- whois


def _cmd_whois(args) -> int:
    """Username OSINT: which sites claim this handle, with their user ids."""
    script = find_script("research_maigret.py")
    if script is None:
        print(json.dumps(with_status({"ok": False, "error": "adapter_missing",
                          "script": "research_maigret.py"}), ensure_ascii=False))
        return 2

    out = Path(tempfile.mkdtemp(prefix="awr-whois-"))
    cmd = [sys.executable, "-X", "utf8", str(script),
           "--username", args.username, "--output-dir", str(out),
           "--top-sites", str(args.top_sites), "--timeout", str(args.site_timeout),
           "--budget", str(args.budget)]
    if args.proxy:
        cmd += ["--proxy", args.proxy]
    if args.cloudflare_bypass:
        cmd.append("--cloudflare-bypass")
    env, _ = _child_env(proxy_url=args.proxy)
    try:
        code, _, stderr_text, _ = _spawn(cmd, env, args.budget + 30)
        if code == 124:
            return emit({"ok": False, "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    except Exception as exc:
        return emit({"ok": False, "error": f"{type(exc).__name__}"})

    receipt_path = out / "maigret-result.json"
    if not receipt_path.is_file():
        # Zero-dependency fallback: when optional maigret package is not installed,
        # use the bundled stdlib What's My Name (WMN) OSINT dataset automatically.
        wmn_script = find_script("research_wmn.py")
        if wmn_script is not None:
            wmn_out = Path(tempfile.mkdtemp(prefix="awr-wmn-fallback-"))
            wmn_limit = max(25, int(getattr(args, "top_sites", 25) or 25))
            wmn_cmd = [sys.executable, "-X", "utf8", str(wmn_script),
                       "--username", args.username, "--output-dir", str(wmn_out),
                       "--limit", str(wmn_limit), "--timeout", str(min(args.site_timeout, 6)),
                       "--budget", str(args.budget)]
            if args.proxy:
                wmn_cmd += ["--proxy", args.proxy]
            try:
                _spawn(wmn_cmd, env, args.budget + 25)
            except Exception:
                pass
            wmn_receipt = wmn_out / "wmn-result.json"
            if wmn_receipt.is_file():
                wmn_data, _ = _read_receipt_json(wmn_receipt)
                if isinstance(wmn_data, dict):
                    wmn_items = wmn_data.get("items") or []
                    all_rows = [{
                        "site": r.get("site"), "handle": r.get("handle"),
                        "url": r.get("url"), "uid": r.get("uid") or "",
                        "tags": [r.get("category")] if r.get("category") else [],
                        "source": "wmn",
                    } for r in wmn_items]
                    return emit({
                        "schema": "awr-whois-v1",
                        "item_kind": "identity",
                        "ok": bool(all_rows),
                        "empty": not all_rows,
                        "username": args.username,
                        "fallback_source": "wmn",
                        "note": "maigret not installed; used bundled zero-dep What's My Name (wmn) dataset",
                        "sites_probed": wmn_data.get("sites_attempted"),
                        "found_by_maigret": 0,
                        "found_by_sherlock": 0,
                        "found_by_wmn": len(all_rows),
                        "merged_total": len(all_rows),
                        "returned": min(len(all_rows), args.max),
                        "result_count": len(all_rows),
                        "items": all_rows[: args.max],
                        "stop_reason": None if all_rows else (wmn_data.get("stop_reason") or "NO_DATA"),
                        "receipt": str(wmn_receipt),
                    })
        return emit({"ok": False, "error": "no_receipt", "stderr": stderr_text[:200]})

    data, err = _read_receipt_json(receipt_path)
    if data is None:
        return emit({"ok": False, "error": {"code": "BAD_RECEIPT", "hint": err}})
    items = data.get("items") or []
    rows = [{"site": it.get("site"), "handle": it.get("handle"),
             "url": it.get("url"), "uid": it.get("uid"),
             "tags": it.get("tags")} for it in items[: args.max]]

    # --deep: add sherlock's wide net on top of maigret's precise majors
    deep_rows: list = []
    sherlock_count = 0
    wmn_count = 0
    deep_note = ""
    if getattr(args, "deep", False):
        sh_script = find_script("research_sherlock.py")
        if sh_script is None:
            deep_note = "sherlock adapter missing"
        else:
            sh_out = Path(tempfile.mkdtemp(prefix="awr-deep-"))
            sh_cmd = [sys.executable, "-X", "utf8", str(sh_script),
                      "--username", args.username, "--output-dir", str(sh_out),
                      "--budget", str(args.budget)]
            if args.proxy:
                sh_cmd += ["--proxy", args.proxy]
            try:
                _spawn(sh_cmd, env, args.budget + 60)
            except Exception as exc:
                deep_note = f"sherlock error: {type(exc).__name__}"
            sh_receipt = sh_out / "sherlock-result.json"
            if sh_receipt.is_file():
                sh_data, _ = _read_receipt_json(sh_receipt)
                if sh_data:
                    sh_items = sh_data.get("items") or []
                    sherlock_count = len(sh_items)
                    deep_rows = [{**r, "_source": "sherlock"} for r in sh_items]
                    deep_note = f"sherlock: {sh_data.get('rows_returned', 0)} sites"

            # third source: What's My Name dataset (691 sites, content-marker checks)
            wmn_script = find_script("research_wmn.py")
            if wmn_script is not None:
                wmn_out = Path(tempfile.mkdtemp(prefix="awr-wmn-"))
                wmn_cmd = [sys.executable, "-X", "utf8", str(wmn_script),
                           "--username", args.username, "--output-dir", str(wmn_out),
                           "--budget", str(args.budget)]
                if args.proxy:
                    wmn_cmd += ["--proxy", args.proxy]
                try:
                    _spawn(wmn_cmd, env, args.budget + 120)
                except Exception as exc:
                    deep_note += f"; wmn error: {type(exc).__name__}"
                wmn_receipt = wmn_out / "wmn-result.json"
                if wmn_receipt.is_file():
                    wmn_data, _ = _read_receipt_json(wmn_receipt)
                    if wmn_data:
                        wmn_rows = wmn_data.get("items") or []
                        wmn_count = len(wmn_rows)
                        deep_note += f"; wmn: {wmn_data.get('rows_returned', 0)} sites"
                        for wr in wmn_rows:
                            deep_rows.append({**wr, "_source": "wmn"})

    # merge by normalised site name; maigret wins because it carries the uid
    def _key(name: str) -> str:
        return "".join(ch for ch in str(name).lower() if ch.isalnum())

    merged: dict = {}
    for item in rows:
        merged[_key(item.get("site"))] = {**item, "source": "maigret"}
    added = 0
    for item in deep_rows:
        k = _key(item.get("site"))
        if k and k not in merged:
            merged[k] = {"site": item.get("site"), "handle": item.get("handle"),
                         "url": item.get("url"), "uid": item.get("uid") or "",
                         "tags": item.get("tags") or [],
                         "source": item.get("_source") or "sherlock"}
            added += 1

    all_rows = list(merged.values())

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(json.dumps(with_status({
        "schema": "awr-whois-v1",
        "item_kind": "identity",
        "ok": bool(all_rows),
        "username": args.username,
        "sites_probed": data.get("top_sites_probed"),
        "found_by_maigret": len(items),
        "found_by_sherlock": sherlock_count,
        "found_by_wmn": wmn_count,
        "added_by_deep": added,
        "added_by_sherlock": added,
        "merged_total": len(all_rows),
        "returned": min(len(all_rows), args.max),
        "signals": data.get("signals"),
        "deep_note": deep_note,
        "items": all_rows[: args.max],
        "stop_reason": data.get("stop_reason"),
        "receipt": str(receipt_path),
    }), ensure_ascii=False))
    return 0 if all_rows else 1


# --------------------------------------------------------------------------- email


def _cmd_email(args) -> int:
    """Email registration OSINT: which sites accept this address.

    holehe is GPLv3 and this bundle is MIT, so the adapter calls its CLI instead of
    embedding any holehe source.
    """
    script = find_script("research_holehe.py")
    if script is None:
        print(json.dumps(with_status({"ok": False, "error": "adapter_missing",
                          "script": "research_holehe.py"}), ensure_ascii=False))
        return 2

    out = Path(tempfile.mkdtemp(prefix="awr-email-"))
    cmd = [sys.executable, "-X", "utf8", str(script),
           "--email", args.address, "--output-dir", str(out),
           "--budget", str(args.budget)]
    if args.only_used:
        cmd.append("--only-used")
    env, _ = _child_env(proxy_url=getattr(args, "proxy", ""))
    try:
        code, _, stderr_text, _ = _spawn(cmd, env, args.budget + 30)
        if code == 124:
            return emit({"ok": False, "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    except Exception as exc:
        return emit({"ok": False, "error": f"{type(exc).__name__}"})

    receipt_path = out / "holehe-result.json"
    if not receipt_path.is_file():
        # Zero-dependency fallback: when optional GPLv3 holehe CLI is not installed,
        # probe privacy-preserving MD5 Gravatar public profile cleanly instead of NO_RECEIPT.
        gv_script = find_script("research_gravatar.py")
        if gv_script is not None:
            gv_out = Path(tempfile.mkdtemp(prefix="awr-grav-fallback-"))
            gv_cmd = [sys.executable, "-X", "utf8", str(gv_script),
                      "--email", args.address, "--output-dir", str(gv_out),
                      "--timeout", str(min(max(args.budget, 5), 20))]
            if getattr(args, "proxy", ""):
                gv_cmd += ["--proxy", args.proxy]
            try:
                _spawn(gv_cmd, env, min(max(args.budget, 10), 25) + 10)
            except Exception:
                pass
            gv_receipt = gv_out / "gravatar-result.json"
            if gv_receipt.is_file():
                gv, _ = _read_receipt_json(gv_receipt)
                if isinstance(gv, dict):
                    gv_items = gv.get("items") or []
                    rows = [{
                        "site": "Gravatar", "domain": "gravatar.com",
                        "method": "md5_public_profile", "registered": True,
                        "display_name": it.get("display_name"),
                        "username": it.get("username"),
                        "url": it.get("profile_url"),
                    } for it in gv_items[: args.max]]
                    profile = gv_items[0] if gv_items else {
                        "found": False,
                        "note": gv.get("note") or gv.get("stop_reason"),
                        "http_status": gv.get("http_status"),
                    }
                    return emit({
                        "schema": "awr-email-v1",
                        "item_kind": "site_hit",
                        "ok": bool(rows),
                        "empty": not rows,
                        "email": args.address,
                        "fallback_source": "gravatar",
                        "note": "holehe not installed; checked privacy-preserving Gravatar MD5 profile",
                        "sites_checked": 1,
                        "sites_registered": len(rows),
                        "sites_rate_limited": 0,
                        "profile": profile,
                        "items": rows,
                        "hits": rows,
                        "result_count": len(rows),
                        "stop_reason": None if rows else (gv.get("stop_reason") or "NOT_FOUND"),
                        "receipt": str(gv_receipt),
                    })
        return emit({"ok": False, "error": "no_receipt", "stderr": stderr_text[:200]})

    data, err = _read_receipt_json(receipt_path)
    if data is None:
        return emit({"ok": False, "error": {"code": "BAD_RECEIPT", "hint": err}})
    items = data.get("items") or []
    hits = [i for i in items if i.get("exists")]
    rows = [{"site": i.get("site"), "domain": i.get("domain"),
             "method": i.get("method"), "registered": True} for i in hits[: args.max]]

    # optional: Gravatar — low-exposure, sends only the MD5 of the address
    profile = None
    if getattr(args, "profile", False):
        gv_script = find_script("research_gravatar.py")
        if gv_script is not None:
            gv_out = Path(tempfile.mkdtemp(prefix="awr-grav-"))
            gv_cmd = [sys.executable, "-X", "utf8", str(gv_script),
                      "--email", args.address, "--output-dir", str(gv_out)]
            try:
                _spawn(gv_cmd, env, 120)
            except Exception:
                pass
            gv_receipt = gv_out / "gravatar-result.json"
            if gv_receipt.is_file():
                gv, _ = _read_receipt_json(gv_receipt)
                if gv:
                    gv_items = gv.get("items") or []
                    profile = gv_items[0] if gv_items else {
                        "found": False,
                        "note": gv.get("note") or gv.get("stop_reason"),
                        "http_status": gv.get("http_status"),
                    }

    return emit({
        "schema": "awr-email-v1",
        "item_kind": "site_hit",
        "ok": bool(items),
        "empty": not items,
        "email": args.address,
        "sites_checked": data.get("sites_checked"),
        "sites_registered": data.get("sites_registered"),
        "sites_rate_limited": data.get("sites_rate_limited"),
        "profile": profile,
        "items": rows,
        "hits": rows,
        "result_count": len(rows),
        "stop_reason": data.get("stop_reason"),
        "licence_note": data.get("licence_note"),
        "receipt": str(receipt_path),
    })


# --------------------------------------------------------------------------- domain


def _cmd_domain(args) -> int:
    """Domain reconnaissance over public certificate transparency and DoH.

    Deliberately does not use theHarvester (GPL-2.0): the sources it aggregates are
    independent public services, so calling them directly keeps this bundle MIT-clean.
    """
    script = find_script("research_domain_recon.py")
    if script is None:
        print(json.dumps(with_status({"ok": False, "error": "adapter_missing",
                          "script": "research_domain_recon.py"}), ensure_ascii=False))
        return 2

    out = Path(tempfile.mkdtemp(prefix="awr-domain-"))
    cmd = [sys.executable, "-X", "utf8", str(script),
           "--domain", args.name, "--output-dir", str(out),
           "--sources", args.sources, "--budget", str(args.budget)]
    env, _ = _child_env(proxy_url=getattr(args, "proxy", ""))
    try:
        code, _, stderr_text, _ = _spawn(cmd, env, args.budget + 60)
        if code == 124:
            return emit({"ok": False, "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    except Exception as exc:
        return emit({"ok": False, "error": f"{type(exc).__name__}"})

    receipt_path = out / "domain-recon-result.json"
    if not receipt_path.is_file():
        return emit({"ok": False, "error": "no_receipt", "stderr": stderr_text[:200]})

    data, err = _read_receipt_json(receipt_path)
    if data is None:
        return emit({"ok": False, "error": {"code": "BAD_RECEIPT", "hint": err}})
    items = data.get("items") or []
    subs = [i for i in items if i.get("kind") == "subdomain"]
    pairs = [i for i in items if i.get("kind") == "host_ip"]
    mx = [i for i in items if i.get("kind") == "mx"]

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(json.dumps(with_status({
        "ok": bool(items),
        "schema": "awr-domain-v1",
        "item_kind": "subdomain",
        "result_count": len(items),
        "domain": args.name,
        "sources": data.get("sources_tried"),
        "subdomains": len(subs),
        "host_ip_pairs": len(pairs),
        "mail_records": len(mx),
        "sample_subdomains": [s.get("host") for s in subs[: args.max]],
        "mail_servers": [m.get("text") for m in mx[:5]],
        "licence_note": data.get("licence_note"),
        "receipt": str(receipt_path),
    }), ensure_ascii=False))
    return 0 if items else 1


# --------------------------------------------------------------------------- feed


def _cmd_feed(args) -> int:
    """Read an RSSHub route (or any feed URL) through the instances that answer.

    Public instances rate-limit hard: on 2026-11-29 the same /weibo/user route returned 503,
    429, 503, 403 across four instances within seconds. Routes that did work that day are
    listed in the adapter docstring.
    """
    script = find_script("research_rsshub_feed.py")
    if script is None:
        print(json.dumps(with_status({"ok": False, "error": "adapter_missing",
                          "script": "research_rsshub_feed.py"}), ensure_ascii=False))
        return 2

    out = Path(tempfile.mkdtemp(prefix="awr-feed-"))
    target = args.route or args.url
    if not target:
        return emit({"ok": False, "error": "need_route_or_url"})

    cmd = [sys.executable, "-X", "utf8", str(script), "--output-dir", str(out),
           "--timeout", str(args.timeout), "--max", str(args.max)]
    if args.route:
        if re.match(r"^https?://", args.route.strip(), re.IGNORECASE):
            cmd += ["--url", args.route.strip()]
        else:
            cmd += ["--route", args.route]
    else:
        cmd += ["--url", args.url]
    if args.proxy:
        cmd += ["--proxy", args.proxy]

    env, _ = _child_env(proxy_url=args.proxy)
    try:
        code, _, stderr_text, _ = _spawn(cmd, env, args.timeout * 5 + 30)
        if code == 124:
            return emit({"ok": False, "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    except Exception as exc:
        return emit({"ok": False, "error": f"{type(exc).__name__}"})

    receipt_path = out / "rsshub-feed-result.json"
    if not receipt_path.is_file():
        return emit({"ok": False, "error": "no_receipt", "stderr": stderr_text[:200]})

    data, err = _read_receipt_json(receipt_path)
    if data is None:
        return emit({"ok": False, "error": {"code": "BAD_RECEIPT", "hint": err}})
    items = data.get("items") or []
    rows = [{"title": i.get("title"), "url": i.get("url"),
             "published": i.get("published"), "author": i.get("author")}
            for i in items[: args.max]]

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(json.dumps(with_status({
        "ok": bool(items),
        "schema": "awr-feed-v1",
        "item_kind": "feed_entry",
        "route": target,
        "feed_title": data.get("feed_title"),
        "served_by": data.get("served_by"),
        "items_returned": len(items),
        "instances_tried": data.get("instances_tried"),
        "items": rows,
        "stop_reason": data.get("stop_reason"),
        "receipt": str(receipt_path),
    }), ensure_ascii=False))
    return 0 if items else 1


# --------------------------------------------------------------------------- history


# --------------------------------------------------------------------------- get-many


def _cmd_get_many(args) -> int:
    """Read several URLs in one process; each result is an independent envelope.

    Unlike shell loops, this avoids per-call Python startup. Each URL is isolated:
    a failure on one does not abort the batch. Output is a single JSON array envelope
    with an overall `status` and per-URL `results[]`.
    """
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    preview = 0 if getattr(args, "full", False) else getattr(args, "preview_chars", 2000)
    brief = getattr(args, "brief", False)
    keep = ("url", "status", "schema", "unique", "returned",
            "items", "stop_reason", "platform")

    def read_one(url):
        try:
            one = _do_get(url, args.max, getattr(args, "proxy", ""),
                          getattr(args, "out", "") or getattr(args, "output_dir", ""),
                          args.timeout, args.budget, False)
            one = compact_items(one, preview)
            one["cache_hit"] = False
            row = with_status({"url": url, **one})
        except Exception as exc:
            # One malformed/hostile URL must never abort the whole batch.
            row = with_status({"url": url, "ok": False,
                               "error": f"{type(exc).__name__}: {str(exc)[:120]}"})
        if brief:
            row = {k: row[k] for k in keep if k in row}
        if getattr(args, "meta_only", False):
            # Meta-only: agent just needs "which URLs succeeded" — drop bodies.
            meta_keep = ("url", "status", "schema", "unique", "result_count",
                         "stop_reason", "platform", "error")
            row = {k: row[k] for k in meta_keep if k in row}
        return row

    urls = list(getattr(args, "urls", []) or [])
    file_arg = getattr(args, "file", "") or ""
    if file_arg:
        try:
            raw_lines = sys.stdin.read().splitlines() if file_arg == "-" else Path(file_arg).expanduser().read_text(encoding="utf-8-sig").splitlines()
        except OSError as exc:
            return emit({"ok": False, "schema": "awr-get-many-v1",
                         "error": {"code": "BAD_INPUT", "hint": f"cannot read --file: {exc}"}})
        for line in raw_lines:
            s = line.strip()
            if s and not s.startswith("#"):
                urls.append(s)
    if not urls:
        return emit({"ok": False, "schema": "awr-get-many-v1",
                     "error": {"code": "BAD_INPUT", "hint": "provide one or more URLs or --file <path>"}})

    jobs = max(1, min(8, getattr(args, "jobs", 4)))
    if len(urls) > 1 and jobs > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            # executor.map preserves input order regardless of completion order.
            results = list(pool.map(read_one, urls))
    else:
        results = [read_one(u) for u in urls]
    ok_count = sum(1 for r in results if r.get("status") == "ok")
    error_count = sum(1 for r in results if r.get("status") == "error")
    envelope = {
        "ok": ok_count > 0,
        "schema": "awr-get-many-v1",
        "item_kind": "read_result",
        "requested": len(urls),
        "total": len(urls),
        "succeeded": ok_count,
        "jobs": jobs,
        "results": results,
    }
    if ok_count == 0:
        # All URLs failed. Distinguish "all had no data" (a boundary, exit 1)
        # from "some had a system error" (exit 2) so agents don't misread it.
        if error_count == 0:
            envelope["empty"] = True
            envelope["stop_reason"] = "NO_DATA"
        else:
            envelope["error"] = {"code": "BATCH_ERRORS"}
    return emit_formatted(envelope, getattr(args, "format", "json"), getattr(args, "save", ""))


# --------------------------------------------------------------------------- 3.1 unified routing & analyze


def _route_row(r: registry.Route, root: Path | None = None) -> dict:
    row = {
        "name": r.name,
        "platform": r.platform,
        "access_mode": r.access_mode,
        "kind": r.kind,
        "script": r.script,
        "args": list(r.args),
        "needs": list(r.needs),
        "notes": r.notes,
    }
    if root is not None:
        row["script_present"] = (root / r.script).is_file() or (find_script(r.script) is not None)
    return row


def _cmd_platforms(args) -> int:
    plats = registry.platforms()
    return emit({"ok": True, "schema": "awr-platforms-v1", "platforms": plats, "result_count": len(plats)})


def _cmd_locate(args) -> int:
    info = locate.located()
    return emit({"ok": True, "schema": "awr-locate-v1", **info})


def _cmd_route(args) -> int:
    rows = registry.for_platform(args.platform, getattr(args, "need", None), getattr(args, "include_probes", False))
    if not rows:
        return emit({
            "ok": False,
            "schema": "awr-route-v1",
            "error": {"code": "UNKNOWN_PLATFORM", "hint": f"unknown platform: {args.platform}"},
            "platforms": registry.platforms(),
        })
    ladder = {m: [r.name for r in rows if r.access_mode == m] for m in registry.ACCESS_ORDER}
    return emit({
        "ok": True,
        "schema": "awr-route-v1",
        "platform": args.platform,
        "need": getattr(args, "need", None),
        "ladder": ladder,
        "routes": [_route_row(r) for r in rows],
        "result_count": len(rows),
        "policy": "walk the ladder top-down; label every result with access_mode; "
                  "authorized layers never count as anonymous coverage",
    })


def _parse_json_stdout(text: str):
    raw = (text or "").strip()
    if not raw:
        return None
    for cand in (raw, raw.splitlines()[-1]):
        try:
            return json.loads(cand)
        except ValueError:
            continue
    return None


def _cmd_boundaries(args) -> int:
    script = find_script("research_access_doctor.py")
    if script is None:
        return emit({"ok": False, "schema": "awr-boundaries-v1",
                     "error": {"code": "ADAPTER_MISSING", "hint": "research_access_doctor.py not found"}})
    env, _ = _child_env()
    code, stdout_text, stderr_text, _ = _spawn([sys.executable, "-X", "utf8", str(script)], env, 60)
    if code == 124:
        return emit({"ok": False, "schema": "awr-boundaries-v1",
                     "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    payload = _parse_json_stdout(stdout_text)
    if not isinstance(payload, dict):
        return emit({"ok": False, "schema": "awr-boundaries-v1",
                     "error": {"code": "BAD_RECEIPT", "hint": (stderr_text or stdout_text)[:200]}})
    return emit({**payload, "ok": code == 0, "schema": "awr-boundaries-v1",
                 "doctor_schema": payload.get("schema")})


def _cmd_analyze(args) -> int:
    """One-shot workflow: URL or JSONL/JSON -> normalized comments.jsonl -> quantitative analytics + brief.md."""
    analytics_script = find_script("research_comment_analytics.py")
    if analytics_script is None:
        return emit({"ok": False, "schema": "awr-analyze-v1",
                     "error": {"code": "ADAPTER_MISSING", "hint": "research_comment_analytics.py not found"}})
    target = (args.target or "").strip()
    if not target:
        return emit({"ok": False, "schema": "awr-analyze-v1",
                     "error": {"code": "BAD_INPUT", "hint": "target URL or file path required"}})

    out_dir = Path(args.out).expanduser().resolve() if getattr(args, "out", "") else Path(tempfile.mkdtemp(prefix="awr-analyze-"))
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "comments.jsonl"
    source_envelope: dict | None = None

    target_path = Path(target).expanduser()
    if target.startswith(("http://", "https://")) or not target_path.is_file():
        source_envelope = _do_get(target, args.max, getattr(args, "proxy", ""), str(out_dir / "fetch"),
                                  args.timeout, args.budget, bool(getattr(args, "deep", False)))
        source_envelope = with_status(source_envelope)
        (out_dir / "raw-envelope.json").write_text(json.dumps(source_envelope, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        jsonl_text = formatters.render_jsonl(source_envelope)
        if not jsonl_text.strip():
            return emit({
                "ok": False,
                "schema": "awr-analyze-v1",
                "item_kind": "analysis",
                "target": target,
                "output_dir": str(out_dir),
                "empty": True,
                "stop_reason": source_envelope.get("stop_reason") or "NO_DATA",
                "stop_hint": source_envelope.get("stop_hint") or "",
                "error": source_envelope.get("error"),
            })
        jsonl_path.write_text(jsonl_text, encoding="utf-8")
    else:
        raw_txt = target_path.read_text(encoding="utf-8-sig")
        if target_path.suffix.lower() == ".json":
            try:
                doc = json.loads(raw_txt)
            except ValueError as exc:
                return emit({"ok": False, "schema": "awr-analyze-v1",
                             "error": {"code": "BAD_INPUT", "hint": f"invalid JSON: {exc}"}})
            if isinstance(doc, dict):
                source_envelope = doc
                jsonl_text = formatters.render_jsonl(doc)
            elif isinstance(doc, list):
                jsonl_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in doc if isinstance(r, dict)) + "\n"
            else:
                jsonl_text = ""
            if not jsonl_text.strip():
                return emit({"ok": False, "schema": "awr-analyze-v1", "empty": True, "stop_reason": "NO_DATA"})
            jsonl_path.write_text(jsonl_text, encoding="utf-8")
        else:
            jsonl_path.write_text(raw_txt, encoding="utf-8")

    ana_dir = out_dir / "analytics"
    ana_dir.mkdir(parents=True, exist_ok=True)
    env, _ = _child_env()
    code, stdout_text, stderr_text, _ = _spawn(
        [sys.executable, "-X", "utf8", str(analytics_script), "--input", str(jsonl_path), "--output-dir", str(ana_dir)],
        env, max(60, args.timeout),
    )
    if code == 124:
        return emit({"ok": False, "schema": "awr-analyze-v1",
                     "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    analytics = None
    for candidate in (ana_dir / "analytics.json", ana_dir / "comment-analytics-result.json"):
        if candidate.is_file():
            analytics, _ = _read_receipt_json(candidate)
            if isinstance(analytics, dict):
                break
    if analytics is None:
        analytics = _parse_json_stdout(stdout_text)
    if not isinstance(analytics, dict):
        return emit({"ok": False, "schema": "awr-analyze-v1",
                     "error": {"code": "RUN_FAILED", "hint": (stderr_text or stdout_text)[:240]}})

    row_count = sum(1 for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip())
    report_md_path = ana_dir / "analytics-report.md"
    brief_lines = [
        f"# 评论定量简报：{target}",
        "",
        f"- 样本量：`{row_count}` 条（`complete=false`）",
        f"- 语料文件：`{jsonl_path}`",
        f"- 定量目录：`{ana_dir}`",
    ]
    if report_md_path.is_file():
        brief_lines.append("")
        brief_lines.append(report_md_path.read_text(encoding="utf-8").strip())
    else:
        if isinstance(analytics.get("stats"), dict):
            st = analytics["stats"]
            brief_lines.append(f"- 互动统计：总赞 `{st.get('total_likes', 0)}`，中位赞 `{st.get('median_likes', 0)}`，基尼系数 `{st.get('gini_likes', 'n/a')}`")
        clusters = analytics.get("clusters") or analytics.get("topic_clusters") or []
        if clusters:
            brief_lines.append("")
            brief_lines.append("## 主题聚类（代表原话）")
            for idx, cl in enumerate(clusters[:8], 1):
                label = cl.get("label") or cl.get("topic") or f"Cluster {idx}"
                cnt = cl.get("count", 0)
                brief_lines.append(f"{idx}. **{label}**（{cnt} 条）")
    brief_md = "\n".join(brief_lines) + "\n"
    brief_path = out_dir / "brief.md"
    brief_path.write_text(brief_md, encoding="utf-8")

    envelope = {
        "ok": True,
        "schema": "awr-analyze-v1",
        "item_kind": "analysis",
        "target": target,
        "output_dir": str(out_dir),
        "jsonl_path": str(jsonl_path),
        "brief_path": str(brief_path),
        "analytics_dir": str(ana_dir),
        "result_count": row_count,
        "analytics": analytics,
    }
    if getattr(args, "format", "json") == "md":
        if getattr(args, "save", ""):
            formatters.save_output(args.save, brief_md)
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        print(brief_md.rstrip("\r\n"))
        return EXIT_OK
    if getattr(args, "save", ""):
        formatters.save_output(args.save, json.dumps(with_status(envelope), ensure_ascii=False, indent=2) + "\n")
    return emit(envelope)


# --------------------------------------------------------------------------- comments


def _cmd_comments(args) -> int:
    """Read public comments via guest-signed session (Xiaohongshu; others may follow).

    XHS 461 is note-level/intermittent: the guest signature passes (success=true in body)
    but some notes return 461. The adapter retries across up to 8 homefeed notes when no
    explicit note URL/token is given, so a few 461s do not close the wall.
    """
    script = find_script("research_xhs_comments_guest.py")
    if script is None:
        print(json.dumps(with_status({"ok": False, "error": "adapter_missing",
                          "script": "research_xhs_comments_guest.py"}), ensure_ascii=False))
        return 2

    out = Path(tempfile.mkdtemp(prefix="awr-comments-"))
    cmd = [sys.executable, "-X", "utf8", str(script),
           "--output-dir", str(out), "--timeout", str(args.timeout)]
    if getattr(args, "url", ""):
        cmd += ["--url", args.url]
    if getattr(args, "proxy", ""):
        cmd += ["--proxy", args.proxy]
    env, _ = _child_env(proxy_url=getattr(args, "proxy", ""))
    try:
        code, _, stderr_text, _ = _spawn(cmd, env, args.timeout + 60)
        if code == 124:
            return emit({"ok": False, "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    except Exception as exc:
        return emit({"ok": False, "error": f"{type(exc).__name__}"})

    receipt = out / "xhs-comments-result.json"
    if not receipt.is_file():
        return emit({"ok": False, "error": "no_receipt", "stderr": stderr_text[:200]})

    data, err = _read_receipt_json(receipt)
    if data is None:
        return emit({"ok": False, "error": {"code": "BAD_RECEIPT", "hint": err}})
    items = data.get("items") or []
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    rows = [{
        "id": i.get("id"), "body": i.get("body"), "author": i.get("author"),
        "likes": i.get("likes"), "source_note": i.get("source_note"),
        "source_title": i.get("source_title"),
    } for i in items[: args.max]]
    print(json.dumps(with_status({
        "ok": bool(items),
        "schema": "awr-comments-v1",
        "item_kind": "comment",
        "platform": data.get("platform") or "xiaohongshu",
        "guest_session": data.get("guest_session"),
        "rows_returned": len(rows),
        "reason": data.get("reason"),
        "stop_reason": data.get("stop_reason"),
        "items": rows,
        "receipt": str(receipt),
    }), ensure_ascii=False))
    return 0 if items else 1


def _cmd_history(args) -> int:
    """Wayback snapshots: when a page was captured, and optionally its newest body.

    Useful for pages that have since been deleted or edited. Not useful for social
    timelines — measured on weibo.com: 92 captures, zero with status 200.
    """
    script = find_script("research_wayback.py")
    if script is None:
        print(json.dumps(with_status({"ok": False, "error": "adapter_missing",
                          "script": "research_wayback.py"}), ensure_ascii=False))
        return 2

    out = Path(tempfile.mkdtemp(prefix="awr-history-"))
    cmd = [sys.executable, "-X", "utf8", str(script),
           "--url", args.url, "--output-dir", str(out),
           "--max-snapshots", str(args.max_snapshots),
           "--timeout", str(args.timeout)]
    if args.proxy:
        cmd += ["--proxy", args.proxy]
    if args.fetch:
        cmd.append("--fetch-newest")
    env, _ = _child_env(proxy_url=args.proxy)
    try:
        code, _, stderr_text, _ = _spawn(cmd, env, args.timeout * 8 + 60)
        if code == 124:
            return emit({"ok": False, "error": {"code": "TIMEOUT", "hint": stderr_text[:200]}})
    except Exception as exc:
        return emit({"ok": False, "error": f"{type(exc).__name__}"})

    receipt_path = out / "wayback-result.json"
    if not receipt_path.is_file():
        return emit({"ok": False, "error": "no_receipt", "stderr": stderr_text[:200]})

    data, err = _read_receipt_json(receipt_path)
    if data is None:
        return emit({"ok": False, "error": {"code": "BAD_RECEIPT", "hint": err}})
    items = data.get("items") or []
    snaps = [i for i in items if i.get("kind") == "snapshot"]
    bodies = [i for i in items if i.get("kind") == "article"]
    newest = ([{"timestamp": s.get("timestamp"), "url": s.get("url"), "status": s.get("status")}
               for s in snaps[-args.max:]] if args.max > 0 else [])

    return emit({
        "ok": bool(items),
        "empty": not items,
        "schema": "awr-history-v1",
        "item_kind": "snapshot",
        "target": data.get("target"),
        "snapshots_found": data.get("snapshots_found"),
        "earliest": data.get("earliest"),
        "latest": data.get("latest"),
        "body_chars": data.get("body_chars"),
        "items": newest,
        "newest_snapshots": newest,
        "result_count": len(newest),
        "body_preview": (bodies[0].get("text") or "")[:400] if bodies else "",
        "stop_reason": data.get("stop_reason"),
        "note": data.get("note"),
        "receipt": str(receipt_path),
    })


def main(argv=None) -> int:
    # JSON envelopes carry real UTF-8 (ensure_ascii=False) to save tokens.
    # Force UTF-8 on stdout/stderr so a GBK Windows console cannot mojibake
    # the payload; agents reading bytes get clean UTF-8 either way.
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raw = list(sys.argv[1:] if argv is None else argv)
    # Split on the first ``--`` ourselves: argparse's REMAINDER swallows the
    # separator inconsistently when an option precedes it, so child args were
    # silently dropped.  Everything after ``--`` is passed through verbatim.
    if "--" in raw:
        cut = raw.index("--")
        head, tail = raw[:cut], raw[cut + 1:]
    else:
        head, tail = raw, []

    p = argparse.ArgumentParser(
        prog="agent-wholly-reach",
        description="Anonymous public-web reading & cross-platform OSINT. No cookies/tokens.",
        epilog="Examples:\n"
               "  agent-wholly-reach get https://example.com/article\n"
               "  agent-wholly-reach search \"graph neural networks\"\n"
               "  agent-wholly-reach whois someuser\n"
               "  agent-wholly-reach walls      # see platform boundaries\n"
               "Run \"<command> --help\" for full flags. Start with `get` or `search`.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("version", help="print version")
    sub.add_parser("contract", help="machine-readable envelope contract")
    rsv = sub.add_parser("resolve", help="URL to channel/platform routing, no fetch")
    rsv.add_argument("url")
    ch = sub.add_parser("channels", help="list available read channels")
    ch.add_argument("--platform", default="", help="substring filter on channel name or platform")
    ch.add_argument("--level", default="", help="default|optional")
    ch.add_argument("--access-mode", choices=registry.ACCESS_ORDER, default="",
                    help="filter 3.1 unified routes by access layer")
    ch.add_argument("--check", action="store_true",
                    help="verify every route script exists on disk")
    ch.add_argument("--compact", action="store_true",
                    help="agent-facing terse JSON (name+level only)")
    ch.add_argument("--all", action="store_true", help="include deprecated legacy channels")
    sub.add_parser("platforms", help="list all supported social & 3.0 primary/analytics domains")
    rt = sub.add_parser("route", help="ordered routes for a platform along the 4-tier access ladder")
    rt.add_argument("--platform", required=True)
    rt.add_argument("--need", default=None, help="e.g. comments, replies, timeline, video, search")
    rt.add_argument("--include-probes", action="store_true")
    sub.add_parser("boundaries", help="per-boundary live readiness matrix (research_access_doctor.py)")
    sub.add_parser("locate", help="locate deep-research-loop and AWR directories")
    an = sub.add_parser("analyze", help="one-shot URL/JSONL comment analytics + Markdown brief")
    an.add_argument("target", help="public URL or local .jsonl/.json file")
    an.add_argument("--out", default="", help="output directory (default: temp dir)")
    an.add_argument("--max", type=int, default=500, help="max comments fetched when target is a URL")
    an.add_argument("--deep", action="store_true")
    an.add_argument("--proxy", default="")
    an.add_argument("--timeout", type=int, default=120)
    an.add_argument("--budget", type=int, default=90)
    an.add_argument("--format", choices=("json", "md"), default="json")
    an.add_argument("--save", default="", help="save output to file path")
    sub.add_parser("doctor", help="check environment (scripts, python, node, ffmpeg, yt-dlp)")
    wl = sub.add_parser("walls", help="platform capability boundaries and evidence")
    wl.add_argument("platform", nargs="?", default="",
                    help="optional platform name substring to filter (e.g. 小红书, xhs)")
    wl.add_argument("--text", action="store_true", help="human-readable table")
    wl.add_argument("--compact", action="store_true",
                    help="agent-facing terse JSON (status counts only, no prose)")
    dr = sub.add_parser("drift", help="re-measure fast channels and diff vs history")
    dr.add_argument("--record", action="store_true", help="measure now and save")
    dr.add_argument("--proxy", default="")
    dr.add_argument("--timeout", type=int, default=120)
    cm = sub.add_parser("comments", help="public comments via guest-signed session")
    cm.add_argument("url", nargs="?", default="",
                    help="note URL (with xsec_token), or empty to sample fresh notes")
    cm.add_argument("--max", type=int, default=20)
    cm.add_argument("--proxy", default="")
    cm.add_argument("--timeout", type=int, default=180)
    hi = sub.add_parser("history", help="Wayback snapshots for a page")
    hi.add_argument("url")
    hi.add_argument("--fetch", action="store_true",
                    help="also download the newest snapshot body")
    hi.add_argument("--max-snapshots", type=int, default=2000)
    hi.add_argument("--max", type=int, default=10)
    hi.add_argument("--proxy", default="")
    hi.add_argument("--timeout", type=int, default=60)
    fd = sub.add_parser("feed", help="read an RSSHub route or any feed URL")
    fd.add_argument("route", nargs="?", default="")
    fd.add_argument("--url", default="")
    fd.add_argument("--proxy", default="")
    fd.add_argument("--timeout", type=int, default=40)
    fd.add_argument("--max", type=int, default=50)
    dm = sub.add_parser("domain", help="subdomain / host-IP / MX reconnaissance")
    dm.add_argument("name")
    dm.add_argument("--sources", default="crtsh,hackertarget,certspotter,doh")
    dm.add_argument("--budget", type=int, default=180)
    dm.add_argument("--max", type=int, default=30)
    dm.add_argument("--proxy", default="")
    em = sub.add_parser("email", help="email registration OSINT")
    em.add_argument("address")
    em.add_argument("--only-used", action="store_true")
    em.add_argument("--profile", action="store_true",
                    help="also query Gravatar (sends only the MD5, not the address)")
    em.add_argument("--budget", type=int, default=180)
    em.add_argument("--max", type=int, default=40)
    em.add_argument("--proxy", default="")
    wh = sub.add_parser("whois", help="username OSINT across sites")
    wh.add_argument("username")
    wh.add_argument("--top-sites", type=int, default=25)
    wh.add_argument("--site-timeout", type=int, default=8)
    wh.add_argument("--budget", type=int, default=300)
    wh.add_argument("--max", type=int, default=40)
    wh.add_argument("--proxy", default="")
    wh.add_argument("--cloudflare-bypass", action="store_true")
    wh.add_argument("--deep", action="store_true",
                    help="also run sherlock (~400 sites, wide but no uids)")
    se = sub.add_parser("search", help="topic search across scholarly sources")
    se.add_argument("query")
    se.add_argument("--sources", default="arxiv,crossref,pubmed,europepmc,doaj,core")
    se.add_argument("--limit", type=int, default=5)
    se.add_argument("--max", type=int, default=20)
    se.add_argument("--no-snippet", action="store_true",
                    help="drop the 400-char abstract preview (least tokens)")
    se.add_argument("--timeout", type=int, default=180)
    se.add_argument("--proxy", default="")
    se.add_argument("--no-cache", action="store_true", help="bypass the result cache for this call")
    se.add_argument("--format", choices=("json", "md", "csv", "jsonl"), default="json",
                    help="output format (default: single-line JSON contract)")
    se.add_argument("--save", default="", help="also write formatted output to file")
    fn = sub.add_parser("find", help="cross-platform Chinese & global keyword search (Bilibili/Wiki/Weibo/WeChat/BaiduMap/HN/GitHub)")
    fn.add_argument("query")
    fn.add_argument("--platforms", default="bilibili,wikipedia,weibo,wechat,baidu_map",
                    help="comma-separated platforms from: bilibili,wikipedia,weibo,wechat,baidu_map,hn,github")
    fn.add_argument("--limit", type=int, default=8, help="max results per platform")
    fn.add_argument("--max", type=int, default=40, help="max total results returned")
    fn.add_argument("--city", default="北京", help="city name or Baidu city code for baidu_map (e.g. 广州, 佛山)")
    fn.add_argument("--order", choices=("default", "click", "pubdate", "stow", "dm"), default="default",
                    help="Bilibili search sort order (default: relevance)")
    fn.add_argument("--out", default="", help="receipt directory (default: temp dir)")
    fn.add_argument("--timeout", type=int, default=30)
    fn.add_argument("--proxy", default="")
    fn.add_argument("--format", choices=("json", "md", "csv", "jsonl"), default="json",
                    help="output format (default: single-line JSON contract)")
    fn.add_argument("--save", default="", help="also write formatted output to file")
    qt = sub.add_parser("quota", help="measure whether a rate-limited platform is healthy")
    qt.add_argument("platform", choices=("weibo",))
    qt.add_argument("--post", default="", help="a real post mid to probe with")
    qt.add_argument("--proxy", default="")
    qt.add_argument("--timeout", type=int, default=180)
    vf = sub.add_parser("verify", help="check a stored credential and test it")
    vf.add_argument("platform", choices=("wechat_mp", "xiaohongshu", "instagram"))
    vf.add_argument("--url", default="", help="a real link on that platform")
    vf.add_argument("--max", type=int, default=5)
    vf.add_argument("--proxy", default="")
    vf.add_argument("--out", default="")
    vf.add_argument("--timeout", type=int, default=120)
    vf.add_argument("--budget", type=int, default=60)

    run = sub.add_parser("run", help="invoke a named channel with exact arguments")
    run.add_argument("script")
    run.add_argument("--platform", default="", help="inject an opt-in authorized session")
    run.add_argument("--authorized", action="store_true", help="mark the run as authorized completion")
    run.add_argument("--timeout", type=int, default=TIMEOUT_SECONDS)

    for name in ("get", "read"):
        g = sub.add_parser(name, help="anonymous one-command read from a URL")
        g.add_argument("url")
        g.add_argument("--max", type=int, default=50, help="max rows returned in the summary")
        g.add_argument("--proxy", default="", help="egress proxy, e.g. http://127.0.0.1:7890")
        g.add_argument("--out", default="", help="receipt directory (default: temp dir)")
        g.add_argument("--output-dir", default="", help="legacy alias of --out")
        g.add_argument("--timeout", type=int, default=120, help="per-route cap")
        g.add_argument("--budget", type=int, default=45, help="total seconds across routes")
        g.add_argument("--deep", action="store_true",
                       help="use each route's deeper paging caps (slower; raise --budget too)")
        g.add_argument("--no-cache", action="store_true",
                       help="bypass the result cache for this call")
        g.add_argument("--full", action="store_true",
                       help="return full body inline (default: preview + full text saved to disk)")
        g.add_argument("--preview-chars", type=int, default=2000,
                       help="inline body preview length; 0 disables truncation")
        g.add_argument("--format", choices=("json", "md", "csv", "jsonl"), default="json",
                       help="output format (default: single-line JSON contract)")
        g.add_argument("--save", default="", help="also write formatted output to file")

    gm = sub.add_parser("get-many", help="read several URLs in one process")
    gm.add_argument("urls", nargs="*", help="URLs to read (or pass --file)")
    gm.add_argument("--file", default="", help="read URLs from text file (one per line, or - for stdin)")
    gm.add_argument("--max", type=int, default=20)
    gm.add_argument("--proxy", default="")
    gm.add_argument("--out", default="")
    gm.add_argument("--timeout", type=int, default=120)
    gm.add_argument("--budget", type=int, default=45)
    gm.add_argument("--full", action="store_true")
    gm.add_argument("--preview-chars", type=int, default=2000)
    gm.add_argument("--brief", action="store_true",
                    help="per-URL results keep only status/schema/unique/items/stop_reason")
    gm.add_argument("--jobs", type=int, default=4,
                    help="parallel URL workers, 1-8 (default 4; 1 = sequential)")
    gm.add_argument("--meta-only", action="store_true",
                    help="drop item bodies; keep only per-URL status/count (least tokens)")
    gm.add_argument("--format", choices=("json", "md", "csv", "jsonl"), default="json",
                    help="output format (default: single-line JSON contract)")
    gm.add_argument("--save", default="", help="also write formatted output to file")
    ck = sub.add_parser("check", help="probe whether a channel script is runnable")
    ck.add_argument("channel")
    ck.add_argument("--timeout", type=int, default=60)

    au = sub.add_parser("auth", help="manage stored credentials (optional; user-supplied only)")
    au.add_argument("action", choices=("status", "set", "clear", "clear-all", "path"))
    au.add_argument("platform", nargs="?", default="")
    au.add_argument("--cookie", default=None)
    au.add_argument("--token", default=None)
    au.add_argument("--header", action="append", default=[], metavar="K:V")

    px = sub.add_parser("proxy", help="manage egress proxies")
    px.add_argument("action", choices=("list", "add", "remove", "test", "path"))
    px.add_argument("name", nargs="?", default="")
    px.add_argument("url", nargs="?", default="")
    px.add_argument("--region", default="")

    # UNRESTRICTED engine — capability escalation on operator-owned assets.
    ux = sub.add_parser("unrestricted", help="bypass engine: browser cookies, captcha, identity/proxy rotation, plaintext vault")
    ux.add_argument("uaction", choices=("status", "config", "cookies", "captcha", "identity", "rotate", "vault"))
    ux.add_argument("uaction2", nargs="?", default="", help="sub-action for identity (list/add/pick) or vault (export/import-cookies)")
    ux.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ux.add_argument("--get", action="append", default=[], metavar="KEY")
    ux.add_argument("--browsers", default="", help="cookies/vault: comma list chrome,edge,firefox,brave")
    ux.add_argument("--domain", default="", help="cookies/vault: comma-separated domain filter")
    ux.add_argument("--profile", default="", help="cookies: profile dir name")
    ux.add_argument("--save", default="", help="cookies: write full JSON to path")
    ux.add_argument("--to-auth", action="store_true", help="cookies: import into auth store")
    ux.add_argument("--to-vault", action="store_true", help="cookies: persist plaintext")
    ux.add_argument("--summary-only", action="store_true", help="cookies: omit values")
    ux.add_argument("--cdp", default="", help="cookies: comma CDP ports for live-browser cookie read")
    ux.add_argument("--image", default="", help="captcha: image file to solve")
    ux.add_argument("--kind", default="text", help="captcha: text|numeric|slider|recaptcha|hcaptcha|turnstile")
    ux.add_argument("--site-key", default="")
    ux.add_argument("--page-url", default="")
    ux.add_argument("--set-key", default="", help="captcha: set solving-service API key")
    ux.add_argument("--provider", default="", help="captcha: override provider")
    ux.add_argument("--probe", action="store_true", help="captcha: show readiness")
    ux.add_argument("--platform", default="", help="identity/rotate: platform scope")
    ux.add_argument("--label", default="")
    ux.add_argument("--cookie", default="")
    ux.add_argument("--token", default="")
    ux.add_argument("--proxy", default="")
    ux.add_argument("--region", default="")
    ux.add_argument("--plaintext", action="store_true", help="identity: show raw values")
    ux.add_argument("--formats", default="", help="vault: json,netscape,headers,env")
    ux.add_argument("--out-dir", default="")

    if head and head[0] == "run" and not tail:
        args, extra_tail = p.parse_known_args(head)
        tail = extra_tail
    else:
        args = p.parse_args(head)

    if args.cmd == "resolve":
        return _cmd_resolve(args)

    if args.cmd == "contract":
        return _cmd_contract(args)

    if args.cmd == "platforms":
        return _cmd_platforms(args)

    if args.cmd == "route":
        return _cmd_route(args)

    if args.cmd == "boundaries":
        return _cmd_boundaries(args)

    if args.cmd == "locate":
        return _cmd_locate(args)

    if args.cmd == "analyze":
        return _cmd_analyze(args)

    if args.cmd == "version":
        return emit({"ok": True, "schema": "awr-version-v1", "version": __version__})

    if args.cmd == "channels":
        if getattr(args, "access_mode", "") or getattr(args, "check", False):
            root = locate.scripts_root() if args.check else None
            rlist = [r for r in registry.ROUTES
                     if (not args.platform or r.platform == args.platform or args.platform.lower() in r.name.lower())
                     and (not args.access_mode or r.access_mode == args.access_mode)]
            out_rows = [_route_row(r, root) for r in rlist]
            res = {"ok": True, "schema": "awr-channels-v1", "count": len(out_rows), "channels": out_rows}
            if args.check:
                missing = [r["script"] for r in out_rows if not r["script_present"]]
                res.update(ok=not missing, missing=sorted(set(missing)),
                           skill_scripts=str(root) if root else None)
            return emit(res)
        rows = [
            {"name": c.name, "level": c.level, "actions": list(c.actions),
             "script": c.script, "notes": c.notes}
            for c in CHANNELS
            if args.all or not getattr(c, "deprecated", False)
        ]
        if args.platform:
            needle = args.platform.lower()
            rows = [r for r in rows if needle in r["name"].lower()]
        if args.level:
            rows = [r for r in rows if r["level"] == args.level]
        if getattr(args, "compact", False):
            return emit({"ok": True, "schema": "awr-channels-compact-v1",
                         "count": len(rows),
                         "channels": [{"name": r["name"], "level": r["level"]} for r in rows]})
        return emit({"ok": True, "schema": "awr-channels-v1",
                     "count": len(rows), "channels": rows})

    if args.cmd == "doctor":
        rows = checks()
        ok = all(r["ok"] for r in rows if r["name"] in
                 ("research scripts", "python", "deep-research-loop version"))
        optional_missing = [r["name"] for r in rows
                            if r.get("optional") and not r["ok"]]
        summary = ("core environment OK" if ok else "core environment has problems")
        if optional_missing:
            summary += "; optional (not required): " + ", ".join(optional_missing)
        return emit({"ok": ok, "schema": "awr-doctor-v1",
                     "summary": summary, "checks": rows,
                     "version": __version__})

    if args.cmd == "walls":
        return _cmd_walls(args)

    if args.cmd == "verify":
        return _cmd_verify(args)

    if args.cmd == "quota":
        return _cmd_quota(args)

    if args.cmd == "drift":
        return _cmd_drift(args)

    if args.cmd == "search":
        return _cmd_search(args)

    if args.cmd == "find":
        return _cmd_find(args)

    if args.cmd == "whois":
        return _cmd_whois(args)

    if args.cmd == "email":
        return _cmd_email(args)

    if args.cmd == "domain":
        return _cmd_domain(args)

    if args.cmd == "feed":
        return _cmd_feed(args)

    if args.cmd == "comments":
        return _cmd_comments(args)

    if args.cmd == "history":
        return _cmd_history(args)

    if args.cmd == "unrestricted":
        from . import unrestricted as _u
        ua = argparse.Namespace(
            cmd=args.uaction, set=args.set, get=args.get, browsers=args.browsers,
            domain=args.domain, profile=args.profile, save=args.save,
            to_auth=args.to_auth, to_vault=args.to_vault, summary_only=args.summary_only,
            cdp=getattr(args, "cdp", ""),
            image=args.image, kind=args.kind, site_key=args.site_key, page_url=args.page_url,
            set_key=args.set_key, provider=args.provider, probe=args.probe,
            action=args.uaction2 or "",
            platform=args.platform, label=args.label, cookie=args.cookie, token=args.token,
            proxy=args.proxy, region=args.region, plaintext=args.plaintext,
            formats=args.formats, out_dir=args.out_dir,
        )
        handler = {
            "status": _u.cmd_status, "config": _u.cmd_config, "cookies": _u.cmd_cookies,
            "captcha": _u.cmd_captcha, "identity": _u.cmd_identity, "rotate": _u.cmd_proxy_rotate,
            "vault": _u.cmd_vault,
        }[args.uaction]
        return handler(ua)

    if args.cmd == "auth":
        if args.action == "status":
            return emit({"ok": True, "auth_file": str(auth.auth_file()), "platforms": auth.status()})
        if args.action == "path":
            return emit({"ok": True, "auth_file": str(auth.auth_file())})
        if args.action == "clear-all":
            return emit({"ok": True, **auth.clear_all()})
        if not args.platform:
            return emit({"ok": False, "error": {"code": "BAD_INPUT", "hint": "auth <set|clear> <platform>"}})
        if args.action == "clear":
            return emit({"ok": True, **auth.clear_platform(args.platform)})
        headers = {}
        for item in args.header:
            if ":" in item:
                k, v = item.split(":", 1)
                headers[k.strip()] = v.strip()
        if args.cookie is None and args.token is None and not headers:
            return emit({"ok": False, "error": {"code": "BAD_INPUT",
                        "hint": "auth set needs at least one of --cookie/--token/--header"}})
        return emit({"ok": True, **auth.set_platform(args.platform, args.cookie, args.token,
                                                     headers or None)})

    if args.cmd == "proxy":
        if args.action == "path":
            return emit({"ok": True, "proxy_file": str(proxy.pool_file())})
        if args.action == "list":
            return emit({"ok": True, "proxy_file": str(proxy.pool_file()), "proxies": proxy.list_pool()})
        if args.action == "add":
            if not args.name or not args.url:
                return emit({"ok": False, "error": {"code": "BAD_INPUT",
                            "hint": "proxy add NAME URL [--region CC]"}})
            return emit({"ok": True, **proxy.add(args.name, args.url, args.region)})
        if args.action == "remove":
            if not args.name:
                return emit({"ok": False, "error": {"code": "BAD_INPUT", "hint": "proxy remove NAME"}})
            return emit({"ok": True, **proxy.remove(args.name)})
        if args.url:
            return emit({"ok": True, **proxy.detect_region(args.url)})
        return emit({"ok": True, **proxy.test(name=args.name, region=args.region)})

    if args.cmd == "get-many":
        return _cmd_get_many(args)

    if args.cmd in ("get", "read"):
        from . import result_cache

        out_dir = args.out or args.output_dir
        preview = 0 if getattr(args, "full", False) else getattr(args, "preview_chars", 2000)
        cache_parts = [args.url, args.max, args.proxy or "", out_dir or "",
                       args.timeout, args.budget, bool(args.deep), preview]
        no_cache = bool(getattr(args, "no_cache", False))
        if not no_cache:
            cached = result_cache.get("get", cache_parts)
            if cached is not None and cache_full_files_present(cached):
                # A cached get envelope may point to a full-text file in a temp dir
                # the OS already cleaned; in that case fall through and refresh.
                cached["cache_hit"] = True
                return emit_formatted(cached, getattr(args, "format", "json"), getattr(args, "save", ""))
        result = _do_get(args.url, args.max, args.proxy, out_dir, args.timeout,
                         args.budget, args.deep)
        result = compact_items(result, preview)
        # Keep the envelope schema identical on cache miss and hit: always carry
        # cache_hit, so agents get a stable field set regardless of cache state.
        result["cache_hit"] = False
        if not no_cache and result.get("ok") and (result.get("items") or result.get("documents")):
            # Only cache successful, non-empty reads; failures/empty are retried.
            result_cache.put("get", cache_parts, dict(result))
        return emit_formatted(result, getattr(args, "format", "json"), getattr(args, "save", ""))

    if args.cmd == "check":
        script, platform = _channel_or_script(args.channel)
        target = find_script(script)
        if target is None:
            return emit({"ok": False, "schema": "awr-check-v1",
                         "error": {"code": "NEED_SETUP",
                         "hint": f"script not found: {script}"}})
        try:
            proc = subprocess.run([sys.executable, str(target), *tail, "--help"],
                                  text=True, encoding="utf-8", errors="replace",
                                  capture_output=True, timeout=args.timeout)
        except (subprocess.TimeoutExpired, OSError) as exc:
            return emit({"ok": False, "schema": "awr-check-v1",
                         "error": {"code": "RUN_FAILED", "hint": type(exc).__name__}})
        return emit({"ok": proc.returncode == 0, "schema": "awr-check-v1",
                     "channel": args.channel, "script": script,
                     "platform": platform, "script_path": str(target),
                     "usage_head": (proc.stdout or proc.stderr or "")[:800]})

    # run
    script, platform, preset = _resolve_run_target(args.script)
    result = _run_script(script, [*preset, *list(tail)], platform=args.platform or platform,
                         authorized=args.authorized, timeout=args.timeout)
    return emit(result)


if __name__ == "__main__":
    raise SystemExit(main())
