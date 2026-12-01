"""Full documented Scrapling method gate, extending the legacy 26-method gate.

Every documented method family is attempted at least once per research item.
Mutating HTTP verbs and spider templates run against an ephemeral local fixture,
never against a third-party site. No login, cookies, tokens, browser profile,
captcha solving or identity rotation is used. Proxy remains caller-supplied.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime
import http.server
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_scrapling_gate as base  # noqa: E402

SCHEMA = "research-scrapling-full-gate-v2"
DEEP_METHODS = [
    "runtime.fetcher_post", "runtime.fetcher_put", "runtime.fetcher_delete",
    "runtime.async_fetcher_post", "runtime.async_fetcher_put", "runtime.async_fetcher_delete",
    "runtime.stealthy_fetcher_fetch", "runtime.stealthy_fetcher_async_fetch",
    "runtime.fetcher_session_get", "runtime.fetcher_session_post", "runtime.fetcher_session_put", "runtime.fetcher_session_delete",
    "runtime.async_fetcher_session_get", "runtime.async_fetcher_session_post", "runtime.async_fetcher_session_put", "runtime.async_fetcher_session_delete",
    "runtime.stealthy_session_fetch", "runtime.async_stealthy_session_fetch",
    "runtime.remote_session_fetch", "runtime.async_remote_session_fetch",
    "runtime.proxy_rotator_cyclic",
    "runtime.selector_css", "runtime.selector_xpath", "runtime.selector_find_by_text",
    "runtime.selector_find_by_regex", "runtime.selector_find_by_filter", "runtime.selector_find_similar",
    "runtime.selector_get_all_text", "runtime.selector_generate_selectors",
    "runtime.selector_save_retrieve_relocate", "runtime.selector_markdown",
    "runtime.spider_stream", "runtime.spider_pause_resume", "runtime.spider_autothrottle",
    "runtime.spider_robots_txt", "runtime.spider_development_mode", "runtime.spider_blocked_retry",
    "runtime.spider_link_extractor", "runtime.spider_templates", "runtime.spider_session_manager",
    "runtime.export_json", "runtime.export_jsonl", "runtime.export_csv", "runtime.export_xml",
    "cli.extract_get_html", "cli.extract_get_text", "cli.extract_fetch", "cli.extract_post",
    "cli.extract_put", "cli.extract_delete", "cli.shell_help",
    "mcp.agent_skill",
]
ALL_METHODS = list(base.ALL_METHODS) + DEEP_METHODS

FIXTURE = (b"<!doctype html><html><head><title>scrapling gate fixture</title></head>"
           b"<body><div id='target' class='row'>gate fixture alpha</div>"
           b"<div class='row'>gate fixture beta</div>"
           b"<a href='/next'>next</a></body></html>")
SITEMAP = b"<?xml version='1.0'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'><url><loc>/next</loc></url></urlset>"
FEED = b"<?xml version='1.0'?><rss><channel><item><title>fixture</title><link>/next</link></item></channel></rss>"
CSV = b"id,name\n1,fixture\n"


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _body(self) -> bytes:
        if self.path.endswith("sitemap.xml"):
            return SITEMAP
        if self.path.endswith("feed.xml"):
            return FEED
        if self.path.endswith("feed.csv"):
            return CSV
        return FIXTURE

    def _serve(self) -> None:
        raw = self._body()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    do_GET = _serve
    do_POST = _serve
    do_PUT = _serve
    do_DELETE = _serve
    do_HEAD = _serve

    def log_message(self, *args: Any) -> None:
        return


class FixtureServer:
    def __init__(self) -> None:
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/fixture"

    def child(self, name: str) -> str:
        return self.url.replace("/fixture", "/" + name)

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def start_cdp_browser(args: argparse.Namespace) -> dict[str, Any] | None:
    exe = args.executable_path or "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
    if not pathlib.Path(exe).exists():
        return None
    profile = pathlib.Path(tempfile.mkdtemp(prefix="scrapling-full-gate-cdp-"))
    proc = subprocess.Popen(
        [exe, "--headless=new", "--disable-gpu", "--remote-debugging-port=0",
         f"--user-data-dir={profile}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    port_file = profile / "DevToolsActivePort"
    for _ in range(60):
        if port_file.exists():
            try:
                port = port_file.read_text(encoding="ascii", errors="replace").splitlines()[0].strip()
                if port.isdigit():
                    return {"url": f"http://127.0.0.1:{port}", "process": proc, "profile": profile}
            except OSError:
                pass
        threading.Event().wait(0.25)
    proc.terminate()
    shutil.rmtree(profile, ignore_errors=True)
    return None


def stop_cdp_browser(info: dict[str, Any] | None) -> None:
    if not info:
        return
    try:
        info["process"].terminate()
        info["process"].wait(timeout=5)
    except Exception:
        try:
            info["process"].kill()
        except Exception:
            pass
    shutil.rmtree(info["profile"], ignore_errors=True)


def summarize_response(response: Any) -> dict[str, Any]:
    raw = base.body_bytes(getattr(response, "body", b""))
    return {"status": getattr(response, "status", None), "bytes": len(raw),
            "sha256": base.digest(raw), "head": base.redact(raw[:160].decode("utf-8", "replace"))}


def deep_phase(url: str, args: argparse.Namespace, rec: Any, out: pathlib.Path, html: str) -> None:
    base.bootstrap()
    from scrapling.fetchers import (AsyncFetcher, AsyncStealthySession, Fetcher, FetcherSession,
                                    ProxyRotator, RemoteSession, StealthyFetcher, StealthySession)
    from scrapling.parser import Selector
    from scrapling.spiders import (CSVFeedSpider, CrawlSpider, LinkExtractor, SessionManager,
                                   SitemapSpider, Spider, XMLFeedSpider)

    fixture = FixtureServer()
    cdp: dict[str, Any] | None = None
    try:
        def attempt(name: str, fn: Any) -> Any:
            try:
                payload = fn()
                rec.record(name, "attempted", payload)
                return payload
            except Exception as exc:
                rec.record(name, "error", {"exception": type(exc).__name__,
                                           "detail": base.redact(str(exc))[:300]})
                return None

        def call(method: str, url_: str, **kwargs: Any) -> Any:
            fn = getattr(Fetcher, method.split(".")[-1])
            return fn(url_, timeout=args.timeout, **kwargs)

        for verb in ("post", "put", "delete"):
            attempt("runtime.fetcher_" + verb,
                    lambda v=verb: summarize_response(call("runtime." + v, fixture.url, data={"probe": "1"})))

        async def async_verb(verb: str) -> Any:
            return await getattr(AsyncFetcher, verb)(fixture.url, timeout=args.timeout, data={"probe": "1"})

        for verb in ("post", "put", "delete"):
            attempt("runtime.async_fetcher_" + verb,
                    lambda v=verb: summarize_response(asyncio.run(async_verb(v))))

        attempt("runtime.stealthy_fetcher_fetch",
                lambda: summarize_response(StealthyFetcher.fetch(
                    url, proxy=args.proxy, headless=True, network_idle=False,
                    timeout=min(args.timeout, 20) * 1000,
                    executable_path=args.executable_path or None)))
        attempt("runtime.stealthy_fetcher_async_fetch",
                lambda: summarize_response(asyncio.run(StealthyFetcher.async_fetch(
                    url, proxy=args.proxy, headless=True, network_idle=False,
                    timeout=min(args.timeout, 20) * 1000,
                    executable_path=args.executable_path or None))))

        try:
            with FetcherSession(impersonate="chrome", proxy=args.proxy, timeout=args.timeout) as session:
                for verb in ("get", "post", "put", "delete"):
                    target = url if verb == "get" else fixture.url
                    kwargs = {"data": {"probe": "1"}} if verb != "get" else {}
                    attempt("runtime.fetcher_session_" + verb,
                            lambda s=session, v=verb, t=target, k=kwargs: summarize_response(
                                getattr(s, v)(t, timeout=args.timeout, **k)))
        except Exception as exc:
            for verb in ("get", "post", "put", "delete"):
                rec.record("runtime.fetcher_session_" + verb, "error",
                           {"exception": type(exc).__name__, "detail": base.redact(str(exc))[:300]})

        async def async_session_phase() -> dict[str, Any]:
            rows: dict[str, Any] = {}
            async with FetcherSession(impersonate="chrome", proxy=args.proxy, timeout=args.timeout) as session:
                for verb in ("get", "post", "put", "delete"):
                    target = url if verb == "get" else fixture.url
                    kwargs = {"data": {"probe": "1"}} if verb != "get" else {}
                    try:
                        rows[verb] = summarize_response(await getattr(session, verb)(
                            target, timeout=args.timeout, **kwargs))
                    except Exception as exc:
                        rows[verb] = {"error": type(exc).__name__, "detail": base.redact(str(exc))[:200]}
            return rows

        try:
            rows = asyncio.run(async_session_phase())
            for verb, payload in rows.items():
                status = "attempted" if "error" not in payload else "error"
                rec.record("runtime.async_fetcher_session_" + verb, status, payload)
        except Exception as exc:
            for verb in ("get", "post", "put", "delete"):
                rec.record("runtime.async_fetcher_session_" + verb, "error",
                           {"exception": type(exc).__name__, "detail": base.redact(str(exc))[:300]})

        if args.skip_browser:
            for name in ("runtime.stealthy_session_fetch", "runtime.async_stealthy_session_fetch",
                         "runtime.remote_session_fetch", "runtime.async_remote_session_fetch"):
                rec.record(name, "policy_skipped", {"reason": "--skip-browser"})
        else:
            browser_kwargs = {"headless": True, "proxy": args.proxy, "network_idle": False,
                              "timeout": min(args.timeout, 20) * 1000}
            if args.executable_path:
                browser_kwargs["executable_path"] = args.executable_path
            try:
                with StealthySession(**browser_kwargs) as session:
                    session.start()
                    attempt("runtime.stealthy_session_fetch",
                            lambda: summarize_response(session.fetch(url)))
            except Exception as exc:
                rec.record("runtime.stealthy_session_fetch", "error",
                           {"exception": type(exc).__name__, "detail": base.redact(str(exc))[:300]})
            try:
                async def async_stealthy() -> Any:
                    async with AsyncStealthySession(**browser_kwargs) as session:
                        await session.start()
                        return summarize_response(await session.fetch(url))
                attempt("runtime.async_stealthy_session_fetch", lambda: asyncio.run(async_stealthy()))
            except Exception as exc:
                rec.record("runtime.async_stealthy_session_fetch", "error",
                           {"exception": type(exc).__name__, "detail": base.redact(str(exc))[:300]})
            cdp = start_cdp_browser(args)
            if not cdp:
                for name in ("runtime.remote_session_fetch", "runtime.async_remote_session_fetch"):
                    rec.record(name, "not_applicable",
                               {"reason": "no Chromium executable available for a fresh anonymous CDP browser"})
            else:
                remote_kwargs = {"new_context": True, "headless": True, "proxy": args.proxy,
                                 "timeout": min(args.timeout, 20) * 1000}
                try:
                    with RemoteSession(cdp["url"], **remote_kwargs) as session:
                        session.start()
                        attempt("runtime.remote_session_fetch",
                                lambda: summarize_response(session.fetch(fixture.url)))
                except Exception as exc:
                    rec.record("runtime.remote_session_fetch", "error",
                               {"exception": type(exc).__name__, "detail": base.redact(str(exc))[:300]})
                try:
                    async def async_remote() -> Any:
                        async with AsyncRemoteSession(cdp["url"], **remote_kwargs) as session:
                            await session.start()
                            return summarize_response(await session.fetch(fixture.url))
                    attempt("runtime.async_remote_session_fetch", lambda: asyncio.run(async_remote()))
                except Exception as exc:
                    rec.record("runtime.async_remote_session_fetch", "error",
                               {"exception": type(exc).__name__, "detail": base.redact(str(exc))[:300]})

        if args.proxy:
            attempt("runtime.proxy_rotator_cyclic", lambda: summarize_response(
                Fetcher.get(fixture.url, proxy=ProxyRotator([args.proxy]), timeout=args.timeout)))
        else:
            rec.record("runtime.proxy_rotator_cyclic", "not_applicable",
                       {"reason": "no caller-supplied proxy endpoint; no proxy or identity rotation used"})

        page_html = html or FIXTURE.decode("utf-8")
        parse_url = url if html else fixture.url
        attempt("runtime.selector_css", lambda: {"count": len(Selector(page_html, url=parse_url).css("body"))})
        attempt("runtime.selector_xpath", lambda: {"count": len(Selector(page_html, url=parse_url).xpath("//body"))})
        attempt("runtime.selector_find_by_text",
                lambda: {"count": len(Selector(page_html, url=parse_url).find_by_text("fixture", first_match=False, partial=True))})
        attempt("runtime.selector_find_by_regex",
                lambda: {"count": len(Selector(page_html, url=parse_url).find_by_regex(r"gate\s+fixture", first_match=False))})
        attempt("runtime.selector_find_by_filter",
                lambda: {"count": len(Selector(page_html, url=parse_url).find_all("div") or [])})
        attempt("runtime.selector_find_similar",
                lambda: {"count": len((Selector(page_html, url=parse_url).css("body").first or Selector("<body></body>")).find_similar() or [])})
        attempt("runtime.selector_get_all_text",
                lambda: {"chars": len(Selector(page_html, url=parse_url).get_all_text())})
        def generated_selector(item: Any, name: str) -> Any:
            value = getattr(item, name)
            return value() if callable(value) else value
        attempt("runtime.selector_generate_selectors", lambda: (lambda p: {
            "css": generated_selector(p.css("body").first, "generate_css_selector"),
            "xpath": generated_selector(p.css("body").first, "generate_xpath_selector"),
        })(Selector(page_html, url=parse_url)))
        def selector_state() -> dict[str, Any]:
            p = Selector(page_html, url=parse_url, adaptive=True)
            ident = "full-gate-" + base.redact(args.item)[:40]
            saved = p.css("body", auto_save=True, identifier=ident)
            stored = p.retrieve(ident)
            relocated = p.relocate(stored, selector_type=True) if stored else []
            return {"saved": len(saved), "stored": bool(stored), "relocated": len(relocated)}
        attempt("runtime.selector_save_retrieve_relocate", selector_state)
        attempt("runtime.selector_markdown", lambda: {
            "chars": len(Fetcher.get(fixture.url, timeout=args.timeout).markdown("body") or "")})

        async def gate_parse(self: Any, response: Any) -> Any:
            yield {"kind": "fixture", "status": getattr(response, "status", None)}

        def simple_spider(attrs: dict[str, Any] | None = None, crawldir: pathlib.Path | None = None) -> Any:
            fields = {"name": "full-gate-" + base.redact(args.item)[:30].replace(" ", "-"),
                      "start_urls": [fixture.url], "concurrent_requests": 1,
                      "parse": gate_parse}
            fields.update(attrs or {})
            return type("FullGateSpider", (Spider,), fields)(crawldir=str(crawldir) if crawldir else None)

        def run_spider(spider: Any) -> dict[str, Any]:
            result = spider.start()
            items = getattr(result, "items", [])
            return {"items": len(items), "sample": items[:2]}

        attempt("runtime.spider_stream", lambda: asyncio.run(_stream_spider(simple_spider())))
        attempt("runtime.spider_pause_resume", lambda: {
            "first": run_spider(simple_spider(crawldir=out / "crawldir-first")),
            "resume": run_spider(simple_spider(crawldir=out / "crawldir-first")),
        })
        for name, attrs in (
            ("runtime.spider_autothrottle", {"autothrottle_enabled": True, "autothrottle_start_delay": 0.0}),
            ("runtime.spider_robots_txt", {"robots_txt_obey": True}),
            ("runtime.spider_development_mode", {"development_mode": True}),
            ("runtime.spider_blocked_retry", {"max_blocked_retries": 1}),
        ):
            attempt(name, lambda a=attrs: run_spider(simple_spider(a)))

        attempt("runtime.spider_link_extractor", lambda: {
            "links": LinkExtractor().extract(Fetcher.get(fixture.url, timeout=args.timeout))})
        attempt("runtime.spider_templates", lambda: _run_spider_templates(args, fixture, out))
        try:
            manager = SessionManager()
            manager.add("gate", FetcherSession(proxy=args.proxy, timeout=args.timeout))
            rec.record("runtime.spider_session_manager", "attempted",
                       {"sessions": len(getattr(manager, "sessions", {}) or {})})
        except Exception as exc:
            rec.record("runtime.spider_session_manager", "error",
                       {"exception": type(exc).__name__, "detail": base.redact(str(exc))[:300]})

        result = simple_spider().start()
        items = getattr(result, "items", [])
        export_payload: dict[str, Any] = {"items": len(items)}
        for name, method in (("runtime.export_json", "to_json"), ("runtime.export_jsonl", "to_jsonl"),
                             ("runtime.export_csv", "to_csv"), ("runtime.export_xml", "to_xml")):
            try:
                target = out / ("export." + method.replace("to_", ""))
                getattr(items, method)(str(target))
                raw = target.read_bytes() if target.exists() else b""
                rec.record(name, "attempted", {"bytes": len(raw), "sha256": base.digest(raw)})
                export_payload[name] = len(raw)
            except Exception as exc:
                rec.record(name, "error", {"exception": type(exc).__name__,
                                           "detail": base.redact(str(exc))[:300]})
        rec.record("runtime.spider_export_summary", "attempted", export_payload)

        runner = [sys.executable, "-c", "from scrapling.cli import main; main()"]
        cli_env = os.environ.copy()
        cli_env["PYTHONPATH"] = str(base.VENDOR) + os.pathsep + cli_env.get("PYTHONPATH", "")
        def cli_call(name: str, parts: list[str]) -> None:
            try:
                proc = subprocess.run(runner + parts, capture_output=True,
                                      timeout=args.timeout + 20, env=cli_env)
                log = proc.stdout + proc.stderr
                rec.save("cli-" + name + ".log", log[:20000])
                rec.record("cli." + name, "attempted",
                           {"exit": proc.returncode, "bytes": len(log),
                            "head": base.redact(log[:240].decode("utf-8", "replace"))})
            except Exception as exc:
                rec.record("cli." + name, "error", {"exception": type(exc).__name__,
                                                    "detail": base.redact(str(exc))[:300]})
        cli_call("extract_get_html", ["extract", "get", url, str(out / "cli.html")])
        cli_call("extract_get_text", ["extract", "get", fixture.url, str(out / "cli.txt")])
        cli_call("extract_fetch", ["extract", "fetch", url, str(out / "cli-fetch.md"), "--headless"])
        cli_call("extract_post", ["extract", "post", fixture.url, str(out / "cli-post.html")])
        cli_call("extract_put", ["extract", "put", fixture.url, str(out / "cli-put.html")])
        cli_call("extract_delete", ["extract", "delete", fixture.url, str(out / "cli-delete.html")])
        cli_call("shell_help", ["shell", "-c", "print('scrapling shell ready')"])
        rec.record("mcp.agent_skill", "not_applicable",
                   {"reason": "Agent Skill is documentation for coding agents; no runtime scraping method to invoke"})
    finally:
        stop_cdp_browser(cdp)
        fixture.close()


async def _stream_spider(spider: Any) -> dict[str, Any]:
    count = 0
    sample: list[Any] = []
    async for item in spider.stream():
        count += 1
        if len(sample) < 2:
            sample.append(item)
    return {"items": count, "sample": sample}


def _run_spider_templates(args: argparse.Namespace, fixture: FixtureServer, out: pathlib.Path) -> dict[str, Any]:
    from scrapling.spiders import (CSVFeedSpider, CrawlSpider, SitemapSpider,
                                   ShopifySpider, XMLFeedSpider, ContentSpider, SiteToMarkdownSpider)
    async def parse_node(self: Any, response: Any, node: Any) -> Any:
        yield {"kind": "xml-node", "title": node.findtext("title")}

    async def parse_row(self: Any, response: Any, row: dict[str, Any]) -> Any:
        yield {"kind": "csv-row", "row": row}

    template_out = out / "template-markdown"
    template_out.mkdir(parents=True, exist_ok=True)
    specs: list[tuple[str, Any, dict[str, Any]]] = [
        ("CrawlSpider", CrawlSpider, {"start_urls": [fixture.url], "allowed_domains": ["127.0.0.1"]}),
        ("SitemapSpider", SitemapSpider, {"sitemap_urls": [fixture.child("sitemap.xml")], "allowed_domains": ["127.0.0.1"]}),
        ("XMLFeedSpider", XMLFeedSpider, {"start_urls": [fixture.child("feed.xml")], "itertag": "item", "parse_node": parse_node}),
        ("CSVFeedSpider", CSVFeedSpider, {"start_urls": [fixture.child("feed.csv")], "parse_row": parse_row}),
        ("ShopifySpider", ShopifySpider, {"start_urls": [fixture.url]}),
        ("ContentSpider", ContentSpider, {"start_urls": [fixture.url], "allowed_domains": ["127.0.0.1"], "max_pages": 1, "output_dir": str(template_out)}),
        ("SiteToMarkdownSpider", SiteToMarkdownSpider, {"start_urls": [fixture.url], "allowed_domains": ["127.0.0.1"], "max_pages": 1, "output_dir": str(template_out)}),
    ]
    rows: list[dict[str, Any]] = []
    for label, cls, attrs in specs:
        try:
            fields = dict(attrs)
            fields.setdefault("name", "gate-" + label.lower())
            fields.setdefault("concurrent_requests", 1)
            result = type("Gate" + label, (cls,), fields)().start()
            items = getattr(result, "items", [])
            rows.append({"template": label, "status": "attempted", "items": len(items)})
        except Exception as exc:
            rows.append({"template": label, "status": "error", "exception": type(exc).__name__,
                         "detail": base.redact(str(exc))[:200]})
    return {"templates": rows}


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    original_redact = base.redact

    def redact_proxy(text: str) -> str:
        value = original_redact(text)
        if args.proxy:
            value = value.replace(args.proxy, "<PROXY_ENDPOINT_REDACTED>")
        return value

    base.redact = redact_proxy
    original_record = base.GateRecorder.record

    def redacted_record(self: Any, method: str, status: str, payload: Any = None, reason: str = "") -> dict[str, Any]:
        if payload is not None:
            text = json.dumps(payload, ensure_ascii=False, default=str)
            if args.proxy:
                text = text.replace(args.proxy, "<PROXY_ENDPOINT_REDACTED>")
            try:
                payload = json.loads(text)
            except Exception:
                payload = text
        return original_record(self, method, status, payload, reason)

    base.GateRecorder.record = redacted_record
    out = pathlib.Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rec = base.GateRecorder(out)
    base.mcp_phase(args.url, args, rec)
    html = base.runtime_phase(args.url, args, rec)
    base.cli_phase(args.url, args, rec, out)
    deep_phase(args.url, args, rec, out, html)
    statuses = {row["method"]: row["status"] for row in rec.records}
    known = {key.split(".", 1)[1] for key in statuses if key in ALL_METHODS}
    missing = [name for name in ALL_METHODS if name.split(".", 1)[1] not in known]
    manifest = {
        "schema": SCHEMA,
        "item": args.item,
        "url": base.redact(args.url),
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scrapling_version": "0.5.1",
        "legacy_gate_schema": base.SCHEMA,
        "method_count": len(ALL_METHODS),
        "method_list": ALL_METHODS,
        "statuses": statuses,
        "missing_methods": missing,
        "policy": {"no_login": True, "no_cookie_token_profile_read": True,
                   "no_captcha_bypass": True, "no_identity_rotation": True,
                   "proxy_endpoint_not_persisted": True,
                   "mutating_verbs_and_templates_use_ephemeral_local_fixture": True},
        "records": rec.records,
        "saved_files": rec.saved,
        "gate_passed": not missing,
    }
    target = out / "scrapling-full-gate-manifest.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"manifest": str(target), "methods": len(ALL_METHODS), "missing": missing,
            "gate_passed": manifest["gate_passed"]}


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
