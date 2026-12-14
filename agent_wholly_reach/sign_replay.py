"""sign_replay — read signature-gated APIs by letting the *page* sign its own request.

Why this exists
---------------
Three platforms gate their read APIs with a request signature that is computed by
obfuscated JavaScript shipped to the browser:

    xiaohongshu   X-s / X-t / X-s-common   (`window._webmsxyw(path, body)`)
    zhihu         x-zse-93 / x-zse-96      (webpack module, not on `window`)
    douyin        a_bogus                  (`byted_acrawler.sign` / webmssdk)

Re-implementing those algorithms in Python rots the moment the vendor ships a new
bundle. This module takes the other road: run the vendor's own bundle in a real
headless browser, let *it* mint the signature, and issue the request **inside the
page context**, where `credentials`/cookies/tokens are already the page's own.

Two ways to read, in order of cost:

1. :func:`capture_api` — the page already calls the API it needs. Open the page,
   listen for a matching response, hand back its JSON. No signing at all, and it
   keeps working when the signing algorithm changes.
2. :func:`sign_headers` / :func:`replay_api` — call the page-exposed signer, then
   `fetch()` from inside the page.

Honesty rules (these are load-bearing, not decoration)
------------------------------------------------------
* No signature is ever fabricated. If the signer is not reachable, the answer is
  ``{"ok": False, "reason": "signature_not_exposed"}`` plus a ``needs`` list that
  says what was missing — never a plausible-looking header.
* ``verified`` stays ``False`` until a real API response came back with those
  headers. A signer that *ran* is not the same as a signer that *worked*.
* Read-only: no login, no publish/like/follow/upload. ``action`` is vetted against
  a write-verb denylist before it is ever evaluated (:func:`_action_allowed`).
* Cookies are used only inside the page context. Only *names* leave the browser
  (``cookie_names``); values are never copied into a return value.

Kill switch
-----------
``AWR_NO_SIGN_REPLAY=1`` (or ``true`` / ``yes`` / ``on``) makes every entry point
return ``disabled_by_env`` without importing playwright or launching a browser.

Pure stdlib + playwright/patchright, both imported lazily: a machine without the
browser stack gets a ``browser_stack_missing`` reason, never an exception.
"""
from __future__ import annotations

import importlib
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

__all__ = [
    "DEFAULT_PAGE_URLS",
    "KILL_SWITCH_ENV",
    "PLATFORM_ALIASES",
    "available",
    "capture_api",
    "replay_api",
    "sign_headers",
]

PKG_ROOT = Path(__file__).resolve().parents[1]
VENDOR = PKG_ROOT / "vendor" / "scrapling-runtime"
KILL_SWITCH_ENV = "AWR_NO_SIGN_REPLAY"

DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

#: Images/fonts/media never carry an API response; skipping them keeps a capture
#: near 2-4 s. Stylesheets stay on: some SPAs hydrate only after the CSS applies.
BLOCKED_RESOURCES = ("image", "media", "font")

MAX_TEXT = 200_000
TRUTHY = ("1", "true", "yes", "on")

PLATFORM_ALIASES = {
    "xhs": "xiaohongshu",
    "rednote": "xiaohongshu",
    "redbook": "xiaohongshu",
    "xiaohongshu": "xiaohongshu",
    "小红书": "xiaohongshu",
    "zhihu": "zhihu",
    "知乎": "zhihu",
    "douyin": "douyin",
    "抖音": "douyin",
    "tiktok": "douyin",
}

DEFAULT_PAGE_URLS = {
    "xiaohongshu": "https://www.xiaohongshu.com/explore",
    "zhihu": "https://www.zhihu.com/",
    "douyin": "https://www.douyin.com/",
}

#: Where a platform's signed API really lives when the API path is root-relative.
#: Measured: the xiaohongshu web app signs and sends to edith.xiaohongshu.com; the
#: same path on www.xiaohongshu.com answers 500 "create invoker failed".
API_ORIGINS = {"xiaohongshu": "https://edith.xiaohongshu.com"}

#: Candidate globals per platform. Order = most likely first. A name is only ever
#: used when `typeof` says `function`; presence in this list proves nothing.
SIGNER_CANDIDATES = {
    "xiaohongshu": ("_webmsxyw", "_wmsxyw", "_webmsxyw_sign", "xhsSign", "_signature"),
    "douyin": ("byted_acrawler.sign", "byted_acrawler.sign_web", "webmssdk.sign",
               "byted_acrawler"),
}

#: Words that mean "the operator is about to write something". An `action` snippet
#: carrying any of them is refused before the browser is even launched.
WRITE_TOKENS = (
    "发布", "发表", "上传", "点赞", "点踩", "收藏", "关注", "举报", "私信", "打赏",
    "投币", "转发", "发送", "提交", "删除", "登录", "注册", "购买", "支付", "下单",
    "喜欢",
    "publish", "upload", "submit", "login", "signup", "logout", "delete", "confirm",
    "like", "follow", "subscribe",
    "method: 'post'", 'method:"post"', "method:'post'", 'method: "post"',
)

# Requests this module will issue on its own behalf. POST is included because the
# XHS feed/comment reads are POST; every mutating verb is not.
READ_METHODS = ("GET", "POST", "HEAD")

_COUNT_KEYS = ("data", "items", "list", "answers", "comments", "aweme_list", "results",
               "comments_list", "replies", "note_list", "notes")


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _ms(started: float) -> int:
    return int((time.time() - started) * 1000)


def _kill_switch() -> bool:
    return os.environ.get(KILL_SWITCH_ENV, "").strip().lower() in TRUTHY


def _disabled(started: float, via: str) -> dict[str, Any]:
    return {"ok": False, "via": via, "reason": f"disabled_by_env({KILL_SWITCH_ENV}=1)",
            "error": "disabled_by_env", "ms": _ms(started), "kill_switch": True,
            "needs": [f"unset {KILL_SWITCH_ENV}"]}


def _canon_platform(platform: str) -> str:
    key = re.sub(r"[\s_\-]+", "", str(platform or "").strip().lower())
    return PLATFORM_ALIASES.get(key, key)


def _count_items(payload: Any, depth: int = 0) -> int:
    """Best-effort "how many rows did we get"; 0 when the shape is unknown."""
    if depth > 3:
        return 0
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict):
        for key in _COUNT_KEYS:
            value = payload.get(key)
            if isinstance(value, list):
                return len(value)
            if isinstance(value, dict):
                found = _count_items(value, depth + 1)
                if found:
                    return found
    return 0


def _json_or_none(text: str) -> Any:
    body = (text or "").lstrip("\ufeff").strip()
    if not body or body[0] not in "{[":
        return None
    try:
        return json.loads(body)
    except ValueError:
        return None


def _action_allowed(action: str | None) -> tuple[bool, str]:
    """Read-only gate for a caller-supplied JS snippet."""
    if not action:
        return True, ""
    haystack = str(action).lower()
    for token in WRITE_TOKENS:
        probe = token.lower()
        if probe.endswith(("'", '"')) or "method" in probe:
            if probe in haystack:
                return False, f"action_contains_write_call:{token}"
            continue
        if probe in haystack:
            return False, f"action_contains_write_verb:{token}"
    return True, ""


def _clean_bogus(value: str) -> str:
    """``a_bogus=xxx`` / ``?a_bogus=xxx`` -> ``xxx`` (a signer may hand back the pair)."""
    raw = str(value or "").strip().lstrip("?&")
    for prefix in ("a_bogus=", "a-bogus="):
        if raw.startswith(prefix):
            return raw[len(prefix):]
    return raw


def _normalize_sign(raw: Any) -> tuple[dict[str, str], dict[str, str]]:
    """Split a signer result into (headers, query) with canonical casing."""
    headers: dict[str, str] = {}
    query: dict[str, str] = {}
    if isinstance(raw, str):
        parsed = _json_or_none(raw)
        if parsed is None:
            if raw and len(raw) < 4096:
                # A bare string signer result is only trustworthy as a_bogus.
                query["a_bogus"] = _clean_bogus(raw)
            return headers, query
        raw = parsed
    if not isinstance(raw, dict):
        return headers, query
    for key, value in raw.items():
        name = str(key)
        low = name.lower().replace("_", "-")
        if low in ("x-s", "x-t", "x-s-common"):
            headers[{"x-s": "X-s", "x-t": "X-t", "x-s-common": "X-s-common"}[low]] = str(value)
        elif low in ("a-bogus", "a_bogus", "abogus"):
            query["a_bogus"] = _clean_bogus(value)
        elif low in ("x-zse-93", "x-zse-96"):
            headers[low.upper()] = str(value)
    return headers, query


# ---------------------------------------------------------------------------
# browser stack
# ---------------------------------------------------------------------------

_IMPORT_CACHE: dict[str, tuple[Any, str]] = {}


def _import_stack(name: str) -> tuple[Any, str]:
    """Import ``<name>.sync_api``; the bundled runtime wins over a system install.

    The bundled copy is the *pinned* one and is the copy whose expected chromium
    revision is the one installed in ``ms-playwright``; a system-wide playwright
    may want a browser build this machine never downloaded. The system copy is the
    fallback (e.g. a CPython for which the vendored binary wheels do not fit).

    Never raises: ``(module, "")`` or ``(None, "ModuleNotFoundError: ...")`` so a
    machine without the stack gets a reason instead of a traceback.
    """
    if name in _IMPORT_CACHE:
        return _IMPORT_CACHE[name]
    error = ""
    attempts = ["vendor", "installed"] if VENDOR.is_dir() else ["installed"]
    for attempt in attempts:
        if attempt == "vendor":
            if str(VENDOR) not in sys.path:
                sys.path.insert(0, str(VENDOR))
        elif str(VENDOR) in sys.path:
            # A broken vendored copy (wheels for another CPython) must not shadow
            # the system install we are about to try.
            sys.path.remove(str(VENDOR))
        # A half-imported copy leaves modules in sys.modules that would keep
        # shadowing whatever we try next: drop them for every attempt.
        for mod in [m for m in list(sys.modules) if m == name or m.startswith(name + ".")]:
            sys.modules.pop(mod, None)
        try:
            module = importlib.import_module(f"{name}.sync_api")
            _IMPORT_CACHE[name] = (module, "")
            return module, ""
        except Exception as exc:  # noqa: BLE001 - absence is a reportable state
            error = f"{type(exc).__name__}: {exc}"[:300]
    _IMPORT_CACHE[name] = (None, error)
    return None, error


def _browser_cache() -> Path | None:
    explicit = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip()
    candidates: list[Path] = []
    if explicit and explicit != "0":
        candidates.append(Path(explicit).expanduser())
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "ms-playwright")
    candidates.append(Path.home() / ".cache" / "ms-playwright")
    for path in candidates:
        if path.is_dir():
            return path
    return None


def _expected_chromium_rev(module: Any) -> str:
    """The chromium revision the installed playwright driver looks for (e.g. "1255")."""
    try:
        root = importlib.import_module(str(module.__name__).split(".")[0])
        driver = Path(root.__file__).resolve().parent / "driver" / "package" / "browsers.json"
        spec = json.loads(driver.read_text(encoding="utf-8"))
        for row in spec.get("browsers") or []:
            if row.get("name") == "chromium":
                return str(row.get("revision") or "")
    except Exception:  # noqa: BLE001 - a driver without browsers.json is not fatal
        pass
    return ""


def _chromium_executable(cache: Path | None, prefer_rev: str = "") -> str | None:
    if cache is None:
        return None
    wanted = f"chromium-{prefer_rev}" if prefer_rev else ""
    folders = [p for p in cache.glob("chromium-*") if p.is_dir()]
    folders.sort(key=lambda p: (p.name == wanted, p.name), reverse=True)
    for folder in folders:
        # chrome-win64 is what current playwright installs; chrome-win is the old layout.
        for rel in ("chrome-win64/chrome.exe", "chrome-win/chrome.exe", "chrome-linux/chrome",
                    "chrome-mac/Chromium.app/Contents/MacOS/Chromium"):
            candidate = folder / rel
            if candidate.is_file():
                return str(candidate)
    return None


def available() -> dict[str, Any]:
    """Is the browser stack usable? Reports, never launches."""
    report: dict[str, Any] = {
        "ok": False,
        "kill_switch": _kill_switch(),
        "playwright": False,
        "patchright": False,
        "chromium": None,
        "executable": None,
        "cache": None,
        "vendor": str(VENDOR) if VENDOR.is_dir() else None,
        "engine": None,
        "reason": None,
        "errors": {},
    }
    if report["kill_switch"]:
        report["reason"] = f"disabled_by_env({KILL_SWITCH_ENV}=1)"
        return report
    modules: dict[str, Any] = {}
    for name in ("playwright", "patchright"):
        module, error = _import_stack(name)
        modules[name] = module
        report[name] = bool(module)
        if error:
            report["errors"][name] = error
    engine = "playwright" if modules["playwright"] else (
        "patchright" if modules["patchright"] else None)
    report["engine"] = engine
    cache = _browser_cache()
    if cache is not None:
        report["cache"] = str(cache)
        found = sorted((p.name for p in cache.glob("chromium-*") if p.is_dir()), reverse=True)
        report["chromium"] = found[:6] or None
    expected = _expected_chromium_rev(modules[engine]) if engine else ""
    report["expected_revision"] = expected or None
    report["executable"] = _chromium_executable(cache, expected)
    match = re.search(r"chromium-(\d+)", str(report["executable"] or ""))
    report["executable_revision"] = match.group(1) if match else None
    report["revision_match"] = bool(expected and report["executable_revision"] == expected)
    if not engine:
        report["reason"] = "browser_stack_missing"
    elif not report["executable"]:
        report["reason"] = "chromium_not_installed"
    else:
        report["ok"] = True
        if expected and not report["revision_match"]:
            report["note"] = (f"{engine} 期望 chromium-{expected}，缓存里是 "
                              f"chromium-{report['executable_revision']}；launch 可能失败")
    return report


class BrowserUnavailable(RuntimeError):
    """The browser stack could not be imported or launched."""


class _Session:
    """One browser session; closes the browser on exit.

    This class is the single seam tests replace: everything below it (goto,
    evaluate, response listening) is exercised against fakes, so the suite never
    starts a real browser.
    """

    def __init__(self, *, use_patchright: bool = False, proxy: str | None = None,
                 timeout: float = 30.0, block_assets: bool = True,
                 headless: bool = True):
        self.engine = "patchright" if use_patchright else "playwright"
        self.proxy = proxy
        self.timeout = float(timeout)
        self.block_assets = block_assets
        self.headless = headless
        self.page: Any = None
        self.context: Any = None
        self.browser: Any = None
        self._pw: Any = None
        self.warnings: list[str] = []

    # -- routing ------------------------------------------------------------
    def _route(self, route: Any) -> None:
        try:
            if route.request.resource_type in BLOCKED_RESOURCES:
                route.abort()
            else:
                route.continue_()
        except Exception:  # noqa: BLE001 - a route torn down mid-flight is noise
            pass

    # -- lifecycle ----------------------------------------------------------
    def __enter__(self) -> "_Session":
        module, error = _import_stack(self.engine)
        if module is None:
            raise BrowserUnavailable(f"browser_stack_missing: {error or self.engine}")
        self._pw = module.sync_playwright().start()
        launch: dict[str, Any] = {
            "headless": self.headless,
            "args": ["--disable-blink-features=AutomationControlled",
                     "--no-first-run", "--no-default-browser-check",
                     "--disable-dev-shm-usage"],
        }
        if self.proxy:
            launch["proxy"] = {"server": self.proxy}
        self.browser = self._pw.chromium.launch(**launch)
        self.context = self.browser.new_context(
            user_agent=DEFAULT_UA,
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
            viewport={"width": 1366, "height": 900},
            java_script_enabled=True,
        )
        self.page = self.context.new_page()
        try:
            self.page.set_default_timeout(int(self.timeout * 1000))
        except Exception:  # noqa: BLE001 - older driver builds
            pass
        if self.block_assets:
            try:
                self.page.route("**/*", self._route)
            except Exception as exc:  # noqa: BLE001
                self.warnings.append(f"route: {type(exc).__name__}")
        return self

    def __exit__(self, *_exc: Any) -> None:
        for closer in (self.browser, self._pw):
            if closer is None:
                continue
            try:
                closer.close() if closer is self.browser else closer.stop()
            except Exception:  # noqa: BLE001 - teardown must not mask the result
                pass
        self.page = None
        self.context = None
        self.browser = None
        self._pw = None

    # -- convenience --------------------------------------------------------
    def cookie_names(self) -> list[str]:
        try:
            cookies = self.context.cookies() or []
        except Exception:  # noqa: BLE001
            return []
        names = sorted({str(c.get("name")) for c in cookies if c.get("name")})
        return names


def _scroll(page: Any, steps: int) -> None:
    steps = max(0, min(int(steps or 0), 10))
    for _ in range(steps):
        page.mouse.wheel(0, 1400)
        page.wait_for_timeout(350)


#: Static signature headers a page sends on every signed call. They are device
#: identity, not per-request proof, so reusing *the page's own* value is honest —
#: nothing is computed or invented here.
BORROWED_HEADERS = ("x-s-common",)


def _borrow_page_headers(page: Any, match: str = "/api/") -> dict[str, str]:
    """Remember the page's own ``x-s-common`` as its requests fly past.

    Signers like xiaohongshu's ``_webmsxyw`` only mint X-s/X-t; the accompanying
    ``X-S-Common`` is lifted from the page's own first signed request. Nothing is
    fabricated: it is the same value the page already sent.
    """
    borrowed: dict[str, str] = {}

    def _on_request(request: Any) -> None:
        try:
            url = str(getattr(request, "url", "") or "")
            if match not in url:
                return
            headers = getattr(request, "headers", {}) or {}
            lowered = {str(k).lower(): v for k, v in headers.items()}
            for name in BORROWED_HEADERS:
                if name in lowered and name not in borrowed:
                    borrowed[name] = str(lowered[name])
        except Exception:  # noqa: BLE001 - a listener must never break the page
            pass

    try:
        page.on("request", _on_request)
    except Exception:  # noqa: BLE001
        pass
    return borrowed


def _borrowed_as_headers(borrowed: dict[str, str]) -> dict[str, str]:
    return {("X-S-Common" if key == "x-s-common" else key.title()): value
            for key, value in borrowed.items()}


def _goto(page: Any, url: str, timeout: float) -> str:
    """Navigate; returns "" or a short error string (navigation is best-effort)."""
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=int(timeout * 1000))
        return ""
    except Exception as exc:  # noqa: BLE001 - a 403 landing page is still usable
        return f"goto: {type(exc).__name__}: {exc}"[:200]


# ---------------------------------------------------------------------------
# in-page scripts
# ---------------------------------------------------------------------------

#: Probe the candidate globals and, for the first callable one, call it with
#: (path, body) trying string / object / path-only call conventions.
_SIGN_PATH_BODY_JS = """
(args) => {
  const pick = (n) => {
    try {
      let o = window;
      for (const part of String(n).split('.')) {
        if (o == null) return undefined;
        o = o[part];
      }
      return o;
    } catch (e) { return undefined; }
  };
  const found = [];
  let name = null, fn = null;
  for (const n of (args.names || [])) {
    const value = pick(n);
    found.push({ name: n, type: typeof value });
    if (name === null && typeof value === 'function') { name = n; fn = value; }
  }
  const out = { found, name };
  if (fn === null) { out.ok = false; out.error = 'not_function'; return out; }
  const attempts = [];
  const parseBody = () => { try { return JSON.parse(args.body); } catch (e) { return args.body; } };
  const tries = [
    ['string', () => fn(args.path, args.body)],
    ['object', () => fn(args.path, parseBody())],
    ['path-only', () => fn(args.path)],
  ];
  for (const [label, call] of tries) {
    try {
      const result = call();
      out.ok = true;
      out.call = label;
      out.result = result;
      return out;
    } catch (e) { attempts.push(label + ': ' + String(e).slice(0, 120)); }
  }
  out.ok = false;
  out.error = 'call_failed';
  out.attempts = attempts;
  return out;
}
"""

#: Same idea for an object-argument signer (douyin's `byted_acrawler.sign({url})`).
_SIGN_URL_JS = """
(args) => {
  const pick = (n) => {
    try {
      let o = window;
      for (const part of String(n).split('.')) {
        if (o == null) return undefined;
        o = o[part];
      }
      return o;
    } catch (e) { return undefined; }
  };
  const found = [];
  let name = null, fn = null;
  for (const n of (args.names || [])) {
    const value = pick(n);
    found.push({ name: n, type: typeof value });
    if (name === null && typeof value === 'function') { name = n; fn = value; }
  }
  const out = { found, name };
  if (fn === null) {
    out.ok = false;
    out.error = 'not_function';
    // Say what the object we did find actually holds: that is the next lead.
    const asObject = found.find((f) => f.type === 'object');
    if (asObject) {
      try {
        const value = pick(asObject.name);
        out.keys = Object.keys(value).slice(0, 15).map((k) => [k, typeof value[k]]);
      } catch (e) { out.keys = null; }
    }
    return out;
  }
  const attempts = [];
  for (const [label, arg] of [['object', { url: args.url }], ['string', args.url]]) {
    try {
      const result = fn(arg);
      out.ok = true;
      out.call = label;
      out.result = result;
      return out;
    } catch (e) { attempts.push(label + ': ' + String(e).slice(0, 120)); }
  }
  out.ok = false;
  out.error = 'call_failed';
  out.attempts = attempts;
  return out;
}
"""

#: The read request itself, issued from the page so cookies/tokens/UA are its own.
_FETCH_JS = """
async (args) => {
  try {
    const init = { method: args.method, credentials: 'include', headers: args.headers || {} };
    if (args.body != null && args.method !== 'GET' && args.method !== 'HEAD') {
      init.body = args.body;
    }
    const response = await fetch(args.url, init);
    const text = await response.text();
    let payload = null;
    try { payload = JSON.parse(text); } catch (e) { payload = null; }
    return { ok: true, status: response.status, url: response.url || args.url,
             text: text.slice(0, args.max_text || 200000), json: payload };
  } catch (e) {
    return { ok: false, error: 'fetch_failed: ' + String(e).slice(0, 200) };
  }
}
"""


def _sign_in_page(page: Any, platform: str, *, path: str, body: str | None,
                  url: str = "") -> dict[str, Any]:
    """Call the page's own signer. Returns the raw probe dict, ``ok`` included."""
    names = SIGNER_CANDIDATES.get(platform, ())
    if not names:
        return {"ok": False, "error": "no_signer_candidates", "found": []}
    if platform == "douyin":
        return page.evaluate(_SIGN_URL_JS, {"kind": "sign", "names": list(names),
                                            "url": url or path})
    return page.evaluate(_SIGN_PATH_BODY_JS,
                         {"kind": "sign", "names": list(names), "path": path,
                          "body": body if body is not None else "{}"})


# ---------------------------------------------------------------------------
# 1. capture: let the page make its own request
# ---------------------------------------------------------------------------

def _read_response(response: Any, warnings: list[str]) -> dict[str, Any]:
    """Body of one playwright response -> {status, url, text, json, count}."""
    status = 0
    url = ""
    text = ""
    try:
        status = int(getattr(response, "status", 0) or 0)
    except Exception:  # noqa: BLE001
        status = 0
    try:
        url = str(getattr(response, "url", "") or "")
    except Exception:  # noqa: BLE001
        url = ""
    try:
        text = str(response.text() or "")
    except Exception as exc:  # noqa: BLE001 - redirects and aborted bodies have none
        warnings.append(f"body: {type(exc).__name__}")
        text = ""
    payload = _json_or_none(text)
    return {"status": status, "url": url, "text": text, "json": payload,
            "count": _count_items(payload)}


def capture_api(page_url: str, url_pattern: str, *, timeout: float = 25,
                action: str | None = None, scroll: int = 0, wait_ms: int = 1500,
                proxy: str | None = None, use_patchright: bool = False,
                headless: bool = True, block_assets: bool = True) -> dict[str, Any]:
    """Open ``page_url`` and return the JSON of the best response matching ``url_pattern``.

    This is the algorithm-agnostic route: the page signs its own XHR, we just
    listen. Pages usually fire several matching calls (a config probe, then the real
    list), so the answer with rows wins over the first one that merely matched.
    ``action`` is a small JS snippet used only to *trigger* a read (open the comment
    tab, click "展开更多"); it is vetted against :data:`WRITE_TOKENS` first.
    ``scroll`` is a wheel-step count (0-10).

    ``final_url`` says where the browser actually ended up — that is usually the
    fastest answer to "where did it stick" (a redirect to a login wall, a 404 page).

    Returns ``{"ok", "status", "url", "json", "text", "via", "ms", "error", ...}``.
    """
    started = time.time()
    result: dict[str, Any] = {
        "ok": False, "status": 0, "url": "", "json": None, "text": "",
        "via": "capture", "ms": 0, "error": None, "pattern": str(url_pattern),
        "page_url": page_url, "count": 0, "cookie_names": [], "seen": [],
        "engine": "patchright" if use_patchright else "playwright",
    }
    if _kill_switch():
        result.update(_disabled(started, "capture"))
        return result
    try:
        pattern = re.compile(url_pattern)
    except re.error as exc:
        result.update(error="bad_pattern", reason=str(exc)[:200], ms=_ms(started))
        return result
    allowed, why = _action_allowed(action)
    if not allowed:
        result.update(error="action_not_read_only", reason=why, ms=_ms(started),
                      needs=["action 只允许滚动/点开评论/展开更多"])
        return result

    hits: list[Any] = []
    seen: list[str] = []
    warnings: list[str] = []

    def _on_response(response: Any) -> None:
        try:
            url = str(getattr(response, "url", "") or "")
            if not url:
                return
            if pattern.search(url):
                if len(hits) < 8:
                    hits.append(response)
                return
            if len(seen) < 12 and url not in seen and (
                    "/api/" in url or "/aweme/" in url or "graphql" in url):
                seen.append(url)
        except Exception:  # noqa: BLE001 - a listener must never break the page
            pass

    try:
        with _Session(use_patchright=use_patchright, proxy=proxy, timeout=timeout,
                      block_assets=block_assets, headless=headless) as session:
            page = session.page
            page.on("response", _on_response)
            goto_error = _goto(page, page_url, timeout)
            if goto_error:
                warnings.append(goto_error)
            if action:
                try:
                    page.evaluate(action)
                except Exception as exc:  # noqa: BLE001 - action is best-effort
                    warnings.append(f"action: {type(exc).__name__}")
            if scroll:
                try:
                    _scroll(page, scroll)
                except Exception as exc:  # noqa: BLE001
                    warnings.append(f"scroll: {type(exc).__name__}")
            try:
                page.wait_for_timeout(max(0, int(wait_ms)))
            except Exception:  # noqa: BLE001
                pass
            deadline = started + max(1.0, float(timeout))
            while not hits and time.time() < deadline:
                try:
                    page.wait_for_timeout(200)
                except Exception:  # noqa: BLE001
                    break
            if hits:
                try:
                    page.wait_for_timeout(min(1200, max(0, int(wait_ms))))
                except Exception:  # noqa: BLE001
                    pass
            cookie_names = session.cookie_names()

            result["cookie_names"] = cookie_names
            result["seen"] = list(seen)
            result["warnings"] = warnings
            result["matches"] = [str(getattr(h, "url", "") or "") for h in hits]
            try:
                # Where the browser actually ended up: a redirect to /account/unhuman
                # (zhihu) or /404 (xiaohongshu) is the answer to "where did it stick".
                result["final_url"] = str(getattr(page, "url", "") or "")
            except Exception:  # noqa: BLE001
                result["final_url"] = ""
            if not hits:
                result.update(error="no_matching_response", status=0,
                              reason="no_matching_response",
                              needs=["换 action（点开评论/展开更多）或放宽 url_pattern",
                                     "确认页面是否被风控/登录墙拦下"],
                              ms=_ms(started))
                return result

            # A page usually fires several matching XHRs (config, then the real list).
            # Prefer the first one that actually carries rows; fall back to the first
            # parseable one so "200 with a payload" still beats "no answer at all".
            best: dict[str, Any] | None = None
            best_score: tuple[int, int, int] = (-1, -1, -1)
            for response in hits:
                candidate = _read_response(response, warnings)
                score = (1 if candidate["count"] else 0,
                         1 if candidate["status"] == 200 else 0,
                         1 if candidate["json"] is not None else 0)
                if score > best_score:
                    best, best_score = candidate, score
            best = best or _read_response(hits[0], warnings)
            status = best["status"]
            payload = best["json"]
            result.update(
                ok=bool(status == 200 and (payload is not None or best["text"])),
                status=status, url=best["url"], json=payload,
                text=best["text"][:MAX_TEXT], count=best["count"],
                error=None if status == 200 else f"http_{status}",
                reason=None if status == 200 else "http_error",
                ms=_ms(started),
            )
            return result
    except BrowserUnavailable as exc:
        result.update(error="browser_stack_missing", reason=str(exc)[:300],
                      ms=_ms(started), needs=["安装 playwright 或提供 vendor/scrapling-runtime"],
                      available=available())
        return result
    except Exception as exc:  # noqa: BLE001 - a broken browser must not raise
        result.update(error="browser_failed", reason=f"{type(exc).__name__}: {exc}"[:300],
                      ms=_ms(started), warnings=warnings)
        return result


# ---------------------------------------------------------------------------
# 2. sign the page's own way
# ---------------------------------------------------------------------------

def _sign_result(platform: str, probe: dict[str, Any], session: "_Session | None",
                 started: float) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ok": False, "platform": platform, "headers": {}, "cookie_names": [],
        "reason": None, "needs": [], "ms": 0, "found": [], "signer": None,
        "verified": False, "query": {}, "probe": probe,
    }
    if session is not None:
        out["cookie_names"] = session.cookie_names()
    out["ms"] = _ms(started)
    if not probe or not probe.get("ok"):
        found = probe.get("found") or []
        out["found"] = found
        out["reason"] = "not_exposed"
        out["error"] = str(probe.get("error") or "not_exposed")
        out["needs"] = [f"页面未暴露 signer（候选：{', '.join(SIGNER_CANDIDATES.get(platform, ())) or '无'}）",
                        "或改用 capture_api：不签名，直接截页面自身 XHR"]
        return out
    headers, query = _normalize_sign(probe.get("result"))
    out["found"] = probe.get("found") or []
    out["signer"] = probe.get("name")
    out["call"] = probe.get("call")
    out["headers"] = headers
    out["query"] = query
    if headers or query:
        out["ok"] = True
        return out
    out["reason"] = "signer_returned_nothing"
    out["needs"] = ["signer 返回值的形状未知（既不是 X-s/X-t 也不是 a_bogus 字符串）",
                    "记录 probe.result 形状后再决定是否支持"]
    return out


def sign_headers(platform: str, page_url: str = "", *, timeout: float = 25,
                 proxy: str | None = None, path: str | None = None,
                 payload: Any = None, use_patchright: bool = False,
                 headless: bool = True) -> dict[str, Any]:
    """Mint signature headers with the page's own JS. Never fabricates one.

    ``path``/``payload`` matter: XHS signs ``path + body``, so a header is only
    valid for the request it was minted for. The result says which one that was
    (``signed_for``) — :func:`replay_api` re-signs per request instead of reusing.

    zhihu and douyin return ``{"ok": False, "reason": "not_exposed"}`` unless their
    signer really is reachable; the honest answer beats a plausible one.
    """
    started = time.time()
    key = _canon_platform(platform)
    out: dict[str, Any] = {
        "ok": False, "platform": key or str(platform), "headers": {}, "cookie_names": [],
        "reason": None, "needs": [], "ms": 0, "found": [], "signer": None,
        "verified": False, "query": {},
    }
    if _kill_switch():
        out.update(_disabled(started, "sign"))
        return out

    if key == "zhihu":
        out.update(reason="not_exposed",
                   needs=["知乎 x-zse-96 在 webpack 模块内，未挂到 window",
                          "改用 capture_api 截页面自身 /api/v4/... XHR"],
                   next={"fn": "capture_api",
                         "args": {"page_url": page_url or DEFAULT_PAGE_URLS["zhihu"],
                                  "url_pattern": "/api/v4/"}},
                   ms=_ms(started))
        return out
    if key not in SIGNER_CANDIDATES:
        out.update(reason="unsupported_platform", ms=_ms(started),
                   needs=["已支持：xiaohongshu / zhihu / douyin（或直接用 capture_api）"])
        return out

    page_url = page_url or DEFAULT_PAGE_URLS.get(key, "")
    sign_path = path or ("/api/sns/web/v1/feed" if key == "xiaohongshu" else page_url)
    body = None
    if key == "xiaohongshu":
        body = json.dumps(payload or {}, ensure_ascii=False, separators=(",", ":"))
    try:
        with _Session(use_patchright=use_patchright, proxy=proxy, timeout=timeout,
                      headless=headless) as session:
            page = session.page
            borrowed = _borrow_page_headers(
                page, "/api/sns/" if key == "xiaohongshu" else "/api/")
            _goto(page, page_url, timeout)
            try:
                page.wait_for_timeout(1200)
            except Exception:  # noqa: BLE001
                pass
            probe = _sign_in_page(page, key, path=sign_path, body=body, url=sign_path)
            result = _sign_result(key, probe, session, started)
            if result.get("ok"):
                extra = _borrowed_as_headers(borrowed)
                if extra:
                    # xiaohongshu needs X-S-Common alongside X-S/X-T; the page's own
                    # value is reused verbatim, never invented.
                    result["headers"] = {**extra, **result["headers"]}
                    result["borrowed_headers"] = sorted(extra)
            result["page_url"] = page_url
            result["signed_for"] = {"path": sign_path,
                                    "payload": payload,
                                    "note": "签名与 path+body 绑定；换请求必须重签"}
            result["engine"] = session.engine
            return result
    except BrowserUnavailable as exc:
        out.update(reason="browser_stack_missing", error=str(exc)[:300], ms=_ms(started),
                   needs=["安装 playwright 或提供 vendor/scrapling-runtime"])
        return out
    except Exception as exc:  # noqa: BLE001
        out.update(reason="browser_failed", error=f"{type(exc).__name__}: {exc}"[:300],
                   ms=_ms(started))
        return out


# ---------------------------------------------------------------------------
# 3. sign + fetch inside the page
# ---------------------------------------------------------------------------

def _resolve_request(platform: str, api_url: str, page_url: str, method: str,
                     payload: Any) -> tuple[str, str, str | None]:
    """Build (absolute_url, signed_path, body) for one read request.

    A root-relative ``api_url`` resolves against the platform's API origin first
    (:data:`API_ORIGINS`) and only then against the page origin — resolving it
    against the page *path* would turn ``/api/x`` on ``/explore`` into
    ``/explore/api/x`` and land on a 404 page (measured on xiaohongshu).
    """
    method = method.upper()
    url = str(api_url or "")
    if url.startswith("/"):
        origin = API_ORIGINS.get(platform)
        if not origin:
            base = urllib.parse.urlsplit(page_url)
            origin = f"{base.scheme}://{base.netloc}"
        url = origin.rstrip("/") + url
    body: str | None = None
    if isinstance(payload, str):
        body = payload
    elif isinstance(payload, (dict, list)):
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if method == "GET" and isinstance(payload, dict):
        query = urllib.parse.urlencode({k: v for k, v in payload.items()
                                        if isinstance(v, (str, int, float))})
        if query:
            url = url + ("&" if "?" in url else "?") + query
        body = None
    parts = urllib.parse.urlsplit(url)
    signed_path = parts.path + (f"?{parts.query}" if parts.query else "")
    return url, signed_path, body


def replay_api(platform: str, api_url: str, *, method: str = "GET",
               payload: Any = None, page_url: str | None = None,
               timeout: float = 30, proxy: str | None = None,
               use_patchright: bool = False, headless: bool = True) -> dict[str, Any]:
    """Sign with the page's own JS, then ``fetch`` from inside the page.

    Returns the parsed JSON. When the signer is not reachable the answer is
    ``{"ok": False, "reason": "signature_not_exposed", "needs": [...]}`` — the
    caller is expected to switch to :func:`capture_api`, and the hint says so.
    """
    started = time.time()
    key = _canon_platform(platform)
    method = str(method or "GET").upper()
    out: dict[str, Any] = {"ok": False, "platform": key or str(platform), "via": "replay",
                           "status": 0, "url": str(api_url), "json": None, "text": "",
                           "ms": 0, "reason": None, "error": None, "needs": [],
                           "headers_used": [], "cookie_names": [], "verified": False}
    if _kill_switch():
        out.update(_disabled(started, "replay"))
        return out
    if method not in READ_METHODS:
        out.update(reason="method_not_read_only", error="method_not_read_only",
                   ms=_ms(started), needs=[f"允许：{', '.join(READ_METHODS)}"])
        return out
    if key == "zhihu" or key not in SIGNER_CANDIDATES:
        reason = "not_exposed" if key == "zhihu" else "unsupported_platform"
        out.update(reason="signature_not_exposed", signer_reason=reason, ms=_ms(started),
                   needs=["该平台的签名函数不暴露在 window",
                          "改用 capture_api：不签名，直接截页面自身 XHR"],
                   next={"fn": "capture_api",
                         "args": {"page_url": page_url or DEFAULT_PAGE_URLS.get(key, ""),
                                  "url_pattern": "/api/"}})
        return out

    page_url = page_url or DEFAULT_PAGE_URLS.get(key, "")
    url, signed_path, body = _resolve_request(key, str(api_url), page_url, method, payload)
    try:
        with _Session(use_patchright=use_patchright, proxy=proxy, timeout=timeout,
                      headless=headless) as session:
            page = session.page
            borrowed = _borrow_page_headers(
                page, "/api/sns/" if key == "xiaohongshu" else "/api/")
            goto_error = _goto(page, page_url, timeout)
            if goto_error:
                out["warnings"] = [goto_error]
            try:
                page.wait_for_timeout(1200)
            except Exception:  # noqa: BLE001
                pass
            probe = _sign_in_page(page, key, path=signed_path, body=body, url=signed_path)
            signed = _sign_result(key, probe, session, started)
            out["sign"] = {k: signed.get(k) for k in ("ok", "reason", "signer", "found",
                                                       "call", "headers", "query", "needs")}
            out["cookie_names"] = signed.get("cookie_names") or session.cookie_names()
            if not signed.get("ok"):
                out.update(reason="signature_not_exposed", ms=_ms(started),
                           needs=signed.get("needs") or ["signer 未暴露"],
                           next={"fn": "capture_api",
                                 "args": {"page_url": page_url, "url_pattern": "/api/"}})
                return out

            headers = {**_borrowed_as_headers(borrowed), **dict(signed.get("headers") or {})}
            headers.setdefault("Content-Type", "application/json;charset=UTF-8")
            query = dict(signed.get("query") or {})
            if query:
                url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(query)
            out["headers_used"] = sorted(headers)
            fetched = page.evaluate(_FETCH_JS, {"kind": "fetch", "url": url,
                                                "method": method, "headers": headers,
                                                "body": body, "max_text": MAX_TEXT})
            if not fetched or not fetched.get("ok"):
                out.update(reason="fetch_failed", error=str((fetched or {}).get("error"))[:300],
                           ms=_ms(started))
                return out
            payload_out = fetched.get("json")
            text = str(fetched.get("text") or "")
            status = int(fetched.get("status") or 0)
            # An API read that answers 200 with HTML is not a read: on xiaohongshu a
            # wrong path lands on a 404 *page* that still returns 200. JSON or bust.
            ok = bool(status == 200 and payload_out is not None)
            out.update(ok=ok, status=status, url=str(fetched.get("url") or url),
                       json=payload_out, text=text[:MAX_TEXT],
                       count=_count_items(payload_out),
                       verified=ok,
                       error=None if ok else (
                           f"http_{status}" if status != 200 else "non_json_response"),
                       reason=None if ok else (
                           "http_error" if status != 200 else "non_json_response"),
                       ms=_ms(started), signed_for={"path": signed_path, "method": method})
            return out
    except BrowserUnavailable as exc:
        out.update(reason="browser_stack_missing", error=str(exc)[:300], ms=_ms(started),
                   needs=["安装 playwright 或提供 vendor/scrapling-runtime"])
        return out
    except Exception as exc:  # noqa: BLE001
        out.update(reason="browser_failed", error=f"{type(exc).__name__}: {exc}"[:300],
                   ms=_ms(started))
        return out


# ---------------------------------------------------------------------------
# manual probe
# ---------------------------------------------------------------------------

def _main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="sign_replay manual probe")
    parser.add_argument("what", choices=("available", "capture", "sign", "replay"))
    parser.add_argument("args", nargs="*")
    parser.add_argument("--timeout", type=float, default=25.0)
    parser.add_argument("--method", default="GET")
    parser.add_argument("--payload", default=None, help="JSON string")
    parser.add_argument("--action", default=None)
    parser.add_argument("--scroll", type=int, default=0)
    parser.add_argument("--page-url", default=None)
    parser.add_argument("--patchright", action="store_true")
    opts = parser.parse_args(argv)

    if opts.what == "available":
        result: Any = available()
    elif opts.what == "capture":
        page_url = opts.args[0] if opts.args else ""
        pattern = opts.args[1] if len(opts.args) > 1 else "/api/"
        result = capture_api(page_url, pattern, timeout=opts.timeout, action=opts.action,
                             scroll=opts.scroll, use_patchright=opts.patchright)
    elif opts.what == "sign":
        platform = opts.args[0] if opts.args else ""
        result = sign_headers(platform, opts.args[1] if len(opts.args) > 1 else "",
                              timeout=opts.timeout,
                              payload=json.loads(opts.payload) if opts.payload else None,
                              use_patchright=opts.patchright)
    else:
        platform = opts.args[0] if opts.args else ""
        api_url = opts.args[1] if len(opts.args) > 1 else ""
        result = replay_api(platform, api_url, method=opts.method,
                            payload=json.loads(opts.payload) if opts.payload else None,
                            page_url=opts.page_url, timeout=opts.timeout,
                            use_patchright=opts.patchright)
    if isinstance(result, dict):
        result = dict(result)
        if isinstance(result.get("text"), str) and len(result["text"]) > 400:
            result["text"] = result["text"][:400] + f"...(+{len(result['text']) - 400})"
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
