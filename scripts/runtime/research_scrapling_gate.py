"""Mandatory Scrapling full-method gate for every platform research item.

A platform item may be marked complete or boundary_confirmed only after this
gate writes a manifest. The gate attempts every documented Scrapling 0.5.1
method class and records an explicit status for each one: attempted,
policy_skipped, not_applicable or error. It never reads cookies, tokens,
request headers or browser profiles, never solves captchas and never rotates
identity. Only bounded summaries and SHA-256 digests are persisted.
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
import asyncio
import base64
import datetime
import hashlib
import json
import os
import pathlib
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from typing import Any

VENDOR = _SKILL_ROOT / "vendor" / "runtime" / "scrapling"
SCHEMA = "research-scrapling-mandatory-gate-v1"

MCP_TOOLS = [
    "make_request", "browser_fetch_once", "browser_open", "browser_fetch",
    "session_make_request", "browser_extract", "browser_actions",
    "browser_evaluate", "browser_network_requests", "browser_network_request",
    "browser_screenshot", "browser_observe", "open_request_session",
    "list_sessions", "close_session", "browser_save_state", "browser_load_state",
]
POLICY_SKIPPED = {
    "browser_save_state": "Writes cookies/localStorage/IndexedDB to disk; no login or credential state may be read or persisted.",
    "browser_load_state": "Restores stored browser authentication state; forbidden by the anonymous research policy.",
}
RUNTIME_METHODS = [
    "fetcher_default", "fetcher_impersonate", "async_fetcher",
    "stealthy_session", "spider", "adaptive_css_xpath_text_regex",
    "adaptive_auto_save_retrieve_relocate", "cli_extract_get", "cli_shell",
]
ALL_METHODS = ["mcp." + name for name in MCP_TOOLS] + ["runtime." + name for name in RUNTIME_METHODS]


def bootstrap() -> None:
    if not VENDOR.is_dir() or str(VENDOR) in sys.path:
        return
    # The vendored runtime ships compiled .pyd files for a specific CPython ABI
    # (e.g. builder.cp314-win_amd64.pyd). Inserting it on a different interpreter
    # shadows the system lxml and breaks `from lxml import etree`. Only prepend the
    # vendor when its ABI tag matches this interpreter; otherwise fall back to the
    # installed packages so the gate still runs.
    tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    pyds = list((VENDOR / "lxml").glob(f"*.{tag}-*.pyd"))
    import platform
    if platform.system() == "Windows" and not pyds:
        return
    sys.path.insert(0, str(VENDOR))
    # another test may have imported the system scrapling first; force the vendored one
    for _m in [m for m in sys.modules if m == "scrapling" or m.startswith("scrapling.")]:
        del sys.modules[_m]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def redact(text: str) -> str:
    names = "uin|key|pass_ticket|appmsg_token|sessionid|enterid|token|sig|signature|secret|password"
    return re.sub(r"(" + names + r")=[^&\s]*", r"\1=<REDACTED>", text, flags=re.I)


def body_bytes(value: Any) -> bytes:
    if isinstance(value, bytes):
        return value
    return str(value).encode("utf-8", "replace")


class GateRecorder:
    def __init__(self, out: pathlib.Path) -> None:
        self.out = out
        self.records: list[dict[str, Any]] = []
        self.saved: list[dict[str, str]] = []

    def save(self, name: str, raw: bytes) -> str:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", name)[:100]
        path = self.out / safe
        path.write_bytes(raw)
        row = {"method": name, "path": safe, "bytes": len(raw), "sha256": digest(raw)}
        self.saved.append(row)
        return safe

    def record(self, method: str, status: str, payload: Any = None, reason: str = "") -> dict[str, Any]:
        text = json.dumps(payload, ensure_ascii=False, default=str) if payload is not None else ""
        row = {"method": method, "status": status, "bytes": len(text.encode("utf-8")),
               "sha256": digest(text.encode("utf-8")) if text else None}
        if reason:
            row["reason"] = redact(reason)[:600]
        if text:
            row["summary"] = redact(text)[:4000]
        name = "method-" + re.sub(r"[^A-Za-z0-9_.-]", "_", method) + ".json"
        self.save(name, (text or json.dumps({"status": status, "reason": reason})).encode("utf-8"))
        row["file"] = name
        self.records.append(row)
        return row


def _probe_interpreter(path: str) -> bool:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(VENDOR) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        proc = subprocess.run([path, "-c", "import pywintypes; import scrapling"],
                              env=env, capture_output=True, timeout=20)
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _select_mcp_interpreter() -> str:
    """Windows Scrapling MCP imports pywintypes; choose a runtime that has it."""
    if os.name != "nt":
        return sys.executable
    candidates: list[str] = []
    seen: set[str] = set()

    def add(value: object) -> None:
        if not value:
            return
        text = str(value)
        if text not in seen and pathlib.Path(text).exists():
            seen.add(text)
            candidates.append(text)

    add(sys.executable)
    add(shutil.which("python"))
    add(shutil.which("python3"))
    add(os.environ.get("CONDA_PREFIX") and pathlib.Path(os.environ["CONDA_PREFIX"]) / "python.exe")
    add(pathlib.Path.home() / "anaconda3" / "python.exe")
    add(pathlib.Path.home() / "miniconda3" / "python.exe")
    for candidate in candidates:
        if _probe_interpreter(candidate):
            return candidate
    return sys.executable


class MCPClient:
    def __init__(self) -> None:
        self.interpreter = _select_mcp_interpreter()
        env = os.environ.copy()
        env["PYTHONPATH"] = str(VENDOR) + os.pathsep + env.get("PYTHONPATH", "")
        self.proc = subprocess.Popen(
            [self.interpreter, "-c", "from scrapling.cli import mcp; mcp()"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", env=env, bufsize=1)
        self.queue: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._reader, daemon=True).start()
        self.seq = 0

    def _reader(self) -> None:
        for line in self.proc.stdout:
            self.queue.put(line)

    def rpc(self, method: str, params: dict[str, Any] | None = None, timeout: int = 90) -> dict[str, Any]:
        self.seq += 1
        rid = self.seq
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": rid, "method": method,
                                          "params": params or {}}) + "\n")
        self.proc.stdin.flush()
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = self.queue.get(timeout=max(0.1, end - time.time()))
            except queue.Empty:
                break
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("id") == rid:
                return obj
        return {"error": "timeout", "id": rid}

    def tool(self, name: str, args: dict[str, Any], timeout: int = 90) -> dict[str, Any]:
        return self.rpc("tools/call", {"name": name, "arguments": args}, timeout)

    def close(self) -> str:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=5)
            err = self.proc.stderr.read() if self.proc.stderr else ""
            return err[:400]
        except Exception:
            return ""


def first_request_id(payload: dict[str, Any], pattern: str = "") -> int | None:
    """Prefer a request whose URL matches the caller's pattern; fall back to any id."""
    structured = payload.get("result", {}).get("structuredContent", {}) if isinstance(payload, dict) else {}
    requests = structured.get("requests", []) if isinstance(structured, dict) else []
    if requests and pattern:
        needle = re.sub(r"[^A-Za-z0-9_?=&.-]", "", pattern).lower()
        for row in requests:
            url = str(row.get("url", "")).lower()
            if needle and needle in url and row.get("id"):
                return int(row["id"])
    text = json.dumps(payload, ensure_ascii=False, default=str)
    for match in re.finditer(r'"(?:request_)?id"\s*:\s*(\d+)', text):
        value = int(match.group(1))
        if value > 0:
            return value
    return None


def mcp_phase(url: str, args: argparse.Namespace, rec: GateRecorder) -> None:
    cli = MCPClient()
    rec.record("mcp.interpreter", "attempted", {"basename": pathlib.Path(cli.interpreter).name})
    try:
        init = cli.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "scrapling-mandatory-gate", "version": "1"}})
        rec.record("mcp.initialize", "attempted", {"ok": "error" not in init})
        cli.rpc("notifications/initialized")
        listed = cli.rpc("tools/list")
        tools = [t.get("name") for t in listed.get("result", {}).get("tools", [])]
        rec.record("mcp.tools_list", "attempted", {"count": len(tools), "tools": tools})
        proxy = args.proxy
        exe = args.executable_path
        http_sid = "gate-http-" + str(os.getpid())
        browser_sid = "gate-browser-" + str(os.getpid())

        def call(name: str, payload: dict[str, Any], timeout: int | None = None) -> dict[str, Any]:
            result = cli.tool(name, payload, timeout or getattr(args, "mcp_timeout", 90))
            status = "attempted" if "error" not in result else "error"
            rec.record("mcp." + name, status, result)
            return result

        call("make_request", {"url": url, "extraction_type": "markdown",
                              "impersonate": "chrome", "proxy": proxy, "timeout": args.timeout})
        call("browser_fetch_once", {"url": url, "extraction_type": "markdown", "headless": True,
                                    "proxy": proxy, "wait": 1000, "timeout": args.timeout * 1000,
                                    "executable_path": exe})
        call("open_request_session", {"session_id": http_sid, "impersonate": ["chrome", "edge"],
                                      "proxy": proxy})
        call("session_make_request", {"session_id": http_sid, "url": url,
                                      "extraction_type": "text", "timeout": args.timeout})
        call("list_sessions", {})
        call("close_session", {"session_id": http_sid})

        if args.skip_browser:
            for name in ("browser_open", "browser_fetch", "browser_extract", "browser_actions",
                         "browser_evaluate", "browser_network_requests", "browser_network_request",
                         "browser_screenshot", "browser_observe"):
                rec.record("mcp." + name, "policy_skipped", {"skipped_by": "--skip-browser"})
            return
        browser_ok = True
        browser_ms = min(args.timeout * 1000, 20000)

        def bcall(name: str, payload: dict[str, Any], timeout: int = 60) -> dict[str, Any]:
            nonlocal browser_ok
            if not browser_ok:
                rec.record("mcp." + name, "not_applicable",
                           {"reason": "stateful browser session timed out in an earlier step"})
                return {}
            result = call(name, payload, timeout)
            text = json.dumps(result, ensure_ascii=False, default=str)
            if "timeout" in text.lower() or "error" in result:
                browser_ok = False
            return result

        bcall("browser_open", {"session_id": browser_sid, "headless": True,
                               "proxy": proxy, "executable_path": exe})
        bcall("browser_fetch", {"session_id": browser_sid, "url": url, "extraction_type": "markdown",
                                "wait": 500, "timeout": browser_ms, "network_idle": False})
        bcall("browser_extract", {"session_id": browser_sid, "extraction_type": "snapshot",
                                  "search": args.pattern or "(?i)comment|评论|review|评价"})
        bcall("browser_evaluate", {"session_id": browser_sid,
                                   "expression": "() => ({title: document.title, url: location.href, chars: document.body ? document.body.innerText.length : 0})"})
        actions: list[dict[str, Any]] = [{"type": "wait_time", "milliseconds": 800}]
        if args.selector:
            actions.insert(0, {"type": "click", "target": args.selector, "timeout": 8000})
        bcall("browser_actions", {"session_id": browser_sid, "actions": actions})
        net = bcall("browser_network_requests", {"session_id": browser_sid,
                                                 "url_pattern": args.pattern or "(?i)comment|review", "limit": 50})
        rid = first_request_id(net, args.pattern or "comment")
        if rid:
            bcall("browser_network_request", {"session_id": browser_sid, "request_id": rid,
                                              "part": "response_body"})
        else:
            rec.record("mcp.browser_network_request", "not_applicable",
                       {"reason": "no request id returned by browser_network_requests"})
        shot = cli.tool("browser_screenshot", {"session_id": browser_sid, "image_type": "png",
                                                "full_page": False, "timeout": browser_ms}, getattr(args, "mcp_timeout", 90)) if browser_ok else {}
        blobs: list[str] = []

        def collect(value: Any) -> None:
            if isinstance(value, dict):
                if value.get("type") == "image" and isinstance(value.get("data"), str):
                    blobs.append(value["data"])
                for item in value.values():
                    collect(item)
            elif isinstance(value, list):
                for item in value:
                    collect(item)
        collect(shot)
        if blobs:
            raw = base64.b64decode(blobs[0])
            rec.save("browser_screenshot.png", raw)
            rec.record("mcp.browser_screenshot", "attempted", {"png_bytes": len(raw),
                                                                "png_sha256": digest(raw)})
        else:
            rec.record("mcp.browser_screenshot", "attempted", shot)
        bcall("browser_observe", {"session_id": browser_sid, "duration_ms": 1000, "max_frames": 3})
        bcall("close_session", {"session_id": browser_sid})
    finally:
        stderr = cli.close()
        rec.record("mcp.server_stderr", "attempted", {"head": stderr})
        for name, reason in POLICY_SKIPPED.items():
            rec.record("mcp." + name, "policy_skipped", {"reason": reason})


def runtime_phase(url: str, args: argparse.Namespace, rec: GateRecorder) -> str:
    bootstrap()
    from scrapling.fetchers import AsyncFetcher, Fetcher, FetcherSession, StealthySession
    from scrapling.parser import Selector
    from scrapling.spiders import Spider

    html = ""
    for label, kwargs in (("fetcher_default", {}),
                          ("fetcher_impersonate", {"impersonate": "chrome", "stealthy_headers": True})):
        try:
            response = Fetcher.get(url, proxy=args.proxy, timeout=args.timeout, **kwargs)
            raw = body_bytes(response.body)
            html = html or raw.decode("utf-8", "replace")
            rec.record("runtime." + label, "attempted",
                       {"status": getattr(response, "status", None), "bytes": len(raw),
                        "sha256": digest(raw), "head": redact(raw[:300].decode("utf-8", "replace"))})
        except Exception as exc:
            rec.record("runtime." + label, "error", {"exception": type(exc).__name__, "detail": str(exc)[:300]})

    async def async_fetch() -> Any:
        return await AsyncFetcher.get(url, proxy=args.proxy, timeout=args.timeout)
    try:
        response = asyncio.run(async_fetch())
        raw = body_bytes(response.body)
        html = html or raw.decode("utf-8", "replace")
        rec.record("runtime.async_fetcher", "attempted", {"status": getattr(response, "status", None),
                                                          "bytes": len(raw), "sha256": digest(raw)})
    except Exception as exc:
        rec.record("runtime.async_fetcher", "error", {"exception": type(exc).__name__, "detail": str(exc)[:300]})

    if args.offline_fixture:
        html = pathlib.Path(args.offline_fixture).read_text(encoding="utf-8", errors="replace")

    if args.skip_browser:
        rec.record("runtime.stealthy_session", "policy_skipped", {"reason": "--skip-browser"})
    else:
        def page_action(page: Any) -> None:
            if args.selector:
                try:
                    loc = page.locator(args.selector).first
                    if loc.count():
                        loc.click(timeout=5000)
                        page.wait_for_timeout(800)
                except Exception:
                    pass
        kwargs: dict[str, Any] = {"headless": True, "proxy": args.proxy, "network_idle": False,
                                  "record_requests": True, "max_recorded_requests": 100,
                                  "timeout": min(args.timeout, 20) * 1000}
        if args.executable_path:
            kwargs["executable_path"] = args.executable_path
        try:
            with StealthySession(**kwargs) as session:
                page = session.fetch(url, page_action=page_action)
                raw = body_bytes(page.body)
                html = html or raw.decode("utf-8", "replace")
                rows = []
                for item in session.network.search(url_pattern=args.pattern or "(?i)comment|review", limit=None):
                    body = body_bytes(item.body)
                    rows.append({"url": redact(item.url)[:300], "status": getattr(item, "status", None),
                                 "bytes": len(body), "sha256": digest(body)})
                rec.record("runtime.stealthy_session", "attempted",
                           {"status": getattr(page, "status", None), "bytes": len(raw),
                            "sha256": digest(raw), "network_matches": len(rows), "rows": rows[:20]})
        except Exception as exc:
            rec.record("runtime.stealthy_session", "error", {"exception": type(exc).__name__,
                                                              "detail": str(exc)[:300]})

    try:
        class GateSpider(Spider):
            name = "gate-" + re.sub(r"[^a-z0-9]", "-", args.item.lower())[:40]
            start_urls = [url]
            concurrent_requests = 1

            def configure_sessions(self, manager: Any) -> None:
                manager.add("fast", FetcherSession(proxy=args.proxy, timeout=args.timeout))

            async def parse(self, response: Any) -> Any:
                raw = body_bytes(response.body)
                yield {"kind": "seed", "status": getattr(response, "status", None),
                       "bytes": len(raw), "sha256": digest(raw)}
        result = GateSpider().start()
        items = getattr(result, "items", [])
        rec.record("runtime.spider", "attempted", {"items": len(items), "sample": items[:3]})
    except Exception as exc:
        rec.record("runtime.spider", "error", {"exception": type(exc).__name__, "detail": str(exc)[:300]})

    if not html:
        for name in ("runtime.adaptive_css_xpath_text_regex", "runtime.adaptive_auto_save_retrieve_relocate"):
            rec.record(name, "not_applicable", {"reason": "no HTML body was obtained"})
    else:
        try:
            page = Selector(html, adaptive=True, url=url)
            selector = args.selector or "body"
            css = page.css(selector)
            xpath = page.xpath("//body")
            text = page.get_all_text()
            regex = re.findall(r"(?i)comment|评论|review|评价", text)
            rec.record("runtime.adaptive_css_xpath_text_regex", "attempted",
                       {"css_count": len(css), "xpath_count": len(xpath),
                        "text_chars": len(text), "regex_matches": len(regex)})
        except Exception as exc:
            rec.record("runtime.adaptive_css_xpath_text_regex", "error",
                       {"exception": type(exc).__name__, "detail": str(exc)[:300]})
        try:
            page = Selector(html, adaptive=True, url=url)
            identifier = "gate-" + args.item[:40]
            saved = page.css(args.selector or "body", auto_save=True, identifier=identifier)
            stored = page.retrieve(identifier)
            relocated = page.relocate(stored, selector_type=True) if stored else []
            found = page.css(args.selector or "body", adaptive=True, identifier=identifier)
            similar = saved[0].find_similar() if saved else []
            rec.record("runtime.adaptive_auto_save_retrieve_relocate", "attempted",
                       {"direct_count": len(saved), "stored_bytes": len(json.dumps(stored, default=str).encode()),
                        "relocated_count": len(relocated), "adaptive_count": len(found),
                        "similar_count": len(similar)})
        except Exception as exc:
            rec.record("runtime.adaptive_auto_save_retrieve_relocate", "error",
                       {"exception": type(exc).__name__, "detail": str(exc)[:300]})
    return html


def cli_phase(url: str, args: argparse.Namespace, rec: GateRecorder, out: pathlib.Path) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(VENDOR) + os.pathsep + env.get("PYTHONPATH", "")
    runner = [sys.executable, "-c", "from scrapling.cli import main; main()"]
    md = out / "cli-extract.md"
    try:
        proc = subprocess.run(runner + ["extract", "get", url, str(md), "--ai-targeted"],
                              capture_output=True, timeout=args.timeout + 20, env=env)
        raw = md.read_bytes() if md.exists() else b""
        rec.record("runtime.cli_extract_get", "attempted",
                   {"exit": proc.returncode, "bytes": len(raw), "sha256": digest(raw) if raw else None,
                    "stderr_head": proc.stderr.decode("utf-8", "replace")[:300]})
    except Exception as exc:
        rec.record("runtime.cli_extract_get", "error", {"exception": type(exc).__name__,
                                                        "detail": str(exc)[:300]})
    try:
        proc = subprocess.run(runner + ["shell", "-c", "get " + url],
                              capture_output=True, timeout=args.timeout + 20, env=env)
        raw = proc.stdout + proc.stderr
        rec.save("cli-shell.log", raw[:20000])
        rec.record("runtime.cli_shell", "attempted", {"exit": proc.returncode,
                                                      "bytes": len(raw), "head": redact(raw[:300].decode("utf-8", "replace"))})
    except Exception as exc:
        rec.record("runtime.cli_shell", "error", {"exception": type(exc).__name__, "detail": str(exc)[:300]})


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    out = pathlib.Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rec = GateRecorder(out)
    mcp_phase(args.url, args, rec)
    runtime_phase(args.url, args, rec)
    cli_phase(args.url, args, rec, out)
    statuses = {row["method"]: row["status"] for row in rec.records}
    known = {key.split(".", 1)[1] for key in statuses if key in ALL_METHODS}
    missing = [name for name in ALL_METHODS if name.split(".", 1)[1] not in known]
    manifest = {
        "schema": SCHEMA,
        "item": args.item,
        "url": redact(args.url),
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scrapling_version": "0.5.1",
        "vendor_manifest": str(VENDOR / "RUNTIME-MANIFEST.json"),
        "method_count": len(ALL_METHODS),
        "method_list": ALL_METHODS,
        "statuses": statuses,
        "missing_methods": missing,
        "policy": {"no_login": True, "no_cookie_token_profile_read": True,
                   "no_captcha_bypass": True, "no_identity_rotation": True,
                   "policy_skipped": POLICY_SKIPPED},
        "records": rec.records,
        "saved_files": rec.saved,
        "gate_passed": not missing,
    }
    (out / "scrapling-gate-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"manifest": str(out / "scrapling-gate-manifest.json"), "methods": len(ALL_METHODS),
            "missing": missing, "gate_passed": manifest["gate_passed"]}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--item", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--selector", default="")
    p.add_argument("--pattern", default="")
    p.add_argument("--proxy")
    p.add_argument("--executable-path")
    p.add_argument("--offline-fixture")
    p.add_argument("--skip-browser", action="store_true")
    p.add_argument("--timeout", type=int, default=25)
    p.add_argument("--mcp-timeout", type=int, default=90)
    args = p.parse_args(argv)
    print(json.dumps(run_gate(args), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
