"""Android/Linux bridges for the generic crawler stack (offline fixtures only)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "scripts" / "runtime"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Server:
    def __init__(self, body: bytes):
        outer = body

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(outer)))
                self.end_headers()
                self.wfile.write(outer)

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return f"http://127.0.0.1:{self.httpd.server_port}/fixture"

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)


def test_scrapling_autodetects_current_interpreter(tmp_path):
    source = (RUNTIME / "research_scrapling.py").read_text(encoding="utf-8")
    assert '_ilu.find_spec("scrapling")' in source
    if importlib.util.find_spec("scrapling") is None:
        return
    body = b"<html><head><title>Fixture</title></head><body><p>local scrapling marker text</p></body></html>"
    with _Server(body) as url:
        env = dict(os.environ)
        env.pop("SCRAPLING_PYTHON", None)
        proc = subprocess.run(
            [sys.executable, "-B", str(RUNTIME / "research_scrapling.py"), "--url", url,
             "--output-dir", str(tmp_path), "--mode", "fast", "--timeout", "30"],
            env=env, capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, proc.stderr[-300:]
        receipt = json.loads((tmp_path / "scrapling-result.json").read_text(encoding="utf-8"))
        assert receipt["status"] == "ok"
        assert "marker" in receipt["items"][0]["text"].lower()


def test_generic_article_scrapling_uses_runtime_adapter(tmp_path, monkeypatch):
    mod = _load("android_generic_article", ROOT / "scripts" / "adapters" / "misc" / "research_generic_article.py")
    monkeypatch.setenv("SCRAPLING_PYTHON", sys.executable)
    captured = {}

    def fake_run(argv, **kwargs):
        out = Path(argv[argv.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "scrapling-result.json").write_text(
            json.dumps({"items": [{"text": "scr " + "x" * 400}], "text_chars": 404}), encoding="utf-8")
        captured["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    text, note = mod.scrapling_extract("https://example.invalid/page", 30)
    assert text.startswith("scr ") and "scrapling 404 chars" in note
    assert any(Path(arg) == RUNTIME / "research_scrapling.py" for arg in captured["argv"])


def test_curl_impersonate_uses_curl_cffi_without_native_wrapper(monkeypatch):
    mod = _load("android_curl_impersonate", RUNTIME / "research_curl_impersonate.py")
    if mod._curl_cffi()[1] is None:
        return
    monkeypatch.setattr(mod, "tool_dir", lambda: None)
    body = b"<html><head><title>Fixture</title></head><body>" + b"word " * 120 + b"</body></html>"
    with _Server(body) as url:
        result = mod.fetch(url, profile="chrome136", timeout=20)
    assert result["ok"] and "word" in result["text"]
    health = mod.health()
    assert health["ok"] and health["runtime"] == "python:curl_cffi"


def test_crawl4ai_finds_playwright_cache_chromium(tmp_path, monkeypatch):
    if os.name == "nt":
        return  # POSIX Playwright cache layout; Windows uses the legacy junction path below.
    mod = _load("android_crawl4ai", RUNTIME / "research_crawl4ai.py")
    cache = tmp_path / "ms-playwright"
    chrome = cache / "chromium-9999" / "chrome-linux-arm64" / "chrome"
    chrome.parent.mkdir(parents=True)
    chrome.write_bytes(b"#!/bin/sh\nexit 0\n")
    chrome.chmod(0o755)
    monkeypatch.delenv("AWR_CHROME", raising=False)
    monkeypatch.delenv("CHROME_PATH", raising=False)
    monkeypatch.setattr(mod, "_SKILL_ROOT", tmp_path / "skill")
    monkeypatch.setattr(mod, "_browser_roots", lambda: [cache])
    assert mod.chromium_path() == chrome
    assert mod.pw_browsers_layout() == cache


def test_cloakbrowser_finds_local_chromium_without_windows_paths(tmp_path, monkeypatch):
    mod = _load("android_cloakbrowser", RUNTIME / "research_cloakbrowser.py")
    home = tmp_path / "home"
    chrome = home / ".cache" / "ms-playwright" / "chromium-9999" / "chrome-linux-arm64" / "chrome"
    chrome.parent.mkdir(parents=True)
    chrome.write_bytes(b"#!/bin/sh\nexit 0\n")
    chrome.chmod(0o755)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    for key in ("CLOAKBROWSER_BINARY_PATH", "DEEP_RESEARCH_CLOAKBROWSER_EXE",
                "CLOAKBROWSER_EXE", "PLAYWRIGHT_BROWSERS_PATH", "XDG_CACHE_HOME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(mod, "_SKILL_ROOT", tmp_path / "skill")
    assert mod.existing_browser() == chrome


def test_scrapling_virtual_display_helper():
    if not hasattr(os, "name") or os.name == "nt":
        return
    mod = _load("android_scrapling_display", RUNTIME / "research_scrapling.py")
    if shutil.which("Xvfb") is None:
        assert mod._start_virtual_display() == ("", None)
        return
    display, proc = mod._start_virtual_display()
    try:
        assert display.startswith(":") and proc is not None
        assert Path(f"/tmp/.X11-unix/X{display[1:]}").exists()
    finally:
        mod._stop_virtual_display(proc)
    assert proc.poll() is not None
