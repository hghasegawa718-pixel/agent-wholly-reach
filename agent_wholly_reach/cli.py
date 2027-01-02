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

from . import __version__, auth, escalation, evidence, formatters, locate, proxy, read, registry, routes
from . import bypass_kernel
from .channels import CHANNELS, by_name, platform_for
from . import portable_runtime as rt
from .doctor import (action_for, assess_routes, assess_script, checks, find_script,
                     restricted_host, subprocess)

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
    # content walls (page answered, body did not)
    "WALL_SECURITY_CHECK", "WALL_CAPTCHA", "WALL_JS_SHELL", "SSRF_BLOCKED",
    # network-layer unreachable (never reached the platform)
    "UNREACHABLE_DNS", "UNREACHABLE_TLS", "UNREACHABLE_CONNECT", "UNREACHABLE_TIMEOUT",
    "UNREACHABLE_NETWORK", "EGRESS_BLOCKED", "PROVIDER_WALL",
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
    if restricted_host():
        return EXIT_ERROR, "", "UNSUPPORTED_PLATFORM: external processes disabled", False
    # Some legacy commands invoke adapters directly, without _run_script.
    if cmd and cmd[0] == sys.executable:
        index = 3 if cmd[1:3] == ['-X', 'utf8'] else 1
        if index < len(cmd) and str(cmd[index]).endswith('.py'):
            action_token = action_for(cmd[index + 1:])
            state = assess_script(Path(cmd[index]), action_token, literal=True)
            # Diagnostic/utility scripts without CLI action choices are not candidate
            # adapters; only adapter scripts need a READY action contract here.
            if state['status'] != 'READY' and not (
                    action_token is None and state['reason'] == 'unknown_cli_action'):
                return EXIT_ERROR, '', f"{state['status']}: {state['reason']}", False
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


_PUBLIC_CHANNELS = {
    'instagram_union', 'x_union', 'xhs_union',
    'github_public', 'v2ex', 'bilibili_video', 'youtube_video', 'xueqiu', 'web_public',
    'facebook', 'linkedin_jobs', 'boss_jobs', 'reddit_public', 'reddit', 'x_syndication',
    'x_adlicio_profile', 'instagram_profile', 'instagram_public_posts', 'instagram_search',
    'xhs_search', 'xhs_dom', 'xhs_ssr_note', 'x',
}
_PUBLIC_SCRIPTS = {c.script for c in CHANNELS if c.name in _PUBLIC_CHANNELS} | {
    'research_youtube_subtitle.py', 'research_bilibili_wbi_search.py', 'research_anon_tweet.py'}


def _public_env():
    # Deliberately do not consult the authorization store or identity configuration.
    keep = {'PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'LANG', 'PATHEXT', 'COMSPEC',
            'CLOAKBROWSER_PYTHON', 'DEEP_RESEARCH_CLOAKBROWSER_EXE', 'PLAYWRIGHT_NODE_MODULES'}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    # Resolve only the installed browser binary/runtime; never inherit a profile.
    if os.environ.get('CLOAKBROWSER_EXE'):
        env['CLOAKBROWSER_EXE'] = os.environ['CLOAKBROWSER_EXE']
    env.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1',
               AWR_BYPASS='0', AWR_NO_ESCALATE='1', AWR_NO_SIGN_REPLAY='1', DRL_NO_EGRESS_RETRY='1')
    return env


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
    state = assess_script(target, action_for(argv), literal=True)
    if state['status'] != 'READY':
        return {'ok': False, 'script': script_name, 'readiness': state,
                'error': {'code': state['status'], 'hint': state['reason']}}
    public_only = target.name in _PUBLIC_SCRIPTS or bool(getattr(_THREAD_PROXY, 'anonymous_only', False))
    if public_only:
        forbidden = {'--persist', '--cookies-file', '--cookies-from-browser', '--authorized'}
        if authorized or any(x.partition('=')[0] in forbidden for x in argv) or (
                target.name == 'research_xueqiu.py' and any(x.split('=')[-1] in {'hot_posts', 'hot_stocks'} for x in argv)):
            return {'ok': False, 'error': {'code': 'UNSUPPORTED_ACCESS_MODE'}}
        env, proxy_used = _public_env(), ''
        if target.name in {'research_xhs_browser.py', 'research_instagram_profile.py'}:
            runtime = target.parents[2] / 'runtime'
            if str(runtime) not in sys.path:
                sys.path.insert(0, str(runtime))
            from research_cloakbrowser import existing_browser, find_python
            exe, py = existing_browser(), find_python()
            if not exe:
                return {'ok': False, 'error': {'code': 'NEED_SETUP'}}
            env['DEEP_RESEARCH_CLOAKBROWSER_EXE'] = str(exe)
            if py:
                env['CLOAKBROWSER_PYTHON'] = py
    else:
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
        result["authorized_session"] = False if public_only else auth.has(platform)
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
    "detective": "research_provenance_trace.py",
    # Generic crawler/extraction tiers (scripts/runtime/research_*.py)
    "crawl4ai": "research_crawl4ai.py",
    "scrapling": "research_scrapling.py",
    "cloakbrowser": "research_cloakbrowser.py",
    "scraptool": "research_scraptool.py",
    "crawlee": "research_crawlee.py",
    "scrapy": "research_scrapy.py",
    "markitdown": "research_markitdown.py",
    "autoscraper": "research_autoscraper.py",
    "curl_impersonate": "research_curl_impersonate.py",
    "upstream_cli": "research_upstream_cli.py",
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
    if target is not None and assess_script(target)['status'] == 'READY':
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
    # --- transport-layer walls (the page answered, the body did not) --------
    "WALL_SECURITY_CHECK": "命中安全检测/人机校验墙（常见 200 状态码 + 极短正文）："
                           "换 r.jina.ai 镜像或移动端域名重取，别只看 HTTP 状态码",
    "WALL_CAPTCHA": "命中验证码/challenge 页：等冷却、换出口 IP，或走镜像（jina/wayback）",
    "WALL_JS_SHELL": "正文由 JS 渲染：先挖 __NEXT_DATA__/__INITIAL_STATE__ 里的状态，"
                     "再退 jina reader 渲染，不要直接判失败",
    "SSRF_BLOCKED": "目标是内网/回环地址，被 SSRF 护栏拦下：换公网域名或显式放开范围",
    # --- network-layer unreachable (we never reached the platform) ---------
    "UNREACHABLE_DNS": "本机 DNS 解析不到该域名：换 DNS/出口，或换镜像域名重试",
    "UNREACHABLE_TLS": "TLS 握手或证书失败：换出口，或经由透明代理后重试",
    "UNREACHABLE_CONNECT": "TCP 连不上（拒绝/重置）：多为出口被封，换代理池下一个出口",
    "UNREACHABLE_TIMEOUT": "连接或读取超时：换出口、加大 --timeout，或改走镜像",
    "UNREACHABLE_NETWORK": "网络层不可达（路由/防火墙）：确认出口后换镜像域名",
    "EGRESS_BLOCKED": "出口被区域/ASN 风控（如 TikTok 地区封禁）：换代理池里另一个地区的出口",
    "PROVIDER_WALL": "检索源回了验证码/限速页：该源进入退避期，换源或稍后重试",
}


def stop_hint(reason: str | None) -> str:
    """Plain-language advice for a boundary signal; empty when nothing stopped us."""
    if not reason:
        return ""
    return _STOP_HINTS.get(str(reason), "")


#: Fields that carry prose in captured platform JSON (comments, answers, notes).
_CAPTURED_TEXT_KEYS = ("text", "content", "content_text", "excerpt", "description",
                       "content_html", "title")
#: Fields that carry an id, most specific first.
_CAPTURED_ID_KEYS = ("cid", "comment_id", "id", "answer_id", "note_id", "aweme_id")


def _sign_page_url(platform: str, template: str, url: str) -> str:
    """Turn a fallback target template into a concrete page URL for the browser."""
    if not template or "{" not in template:
        return template or url
    import re as _re

    for pattern, placeholder in ((r"/question/(\d+)", "{qid}"),
                                 (r"/video/(\d+)", "{aweme_id}"),
                                 (r"/(?:explore|discovery/item)/([0-9a-fA-F]{16,32})", "{note_id}")):
        match = _re.search(pattern, url or "")
        if match and placeholder in template:
            return template.replace(placeholder, match.group(1))
    # Unknown placeholder: fall back to the page the caller asked for.
    return url or template.split("{", 1)[0]


def _rows_from_captured(payload, url: str, platform: str, limit: int = 80) -> list[dict]:
    """Flatten captured API JSON into evidence rows without inventing structure."""
    rows: list[dict] = []

    def walk(node, depth: int = 0) -> None:
        if depth > 7 or len(rows) >= limit:
            return
        if isinstance(node, list):
            for item in node:
                walk(item, depth + 1)
            return
        if not isinstance(node, dict):
            return
        text = next((node[key] for key in _CAPTURED_TEXT_KEYS
                     if isinstance(node.get(key), str) and node[key].strip()), "")
        if text:
            author = ""
            user = node.get("user") or node.get("author")
            if isinstance(user, dict):
                author = str(user.get("nickname") or user.get("name") or user.get("screen_name") or "")
            elif isinstance(user, str):
                author = user
            rows.append({
                "id": str(next((node[key] for key in _CAPTURED_ID_KEYS
                                if isinstance(node.get(key), (str, int)) and str(node[key]).strip()), "")),
                "kind": "reply",
                "text": text[:4000],
                "author": author,
                "url": url,
                "source": f"sign_replay:{platform}",
            })
        for value in node.values():
            if isinstance(value, (list, dict)):
                walk(value, depth + 1)

    walk(payload)
    return rows


def _rows_from_reader(name: str, result: dict, url: str) -> list[dict]:
    """Flatten a per-platform reader result into evidence rows."""
    rows: list[dict] = []
    if name == "zhihu_read":
        for answer in result.get("answers") or []:
            if isinstance(answer, dict) and answer.get("text"):
                rows.append({"id": str(answer.get("id") or ""), "kind": "post",
                             "text": str(answer["text"])[:4000],
                             "author": str(answer.get("author") or ""), "url": url,
                             "metrics": {"voteup": answer.get("voteup")},
                             "source": "reader:zhihu_read"})
        for comment in result.get("comments") or []:
            if isinstance(comment, dict) and comment.get("text"):
                rows.append({"id": str(comment.get("id") or ""), "kind": "reply",
                             "text": str(comment["text"])[:4000], "author": "", "url": url,
                             "source": "reader:zhihu_read_comments"})
    elif name == "zhihu_article":
        if result.get("text"):
            rows.append({"id": str(result.get("article_id") or ""), "kind": "post",
                         "text": str(result["text"])[:4000], "author": "",
                         "url": result.get("url") or url, "title": result.get("title"),
                         "source": "reader:zhihu_article"})
    elif name == "xhs_read":
        if result.get("text"):
            rows.append({"id": str(result.get("note_id") or ""), "kind": "post",
                         "text": str(result["text"])[:4000],
                         "author": str(result.get("author") or ""), "url": url,
                         "title": result.get("title"),
                         "metrics": {"likes": result.get("likes"),
                                     "comment_count": result.get("comment_count")},
                         "source": "reader:xhs_read"})
        for comment in result.get("comments") or []:
            if isinstance(comment, dict) and comment.get("text"):
                rows.append({"id": str(comment.get("id") or ""), "kind": "reply",
                             "text": str(comment["text"])[:4000],
                             "author": str(comment.get("user") or ""), "url": url,
                             "source": "reader:xhs_read_comments"})
    return rows


def _find_script(scripts_dir, name):
    """Locate research_<name>.py or a full research_*.py name under scripts/."""
    filename = name if str(name).startswith("research_") and str(name).endswith(".py") else f"research_{name}.py"
    direct = scripts_dir / filename
    if direct.is_file():
        return direct
    hits = list(scripts_dir.rglob(filename))
    return hits[0] if hits else direct


def _try_platform_adapters(url: str, out_dir: str, timeout: int) -> dict:
    """Run the platform's own adapter(s) before the generic ladder.

    Why: 265 research_*.py adapters existed but only ran if the caller already knew which one
    to invoke. `read` walked the generic ladder for every URL, so a reddit post came back
    `comments_only` while research_reddit_light.py retrieved the submission body. Best-first,
    stop at the first adapter that returns rows, and report which one answered.
    """
    from . import url_router

    # Two lanes. Comments are not a failed body read -- they are the corpus for any
    # comment analysis, and excluding them put those adapters back out of reach.
    lanes = [("body", url_router.body_adapters(url)),
             ("comment", url_router.comment_adapters(url))]
    names = [n for _lane, group in lanes for n in group]
    # Adapters that take a single identifier instead of --url (x_public --handle,
    # weibo_pc_search --post-id, mafengwo_poi_comments --poi-id, ...). The value comes out of
    # the URL; without this they were reachable only by a caller who already knew the id.
    id_args: dict[str, dict[str, str]] = {}
    for adapter_name, extra in url_router.id_adapters_for(url):
        id_args[adapter_name] = extra
        if adapter_name not in names:
            names.append(adapter_name)
    if not names:
        return {"tried": [], "items": [], "documents": []}

    scripts_dir = Path(__file__).resolve().parent.parent / "scripts"
    tried: list[dict] = []
    collected_items: list[dict] = []
    collected_docs: list[dict] = []
    answered: list[str] = []
    _satisfied_lanes: set[str] = set()
    import time as _time
    #: No single adapter may eat the whole budget. 45 s covers the slowest measured reader
    #: (youtube_subtitle ~48 s with mirror fallbacks is close, so keep a little headroom).
    PER_ADAPTER_CAP_SECONDS = 60
    _deadline = _time.monotonic() + max(30, timeout)
    for name in names:
        _lane = next((lane for lane, group in lanes if name in group),
                     "id-param" if name in id_args else "unknown")
        # Checked BEFORE any work: reddit_light returns 22 comments in ~15 s, and spending
        # another 60 s on reddit_redlib afterwards buys nothing. The earlier placement ran the
        # adapter first and only then noticed the lane was satisfied.
        if _lane in _satisfied_lanes:
            tried.append({"adapter": name, "lane": _lane, "ok": False,
                          "rows": 0, "documents": 0,
                          "stop_reason": "lane_already_satisfied", "elapsed_ms": 0})
            continue
        script = _find_script(scripts_dir, name)
        if not script.is_file():
            tried.append({"adapter": name, "ok": False, "error": "script_missing"})
            continue
        state = assess_script(script, {'body': 'body', 'comment': 'comments'}.get(_lane))
        if state['status'] != 'READY':
            tried.append({'adapter': name, 'ok': False, 'error': state['status'], 'readiness': state})
            continue
        _remaining = _deadline - _time.monotonic()
        if _remaining <= 5:
            tried.append({"adapter": name, "ok": False, "stop_reason": "budget_exhausted",
                          "elapsed_ms": 0})
            continue
        adapter_out = Path(out_dir or tempfile.mkdtemp(prefix="awr-adapter-")) / name
        adapter_out.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(script)]
        if name in id_args:
            for flag, value in id_args[name].items():
                cmd.extend([flag, value])
        else:
            cmd.extend(["--url", url])
        cmd.extend(["--output-dir", str(adapter_out),
                    "--timeout", str(max(10, min(PER_ADAPTER_CAP_SECONDS, int(_remaining))))])
        _started = _time.monotonic()
        _per_adapter = max(10, min(PER_ADAPTER_CAP_SECONDS, int(_remaining)))
        try:
            proc = subprocess.run(cmd, cwd=str(scripts_dir.parent), capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  timeout=_per_adapter)
        except (subprocess.TimeoutExpired, OSError) as exc:
            tried.append({"adapter": name, "ok": False, "error": type(exc).__name__,
                          "elapsed_ms": int((_time.monotonic() - _started) * 1000)})
            continue
        _elapsed_ms = int((_time.monotonic() - _started) * 1000)
        raw = (proc.stdout or "").strip()
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            tried.append({"adapter": name, "ok": False,
                          "error": "not_json", "stdout_head": raw[:200],
                          "elapsed_ms": _elapsed_ms})
            continue

        rows: list[dict] = []
        for key in ("items", "rows", "comments", "answers", "notes", "statuses"):
            value = payload.get(key)
            if isinstance(value, list) and value:
                rows = value
                break
        docs: list[dict] = []
        for key in ("documents", "articles", "posts", "threads"):
            value = payload.get(key)
            if isinstance(value, list) and value:
                docs = value
                break
        # stdout may be a metadata envelope only (x_xcrap, zhihu_question_answer_corpus).
        # In that case the rows live in the adapter's own JSON files under --output-dir.
        if not rows and not docs:
            for cand in sorted(Path(adapter_out).glob("*.json")):
                if cand.name.endswith(("requests.json",)):
                    continue
                try:
                    blob = json.loads(cand.read_text(encoding="utf-8", errors="replace"))
                except (OSError, ValueError):
                    continue
                if not isinstance(blob, dict):
                    continue
                for key in ("items", "rows", "comments", "answers", "notes", "statuses",
                            "documents", "articles", "posts", "threads", "data"):
                    value = blob.get(key)
                    if isinstance(value, list) and value:
                        if key in ("documents", "articles", "posts", "threads"):
                            docs = value
                        else:
                            rows = value
                        break
                if rows or docs:
                    break

        tried.append({
            "adapter": name,
            "lane": _lane,
            "ok": bool(payload.get("ok")),
            "rows": len(rows),
            "documents": len(docs),
            "stop_reason": payload.get("stop_reason"),
            "available": payload.get("available"),
            # How long this adapter actually took, so a caller can size --budget from data
            # instead of guessing (a 50s budget once made x_xcrap look unsupported).
            "elapsed_ms": _elapsed_ms,
        })
        collected_items.extend(rows)
        collected_docs.extend(docs)
        if rows or docs:
            answered.append(name)
            _satisfied_lanes.add(_lane)

    # No early return: the body lane and the comment lane both carry data a researcher wants,
    # and stopping at the first hit is what made comment adapters unreachable.
    return {"tried": tried, "items": collected_items, "documents": collected_docs,
            "answered": answered}


def _run_fallback_chain(platform: str, url: str, out_dir: str, timeout: int,
                        *, query: str = "", mode: str = "text") -> dict:
    """Execute the platform fallback chain's adapter rungs with matching argv style.

    URL-read adapters receive --url; keyword adapters receive --query. Rows whose
    entry style is incompatible are skipped explicitly instead of crashing argparse.
    """
    from . import bypass_kernel as _bk
    tried: list[dict] = []
    items: list[dict] = []
    documents: list[dict] = []
    scripts_dir = Path(__file__).resolve().parent.parent / "scripts"
    deadline = time.monotonic() + max(20, timeout)
    for row in _bk.platform_fallbacks(platform, mode):
        if row.get("kind") != "adapter" or row.get("available") is False:
            continue
        if mode not in (row.get("needs") or []):
            continue
        name = row.get("target") or ""
        script = _find_script(scripts_dir, name)
        if not script or not script.is_file():
            tried.append({"adapter": name, "ok": False, "error": "script_missing"})
            continue
        try:
            src = script.read_text(encoding="utf8", errors="ignore")
        except OSError:
            src = ""
        if mode == "search":
            if "--query" not in src or not query:
                tried.append({"adapter": name, "ok": False, "error": "requires_query_args"})
                continue
            input_args = ["--query", query]
        else:
            if "--url" in src:
                input_args = ["--url", url]
            elif "--query" in src:
                tried.append({"adapter": name, "ok": False, "error": "requires_query_not_url"})
                continue
            elif "--input" in src:
                tried.append({"adapter": name, "ok": False, "error": "requires_input_action"})
                continue
            else:
                tried.append({"adapter": name, "ok": False, "error": "unknown_input_args"})
                continue
        remaining = deadline - time.monotonic()
        if remaining <= 5:
            tried.append({"adapter": name, "ok": False, "stop_reason": "budget_exhausted"})
            continue
        adapter_out = Path(out_dir or tempfile.mkdtemp(prefix="awr-fallback-")) / name
        adapter_out.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(script), *input_args, "--output-dir", str(adapter_out),
               "--timeout", str(max(10, min(60, int(remaining))))]
        started = time.monotonic()
        try:
            proc = subprocess.run(cmd, cwd=str(scripts_dir.parent), capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  timeout=max(10, min(60, int(remaining))))
        except (subprocess.TimeoutExpired, OSError) as exc:
            tried.append({"adapter": name, "ok": False, "error": type(exc).__name__,
                          "elapsed_ms": int((time.monotonic() - started) * 1000)})
            continue
        elapsed_ms = int((time.monotonic() - started) * 1000)
        parse_error = None
        try:
            payload = json.loads((proc.stdout or "").strip())
        except json.JSONDecodeError:
            payload, parse_error = {}, "not_json"
        if not isinstance(payload, dict):
            payload, parse_error = {}, "not_json"
        if proc.returncode != 0:
            tried.append({"adapter": name, "ok": False,
                          "error": payload.get("stop_reason") or payload.get("error") or f"exit_{proc.returncode}",
                          "rows": 0, "documents": 0, "elapsed_ms": elapsed_ms})
            continue
        rows, docs = [], []
        for key in ("items", "rows", "comments", "answers", "notes", "statuses"):
            if isinstance(payload.get(key), list) and payload[key]:
                rows = payload[key]; break
        for key in ("documents", "articles", "posts", "threads"):
            if isinstance(payload.get(key), list) and payload[key]:
                docs = payload[key]; break
        if not rows and not docs:
            # Some adapters only print a count summary; the rows live in their
            # receipt file (Bilibili WBI stores videos in bilibili-wbi-search-result.json).
            for receipt_path in sorted(adapter_out.glob("*.json")):
                try:
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
                except (OSError, ValueError):
                    continue
                if not isinstance(receipt, dict):
                    continue
                for key in ("items", "rows", "comments", "answers", "notes", "statuses", "videos"):
                    value = receipt.get(key)
                    if not (isinstance(value, list) and value):
                        continue
                    if key == "videos":
                        rows = [dict(row, kind="search_hit", source="bilibili",
                                     id=str(row.get("bvid") or row.get("aid") or ""),
                                     snippet=(row.get("description") or "")[:320] or None,
                                     via="platform_fallback_chain")
                                for row in value if isinstance(row, dict)]
                    else:
                        rows = value
                    if not payload.get("stop_reason"):
                        payload["stop_reason"] = receipt.get("stop_reason")
                    break
                for key in ("documents", "articles", "posts", "threads"):
                    if isinstance(receipt.get(key), list) and receipt[key]:
                        docs = receipt[key]; break
                if rows or docs:
                    break
        if not rows and not docs and parse_error:
            tried.append({"adapter": name, "ok": False, "error": parse_error, "elapsed_ms": elapsed_ms})
            continue
        items.extend(rows); documents.extend(docs)
        tried.append({"adapter": name, "ok": bool(rows or docs), "rows": len(rows),
                      "documents": len(docs), "stop_reason": payload.get("stop_reason"),
                      "elapsed_ms": elapsed_ms})
        if rows or docs:
            break
    return {"tried": tried, "items": items, "documents": documents}



def _public_receipt(channel, extra, base, timeout):
    # Each native adapter owns its protocol and validation. Never reuse stale receipts.
    base = Path(base).expanduser() if base else None
    if base:
        base.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix=f'awr-{channel}-', dir=base))
    script = registry.by_name(channel).script
    result = _run_script(script, [*extra, '--output-dir', str(root), '--timeout', str(timeout)], timeout=timeout + 1)
    name = 'reddit-public-result.json' if channel == 'reddit_public' else 'result.json'
    data, _ = _read_receipt_json(root / name)
    if not data:
        summary = result.get('result') or result.get('stdout')
        stop = summary.get('stop_reason') if isinstance(summary, dict) else None
        return [], stop or (result.get('error') or {}).get('code') or 'NO_RECEIPT', root
    error = data.get('error')
    reason = data.get('stop_reason') or (error.get('code') if isinstance(error, dict) else error)
    if data.get('boundary') and not _search_stop(reason):
        reason='PLATFORM_BLOCKED'
    if (data.get('boundary') or data.get('http_status') in (401,403,429)) and data.get('status') != 'partial':
        return [], reason if _search_stop(reason) else 'PLATFORM_BLOCKED', root
    if reason == 'OK':
        reason = None
    rows = data.get('items') or []
    if not isinstance(rows, list) or not all(isinstance(row, dict) and row.get('kind') and row.get('id') for row in rows):
        return [], 'INVALID_RESPONSE', root
    if not result.get('ok') or data.get('status') not in ('ok', 'partial'):
        return [], reason or 'INVALID_RESPONSE', root
    return rows, reason or (None if rows else 'EMPTY'), root


def _public_get(target, url, maximum, out_dir, timeout, subtitle):
    channel, extra = target
    video = channel in {'bilibili_video', 'youtube_video'}
    if video and subtitle:
        extra = [*extra, '--action', 'subtitle']
    if channel in {'instagram_union','x_union','xhs_union'}:
        extra = [*extra,'--limit',str(max(1,min(maximum,50)))]
    if channel in {'github_public', 'v2ex', 'reddit_public'}:
        extra = [*extra, '--limit', str(max(1, min(maximum, 100)))]
    rows, reason, root = _public_receipt(channel, extra, out_dir, timeout)
    if channel=='xhs_union':
        url=extra[extra.index('--url')+1]
    counts = {}
    for row in rows:
        kind = row['kind']
        counts[kind] = counts.get(kind, 0) + 1
    envelope = dict(schema='awr-get-v1', ok=bool(rows), url=url, platform=platform_for(channel),
                    item_kind='content' if rows else 'empty', empty=not rows, complete=False,
                    access_mode='anonymous', login_free=True, counts_as_anonymous=True,
                    routes=[dict(channel=channel, count=len(rows), ok=bool(rows), error=reason,
                                 status='ok' if rows else reason, complete=False)],
                    items=rows[:maximum], documents=[], content_counts=counts, unique=len(rows),
                    returned=min(len(rows), maximum), stop_reason=reason, output_dir=str(root))
    if channel in ('instagram_union','xhs_union','x_union','linkedin_jobs','boss_jobs','facebook'):
        receipt,_ = _read_receipt_json(Path(root)/'result.json')
        envelope['attempts'] = (receipt or {}).get('attempts',[])
        if reason and rows:
            envelope['routes'][0]['status']='partial'
    if video and subtitle:
        track = rows[0] if rows else {}
        text = track.get('text', '')
        envelope['subtitle_status'] = 'ok' if text else reason
        envelope['subtitle'] = dict(status=envelope['subtitle_status'], via=channel,
                                    lang=track.get('language_code'), chars=len(text), text=text[:8000],
                                    segments=track.get('segments',[]), tracks_available=track.get('tracks_available',[]))
    if reason and not rows:
        envelope['error'] = {'code': reason}
    return envelope


def _do_get(url: str, max_items: int, proxy_url: str, out_dir: str, timeout: int,
            budget: int = 45, deep: bool = False, use_bypass: bool = True,
            subtitle: bool = False, escalate: bool = True,
            max_escalation: int = escalation.DEFAULT_MAX_ESCALATION,
            sign_mode: str = "auto") -> dict:
    """Anonymous one-command read: URL in, merged bounded rows out.

    Runs every anonymous route in the platform's chain, unions rows by id, and
    reports per-route status.  A total ``budget`` (seconds) stops the chain
    early with ``budget_exhausted`` instead of letting one slow adapter eat the
    whole call.

    Ascent: when the chain bottoms out on a wall the *peer* raised
    (``LOGIN_REQUIRED`` / ``PLATFORM_BLOCKED`` / ``RATE_LIMITED`` / ...), the
    escalation ladder walks on instead of just returning ``fallback_chain``:
    L1 anonymous visitor cookie, L2 the operator's own browser session (read-only,
    local), and — only with an explicit ceiling — L3 the stored ``auth`` cookie.
    ``escalation`` in the envelope records every rung, and ``access_mode`` keeps
    L1 inside anonymous coverage while L2+ is labelled ``authorized_session``.
    """
    _started = time.monotonic()
    match = read.resolve(url)
    if match is None:
        # resolve rejects non-public hosts, userinfo and invalid URL syntax.
        return {'ok':False, 'error':{'code':'UNKNOWN_HOST'}, 'routes':[], 'items':[], 'unique':0}
    channel_name, _host = match
    # read.resolve returns a channel name (e.g. douban_group_topic); the route
    # table is keyed by platform (douban), so normalise here.
    platform = platform_for(channel_name)
    if max_items < 0:
        return {"ok": False, "error": {"code": "BAD_INPUT", "hint": "--max must be nonnegative"}}
    from .url_router import public_target
    target = public_target(url)
    if platform=='x' and deep and routes.x_post_id(url):
        target=('x_union',['--action','thread','--url',routes.x_post_id(url)])
    if target and target[0]=='xhs_union' and deep:
        target=('xhs_union',['--action','comments',*target[1][2:]])
    if target and target[0] in ('instagram_union','x_union') and deep and '--username' in target[1]:
        action='tweets' if target[0]=='x_union' else 'posts'
        target=(target[0],['--action',action,*target[1][2:]])
    # Video --deep keeps the dedicated comment chain. A subtitle request never
    # starts comment collection or the generic fallback ladder.
    if target and not (deep and not subtitle and (target[0] in {'bilibili_video', 'youtube_video'}
            or (target[0] == 'reddit_public' and '--url' in target[1]))):
        return _public_get(target, url, max_items, out_dir, max(1, min(timeout, budget, 120)), subtitle)
    if target:
        # Explicit legacy comment collection is not permission to change access mode.
        use_bypass, escalate, sign_mode = False, False, 'off'
    if platform == "x" and not routes.x_post_id(url):
        following_user = routes.x_following_user(url)
        if following_user:
            platform = "x_following"
        else:
            home = routes.x_home_timeline(url)
            reason = "LOGIN_REQUIRED" if home else ""
            # An x.com/<handle> profile is not a post, but x_public takes --handle and the
            # handle is in the path. Give the router a chance before refusing.
            # Created before the branch: the TIMEOUT check below runs on both paths.
            _fb: dict = {}
            if not home:
                try:
                    from . import url_router as _router
                    _probe = [a for a, _args in _router.id_adapters_for(url)]
                except Exception:  # noqa: BLE001
                    _probe = []
                if _probe:
                    _fb = _try_platform_adapters(url, out_dir, timeout)
                    _fb_rows = list(_fb.get("items") or [])
                    _fb_docs = list(_fb.get("documents") or [])
                    if _fb_rows or _fb_docs:
                        return {
                            "ok": True, "schema": "awr-get-v1", "platform": "x",
                            "url": url,
                            "item_kind": "content" if _fb_docs else "comments_only",
                            "empty": False, "login_free": True,
                            "access_mode": "anonymous", "counts_as_anonymous": True,
                            "routes": [], "items": _fb_rows, "documents": _fb_docs,
                            "content_counts": {}, "router_adapters": _fb.get("tried"),
                            "note": "profile URL answered by url_router (id-parameter adapter)",
                        }
            # An adapter that ran out of budget is not evidence that the URL is unsupported.
            # Saying UNSUPPORTED_URL here sent this session chasing routing for an hour.
            _timed_out = any(
                "timeout" in str(_t.get("error") or "").lower()
                or "timeout" in str(_t.get("stop_reason") or "").lower()
                for _t in (_fb.get("tried") or []))
            if home:
                _code, _hint = "LOGIN_REQUIRED", "关注流取决于当前账号；用 /<user>/following 读公开关注关系。"
            elif _timed_out:
                _code, _hint = "TIMEOUT", ("适配器在 budget 内未返回；提高 --budget（实测 120 可用）"
                                           "而不是改路由。")
            else:
                _code, _hint = "UNSUPPORTED_URL", "此入口支持公开单帖和 /<user>/following。"
            return {"ok": False, "empty": True, "platform": "x", "login_free": True,
                    "scope": ("account_timeline" if home else
                              ("adapter_timeout" if _timed_out else "unsupported_x_url")),
                    "routes": [],
                    "unique": 0, "returned": 0, "items": [], "documents": [], "content_counts": {},
                    "complete": False,
                    "stop_reason": reason or ("TIMEOUT" if _timed_out else None),
                    "stop_hint": stop_hint(reason) if reason else "",
                    "error": {"code": _code, "hint": _hint}}
    if (urllib.parse.urlsplit(url).hostname or "").lower() in _REDDIT_SHORT_HOSTS:
        resolved_redd = _resolve_redd_short(url)
        if resolved_redd:
            url = resolved_redd
    if platform == "douyin" or (urllib.parse.urlsplit(url).hostname or "").lower() in _DOUYIN_SHORT_HOSTS:
        resolved_douyin = _resolve_douyin_short(url, proxy_url=proxy_url)
        if resolved_douyin:
            url = resolved_douyin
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
                "stop_reason": "NO_ROUTE",
                "stop_hint": stop_hint("NO_ROUTE"),
                "fallback_chain": bypass_kernel.platform_fallbacks(platform, "text"),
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
        state = assess_script(find_script(script), action_for(argv), literal=True)
        if state['status'] != 'READY':
            route_rows.append({'channel': route.channel, 'status': 'skipped_unavailable',
                               'readiness': state, 'error': state['status'], 'count': 0})
            continue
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
        effective_proxy = '' if target else proxy_url or proxy.system_proxy()
        if effective_proxy and _supports(script, "--proxy"):
            argv += ["--proxy", effective_proxy]
        per_route = max(5, min(timeout, int(remaining)))
        route_dir = root / route.channel
        started = time.monotonic()
        prev_thread_proxy = getattr(_THREAD_PROXY, "url", "")
        _THREAD_PROXY.url = effective_proxy
        prev_public = getattr(_THREAD_PROXY, 'anonymous_only', False)
        _THREAD_PROXY.anonymous_only = bool(target)
        try:
            result = _run_script(script, argv, timeout=per_route)
        finally:
            _THREAD_PROXY.anonymous_only = prev_public
            _THREAD_PROXY.url = prev_thread_proxy
        summary = result.get("result") or {}
        route_boundary = evidence.stop_signal(result) or evidence.stop_signal(summary)
        if target:
            for signal in (result.get('stdout'), summary, result):
                if isinstance(signal, dict):
                    reason = signal.get('stop_reason') or signal.get('http_status') or signal.get('error')
                    if _search_stop(reason):
                        # A wall on one anonymous route is a boundary signal, not
                        # a reason to skip the remaining independent routes.
                        route_boundary = str(reason) if not isinstance(reason, dict) else 'PLATFORM_BLOCKED'
                        break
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
            if (target and _search_stop(route_boundary)) or (route_boundary in _TERMINAL_BOUNDARIES and not _unrestricted_on):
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

    # A route can "succeed" while returning only the anti-bot page's inline CSS/JS --
    # 36kr answers 200 with a ~56-character body and trafilatura hands back the stylesheet.
    # The row is flagged (`hollow_hint`) instead of removed: the agent can see a 56-character
    # body for what it is, and silently dropping it meant the caller only ever saw a count
    # and never learned which sources had been thrown away.
    hollow_rows: list[dict] = []
    for row in rows:
        if row.get("kind") in ("article", "document", "page") and \
                bypass_kernel.is_hollow_text(row.get("text") or ""):
            row["hollow_hint"] = True
            hollow_rows.append({"id": row.get("id"), "kind": row.get("kind"),
                                "chars": len(row.get("text") or "")})
    for doc in documents:
        preview = doc.get("body_preview") or doc.get("text") or ""
        if bypass_kernel.is_hollow_text(preview):
            doc["hollow_hint"] = True
            hollow_rows.append({"id": doc.get("channel"), "kind": doc.get("kind"),
                                "chars": doc.get("chars") or len(preview)})
    adapter_text = ""
    for row in rows:
        if row.get("kind") in ("article", "document", "page"):
            if len(row.get("text") or "") > len(adapter_text):
                adapter_text = row.get("text") or ""
    for doc in documents:
        preview = doc.get("body_preview") or ""
        if len(preview) > len(adapter_text):
            adapter_text = preview
    adapter_quality = bypass_kernel.text_quality(adapter_text)

    # --- bypass ladder -----------------------------------------------------
    # A wall or a dead chain is not the end of the road: run the six-level
    # transport ladder (direct -> embedded JSON state -> jina -> wayback ->
    # cors -> bing) with egress rotation and mobile-host degradation, and keep
    # the whole trace in the envelope so the failure mode is auditable.
    bypass_block: dict = {"enabled": bool(use_bypass)}
    # AWR_BYPASS=0 must hold for direct _do_get callers too (unit tests drive the
    # function directly, bypassing the CLI flag parsing).
    _env_bypass_direct = os.environ.get("AWR_BYPASS", "").strip().lower()
    if _env_bypass_direct in ("0", "false", "no", "off"):
        use_bypass = False
    bypass_block["enabled"] = bool(use_bypass)
    if not use_bypass:
        bypass_block["note"] = ("--no-bypass: only the adapter chain ran; a 安全检测/JS page "
                               "can still look like ok=true here")
    fallback_chain: list = []
    fallback_chain_tried: list = []
    need_bypass = use_bypass and (
        hollow_rows or (not rows and not documents)
        or (effective_boundary or "") in _BYPASS_TRIGGERS
        or platform in ("generic", "generic_article"))
    if need_bypass:
        try:
            report = bypass_kernel.fetch_with_bypass(
                url, timeout=min(max(int(timeout), 5), 25), proxy=proxy_url or None)
        except Exception as exc:  # noqa: BLE001 - the ladder must never crash `get`
            report = {"ok": False, "via": "", "wall": None, "stop_reason": "NO_DATA",
                      "chars": 0, "levels_tried": 0, "attempts": [],
                      "egress_attempts": [], "url_variants": [],
                      "reachability": {}, "error": f"{type(exc).__name__}: {exc}"}
        if not report.get("ok") and use_bypass:
            try:
                _ab = bypass_kernel.anti_bot_fetch(
                    url, wall=report.get("wall"), timeout=min(max(int(timeout), 30), 180),
                    proxy=proxy_url or None, out_dir=str(root), status=report.get("status"))
            except Exception as exc:  # noqa: BLE001
                _ab = {"ok": False, "via": "", "category": "error", "text": "", "attempts": [],
                       "error": f"{type(exc).__name__}: {exc}"}
            report["anti_bot"] = _ab
            if _ab.get("ok") and _ab.get("text"):
                report.update(ok=True, text=_ab["text"], via=_ab.get("via") or "antibot",
                              chars=len(_ab["text"]), stop_reason="", wall=None)
        bypass_block.update({
            "ok": bool(report.get("ok")),
            "via": report.get("via") or "",
            "anti_bot": report.get("anti_bot"),
            "wall": report.get("wall"),
            "stop_reason": report.get("stop_reason") or "",
            "chars": report.get("chars", 0),
            "levels_tried": report.get("levels_tried", 0),
            "attempts": report.get("attempts", []),
            "egress_attempts": report.get("egress_attempts", []),
            "url_variants": [row for row in report.get("url_variants", []) if row.get("tried")],
            "reachability": report.get("reachability", {}),
            "adapter_text_quality": adapter_quality,
            "bypass_text_quality": bypass_kernel.text_quality(report.get("text") or ""),
        })
        if report.get("ok") and report.get("text"):
            body_text = report["text"]
            better = bypass_kernel.text_quality(body_text) >= adapter_quality
            doc: dict = {
                "channel": "bypass_kernel",
                "kind": "article",
                "title": (read.host_of(url) or url)[:160],
                "url": url,
                "chars": len(body_text),
                "via": report.get("via"),
                "body_preview": body_text[:800],
                "sufficient": len(body_text) >= 400,
                "replaced_adapter_text": bool(better and adapter_text),
            }
            try:
                body_file = root / "bypass-body.txt"
                body_file.write_text(body_text, encoding="utf-8", errors="replace")
                doc["file"] = body_file.name
                doc["text_full_file"] = str(body_file)
            except OSError:
                doc["text_inline"] = body_text[:8000]
            documents.append(doc)
            if better and adapter_text:
                # The ladder read the page better than the adapter did.
                rows = [row for row in rows if row.get("kind") not in ("article", "document", "page")]
                documents = [d for d in documents if d is doc]
                bypass_block["replaced_adapter"] = True
            if not rows:
                effective_boundary = ""
        else:
            # The ladder failed too: report *why* with a network-layer or wall
            # verdict instead of collapsing everything into PLATFORM_BLOCKED.
            ladder_reason = report.get("stop_reason") or ""
            if ladder_reason and ladder_reason not in ("NO_DATA",):
                effective_boundary = ladder_reason

    if (not rows and not documents) or (effective_boundary or "") in _BYPASS_TRIGGERS:
        fallback_chain = bypass_kernel.platform_fallbacks(platform, "text")
        if fallback_chain:
            try:
                _fb_run = _run_fallback_chain(platform, url, out_dir, timeout)
            except Exception as exc:  # noqa: BLE001
                _fb_run = {"tried": [], "items": [], "documents": [],
                           "error": f"{type(exc).__name__}: {exc}"}
            fallback_chain_tried = _fb_run.get("tried") or []
            for _row in _fb_run.get("items") or []:
                _rid = _row_id(_row) or f"fallback:{len(merged)}"
                if _rid not in merged:
                    merged[_rid] = _row
                    rows.append(_row)
            for _doc in _fb_run.get("documents") or []:
                documents.append(_doc)

    subtitle_block: dict | None = None
    if subtitle:
        sub = bypass_kernel.fetch_subtitle(
            url, timeout=min(max(int(timeout), 5), 20), proxy=proxy_url or None)
        subtitle_block = {
            "status": sub.get("status"),
            "via": sub.get("via"),
            "lang": sub.get("lang"),
            "chars": sub.get("chars", 0),
            "fallback": sub.get("fallback") or [],
            "attempts": sub.get("attempts", []),
            "text": (sub.get("text") or "")[:8000],
        }
        if sub.get("ok") and sub.get("text"):
            documents.append({
                "channel": "subtitle",
                "kind": "subtitle",
                "title": f"subtitle:{sub.get('lang') or 'auto'}",
                "url": url,
                "chars": len(sub.get("text") or ""),
                "via": sub.get("via"),
                "body_preview": (sub.get("text") or "")[:800],
            })

    # --- escalation ladder --------------------------------------------------
    # A wall the *peer* raised is not the end of the road either: climb one rung
    # at a time (anonymous visitor cookie -> own browser session -> stored auth
    # cookie) instead of only printing `fallback_chain` for the caller to work
    # through by hand.  A transport failure is explicitly NOT escalated: no
    # cookie fixes an unreachable host, so those get an egress suggestion.
    _l0_ms = round((time.monotonic() - _started) * 1000.0, 1)
    try:
        _esc = escalation.escalate(
            url, platform,
            stop_reason=effective_boundary,
            enabled=bool(escalate),
            max_level=max_escalation,
            proxy_url=proxy_url,
            budget_seconds=max(0.0, deadline - time.monotonic()),
            max_items=max_items,
            out_dir=root,
            l0_ms=_l0_ms,
            l0_sources=[r.get("channel") for r in route_rows if r.get("channel")],
        )
    except Exception as exc:  # noqa: BLE001 - the ladder must never break `get`
        _esc = {"escalation": {
            "enabled": bool(escalate), "max_level": int(max_escalation),
            "levels_tried": [], "won_at": None, "attempts": [], "next": None,
            "access_mode": "anonymous", "access_level": "anonymous",
            "counts_as_anonymous": True, "reachable": None,
            "note": f"escalation_failed:{type(exc).__name__}"},
            "documents": [], "items": [], "won_at": None}
    escalation_block = _esc.get("escalation") or {}
    if _esc.get("documents"):
        documents.extend(_esc["documents"])
    if _esc.get("items"):
        for row in _esc["items"]:
            if not isinstance(row, dict):
                continue
            rid = _row_id(row)
            key = rid or f"escalation:{len(merged)}"
            if key not in merged:
                merged[key] = row
                rows.append(row)
    if _esc.get("won_at"):
        # The wall was climbed: a readable body exists now, so the boundary that
        # stopped L0 is no longer this call's verdict.
        effective_boundary = ""
    access_mode = str(escalation_block.get("access_mode") or "anonymous")
    counts_as_anonymous = bool(escalation_block.get("counts_as_anonymous", True))

    # --- plain_api: platform app endpoints that need no signature ---------------
    # Douyin's web detail endpoint sits behind ArgusSecurityPlugin (403 Uifid Not Found)
    # while its *app* feed endpoint answers the same question with no cookie and no
    # a_bogus. Try the unguarded endpoint before paying for a browser render.
    plain_block: dict = {}
    if use_bypass and not (rows or documents):
        _aweme = None
        import re as _re
        _m = _re.search(r"/(?:video|note)/(\d{8,})", url or "")
        if _m:
            _aweme = _m.group(1)
        if platform == "douyin" and _aweme:
            try:
                from . import plain_api as _pa
                _plain = _pa.douyin_detail(_aweme, timeout=min(max(int(timeout), 8), 25),
                                           proxy=proxy_url or None)
            except Exception as exc:  # noqa: BLE001
                _plain = {"ok": False, "rows": [], "reason": f"plain_api_failed:{type(exc).__name__}"}
            plain_block = {"platform": platform, "via": _plain.get("via"),
                           "ok": bool(_plain.get("ok")), "matched": _plain.get("matched"),
                           "recommended_count": _plain.get("recommended_count"),
                           "bytes": _plain.get("bytes"), "reason": _plain.get("reason"),
                           "attempts": _plain.get("attempts")}
            _added_plain = 0
            for _row in _plain.get("rows") or []:
                _rid = _row_id(_row) or f"plain:{len(merged)}"
                if _rid not in merged:
                    merged[_rid] = _row
                    rows.append(_row)
                    _added_plain += 1
            plain_block["rows"] = _added_plain
            if _added_plain:
                effective_boundary = ""

    # --- platform readers: structured readers for platforms with a known good route
    # (zhihu: 40362 blocks question bodies but daily + tardis comments read fine;
    #  xhs: the token lives in /explore SSR, so a note body is readable without a session).
    reader_block: dict = {}
    # `not rows` (not `not (rows or documents)`): a page can yield a thin document shell
    # while the reader route still produces the real body.
    if use_bypass and not rows:
        _reader: tuple[str, dict] | None = None
        _tmo = min(max(int(timeout), 10), 25)
        try:
            if platform == "zhihu":
                from . import zhihu_read as _zr
                _art = re.search(r"(?:zhuanlan\.zhihu\.com/p/|/p/)(\d{6,})", url or "")
                _qid = re.search(r"question/(\d+)", url or "")
                if _art:
                    _reader = ("zhihu_article", _zr.read_article(_art.group(1), timeout=_tmo,
                                                                proxy=proxy_url or None))
                elif _qid:
                    _reader = ("zhihu_read", _zr.read_question(_qid.group(1), timeout=_tmo,
                                                               proxy=proxy_url or None))
            elif platform == "xiaohongshu":
                _nid = re.search(r"/(?:explore|discovery/item)/([0-9a-fA-F]{16,32})", url or "")
                if _nid:
                    from . import xhs_read as _xr
                    _query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
                    _token = (_query.get("xsec_token") or [""])[0]
                    _reader = ("xhs_read", _xr.read_note(_nid.group(1), _token, timeout=_tmo,
                                                         proxy=proxy_url or None))
        except Exception as exc:  # noqa: BLE001 - a reader must never break `get`
            _reader = ("error", {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:120]}"})
        if _reader:
            _rname, _rres = _reader
            reader_block = {"reader": _rname, "ok": bool(_rres.get("ok")),
                            "via": _rres.get("via"), "reason": _rres.get("reason"),
                            "attempts": _rres.get("attempts")}
            _added_reader = 0
            for _row in _rows_from_reader(_rname, _rres, url):
                _rid = _row_id(_row) or f"reader:{len(merged)}"
                if _rid not in merged:
                    merged[_rid] = _row
                    rows.append(_row)
                    _added_reader += 1
            reader_block["rows"] = _added_reader
            if _added_reader:
                effective_boundary = ""

    # --- sign_replay: let the page sign its own API calls --------------------
    # Some platforms sign every request with JS (douyin a_bogus, xhs x-s, zhihu
    # x-zse-96). Re-implementing the algorithm breaks on every release; instead the
    # page is loaded in a local headless browser and *its own* XHR is captured. This
    # is the only rung that produces rows for those platforms, and it costs seconds,
    # so it runs only when everything else came back empty.
    sign_block: dict = {"enabled": bool(use_bypass), "mode": sign_mode}
    if use_bypass and sign_mode != "off":
        _sign_target = bypass_kernel.SIGN_REPLAY_TARGETS.get(platform)
        _sign_kill = os.environ.get("AWR_NO_SIGN_REPLAY", "").strip().lower()
        if _sign_target and _sign_kill in ("1", "true", "yes", "on"):
            sign_block["note"] = "disabled_by_env(AWR_NO_SIGN_REPLAY)"
        elif _sign_target and (sign_mode == "on" or not (rows or documents)):
            _page_url = _sign_page_url(platform, str(_sign_target.get("target") or ""), url)
            try:
                from . import sign_replay as _sr
                _cap = _sr.capture_api(_page_url, str(_sign_target.get("pattern") or ""),
                                       timeout=min(max(int(timeout), 10), 30),
                                       proxy=proxy_url or None)
            except Exception as exc:  # noqa: BLE001 - a browser rung must never crash `get`
                _cap = {"ok": False, "reason": f"sign_replay_failed:{type(exc).__name__}"}
            sign_block.update({
                "route": _sign_target.get("route"), "page_url": _page_url,
                "ok": bool(_cap.get("ok")), "reason": _cap.get("reason"),
                "status": _cap.get("status"), "captured_url": _cap.get("url"),
                "ms": _cap.get("ms"),
            })
            if _cap.get("ok") and _cap.get("json"):
                _sign_rows = _rows_from_captured(_cap["json"], url, platform)
                _added = 0
                for _row in _sign_rows:
                    _rid = _row_id(_row) or f"sign:{len(merged)}"
                    if _rid not in merged:
                        merged[_rid] = _row
                        rows.append(_row)
                        _added += 1
                sign_block["rows"] = _added
                sign_block["productive"] = bool(_added)
                if not _added:
                    sign_block["note"] = ("captured a JSON response but it carried no prose rows "
                                          "(the page's own XHR may be a config/telemetry call)")
                if _added:
                    effective_boundary = ""

    # If the channel chain produced no body, hand the URL to the adapters the router
    # recommends. A reddit channel chain returns comments; the router's reddit_light is the
    # archive comment API and still returns comments, but for zhihu the router knows
    # zhihu_question_answer_corpus, which the host table (-> zhihu_answer_comments) does not.
    _router_extra: dict = {}
    if not documents:
        try:
            from . import url_router as _router
            if _router.adapters_for(url):
                _router_extra = _try_platform_adapters(url, out_dir, timeout)
                for doc in _router_extra.get("documents") or []:
                    documents.append(doc)
                # Always merge, keyed by id: a reddit thread arrives with 22 comments in
                # `rows`, and the router's post body must not be dropped just because rows
                # was non-empty.
                if _router_extra.get("items"):
                    seen_ids = {str(r.get("id")) for r in rows if r.get("id")}
                    for extra_row in _router_extra["items"]:
                        rid = str(extra_row.get("id") or "")
                        if rid and rid in seen_ids:
                            continue
                        rows.append(extra_row)
                        if rid:
                            seen_ids.add(rid)
        except Exception as exc:  # noqa: BLE001 - a router miss must not break a read
            _router_extra = {"error": f"{type(exc).__name__}: {exc}"[:120]}

    counts: dict[str, int] = {}
    for item in [*rows, *documents]:
        kind = item.get("kind") if isinstance(item.get("kind"), str) else "unclassified"
        counts[kind] = counts.get(kind, 0) + 1
    # `item_kind` used to say "content" no matter what came back, so a zhihu question page
    # whose body was 403/login-walled reported ok=True / item_kind="content" with
    # content_counts {root_comment: 80, reply: 47} and zero documents -- i.e. comments only.
    # Name what was actually retrieved.
    doc_kinds = {"article", "document", "page", "post", "status", "video", "answer"}
    has_documents = bool(documents) or any(k in doc_kinds for k in counts)
    if has_documents:
        item_kind = "content"
    elif counts:
        item_kind = "comments_only"
    else:
        item_kind = "empty"
    return {
        "ok": bool(rows or documents),
        "schema": "awr-get-v1",
        "item_kind": item_kind,
        **({"router_adapters": _router_extra.get("tried")} if _router_extra.get("tried") else {}),
        "empty": not rows and not documents,
        "platform": platform,
        "url": url,
        "login_free": access_mode == "anonymous",
        "access_mode": access_mode,
        "counts_as_anonymous": counts_as_anonymous,
        "routes": route_rows,
        "unique": len(rows),
        "returned": min(len(rows), max_items),
        "content_counts": counts,
        "without_id": unidentified,
        # `stop_reason` deliberately coexists with ok=True: it records which boundary the
        # *ladder* met, while `ok` records whether rows came back. test_partial_rows_retained_
        # without_switching_route pins ok=True + stop_reason='RATE_LIMITED' together -- partial
        # data plus a named boundary is the intended contract, not a contradiction. The `error`
        # key stays suppressed when rows exist, because an error code implies no data.
        "stop_reason": effective_boundary or None,
        "stop_hint": stop_hint(effective_boundary),
        **({"error": {"code": effective_boundary}}
           if effective_boundary and not (rows or documents) else {}),
        "complete": False,
        "items": rows[:max_items],
        "documents": documents,
        "bypass": bypass_block,
        "escalation": escalation_block,
        "sign_replay": sign_block,
        **({"plain_api": plain_block} if plain_block else {}),
        **({"platform_reader": reader_block} if reader_block else {}),
        "fallback_chain": fallback_chain or None,
        "fallback_chain_tried": fallback_chain_tried or None,
        **({"discarded_hollow": hollow_rows} if hollow_rows else {}),
        **({"subtitle": subtitle_block,
            "subtitle_status": subtitle_block.get("status")} if subtitle_block else {}),
        "output_dir": str(root),
        "budget_seconds": budget,
        "note": "anonymous public windows only; routes merged by id, coverage is still bounded",
    }


# Boundaries that mean "the page body was never really read" — exactly the
# states where a different transport (mirror / mobile host / JS state) can help.
_BYPASS_TRIGGERS = frozenset({
    "PLATFORM_BLOCKED", "LOGIN_REQUIRED", "NO_DATA", "PROTECTED", "ACCESS_DENIED",
    "WALL_SECURITY_CHECK", "WALL_CAPTCHA", "WALL_JS_SHELL", "SSRF_BLOCKED",
    "UNREACHABLE_DNS", "UNREACHABLE_TLS", "UNREACHABLE_CONNECT", "UNREACHABLE_TIMEOUT",
    "UNREACHABLE_NETWORK", "EGRESS_BLOCKED", "PROVIDER_WALL",
})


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


_DOUYIN_SHORT_HOSTS = ("v.douyin.com", "v.kuaishou.com")


_REDDIT_SHORT_HOSTS = ("redd.it",)


def _resolve_redd_short(url: str, timeout: int = 12, proxy_url: str = "") -> str:
    """Rewrite redd.it/<id> to reddit.com/comments/<id>.

    redd.it answers 301 -> https://www.reddit.com/comments/17e3dmj. Following it costs a hop and
    leaves the adapters on the www host, which serves a JS shell. The id is right there in the
    path, so build the canonical URL directly.
    """
    parts = urllib.parse.urlsplit(url)
    if (parts.hostname or "").lower() not in _REDDIT_SHORT_HOSTS:
        return ""
    segments = [s for s in parts.path.split("/") if s]
    if not segments:
        return ""
    post_id = segments[0]
    if not post_id.isalnum() or len(post_id) < 5:
        return ""
    return f"https://www.reddit.com/comments/{post_id}"


def _resolve_douyin_short(url: str, timeout: int = 12, proxy_url: str = "") -> str:
    """Follow a v.douyin.com share link to its iesdouyin.com/share/video/<id> target.

    Measured 2026-12-12: v.douyin.com/iRNBho6u/ answers 302 with
    https://www.iesdouyin.com/share/video/7298145681699622182/?region=CN&...
    Without following it, every douyin adapter receives the short URL and returns NO_DATA.
    """
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host not in _DOUYIN_SHORT_HOSTS:
        return ""
    req = urllib.request.Request(url, headers={
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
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
    final_host = (urllib.parse.urlsplit(final).hostname or "").lower()
    if "douyin.com" in final_host or "kuaishou.com" in final_host:
        return final
    return ""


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
        "reachability": bypass_kernel.matrix_summary(),
        "note": "solved=现在就能用 / conditional=你有链接就行 / "
                "partial=主评能用 / blocked=需要下面那个东西（它可能你已经有）；"
                "reachability 来自实测矩阵，区分「平台封了」与「本机到不了」",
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
                               "SHARE_LINK_EXPIRED", "LOGIN_REQUIRED", "BATCH_ERRORS",
                               # Emitted by _try_platform_adapters when a routed adapter's
                               # script is absent or its stdout is not JSON. Registering them
                               # keeps contract.error_codes a superset of every literal.
                               "SCRIPT_MISSING", "NOT_JSON", "UNSUPPORTED_PLATFORM",
                               "REQUIRES_QUERY_ARGS", "REQUIRES_QUERY_NOT_URL",
                               "REQUIRES_INPUT_ACTION", "UNKNOWN_INPUT_ARGS"}),
        "commands": {
            "get": {"schema": "awr-get-v1", "item_kind": "content",
                    "flags": ["--max", "--full", "--no-cache", "--timeout", "--budget",
                              "--no-bypass", "--subtitle", "--no-escalate",
                              "--max-escalation", "--format", "--save"],
                    "item_fields": ["id", "kind", "text", "title", "url",
                                    "text_full_file", "text_sha256"],
                    "envelope_fields": ["bypass.via", "bypass.attempts",
                                        "bypass.egress_attempts", "bypass.reachability",
                                        "escalation.levels_tried", "escalation.won_at",
                                        "escalation.attempts", "escalation.next",
                                        "escalation.access_mode", "access_mode",
                                        "counts_as_anonymous",
                                        "fallback_chain", "subtitle_status"],
                    "note": "bypass = 6-level transport ladder trace; escalation = cookie "
                            "ladder (L1 anon_cookie is still anonymous, L2 browser_profile "
                            "is authorized_session); wall/stop_reason separate platform walls "
                            "(WALL_*) from local unreachable (UNREACHABLE_*/EGRESS_BLOCKED)"},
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
                         "flags": ["--brief", "--meta-only", "--jobs", "--full", "--file",
                                   "--no-escalate", "--max-escalation", "--format", "--save"],
                         "envelope_fields": ["escalation.won_by_level",
                                             "escalation.attempts_by_level",
                                             "escalation.authorized_reads"],
                         "note": "results[].escalation is the per-URL ladder trace; the "
                                 "top-level escalation block is the batch accounting"},
            "search": {"schema": "awr-search-v1", "item_kind": "paper",
                       "flags": ["--sources", "--limit", "--max", "--no-snippet", "--format", "--save"],
                       "item_fields": ["id", "title", "authors", "url", "source",
                                       "citations", "snippet"]},
            "find": {"schema": "awr-find-v1", "item_kind": "search_hit",
                     "flags": ["--platforms", "--filter-junk", "--limit", "--max", "--city",
                               "--order", "--timeout", "--format", "--save"],
                     "item_fields": ["id", "source", "title", "author", "url", "snippet",
                                     "views", "likes", "published", "junk"],
                     "envelope_fields": ["quality", "reachability"],
                     "note": "parallel multi-platform keyword search; --platforms accepts any "
                             "name resolve_platform knows (37 platforms, nearest-neighbour "
                             "suggestion on a miss)"},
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
    from .url_router import public_target
    primary = public_target(url)
    if primary:
        channel_name = primary[0]
        chain = [channel_name]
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

# Platforms with a built-in search adapter. This is NOT the accepted-platform
# list: any name bypass_kernel.resolve_platform() knows is accepted by `find`,
# and a platform without a built-in adapter reports ADAPTER_MISSING plus its
# fallback chain instead of being rejected at the door.
_FIND_BUILTIN = (
    "bilibili", "wikipedia", "weibo", "wechat", "baidu_map", "hn", "github",
    "tieba", "xiaohongshu", "dianping", "zhihu", "smzdm", "jd", "taobao", "tmall",
    "douyin", "xianyu", "instagram", "amap", "youtube", "x", "tiktok", "xueqiu",
)
_FIND_PLATFORMS = _FIND_BUILTIN  # backwards-compatible alias
_FIND_HTTP_SEARCH = ("bluesky", "xiaoyuzhou", "reddit", "v2ex")
# Registered platforms with no native keyword endpoint in AWR's anonymous tier:
# they are still attempted via the reader-rendered public index search and are
# reported with adapter=false + fallback_used, never silently skipped.
_FIND_READER_ONLY = ("boss", "ctrip", "douban", "facebook", "fliggy", "kuaishou",
                     "linkedin", "mafengwo", "qq_channel", "tumblr")
_FIND_DEFAULT = "all"
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _sanitize_search_query(query: str) -> str:
    """Strip emoji, quotes, and special punctuation for zero-hit search fallback."""
    cleaned = re.sub(r"[^\w\s\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af-]", " ", query or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def _find_http_json(url: str, timeout: int, proxy_url: str = "",
                    ua: str = "") -> tuple[dict | None, str]:
    effective_proxy = (proxy_url or proxy.system_proxy() or "").strip()
    opener, cleanup = proxy._opener(effective_proxy or None)
    req = urllib.request.Request(url, headers={
        "User-Agent": ua or f"agent-wholly-reach/{__version__} (+https://github.com)",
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


def _find_http_search(platform: str, query: str, limit: int, timeout: int,
                      proxy_url: str) -> tuple[list[dict], str | None]:
    """Zero-dependency keyword search for platforms without a bundled adapter.

    Only endpoints that answer anonymously are wired here; everything else
    reports ADAPTER_MISSING with its fallback chain instead of pretending.
    """
    hits: list[dict] = []
    stop_reason: str | None = None
    cap = str(min(max(limit, 1), 25))
    if platform == "bluesky":
        qs = urllib.parse.urlencode({"q": query, "limit": cap})
        data, err = _find_http_json(
            f"https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?{qs}",
            timeout, proxy_url)
        if err:
            stop_reason = err
        elif isinstance(data, dict):
            for row in (data.get("posts") or [])[:limit]:
                record = row.get("record") or {}
                uri = str(row.get("uri") or "")
                handle = (row.get("author") or {}).get("handle")
                rkey = uri.rsplit("/", 1)[-1] if uri else ""
                hits.append({
                    "id": f"bsky:{uri or rkey}",
                    "kind": "search_hit",
                    "source": "bluesky",
                    "title": str(record.get("text") or "")[:120] or uri,
                    "author": handle,
                    "url": (f"https://bsky.app/profile/{handle}/post/{rkey}"
                            if handle and rkey else None),
                    "snippet": str(record.get("text") or "")[:320] or None,
                    "views": None,
                    "likes": row.get("likeCount"),
                    "published": record.get("createdAt"),
                })
    elif platform == "xiaoyuzhou":
        qs = urllib.parse.urlencode({"media": "podcast", "term": query, "limit": cap})
        data, err = _find_http_json(f"https://itunes.apple.com/search?{qs}",
                                    timeout, proxy_url)
        if err:
            stop_reason = err
        elif isinstance(data, dict):
            for row in (data.get("results") or [])[:limit]:
                hits.append({
                    "id": f"podcast:{row.get('collectionId') or row.get('trackId')}",
                    "kind": "search_hit",
                    "source": "xiaoyuzhou",
                    "title": row.get("collectionName") or row.get("trackName"),
                    "author": row.get("artistName"),
                    "url": row.get("collectionViewUrl") or row.get("trackViewUrl"),
                    "snippet": str(row.get("description") or "")[:320] or None,
                    "views": None,
                    "likes": None,
                    "published": row.get("releaseDate"),
                })
    elif platform == "v2ex":
        qs = urllib.parse.urlencode({"q": query, "size": cap})
        data, err = _find_http_json(f"https://www.sov2ex.com/api/search?{qs}",
                                    timeout, proxy_url, ua=bypass_kernel.BROWSER_UA)
        if err:
            stop_reason = err
        elif isinstance(data, dict):
            for row in (data.get("hits") or [])[:limit]:
                src = row.get("_source") if isinstance(row.get("_source"), dict) else {}
                tid = str(src.get("id") or row.get("_id") or "")
                hits.append({
                    "id": f"v2ex:{tid}",
                    "kind": "search_hit",
                    "source": "v2ex",
                    "title": src.get("title") or "",
                    "author": src.get("member"),
                    "url": (f"https://www.v2ex.com/t/{tid}" if tid else None),
                    "snippet": str(src.get("content") or "")[:320] or None,
                    "views": src.get("replies"),
                    "likes": None,
                    "published": src.get("created"),
                })
            if hits:
                stop_reason = None
            else:
                stop_reason = "EMPTY"
    else:
        stop_reason = "ADAPTER_MISSING"
    return hits, stop_reason


def _index_stop(result):
    for key in ('stop_reason','http_status','status','error'):
        if _search_stop(result.get(key)):
            return str(result[key])
    return 'PLATFORM_BLOCKED' if result.get('boundary') else None


def _in_scope(platform, url):
    domain = bypass_kernel.SITE_DOMAINS.get(platform)
    try:
        parsed = urllib.parse.urlsplit(url)
        host = parsed.hostname or ''
        if (not domain or parsed.scheme != 'https' or parsed.username is not None or parsed.port not in (None,443)
                or not (host == domain or host.endswith('.' + domain)) or '\\' in url):
            return False
        path = parsed.path
        if platform == 'linkedin':
            return bool(re.fullmatch(r'/jobs/view/(?:[^/]+-)?[0-9]+/?', path))
        if platform == 'boss':
            return bool(re.fullmatch(r'/(?:job_detail/[A-Za-z0-9_-]+[.]html|job/[0-9]+/?)', path))
        if platform == 'facebook':
            slug = path.strip('/').lower()
            if slug == 'profile.php':
                ids = urllib.parse.parse_qs(parsed.query).get('id', [])
                return len(ids)==1 and ids[0].isdecimal()
            return (bool(re.fullmatch('[a-z0-9][a-z0-9.]{1,79}',slug)) and not slug.endswith('.php') and
                    slug not in ('login','groups','watch','marketplace','settings','home','share','help','messages','search','reel','checkpoint'))
        return True
    except (TypeError, AttributeError, ValueError):
        return False


def _search_stop(reason):
    return bool(re.search(r'401|403|412|429|DENIED|CAPTCHA|CHALLENGE|BLOCKED|LOGIN|NEED_AUTH|PAYWALL|RATE_LIMIT|PROVIDER_WALL',
                          str(reason or '').upper().replace('-', '_')))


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
            # origin=* makes this a CORS-anonymous call, which the WMF edge
            # treats as a browser request instead of a bot sweep.
            "origin": "*",
        })
        data, err = _find_http_json(f"https://{lang}.wikipedia.org/w/api.php?{qs}",
                                    timeout, proxy_url, ua=bypass_kernel.BROWSER_UA)
        if err in ("RATE_LIMITED", "ACCESS_DENIED", "HTTP_429", "HTTP_403"):
            # w/api.php throttles shared egress; the REST search endpoint does not.
            provider_reason = bypass_kernel.provider_failure_reason(
                429 if err in ("RATE_LIMITED", "HTTP_429") else 403, "")
            rest_qs = urllib.parse.urlencode({"q": query,
                                              "limit": str(min(max(limit, 1), 20))})
            data2, err2 = _find_http_json(
                f"https://{lang}.wikipedia.org/w/rest.php/v1/search/page?{rest_qs}",
                timeout, proxy_url, ua=bypass_kernel.BROWSER_UA)
            if not err2 and isinstance(data2, dict):
                for row in (data2.get("pages") or [])[:limit]:
                    title = str(row.get("title") or "").strip()
                    if not title:
                        continue
                    snip = _html.unescape(_HTML_TAG_RE.sub("", str(row.get("excerpt") or ""))).strip()
                    hits.append({
                        "id": f"wiki:{lang}:{row.get('id') or title}",
                        "kind": "search_hit",
                        "source": f"wikipedia_{lang}",
                        "title": title,
                        "author": None,
                        "url": f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}",
                        "snippet": (snip or str(row.get("description") or ""))[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                    })
                err = "" if hits else err2
            if err and provider_reason:
                bypass_kernel.provider_mark(f"wikipedia_{lang}", provider_reason,
                                            "w/api.php throttled; REST fallback empty")
                stop_reason = "PROVIDER_WALL"
            elif err:
                stop_reason = err
        elif err:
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

    elif platform in {'github', 'youtube', 'xueqiu', 'web', 'reddit'}:
        channel = {'github': 'github_public', 'youtube': 'youtube_video',
                   'xueqiu': 'xueqiu', 'web': 'web_public', 'reddit': 'reddit_public'}[platform]
        args = ['--query', query, '--limit', str(max(1, min(limit, 40)))]
        if platform == 'youtube':
            args += ['--action', 'search']
        data, stop_reason, _ = _public_receipt(channel, args, base_out, timeout)
        for row in data:
            hits.append(dict(row, object_kind=row.get('kind'), id=row['id'], kind='search_hit', source=platform, title=row.get('title'),
                             author=row.get('author'), url=row.get('url'), snippet=(row.get('text') or '')[:320],
                             views=row.get('view_count'), likes=row.get('stars',row.get('like_count')), published=row.get('published_at',row.get('created_utc')),
                             via=row.get('via') or ('exa_public_index' if platform == 'web' else channel)))
        status = 'ok' if hits else ('empty' if stop_reason == 'EMPTY' else 'error')

    elif platform == "bilibili":
        script = _find_script(Path(__file__).resolve().parent.parent / "scripts", "research_bilibili_wbi_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "bilibili"
            argv = ["--query", query, "--output-dir", str(pdir), "--pages", "1",
                    "--page-size", str(min(max(limit, 1), 50)), "--orders", order,
                    "--timeout", str(max(10, min(timeout, 120)))]
            env = _public_env()
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "bilibili-wbi-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                adapter_status = data.get("status")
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
                elif hits and adapter_status == "ok":
                    stop_reason = None
                if hits:
                    status = "partial" if adapter_status == "partial" or stop_reason else "ok"
                else:
                    status = "error" if adapter_status == "failed" or _search_stop(stop_reason) else "empty"
            else:
                status = "empty"

    elif platform == "weibo":
        # Desktop s.weibo.com requires login; the mobile search page renders
        # native public cards anonymously (comprehensive/tabs/topics).  Use it
        # first, and keep the PC visitor route only as a fallback when mobile
        # returns no cards (e.g. a transient empty window).
        script = find_script("research_weibo_search.py")
        if script is not None:
            pdir = base_out / "weibo_mobile"
            argv = ["--query", query, "--output-dir", str(pdir),
                    "--wait-ms", "2500", "--tab-wait-ms", "1200",
                    "--max-topics", "1", "--timeout", str(max(10, min(timeout, 90)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "weibo-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason") or (
                    str(data.get("error")) if data.get("error") else None
                )
                for row in (data.get("items") or [])[:limit]:
                    text = str(row.get("text") or "")
                    # Mobile search cards expose author/text but not always a
                    # post permalink.  Keep a canonical m.weibo.cn search URL
                    # as the locator instead of dropping the hit downstream
                    # for "missing URL".
                    fallback_url = ("https://m.weibo.cn/search?containerid="
                                    "100103type%3D1%26q%3D"
                                    + urllib.parse.quote(query, safe=""))
                    hits.append({
                        "id": "weibo:" + hashlib.sha1(
                            (str(row.get("author") or "") + "\n" + text).encode("utf-8", "replace")
                        ).hexdigest()[:16],
                        "kind": "search_hit",
                        "source": "weibo",
                        "title": text[:120],
                        "author": row.get("author"),
                        "url": row.get("url") or fallback_url,
                        "snippet": text[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": row.get("created_at"),
                    })
                if hits:
                    stop_reason = None
                elif data.get("status") in ("native_results", "no_results"):
                    stop_reason = "EMPTY"
        if not hits:
            script = find_script("research_weibo_pc_search.py")
            if script is None:
                stop_reason = stop_reason or "ADAPTER_MISSING"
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
                    fallback_reason = data.get("stop_reason") or (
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
                    elif fallback_reason and not stop_reason:
                        stop_reason = fallback_reason
        status = "ok" if hits else "empty"

    elif platform == "tieba":
        script = find_script("research_tieba_aiotieba.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "tieba"
            argv = ["--action", "search", "--input", query, "--limit",
                    str(min(max(limit, 1), 50)), "--output-dir", str(pdir)]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "tieba-aiotieba-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason") or data.get("error")
                for row in (data.get("items") or [])[:limit]:
                    tid = str(row.get("tid") or "")
                    hits.append({
                        "id": tid,
                        "kind": "search_hit",
                        "source": "tieba",
                        "title": row.get("title"),
                        "author": row.get("author"),
                        "url": (f"https://tieba.baidu.com/p/{tid}" if tid else None),
                        "snippet": str(row.get("text") or row.get("abstract") or "")[:320] or None,
                        "views": row.get("reply_count"),
                        "likes": None,
                        "published": row.get("created_at"),
                        "forum": row.get("forum_name"),
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "wechat":
        # Sogou iweixin (2026-12) is the primary working index; it is fast
        # when not captcha'd.  If it returns no verified article URLs, fall
        # back to the multi-engine public-index adapter (Bing RSS US / Yahoo /
        # 360 + token relevance + og:title verification).
        script = find_script("research_sogou_wechat.py")
        if script is not None:
            pdir = base_out / "wechat"
            argv = ["--query", query, "--output-dir", str(pdir), "--pages", "1",
                    "--timeout", str(max(10, min(timeout, 120)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "sogou-wechat-result.json")
            if isinstance(data, dict):
                fallback_reason = data.get("stop_reason")
                for row in (data.get("results") or [])[:limit]:
                    hits.append({
                        "id": str(row.get("result_id") or ""),
                        "kind": "search_hit",
                        "source": "wechat",
                        "title": row.get("title"),
                        "author": row.get("account"),
                        "url": row.get("url") or None,
                        "snippet": str(row.get("summary") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": row.get("publish_time") or row.get("timestamp"),
                    })
                if hits:
                    stop_reason = None
                elif fallback_reason and not stop_reason:
                    stop_reason = fallback_reason
        if not hits:
            script = find_script("research_wechat_search_multi.py")
            if script is None:
                stop_reason = stop_reason or "ADAPTER_MISSING"
                status = "error"
            else:
                pdir = base_out / "wechat_multi"
                argv = ["--query", query, "--limit", str(min(max(limit, 1), 20)),
                        "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 90)))]
                if proxy_url:
                    argv += ["--proxy", proxy_url]
                env, _ = _child_env(proxy_url=proxy_url)
                _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
                data, _ = _read_receipt_json(pdir / "wechat-search-multi-result.json")
                if isinstance(data, dict):
                    stop_reason = data.get("stop_reason") or data.get("error")
                    for row in (data.get("items") or [])[:limit]:
                        hits.append({
                            "id": str(row.get("url") or row.get("title") or ""),
                            "kind": "search_hit",
                            "source": "wechat",
                            "title": row.get("title"),
                            "author": row.get("account"),
                            "url": row.get("url"),
                            "snippet": str(row.get("summary") or "")[:320] or None,
                            "views": None,
                            "likes": None,
                            "published": row.get("published"),
                        })
                    if hits:
                        stop_reason = None
        status = "ok" if hits else "empty"

    elif platform == "xiaohongshu":
        # XHS native search API requires a signed-in web_session (guest
        # cookies get code -104).  Fall back to public 360 index discovery of
        # /explore/<id> notes; those notes themselves are anonymously readable
        # with research_xhs_ssr_note.py.
        script = find_script("research_xhs_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "xhs_search"
            argv = ["--query", query, "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 60)))]
            env = _public_env()
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "xhs-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("items") or [])[:limit]:
                    hits.append({
                        "id": str(row.get("id") or row.get("url") or ""),
                        "kind": "search_hit",
                        "source": "xiaohongshu",
                        "title": row.get("title"),
                        "author": None,
                        "url": row.get("url"),
                        "snippet": str(row.get("snippet") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": "so360_public_index",
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "dianping":
        # Native Dianping mobile search/review redirect to mlogin.  Use the
        # public 360 index to discover shop/review/discovery URLs; shop pages
        # themselves are readable anonymously via research_dianping_shop.py.
        script = find_script("research_dianping_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "dianping_search"
            argv = ["--query", query, "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 60)))]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "dianping-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("items") or [])[:limit]:
                    hits.append({
                        "id": f"{row.get('kind')}:{row.get('id')}",
                        "kind": "search_hit",
                        "source": "dianping",
                        "title": row.get("title"),
                        "author": None,
                        "url": row.get("url"),
                        "snippet": str(row.get("snippet") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": "so360_public_index",
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "zhihu":
        # Native search_v3 returns 400/403 anonymously and the search page
        # needs a logged-in session.  Use 360 public index discovery as a
        # clearly-labelled fallback.
        script = find_script("research_zhihu_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "zhihu_search"
            argv = ["--query", query, "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 60)))]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "zhihu-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("items") or [])[:limit]:
                    hits.append({
                        "id": f"{row.get('kind')}:{row.get('id')}",
                        "kind": "search_hit",
                        "source": "zhihu",
                        "title": row.get("title"),
                        "author": None,
                        "url": row.get("url"),
                        "snippet": str(row.get("snippet") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": "so360_public_index",
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "smzdm":
        # The search page sits behind a tiny JS probe; CloakBrowser renders
        # the real cards anonymously.  The adapter projects only public
        # title/link/price hints and never reads a user profile.
        script = find_script("research_smzdm_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "smzdm_search"
            argv = ["--query", query, "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(20, min(timeout, 150)))]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 20)
            data, _ = _read_receipt_json(pdir / "smzdm-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("items") or [])[:limit]:
                    meta = " ".join(str(x) for x in (row.get("meta") or []) if x)
                    hits.append({
                        "id": str(row.get("url") or row.get("title") or ""),
                        "kind": "search_hit",
                        "source": "smzdm",
                        "title": row.get("title"),
                        "author": row.get("source"),
                        "url": row.get("url"),
                        "snippet": (str(row.get("price_hint") or "") + " " + meta).strip()[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform in ("jd", "taobao", "tmall"):
        # Native marketplace search pages redirect anonymous browsers to a
        # login/passport wall (JD) or a login shell (Taobao).  Fall back to the
        # public 360 Search index filtered to marketplace-owned URLs; clearly
        # labelled as third-party index discovery, never as native search.
        script = find_script("research_so360_ecommerce.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / ("so360_" + platform)
            argv = ["--query", query, "--platform", platform,
                    "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 60)))]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "so360-ecommerce-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("items") or [])[:limit]:
                    hits.append({
                        "id": str(row.get("url") or row.get("title") or ""),
                        "kind": "search_hit",
                        "source": platform,
                        "title": row.get("title"),
                        "author": None,
                        "url": row.get("url"),
                        "snippet": str(row.get("snippet") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": "so360_public_index",
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "douyin":
        # Douyin native signed search answers anonymous requests with
        # status_code=2483 (login required).  Use public 360 index discovery
        # of /video/, /note/ and /shipin/ links as a clearly-labelled fallback.
        script = find_script("research_douyin_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "douyin_search"
            argv = ["--query", query, "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 60)))]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "douyin-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("stop_reason")
                for row in (data.get("items") or [])[:limit]:
                    hits.append({
                        "id": f"{row.get('kind')}:{row.get('id')}",
                        "kind": "search_hit",
                        "source": "douyin",
                        "title": row.get("title"),
                        "author": None,
                        "url": row.get("url"),
                        "snippet": str(row.get("snippet") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": "so360_public_index",
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "xianyu":
        # alperien/xianyu-mcp drives a windowed browser against Goofish's own
        # JS client with no account.  Its public feed/recommendations work;
        # keyword search can be answered with RGV587 rate-limit — report that
        # honestly instead of substituting homepage recommendations for search.
        script = find_script("research_xianyu_mcp.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "xianyu_mcp_search"
            argv = ["--mode", "search", "--query", query, "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(35, min(timeout, 75)))]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 45)
            data, _ = _read_receipt_json(pdir / "xianyu-mcp-result.json")
            if isinstance(data, dict):
                for row in (data.get("items") or [])[:limit]:
                    hits.append({
                        "id": str(row.get("id") or row.get("url") or ""),
                        "kind": "search_hit",
                        "source": "xianyu",
                        "title": row.get("title"),
                        "author": row.get("seller"),
                        "url": row.get("url"),
                        "snippet": None,
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": "xianyu_mcp",
                    })
                if not hits:
                    stop_reason = str(data.get("status") or "EMPTY").upper()
            status = "ok" if hits else "empty"

    elif platform == "instagram":
        # Instagram native account search needs a session (AgentReach upstream
        # reports User not found).  Use Yahoo public site: index discovery as
        # a clearly-labelled account-search fallback.
        script = find_script("research_instagram_search.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"
            status = "error"
        else:
            pdir = base_out / "instagram_search"
            argv = ["--query", query, "--accounts-only", "--limit", str(min(max(limit, 1), 20)),
                    "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 45)))]
            env = _public_env()
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 10)
            data, _ = _read_receipt_json(pdir / "instagram-search-result.json")
            if isinstance(data, dict):
                stop_reason = data.get("error") or data.get("status")
                for row in (data.get("items") or [])[:limit]:
                    hits.append({
                        "id": str(row.get("handle") or row.get("url") or ""),
                        "kind": "search_hit",
                        "source": "instagram",
                        "title": row.get("title"),
                        "author": row.get("handle"),
                        "url": row.get("url"),
                        "snippet": str(row.get("snippet") or "")[:320] or None,
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": "yahoo_public_index",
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
                        "url": "https://map.baidu.com/search/" + urllib.parse.quote(str(row.get("name") or query)) + "/",
                        "snippet": snip or None,
                        "views": row.get("comment_count_hint"),
                        "likes": None,
                        "published": None,
                    })
                if hits:
                    stop_reason = None
            status = "ok" if hits else "empty"

    elif platform == "amap":
        script = find_script("research_amap_search_browser.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"; status = "error"
        else:
            pdir = base_out / "amap_search"
            # The old default silently searched Beijing for a Foshan query.
            # Infer a city mentioned in the query when the caller did not pass --city.
            amap_city = (city or "").strip()
            if not amap_city:
                for _candidate_city in ("佛山", "广州", "深圳", "上海", "天津", "重庆", "北京", "成都", "杭州", "苏州", "南京", "武汉", "西安", "长沙", "郑州", "厦门", "福州", "昆明"):
                    if _candidate_city in query:
                        amap_city = _candidate_city
                        break
            argv = ["--query", query, "--city", amap_city or "110000", "--output-dir", str(pdir),
                    "--timeout", str(max(30, min(timeout, 180)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, max(timeout, 30) + 60)
            data, _ = _read_receipt_json(pdir / "amap-search-result.json")
            if isinstance(data, dict):
                if data.get("status") == "ok":
                    for row in (data.get("items") or [])[:limit]:
                        pid = str(row.get("id") or "")
                        hits.append({"id": pid, "kind": "search_hit", "source": "amap",
                                     "title": row.get("name"), "author": None,
                                     "url": (f"https://www.amap.com/place/{pid}" if pid else None),
                                     "snippet": str(row.get("address") or "")[:320] or None,
                                     "views": None, "likes": None, "published": None,
                                     "via": data.get("direct_fallback") or "amap_search_browser"})
                    if hits:
                        stop_reason = None
                if not hits:
                    stop_reason = data.get("classification") or data.get("stop_reason") or "EMPTY"
            status = "ok" if hits else "empty"

    elif platform == "x":
        script = find_script("research_anon_tweet.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"; status = "error"
        else:
            pdir = base_out / "x_search"
            argv = ["--mode", "search", "--query", query, "--pages", "1",
                    "--output-dir", str(pdir), "--timeout", str(max(10, min(timeout, 60)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env = _public_env()
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 15)
            data, _ = _read_receipt_json(pdir / "anon-tweet-result.json")
            if isinstance(data, dict):
                for row in (data.get("items") or [])[:limit]:
                    text = str(row.get("text") or "")
                    hits.append({"id": str(row.get("id") or row.get("url") or ""),
                                 "kind": "search_hit", "source": "x",
                                 "title": text[:120], "author": row.get("author_screen_name") or row.get("author_name"),
                                 "url": row.get("url"), "snippet": text[:320] or None,
                                 "views": None, "likes": row.get("favorite_count"),
                                 "published": row.get("created_at"), "via": "anonTweet_public_BFF"})
                if hits:
                    stop_reason = None
                else:
                    stop_reason = _index_stop(data) or data.get("status") or data.get("error") or "EMPTY"
            status = "ok" if hits else "empty"

    elif platform == "tiktok":
        script = find_script("research_tiktok_cli.py")
        if script is None:
            stop_reason = "ADAPTER_MISSING"; status = "error"
        else:
            pdir = base_out / "tiktok_search"
            argv = ["--mode", "search", "--target", query, "--limit", str(min(max(limit, 1), 10)),
                    "--output-dir", str(pdir), "--timeout", str(max(15, min(timeout, 90)))]
            if proxy_url:
                argv += ["--proxy", proxy_url]
            env, _ = _child_env(proxy_url=proxy_url)
            _spawn([sys.executable, "-X", "utf8", str(script), *argv], env, timeout + 15)
            data, _ = _read_receipt_json(pdir / "tiktok-cli-result.json")
            if isinstance(data, dict):
                for row in (data.get("records") or [])[:limit]:
                    author = row.get("author")
                    if isinstance(author, dict):
                        author = author.get("unique_id") or author.get("nickname")
                    rid = row.get("id") or row.get("aweme_id") or row.get("video_id")
                    stats = row.get("stats") if isinstance(row.get("stats"), dict) else {}
                    hits.append({"id": str(rid or row.get("url") or ""), "kind": "search_hit",
                                 "source": "tiktok", "title": row.get("desc") or row.get("title") or row.get("text"),
                                 "author": author, "url": row.get("url") or (f"https://www.tiktok.com/video/{rid}" if rid else None),
                                 "snippet": str(row.get("desc") or row.get("title") or "")[:320] or None,
                                 "views": stats.get("playCount") or row.get("play_count"),
                                 "likes": stats.get("diggCount") or row.get("digg_count"), "published": row.get("create_time"),
                                 "via": "tiktok-cli"})
                if hits:
                    stop_reason = None
                else:
                    stop_reason = data.get("error") or data.get("status") or "EMPTY"
            else:
                stop_reason = "ADAPTER_RUNTIME_MISSING"
            status = "ok" if hits else "empty"

    elif platform in _FIND_HTTP_SEARCH:
        hits, stop_reason = _find_http_search(platform, query, limit, timeout, proxy_url)
        status = "ok" if hits else ("empty" if stop_reason in (None, "ACCESS_DENIED")
                                    else "error")

    else:
        # No native anonymous keyword endpoint is wired for this registered
        # platform. Mark it explicitly; the reader-rendered public index below
        # still attempts a site-restricted search.
        stop_reason = "READER_FALLBACK_ONLY" if platform in _FIND_READER_ONLY else "ADAPTER_MISSING"
        status = "error"

    fallback_used = ''
    scoped = {'boss': 'boss_jobs', 'linkedin': 'linkedin_jobs', 'facebook': 'facebook'}
    if platform in scoped and city:
        query = f'{query} {city}'
    if not hits and platform != 'web' and not _search_stop(stop_reason):
        # Index leads only after an empty or ordinary transport failure.
        site = bypass_kernel.SITE_DOMAINS.get(platform, "")
        try:
            reader = bypass_kernel.search_via_reader(
                query, site=site, limit=max(1, min(limit, 10)),
                timeout=max(15, min(timeout, 40)), proxy=proxy_url or None)
        except Exception as exc:  # noqa: BLE001 - never fail the platform row
            reader = {"ok": False, "items": [], "error": f"{type(exc).__name__}: {exc}",
                      "via": ""}
        if _index_stop(reader):
            stop_reason, status = _index_stop(reader), 'error'
        elif reader.get("ok"):
            for row in reader["items"]:
                host = bypass_kernel._host_of(row["url"])
                hits.append({
                    "id": row["url"],
                    "kind": "search_hit",
                    "source": platform,
                    "title": row["title"][:160],
                    "author": None,
                    "url": row["url"],
                    "snippet": None,
                    "views": None,
                    "likes": None,
                    "published": None,
                    "via": reader["via"],
                    "via_host": host,
                })
            stop_reason = None
            status = "ok"
            fallback_used = reader["via"]
        else:
            # Jina/DDG is often empty from mainland exits; try the
            # site-restricted Yahoo public index before declaring a boundary.
            try:
                yahoo = bypass_kernel.search_via_yahoo(
                    query, site=site, limit=max(1, min(limit, 10)),
                    timeout=max(15, min(timeout, 40)), proxy=proxy_url or None)
            except Exception as exc:  # noqa: BLE001
                yahoo = {"ok": False, "items": [], "error": f"{type(exc).__name__}: {exc}"}
            if _index_stop(yahoo):
                stop_reason, status = _index_stop(yahoo), 'error'
            elif yahoo.get("ok"):
                for row in yahoo["items"]:
                    hits.append({
                        "id": row["url"],
                        "kind": "search_hit",
                        "source": platform,
                        "title": (row.get("title") or "")[:160],
                        "author": None,
                        "url": row["url"],
                        "snippet": row.get("snippet"),
                        "views": None,
                        "likes": None,
                        "published": None,
                        "via": yahoo.get("via", "yahoo_public_index"),
                        "via_host": row.get("host"),
                    })
                stop_reason = None
                status = "ok"
                fallback_used = yahoo.get("via", "yahoo_public_index")
            else:
                if not hits:
                    try:
                        bing = bypass_kernel.search_via_bing(
                            query, site=site, limit=max(1, min(limit, 10)),
                            timeout=max(15, min(timeout, 40)), proxy=proxy_url or None)
                    except Exception as exc:  # noqa: BLE001
                        bing = {"ok": False, "items": [], "error": f"{type(exc).__name__}: {exc}"}
                    if _index_stop(bing):
                        stop_reason, status = _index_stop(bing), 'error'
                    elif bing.get("ok"):
                        for row in bing["items"]:
                            hits.append({"id": row["url"], "kind": "search_hit", "source": platform,
                                         "title": (row.get("title") or "")[:160], "author": None,
                                         "url": row["url"], "snippet": row.get("snippet"),
                                         "views": None, "likes": None, "published": None,
                                         "via": bing.get("via", "bing_public_index"),
                                         "via_host": row.get("host")})
                        stop_reason = None; status = "ok"; fallback_used = bing.get("via", "bing_public_index")
                if not hits:
                    # A 200 search page with zero target-domain links is an
                    # observed empty window (not an adapter crash).  Keep hard
                    # native errors such as PROVIDER_WALL visible.
                    if (yahoo.get("status") == 200 or bing.get("status") == 200) and not yahoo.get("items") and not bing.get("items"):
                        if stop_reason in (None, "", "READER_FALLBACK_ONLY"):
                            stop_reason = "EMPTY"; status = "empty"
                    else:
                        stop_reason = stop_reason or "NO_DATA"

    if hits and (platform in scoped or platform in {'reddit','github','youtube','xueqiu'}):
        hits = [row for row in hits if _in_scope(platform, row.get('url'))]
        if not hits:
            status, stop_reason = 'empty', 'OUT_OF_SCOPE'
    summary = {
        "platform": platform,
        "status": status,
        "count": len(hits),
        "stop_reason": stop_reason,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "adapter": platform in _FIND_BUILTIN or platform in _FIND_HTTP_SEARCH or platform == "web",
        "reader_only": platform in _FIND_READER_ONLY,
        "fallback_used": fallback_used or None,
    }
    if not hits:
        # A native wall (403/412/LOGIN_REQUIRED/rate limit) must trigger the
        # keyword-capable fallback adapters, not suppress them.
        chain = bypass_kernel.platform_fallbacks(platform, "search")
        try:
            _sfb = _run_fallback_chain(platform, "", str(base_out / "fallback-search"),
                                       timeout, query=query, mode="search")
        except Exception as exc:  # noqa: BLE001
            _sfb = {"tried": [], "items": [], "error": f"{type(exc).__name__}: {exc}"}
        summary["fallback_chain"] = [
            {"route": row["route"], "kind": row["kind"], "target": row["target"],
             "note": row["note"]}
            for row in chain[:6]
        ]
        summary["fallback_chain_tried"] = _sfb.get("tried") or None
        if _sfb.get("items"):
            hits.extend(_sfb["items"])
            summary["status"] = "ok"
            summary["count"] = len(hits)
            summary["stop_reason"] = None
            summary["fallback_used"] = "platform_fallback_chain"
        health = bypass_kernel.provider_blocked(platform)
        if health:
            summary["provider_backoff"] = health
    return hits, summary



def _filter_junk_hits(hits: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split hits into (kept, junk) by 引流/广告 heuristics on title+snippet+author."""
    import re as _re
    junk_re = _re.compile(
        r"(加微|加V|私信我|领取|优惠券|代购|推广|招商|代理|扫码|"
        r"关注公众号|点击链接|下载APP|免费领|限时特价|"
        r"https?://(?:bit\.ly|t\.cn|url\.cn|dwz\.cn))", _re.I)
    kept, junk = [], []
    for h in hits:
        blob = " ".join(str(h.get(k) or "") for k in ("title", "snippet", "author"))
        (junk if junk_re.search(blob) else kept).append(h)
    return kept, junk


_SEARCH_COMPLEMENTS = {
    'x': 'x_union', 'instagram':'instagram_union', 'xiaohongshu':'xhs_union',
    'linkedin':'linkedin_jobs', 'boss':'boss_jobs','facebook':'facebook',
}


def _hit_union(rows):
    merged = {}
    for hit in rows:
        url = hit.get('url')
        if not url:
            continue
        key = url
        try:
            p = urllib.parse.urlsplit(url)
            if p.hostname in {'x.com','twitter.com','www.x.com','www.twitter.com'}:
                mid = re.fullmatch(r'/[A-Za-z0-9_]+/status/([0-9]+)/?',p.path)
                if mid:
                    key = 'x:post:'+mid[1]
            elif p.hostname in ('instagram.com','www.instagram.com') and re.fullmatch(r'/[A-Za-z0-9_.]+/?',p.path):
                key = 'ig:'+p.path.strip('/').lower()
            elif p.hostname in ('www.linkedin.com','linkedin.com') and (m:=re.fullmatch(r'/jobs/view/(?:[^/]+-)?([0-9]+)/?',p.path)):
                key = 'linkedin:'+m[1]
            elif p.hostname in ('www.zhipin.com','zhipin.com','www.bilibili.com','www.xiaohongshu.com') and p.path.startswith(('/job_detail/','/video/','/explore/')):
                key = p.hostname+p.path.rstrip('/')
        except (ValueError,TypeError):
            continue
        via = hit.get('via') or hit.get('source') or 'unknown'
        row = merged.setdefault(key,{'sources':[], 'field_sources':{}, 'alternates':{}})
        for source in hit.get('sources') or [via]:
            if source not in row['sources']:
                row['sources'].append(source)
        for field,value in (hit.get('alternates') or {}).items():
            row['alternates'].setdefault(field,[]).extend(value)
        for field,value in hit.items():
            if field in ('sources','field_sources','alternates'):
                continue
            if field not in row or row[field] in (None,'',[],{}):
                row[field]=value
                row['field_sources'][field]=(hit.get('field_sources') or {}).get(field,via)
            elif value not in (None,'',[],{}) and row[field]!=value and field not in ('scope','via','source'):
                row['alternates'].setdefault(field,[]).append(dict(via=via,value=value))
    return list(merged.values())


def _find_aggregate(platform,query,limit,city,order,timeout,proxy_url,base_out):
    channel = _SEARCH_COMPLEMENTS.get(platform)
    if not channel:
        return _find_one_platform(platform,query,limit,city,order,timeout,proxy_url,base_out)
    start=time.monotonic()
    extra=['--query',query,'--limit',str(max(1,min(40,limit)))]
    if channel.endswith('_union') or platform=='bilibili':
        extra+=['--action','search']
    elif city:
        extra+=['--location',city]
    own_index=platform in ('instagram','xiaohongshu')
    allocation=timeout if own_index else max(1,int(timeout*0.65))
    data,reason,root=_public_receipt(channel,extra,base_out,allocation)
    receipt,_=_read_receipt_json(Path(root)/'result.json')
    attempts=(receipt or {}).get('attempts') or [dict(via=channel,count=len(data),reason=reason)]
    hits=[]
    for row in data:
        if not row.get('url'):
            continue
        h=dict(row,source=platform,object_kind=row['kind'],kind='search_hit',
               snippet=(row.get('snippet') or row.get('text') or '')[:320],via=row.get('via') or channel)
        h.setdefault('published',row.get('created_at') or row.get('published_at'))
        h.setdefault('likes',row.get('liked_count') or (row.get('metrics') or {}).get('likes'))
        hits.append(h)
    left=int(timeout-(time.monotonic()-start))
    # Avoid a second request for an index already covered by the platform action.
    if not own_index and left>0 and reason not in ('NO_RECEIPT','TIMEOUT','BAD_INPUT'):
        # A wall on the primary channel is exactly when the independent adapter must run.
        try:
            legacy,summary=_find_one_platform(platform,query,limit,city,order,left,'',base_out)
        except Exception as exc:
            legacy,summary=[],dict(stop_reason=type(exc).__name__)
        second=summary.get('stop_reason')
        via=summary.get('fallback_used') or ('anon_tweet' if platform=='x' else platform+'_existing')
        attempts.append(dict(via=via,count=len(legacy),reason=second))
        for row in legacy:
            row.setdefault('via',via)
            row.setdefault('scope','index' if summary.get('fallback_used') else 'public_window')
            hits.append(row)
        if hits:
            reason=None
        elif _search_stop(second):
            reason=second or reason
    unique=_hit_union(hits)
    summary=dict(platform=platform,adapter=True,reader_only=False,attempts=attempts,
                 status=('partial' if reason else 'ok') if unique else ('error' if _search_stop(reason) else 'empty'),
                 stop_reason=reason,boundary=bool(_search_stop(reason)),elapsed_seconds=round(time.monotonic()-start,3),count=min(limit,len(unique)),
                 unique_before_limit=len(unique),duplicate_count=len(hits)-len(unique),receipt_dir=str(root))
    return unique[:limit],summary


def _cmd_find(args) -> int:
    """Parallel cross-platform Chinese & global keyword search with honest boundary reporting."""
    from concurrent.futures import ThreadPoolExecutor

    raw = [p.strip() for p in str(args.platforms or "").split(",") if p.strip()]
    requested: list[str] = []
    unknown: list[str] = []
    suggestions: dict[str, str] = {}
    auto = (not raw) or any(item.lower() in ("auto", "all", "matrix") for item in raw)
    matrix = bypass_kernel.matrix_summary()
    if auto:
        # "all/auto/matrix" and the default MUST mean every canonical platform,
        # not only the old builtin five or 11 builtin/http platforms.  Every
        # platform is attempted; per-platform summaries say native/reader-only
        # and the actual observed boundary.
        requested = list(bypass_kernel.available_platforms())
    else:
        for item in raw:
            canon, suggestion = ('web', '') if item.lower() == 'web' else bypass_kernel.resolve_platform(item)
            if canon is None:
                unknown.append(item)
                if suggestion:
                    suggestions[item] = suggestion
            elif canon not in requested:
                requested.append(canon)
    if unknown or not requested:
        available = bypass_kernel.available_platforms()
        suggestion_text = ", ".join(f"{k}->{v}" for k, v in suggestions.items()) or "none"
        return emit({"ok": False, "schema": "awr-find-v1",
                     "error": {"code": "BAD_INPUT",
                               "hint": (f"unknown platform(s): {unknown}; "
                                        f"suggestion: {suggestion_text}; "
                                        f"available: {','.join(available)}"),
                               "available": available,
                               "suggestion": suggestions,
                               "builtin_adapters": list(_FIND_BUILTIN),
                               "measured_reachable": matrix["readable"]}})

    requested_out = Path(args.out).expanduser().resolve() if getattr(args, "out", "") else Path(tempfile.mkdtemp(prefix="awr-find-"))
    requested_out.mkdir(parents=True, exist_ok=True)
    # Every invocation gets its own run directory. Reusing --out must never make
    # adapters refuse a consumed directory while this process reads an old receipt.
    out_dir = Path(tempfile.mkdtemp(prefix="run-", dir=str(requested_out)))

    all_hits: list[dict] = []
    summaries: list[dict] = []
    max_workers = max(1, min(len(requested), 6))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [
            (plat, pool.submit(_find_aggregate, plat, args.query, args.limit,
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

    # Junk triage runs AFTER aggregation so cross-result repetition (same title
    # farmed by several accounts) and referral links can be judged together.
    # Drop hits without a URL before triage: they cannot be read, cited, or opened, and a
    # silently-skipped row made `unique` disagree with what a caller could act on.
    # Count them instead so the loss is visible.
    urlless = [h for h in all_hits if not str(h.get("url") or "").strip()]
    all_hits = [h for h in all_hits if str(h.get("url") or "").strip()]
    # Optional junk triage (--filter-junk). Default stays "no filtering": ranking hits
    # is the calling agent's judgement. With the flag we drop obvious 引流/广告 rows by
    # keyword heuristics and account for the loss in `quality`.
    quality = {}
    unique_hits = _hit_union(all_hits)
    if len(unique_hits) != len(all_hits):
        quality['duplicate_urls'] = len(all_hits) - len(unique_hits)
    all_hits = unique_hits
    kept_hits = all_hits
    if getattr(args, "filter_junk", False):
        kept_hits, junk_dropped = _filter_junk_hits(all_hits)
        if junk_dropped:
            quality["dropped_as_junk"] = len(junk_dropped)
            quality["dropped_junk_titles"] = [
                str(h.get("title") or "")[:80] for h in junk_dropped[:5]]
    if urlless:
        quality["dropped_without_url"] = len(urlless)
        quality["dropped_without_url_titles"] = [
            str(h.get("title") or "")[:80] for h in urlless[:5]]
    measured = bypass_kernel.matrix_load().get("platforms") or {}
    reachability = {p: (measured.get(p) or {}).get("state", "unmeasured") for p in requested}

    envelope = {
        "ok": bool(kept_hits),
        "empty": not kept_hits,
        "schema": "awr-find-v1",
        "item_kind": "search_hit",
        "query": args.query,
        "evidence": False,
        "platforms": requested,
        "platforms_summary": summaries,
        "reachability": reachability,
        "unique": len(kept_hits),
        "returned": min(len(kept_hits), args.max),
        "items": kept_hits[: args.max],
        "quality": quality,
        "stop_reason": stop_reason,
        "stop_hint": "主通道命中边界，已尝试备用适配器/公共索引回退后仍无结果；详见 attempts 与 fallback_chain_tried。" if _search_stop(stop_reason) else (stop_hint(stop_reason) if stop_reason else ""),
        "output_dir": str(out_dir),
        "complete": False,
        "note": "anonymous multi-platform search windows; blocked/login-walled platforms are reported honestly in platforms_summary; quality.junk counts referral-farming hits removed by the junk filter",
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
            "items", "stop_reason", "platform", "access_mode", "escalation")

    def read_one(url):
        try:
            one = _do_get(url, args.max, getattr(args, "proxy", ""),
                          getattr(args, "out", "") or getattr(args, "output_dir", ""),
                          args.timeout, args.budget, False,
                          escalate=not getattr(args, "no_escalate", False),
                          max_escalation=getattr(args, "max_escalation",
                                                 escalation.DEFAULT_MAX_ESCALATION))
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
                         "stop_reason", "platform", "error", "access_mode", "escalation")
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
    # Batch-level escalation accounting: which rung won, how often it was tried,
    # and how many reads ended up depending on the operator's own session
    # (those must never be counted as anonymous coverage).
    won_by_level: dict[str, int] = {}
    tried_by_level: dict[str, int] = {}
    next_hints: list[dict] = []
    authorized_reads = 0
    for row in results:
        block = row.get("escalation") if isinstance(row.get("escalation"), dict) else {}
        won = block.get("won_at")
        if won:
            won_by_level[won] = won_by_level.get(won, 0) + 1
        for level in block.get("levels_tried") or []:
            tried_by_level[level] = tried_by_level.get(level, 0) + 1
        if row.get("access_mode") == "authorized_session":
            authorized_reads += 1
        hint = block.get("next")
        if isinstance(hint, dict) and hint and len(next_hints) < 3:
            if hint.get("how") not in {h.get("how") for h in next_hints}:
                next_hints.append(hint)
    envelope = {
        "ok": ok_count > 0,
        "schema": "awr-get-many-v1",
        "item_kind": "read_result",
        "requested": len(urls),
        "total": len(urls),
        "succeeded": ok_count,
        "jobs": jobs,
        "results": results,
        "escalation": {
            "enabled": not getattr(args, "no_escalate", False),
            "max_level": getattr(args, "max_escalation", escalation.DEFAULT_MAX_ESCALATION),
            "won_by_level": won_by_level,
            "attempts_by_level": tried_by_level,
            "authorized_reads": authorized_reads,
            "counts_as_anonymous": authorized_reads == 0,
            "next": next_hints,
            "note": "per-URL rungs live in results[].escalation; L1 counts as anonymous, "
                    "L2+ is authorized_session and never anonymous coverage",
        },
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


def _route_row(r: registry.Route) -> dict:
    row = {
        "name": r.name,
        "platform": r.platform,
        "access_mode": r.access_mode,
        "kind": r.kind,
        "script": r.script,
        "args": list(r.args),
        "actions": list(r.actions),
        "needs": list(r.needs),
        "notes": r.notes,
    }
    return row


def _cmd_platforms(args) -> int:
    plats = registry.platforms()
    probe = getattr(args, "probe", "") or ""
    if probe:
        if probe.strip().lower() in ("all", "auto"):
            targets = bypass_kernel.available_platforms()
        else:
            targets = [p.strip() for p in probe.split(",") if p.strip()]
        measured = bypass_kernel.probe_platforms(
            targets, refresh=True, proxy=getattr(args, "proxy", "") or None)
        return emit({"ok": True, "schema": "awr-platforms-v1", "platforms": plats,
                     "result_count": len(plats), "reachability": measured,
                     "mode": "measured",
                     "note": "state: readable | walled:<wall> | unreachable | empty | "
                             "no_probe; cached for 1h, --probe re-measures now"})
    summary = bypass_kernel.matrix_summary()
    return emit({"ok": True, "schema": "awr-platforms-v1", "platforms": plats,
                 "result_count": len(plats),
                 "reachability": {"mode": "cached" if summary["measured"] else "unmeasured",
                                  **summary},
                 "note": "run `platforms --probe all` to measure what this host can "
                         "actually reach right now"})


def _cmd_locate(args) -> int:
    info = locate.located()
    return emit({"ok": True, "schema": "awr-locate-v1", **info})


def _cmd_route(args) -> int:
    args.platform = {'twitter':'x', 'xhs':'xiaohongshu'}.get(args.platform, args.platform)
    rows = registry.for_platform(args.platform, getattr(args, "need", None), getattr(args, "include_probes", False))
    if not rows:
        return emit({
            "ok": False,
            "schema": "awr-route-v1",
            "error": {"code": "UNKNOWN_PLATFORM", "hint": f"unknown platform: {args.platform}"},
            "platforms": registry.platforms(),
        })
    ready, unavailable = assess_routes([_route_row(r) for r in rows], getattr(args, 'need', None))
    ladder = {m: [r['name'] for r in ready if r['access_mode'] == m] for m in registry.ACCESS_ORDER}
    return emit({
        "ok": True,
        "schema": "awr-route-v1",
        "platform": args.platform,
        "need": getattr(args, "need", None),
        "ladder": ladder,
        "routes": ready, "unavailable": unavailable,
        "result_count": len(ready), "executed": False,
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
    # "Platform blocked us" and "we cannot reach the platform" are different
    # verdicts; report the measured split next to the adapter readiness matrix.
    probe = getattr(args, "probe", "") or ""
    if probe:
        if probe.strip().lower() in ("all", "auto"):
            targets = bypass_kernel.available_platforms()
        else:
            targets = [p.strip() for p in probe.split(",") if p.strip()]
        reachability = bypass_kernel.probe_platforms(targets, refresh=True)
    else:
        summary = bypass_kernel.matrix_summary()
        reachability = {"mode": "cached" if summary["measured"] else "unmeasured", **summary}
    return emit({**payload, "ok": code == 0, "schema": "awr-boundaries-v1",
                 "doctor_schema": payload.get("schema"),
                 "reachability": reachability,
                 "verdicts": {
                     "readable": (reachability.get("readable") or []),
                     "platform_wall": (reachability.get("walled") or []),
                     "local_unreachable": (reachability.get("unreachable") or []),
                 },
                 "verdict_note": "platform_wall = the platform answered with a challenge; "
                                 "local_unreachable = this host/egress never reached it "
                                 "(DNS/TLS/connect/timeout) — different fixes"})


def _cmd_analyze(args) -> int:
    """One-shot workflow: URL or JSONL/JSON -> normalized comments.jsonl -> quantitative analytics + brief.md."""
    if getattr(args, 'verify_receipt_sha256', None) is not None:
        from .local_evidence import verify
        return emit(verify(args.target, args.verify_receipt_sha256))
    if getattr(args, 'require_evidence', None):
        from .local_evidence import analyze
        result = analyze(args.target, args.out, args.require_evidence, args.timeout)
        if getattr(args,'save',''): formatters.save_output(args.save,json.dumps(result,ensure_ascii=False,indent=2))
        return emit(result)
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
                                  args.timeout, args.budget, bool(getattr(args, "deep", False)) or
                                  platform_for((read.resolve(target) or ('',))[0]) in {'bilibili', 'youtube', 'reddit'})
        source_envelope = with_status(source_envelope)
        if source_envelope.get('platform') in {'github','v2ex','xueqiu','linkedin','boss','facebook','reddit','youtube','bilibili'}:
            source_envelope['items'] = [r for r in source_envelope.get('items', []) if r.get('kind') not in
                {'repo','issue','pull_request','document','topic','quote','job','profile','post','video'}]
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
                    help="check local adapter readiness for each registered action")
    ch.add_argument("--compact", action="store_true",
                    help="agent-facing terse JSON (name+level only)")
    ch.add_argument("--all", action="store_true", help="include deprecated legacy channels")
    pl = sub.add_parser("platforms", help="list all supported social & 3.0 primary/analytics domains")
    pl.add_argument("--probe", nargs="?", const="all", default="",
                    help="measure live reachability now for 'all' or a comma-separated list, "
                         "then cache it (TTL 1h); without --probe only the cache is reported")
    route_parser = sub.add_parser("route", help="ordered routes for a platform along the 4-tier access ladder")
    route_parser.add_argument("--platform", required=True)
    route_parser.add_argument("--need", default=None, help="e.g. comments, replies, timeline, video, search")
    route_parser.add_argument("--include-probes", action="store_true")
    bd = sub.add_parser("boundaries", help="per-boundary live readiness matrix (research_access_doctor.py)")
    bd.add_argument("--probe", nargs="?", const="all", default="",
                    help="also refresh the measured platform reachability matrix "
                         "('all' or a comma-separated platform list)")
    sub.add_parser("locate", help="locate deep-research-loop and AWR directories")
    from . import artifact_cli
    artifact_cli.register(sub)
    an = sub.add_parser("analyze", help="one-shot URL/JSONL comment analytics + Markdown brief")
    an.add_argument("target", help="public URL or local .jsonl/.json file")
    evidence_mode = an.add_mutually_exclusive_group()
    evidence_mode.add_argument("--verify-receipt-sha256", help="verify receipt.json and recorded local artifacts against a previously saved digest")
    evidence_mode.add_argument("--require-evidence", nargs="+", metavar="NEED", help="verify local JSONL sample against the capability plan; returns JSON")
    an.add_argument("--out", default="", help="output directory (default: temp dir)")
    an.add_argument("--max", type=int, default=500, help="max comments fetched when target is a URL")
    an.add_argument("--deep", action="store_true")
    an.add_argument("--proxy", default="")
    an.add_argument("--timeout", type=int, default=120)
    an.add_argument("--budget", type=int, default=90)
    an.add_argument("--format", choices=("json", "md"), default="json")
    an.add_argument("--save", default="", help="save output to file path")
    doctor = sub.add_parser("doctor", help="check adapter readiness and local runtime versions")
    doctor.add_argument('--probe', action='store_true', help='also run supported offline adapter probes')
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
    fn.add_argument("--platforms", default=_FIND_DEFAULT,
                    help="comma-separated platform names (any name known to "
                         "bypass_kernel.resolve_platform: bilibili, wikipedia, weibo, wechat, "
                         "baidu_map, hn, github, zhihu, xiaohongshu, douyin, kuaishou, tieba, "
                         "douban, smzdm, ctrip, mafengwo, youtube, reddit, x, instagram, "
                         "facebook, tiktok, tumblr, bluesky, xianyu, dianping, jd, taobao, "
                         "qq_channel, xiaoyuzhou, linkedin, boss, amap, v2ex, xueqiu, fliggy); "
                         "use 'auto' to start from the measured reachability matrix")
    fn.add_argument("--filter-junk", action="store_true",
                       help="drop 引流/广告 rows; quality.dropped_as_junk counts them")
    fn.add_argument("--limit", type=int, default=8, help="max results per platform")
    fn.add_argument("--max", type=int, default=40, help="max total results returned")
    fn.add_argument("--city", default="", help="city name or Baidu city code; if omitted, infer from query for amap and default Beijing only if no city is found")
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
        g.add_argument("--no-bypass", action="store_true",
                       help="skip the transport ladder (direct/json_state/jina/wayback/cors/bing)")
        g.add_argument("--no-escalate", action="store_true",
                       help="do not climb the cookie ladder after a LOGIN_REQUIRED/"
                            "PLATFORM_BLOCKED/RATE_LIMITED wall (only L0 runs)")
        g.add_argument("--max-escalation", type=int, choices=(0, 1, 2, 3), default=2,
                       help="ceiling for the escalation ladder: 0=L0 only, 1=+anon_cookie, "
                            "2=+browser_profile (default), 3=+authorized. L3/L4 (own "
                            "credentials) never run unless the ceiling asks for them")
        g.add_argument("--subtitle", action="store_true",
                       help="also try to pull the subtitle/caption text (Bilibili player/v2, "
                            "YouTube timedtext); reports subtitle_status")
        g.add_argument("--sign-replay", choices=("auto", "on", "off"), default="auto",
                       help="let the page sign its own API calls in a headless browser "
                            "(douyin a_bogus / xhs x-s / zhihu x-zse-96). auto = only when "
                            "every other route came back empty; on = force; off = never")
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
    gm.add_argument("--no-escalate", action="store_true",
                    help="do not climb the cookie ladder after a wall (only L0 runs)")
    gm.add_argument("--max-escalation", type=int, choices=(0, 1, 2, 3), default=2,
                    help="escalation ceiling per URL: 0=L0 only, 1=+anon_cookie, "
                         "2=+browser_profile (default), 3=+authorized")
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

    # Guard before dispatch: several commands call subprocess.run directly.
    if restricted_host():
        offline = {"version", "contract", "resolve", "channels", "route", "locate", "doctor"}
        if args.cmd not in offline and not (args.cmd == "platforms" and not args.probe):
            return emit({"ok": False, "schema": "awr-runtime-v1",
                         "error": {"code": "UNSUPPORTED_PLATFORM",
                                   "hint": "This host supports offline diagnostics and routing only. Run doctor for details."}})

    # Mandatory workflow gate: diagnose-only commands stay reachable, every
    # business/inspection action requires a passing local runtime preflight.
    if args.cmd not in {'doctor', 'version', 'contract', 'locate'} and os.environ.get('AWR_PREFLIGHT_SELFTEST') != '1':
        from . import doctor as _doctor
        gate = _doctor.preflight()
        if not gate['ok']:
            return emit({'ok': False, 'schema': 'awr-preflight-v1',
                         'error': {'code': 'PREFLIGHT_REQUIRED',
                                   'hint': gate['hint']},
                         'preflight': gate, 'executed': False, 'network_called': False})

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

    if args.cmd == "artifact":
        return artifact_cli.run(args)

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
            out_rows, unavailable = assess_routes([_route_row(r) for r in rlist])
            res = {"ok": True, "schema": "awr-channels-v1", "count": len(out_rows),
                   "channels": out_rows, "unavailable": unavailable}
            if args.check:
                if root is None:
                    res["error"] = {"code": "ADAPTER_MISSING", "hint": "No scripts directory found; run locate."}
                missing = [r["script"] for r in unavailable if not r["script_present"]]
                res.update(ok=root is not None and not unavailable, missing=sorted(set(missing)),
                           check_scope="adapter_actions", restricted=restricted_host(),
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
        rows, unavailable = assess_routes(rows)
        if getattr(args, "compact", False):
            return emit({"ok": True, "schema": "awr-channels-compact-v1",
                         "unavailable_count": len(unavailable),
                         "count": len(rows),
                         "channels": [{"name": r["name"], "level": r["level"]} for r in rows]})
        return emit({"ok": True, "schema": "awr-channels-v1",
                     "count": len(rows), "channels": rows, "unavailable": unavailable})

    if args.cmd == "doctor":
        rows = checks()
        ready, unavailable = assess_routes([_route_row(r) for r in registry.ROUTES], probe=args.probe)
        egress = proxy.system_proxy()
        rows.append({"name": "egress proxy", "ok": True,
                     "optional": True,
                     "detail": (f"in use: {proxy.redact(egress)}" if egress
                                else "direct (no proxy configured)"),
                     "note": "a blocked egress shows up as UNREACHABLE_*/EGRESS_BLOCKED, "
                             "not as PLATFORM_BLOCKED"})
        # A companion DRL install is optional when the acquisition scripts are bundled.
        core = {r['name']: r['ok'] for r in rows if not r.get('optional')}
        ok = all(core.get(name, False) for name in ('research scripts', 'python'))
        os_id, arch = rt.host()
        host = {"os": os_id, "arch": arch, "restricted": restricted_host()}
        runtime = rt.runtime_profile()
        optional_missing = [r["name"] for r in rows
                            if (r.get("optional") or r.get("required_for")) and not r["ok"]]
        summary = ("core environment OK" if ok else "core environment has problems")
        if host["restricted"]:
            summary += "; offline diagnostics and routing only (external processes disabled)"
        if optional_missing:
            summary += "; optional (not required): " + ", ".join(optional_missing)
        return emit({"ok": ok, "schema": "awr-doctor-v1", "host": host, "runtime": runtime,
                     "summary": summary, "checks": rows, "adapter_probe": args.probe,
                     "adapters": ready, "unavailable": unavailable,
                     "reachability": bypass_kernel.matrix_summary(),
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
        use_bypass = not bool(getattr(args, "no_bypass", False))
        # AWR_BYPASS env overrides the flag, the same switch the route chain honours.
        # Tests set it to 0 so a unit test never touches the real network through the
        # transport ladder (it used to fire jina/wayback even under AWR_BYPASS=0).
        _env_bypass = os.environ.get("AWR_BYPASS", "").strip().lower()
        if _env_bypass in ("0", "false", "no", "off"):
            use_bypass = False
        elif _env_bypass in ("1", "true", "yes", "on"):
            use_bypass = True
        want_subtitle = bool(getattr(args, "subtitle", False))
        want_escalate = not bool(getattr(args, "no_escalate", False))
        want_sign = str(getattr(args, "sign_replay", "auto") or "auto")
        max_escalation = int(getattr(args, "max_escalation",
                                     escalation.DEFAULT_MAX_ESCALATION))
        cache_parts = ["public-objects-union-v2", args.url, args.max, args.proxy or "", out_dir or "",
                       args.timeout, args.budget, bool(args.deep), preview,
                       use_bypass, want_subtitle, want_escalate, max_escalation, want_sign]
        no_cache = bool(getattr(args, "no_cache", False))
        if not no_cache:
            cached = result_cache.get("get", cache_parts)
            if cached is not None and cache_full_files_present(cached):
                # A cached get envelope may point to a full-text file in a temp dir
                # the OS already cleaned; in that case fall through and refresh.
                cached["cache_hit"] = True
                return emit_formatted(cached, getattr(args, "format", "json"), getattr(args, "save", ""))
        result = _do_get(args.url, args.max, args.proxy, out_dir, args.timeout,
                         args.budget, args.deep, use_bypass=use_bypass,
                         subtitle=want_subtitle, escalate=want_escalate,
                         max_escalation=max_escalation, sign_mode=want_sign)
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
        state = assess_script(target, action_for(tail), literal=True)
        if state['status'] != 'READY':
            return emit({'ok': False, 'schema': 'awr-check-v1', 'readiness': state,
                         'error': {'code': state['status'], 'hint': state['reason']}})
        try:
            proc = subprocess.run([sys.executable, str(target), *tail, "--help"],
                                  text=True, encoding="utf-8", errors="replace",
                                  capture_output=True, timeout=args.timeout)
        except (subprocess.TimeoutExpired, OSError) as exc:
            return emit({"ok": False, "schema": "awr-check-v1",
                         "error": {"code": "RUN_FAILED", "hint": type(exc).__name__}})
        return emit({"ok": proc.returncode == 0, "schema": "awr-check-v1",
                     "channel": args.channel, "script": script,
                     "check_scope": "help_only", "readiness": state, "executed": False,
                     "platform": platform, "script_path": str(target),
                     "usage_head": (proc.stdout or proc.stderr or "")[:800]})

    # run
    script, platform, preset = _resolve_run_target(args.script)
    result = _run_script(script, [*preset, *list(tail)], platform=args.platform or platform,
                         authorized=args.authorized, timeout=args.timeout)
    return emit(result)


if __name__ == "__main__":
    raise SystemExit(main())
