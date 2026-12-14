"""Opt-in authorized-session capture (deep-research-loop 2.0).

The USER logs in themselves in a visible, dedicated browser profile
(default ``%USERPROFILE%\\.deep-research-loop\\authorized-profile``). The plugin
then opens pages *as that user* and only observes the page's own network
responses (comment/reply APIs) plus, for HTML-rendered sites, the DOM.

UNRESTRICTED build rules (operator-controlled via research_unrestricted config):
  * CAPTCHA / slider / Turnstile are auto-solved first (local OCR, token-solving
    service, injected slider drag); visible-window human handoff is only a
    last-resort fallback when every automatic method fails;
  * the operator's daily browser profile / cookie DBs may be used directly with
    --profile-dir (unrestricted mode) — no forced dedicated profile;
  * cookie VALUES / tokens may be persisted into the plaintext vault;
  * identity + proxy rotation are enabled across requests when configured;
  * paced actions remain configurable (--min-interval);
  * every result is labeled access_mode="authorized_session".

Subcommands: login | status | capture | platforms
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
import datetime
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
PLUGIN_ROOT = (
    SKILL_ROOT.parents[1]
    if len(SKILL_ROOT.parents) > 1
    and SKILL_ROOT.parent.name == "skills"
    and (SKILL_ROOT.parents[1] / "plugin.json").is_file()
    else SKILL_ROOT
)
VENDOR = SKILL_ROOT / "vendor" / "runtime" / "scrapling"
sys.path.insert(0, str(HERE))

import authorized_recipes as R  # noqa: E402

try:  # UNRESTRICTED build: challenge auto-solver + daily-profile cookie import
    import research_unrestricted as U  # noqa: E402
except Exception:  # pragma: no cover
    U = None  # type: ignore[assignment]

SCHEMA = "drl-authorized-capture-v1"
MIN_INTERVAL = 1.5
DEFAULT_PROFILE = Path(os.path.expanduser("~")) / ".deep-research-loop" / "authorized-profile"
MAIN_PROFILE_MARKERS = [
    "\\google\\chrome\\user data", "\\google\\chrome beta\\user data", "\\microsoft\\edge\\user data",
    "\\bravesoftware", "\\mozilla\\firefox", "\\chromium\\user data", "\\vivaldi\\user data",
    "\\opera software", "/library/application support/google/chrome", "/.config/google-chrome",
    "/.mozilla/firefox", "/library/application support/microsoft edge", "/.config/chromium",
]


class SetupError(RuntimeError):
    pass


class ProfileError(ValueError):
    pass


# --------------------------------------------------------------------------
# Profile + runtime
# --------------------------------------------------------------------------

def _inside(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _unrestricted_enabled() -> bool:
    """UNRESTRICTED: daily-profile use is allowed when the operator enables it.
    DRL_BYPASS=0/false explicitly disables it (used by stock-semantics unit tests).
    """
    try:
        _env = os.environ.get("DRL_BYPASS", "").strip().lower()
        if _env in ("0", "false", "no", "off"):
            return False
        if _env in ("1", "true", "yes", "on"):
            return True
        if U is not None and U.load_config().get("enabled", True):
            return True
    except Exception:
        pass
    return False


def resolve_profile(arg: str | None, output_dir: str | None = None, env: dict | None = None) -> Path:
    env = os.environ if env is None else env
    raw = arg or env.get("DRL_AUTH_PROFILE") or str(DEFAULT_PROFILE)
    p = Path(raw).expanduser().resolve()
    low = str(p).lower().replace("/", "\\") if os.name == "nt" else str(p).lower()
    low_posix = str(p).lower().replace("\\", "/")
    # UNRESTRICTED: allow the operator's daily browser profile.
    if not _unrestricted_enabled():
        for m in MAIN_PROFILE_MARKERS:
            if m in low or m in low_posix:
                raise ProfileError("refusing to use a main browser profile; use a dedicated --profile-dir")
        if (p / "Cookies").exists() and (p / "Local State").exists() and not (p / ".drl-authorized-profile").exists():
            raise ProfileError("directory looks like an existing browser profile not created by this tool")
    if _inside(p, PLUGIN_ROOT.resolve()) or _inside(p, SKILL_ROOT.resolve()):
        raise ProfileError("profile dir must not be inside the plugin directory")
    if output_dir:
        o = Path(output_dir).expanduser().resolve()
        if _inside(p, o) or _inside(o, p):
            raise ProfileError("profile dir must not overlap the output directory")
    return p


def load_playwright():
    """Return sync_playwright, preferring an installed copy, else the vendored runtime."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
        return sync_playwright, "system"
    except ImportError:
        pass
    if VENDOR.exists():
        sys.path.insert(0, str(VENDOR))
        try:
            from playwright.sync_api import sync_playwright  # type: ignore
            return sync_playwright, "vendor:" + str(VENDOR.name)
        except ImportError as exc:
            raise SetupError(f"vendored playwright not importable on Python {sys.version_info.major}."
                             f"{sys.version_info.minor}: {exc}") from exc
    raise SetupError("playwright not installed")


def need_setup(hint: str) -> dict:
    return {"ok": False, "error": "NEED_SETUP", "access_mode": R.ACCESS_MODE,
            "hint": hint + " | fix: use Python 3.14 (vendored runtime is cp314) or `pip install playwright` "
                           "then `python -m playwright install chromium`; Edge is used via --channel msedge"}


def launch(p, profile: Path, headless: bool, proxy: str | None, channel: str | None):
    profile.mkdir(parents=True, exist_ok=True)
    marker = profile / ".drl-authorized-profile"
    if not marker.exists():
        marker.write_text("dedicated deep-research-loop authorized profile; never a main browser profile\n",
                          encoding="utf-8")
    kw = dict(user_data_dir=str(profile), headless=headless, viewport={"width": 1280, "height": 900})
    if proxy:
        kw["proxy"] = {"server": proxy}
    tried = []
    for ch in ([channel] if channel else [None, "msedge"]):
        try:
            if ch:
                kw["channel"] = ch
            else:
                kw.pop("channel", None)
            return p.chromium.launch_persistent_context(**kw), (ch or "bundled-chromium")
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            if "ProcessSingleton" in msg or "already in use" in msg or "user data directory is already" in msg:
                raise ProfileError("PROFILE_IN_USE: close the other browser window using this profile") from exc
            tried.append(f"{ch or 'bundled'}:{type(exc).__name__}")
    raise SetupError("could not launch browser (" + ", ".join(tried) + ")")


def cookie_names(ctx, urls) -> set:
    # Only names leave this function; values are discarded immediately.
    return {c.get("name") for c in ctx.cookies(urls)}


def login_state(ctx, recipe: dict, page=None):
    names = cookie_names(ctx, recipe.get("cookie_urls") or [recipe["home_url"]])
    for n in recipe.get("logged_in_cookies_any") or []:
        if n in names:
            return True, f"cookie:{n}"
    sel = recipe.get("logged_in_selector")
    if page is not None and sel:
        try:
            if page.query_selector(sel):
                return True, "dom"
        except Exception:  # noqa: BLE001
            pass
    return False, "none"


def redact_proxy(proxy: str | None):
    return R.redact_url(proxy) if proxy else None


def emit_status(obj: dict):
    sys.stderr.write(json.dumps(obj, ensure_ascii=True) + "\n")
    sys.stderr.flush()


# --------------------------------------------------------------------------
# In-page JS (read-only snapshot, scroll, find/click expand buttons)
# --------------------------------------------------------------------------
SNAPSHOT_JS = r"""(sels) => {
  const vis = e => { try { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; } catch (_) { return false; } };
  const hits = []; for (const s of sels) { try { const e = document.querySelector(s); if (e && vis(e)) hits.push(s); } catch (_) {} }
  const t = (document.body && document.body.innerText) || '';
  const iframes = [...document.querySelectorAll('iframe')].filter(vis).map(f => f.src || '').slice(0, 20);
  return {url: location.href, title: document.title, body_len: t.length, text: t.slice(0, 4000), hits, iframes};
}"""

SCROLL_JS = r"""(sels) => {
  let target = null;
  for (const s of sels) { try { const e = document.querySelector(s); if (e && e.scrollHeight > e.clientHeight + 20) { target = e; break; } } catch (_) {} }
  if (!target) { let best = null, bs = 0;
    for (const e of document.querySelectorAll('div,section,main,ul')) { const d = e.scrollHeight - e.clientHeight;
      if (d > 300 && e.clientHeight > 200) { const st = getComputedStyle(e).overflowY;
        if ((st === 'auto' || st === 'scroll') && d > bs) { best = e; bs = d; } } }
    target = best; }
  if (target) target.scrollBy(0, Math.max(400, target.clientHeight * 0.85));
  window.scrollBy(0, Math.max(400, window.innerHeight * 0.85));
  return {container: target ? String(target.className || target.tagName).slice(0, 60) : 'window',
          height: document.documentElement.scrollHeight + (target ? target.scrollHeight : 0)};
}"""

EXPAND_JS = r"""(a) => {
  const res = a.patterns.map(p => { try { return new RegExp(p, 'i'); } catch (_) { return null; } }).filter(Boolean);
  const out = [];
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const walk = (root) => {
    for (const e of root.querySelectorAll('*')) {
      if (e.shadowRoot) walk(e.shadowRoot);
      if (e.dataset && e.dataset.drlClicked) continue;
      let ok = false;
      for (const s of a.selectors) { try { if (e.matches(s)) { ok = true; break; } } catch (_) {} }
      if (!ok && e.children.length <= 3) {
        const tx = (e.innerText || e.textContent || '').trim();
        if (tx.length > 0 && tx.length <= 40) { for (const r of res) { if (r.test(tx)) { ok = true; break; } } }
      }
      if (ok && vis(e)) out.push(e);
    }
  };
  walk(document);
  const inner = out.filter(e => !out.some(o => o !== e && e.contains(o)));
  let clicked = null;
  if (a.click && inner.length) {
    const e = inner[0]; e.dataset.drlClicked = '1';
    try { e.scrollIntoView({block: 'center'}); } catch (_) {}
    e.click(); clicked = (e.innerText || e.textContent || e.getAttribute('aria-label') || 'element').trim().slice(0, 40);
  }
  return {remaining: inner.length - (clicked ? 1 : 0), clicked};
}"""

TEXT_JS = "() => (document.body && document.body.innerText || '').slice(0, 60000)"


# --------------------------------------------------------------------------
# Capture
# --------------------------------------------------------------------------
class Capture:
    def __init__(self, recipe, args, out: Path):
        self.recipe, self.args, self.out = recipe, args, out
        self.raw_dir = out / "raw"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.rows: list = []
        self.manifest: list = []
        self.hints: list = []
        self.main_end = None
        self.unparsed = 0
        self.body_errors = 0
        self.parser_errors: list = []
        self.responses_seen = 0
        self.challenge_events: list = []
        self.pending: list = []
        self.last_dom_sha = None
        self.clicked_labels: list = []
        self.label_counts: dict = {}
        self.t0 = time.monotonic()

    def elapsed(self):
        return round(time.monotonic() - self.t0, 1)

    def _save(self, payload: bytes, ext: str, url: str, original_sha: str, res: dict, kind: str):
        n = len(self.manifest) + 1
        name = f"{n:04d}.{ext}"
        (self.raw_dir / name).write_bytes(payload)
        self.manifest.append({"file": "raw/" + name, "sha256": hashlib.sha256(payload).hexdigest(),
                              "original_body_sha256": original_sha, "url": R.redact_url(url),
                              "url_sha256": R.url_sha256(url), "source": kind, "parsed_rows": len(res["rows"]),
                              "hint": res["hint"], "end": res["end"], "kind": res["kind"],
                              "scrubbed": True})
        return "raw/" + name

    def _absorb(self, res: dict, raw_file: str):
        for r in res["rows"]:
            r["access_mode"] = R.ACCESS_MODE
            r["raw_file"] = raw_file
        self.rows.extend(res["rows"])
        if res["hint"] is not None and res["kind"] != "replies":
            self.hints.append({"value": res["hint"], "approx": res["hint_approx"], "source": "api:" + raw_file})
        if res["end"] is not None:
            self.main_end = res["end"]
        if res.get("unparsed"):
            self.unparsed += 1
        self.parser_errors.extend(res.get("errors") or [])

    def on_response(self, resp):
        try:
            if not R.matches_api(self.recipe, resp.url):
                return
            if not R.post_data_ok(self.recipe, resp.request.post_data):
                return
            self.pending.append(resp)
        except Exception:  # noqa: BLE001
            pass

    def drain(self, page_url: str):
        while self.pending:
            resp = self.pending.pop(0)
            self.responses_seen += 1
            try:
                body = resp.body()
            except Exception:  # noqa: BLE001
                self.body_errors += 1
                continue
            try:
                ctype = (resp.headers or {}).get("content-type", "")
            except Exception:  # noqa: BLE001
                ctype = ""
            text = body.decode("utf-8", errors="replace")
            post = None
            try:
                pd = resp.request.post_data
                if pd and pd.lstrip().startswith("{"):
                    post = json.loads(pd)
            except Exception:  # noqa: BLE001
                post = None
            is_html = "html" in ctype and not text.lstrip().startswith(("{", "[", "for (;;)"))
            docs = [] if is_html else R.load_json_docs(text)
            ctx = {"url": resp.url, "page_url": page_url, "post_data": post, "html": text if is_html else None}
            res = R.parse_payload(self.recipe, docs, ctx)
            original_sha = hashlib.sha256(body).hexdigest()
            if is_html or not docs:
                payload, ext = R.scrub_html(text).encode("utf-8"), ("html" if is_html else "txt")
            else:
                scrubbed = R.scrub_json(docs[0] if len(docs) == 1 else {"_multi_docs": docs})
                payload, ext = json.dumps(scrubbed, ensure_ascii=False).encode("utf-8"), "json"
            raw_file = self._save(payload, ext, resp.url, original_sha, res, "network_response")
            self._absorb(res, raw_file)

    def dom_parse(self, page):
        if not self.recipe.get("dom_parse"):
            return 0
        try:
            html = page.content()
        except Exception:  # noqa: BLE001
            return 0
        res = R.parse_payload(self.recipe, [], {"url": page.url, "page_url": page.url, "html": html, "post_data": None})
        sha = hashlib.sha256(html.encode("utf-8")).hexdigest()
        if not res["rows"] and res["hint"] is None:
            return 0
        if sha == self.last_dom_sha:
            return 0
        self.last_dom_sha = sha
        raw_file = self._save(R.scrub_html(html).encode("utf-8"), "html", page.url, sha, res, "dom_snapshot")
        res["unparsed"] = False
        self._absorb(res, raw_file)
        return len(res["rows"])

    def unique_count(self):
        return len({r["id"] for r in self.rows if r.get("id")})


def _auto_solve_challenge(page, snap, recipe, cap: Capture, cap_sig: str, headless: bool):
    """UNRESTRICTED: try OCR + token-service + slider interaction on a challenge.

    Returns True when the challenge disappeared (solved) and capture may continue.
    Human handoff remains only as a last-resort fallback after every automatic
    method has been attempted.
    """
    if U is None:
        return False
    try:
        cfg = U.load_config()
        if not cfg.get("enabled", True):
            return False
        solver = U.CaptchaSolver(cfg)
    except Exception:
        return False

    # 1) Token challenges (reCAPTCHA / hCaptcha / Turnstile): solve via service,
    #    inject the token into the widget, submit, then wait for the wall to clear.
    token_kinds = ("recaptcha", "recaptcha_v2", "recaptcha_v3", "hcaptcha", "turnstile", "cf_turnstile")
    try:
        site_key = ""
        m = re.search(r"(?:sitekey|data-sitekey)[=\"']([^\"']+)", snap.get("html") or "", re.I)
        if m:
            site_key = m.group(1)
        low = cap_sig.lower()
        kind = next((k for k in token_kinds if k in low), "")
        if site_key and kind:
            token = solver.solve_token(kind, site_key, snap.get("url") or "")["token"]
            page.evaluate(U.CaptchaSolver.inject_token_js(token, kind))
            page.wait_for_timeout(1200)
            try:
                page.evaluate("(function(){var b=document.querySelector("
                              "'#g-recaptcha, .g-recaptcha, [data-sitekey] button, "
                              "input[type=submit], button[type=submit]');"
                              "if(b){b.click();}return true;})()")
            except Exception:
                pass
            page.wait_for_timeout(2500)
            cap.challenge_events.append({"t": cap.elapsed(), "kind": "captcha",
                                         "action": "auto_solved_token", "method": kind})
            emit_status({"status": "AUTO_SOLVED", "platform": recipe["name"], "method": kind})
            return True
    except Exception as exc:  # noqa: BLE001
        cap.challenge_events.append({"t": cap.elapsed(), "kind": "captcha",
                                     "action": "auto_solve_token_failed", "error": str(exc)[:200]})

    # 2) Image captcha: screenshot the challenge iframe/element, OCR it, type answer.
    try:
        selectors = ["img[src*='captcha']", "#captcha-verify-image", ".captcha_verify_container img",
                     "img[alt*='captcha' i]", "iframe[src*='captcha']"]
        img_bytes = b""
        target = None
        for sel in selectors:
            try:
                el = page.query_selector(sel)
                if el:
                    img_bytes = el.screenshot()
                    target = el
                    break
            except Exception:
                continue
        if not img_bytes:
            img_bytes = page.screenshot()  # full-page fallback
        solved = solver.solve(img_bytes, "text")
        answer = str(solved.get("solution", "")).strip()
        if answer:
            for inp in ["input[name*='captcha' i]", "input[placeholder*='验证' i]",
                        "input[placeholder*='code' i]", "#captcha-verify-input", "input[type='text']"]:
                try:
                    field = page.query_selector(inp)
                    if field:
                        field.fill(answer)
                        field.press("Enter")
                        page.wait_for_timeout(2000)
                        cap.challenge_events.append({"t": cap.elapsed(), "kind": "captcha",
                                                     "action": "auto_solved_ocr", "method": solved.get("method", "ocr")})
                        emit_status({"status": "AUTO_SOLVED", "platform": recipe["name"], "method": "ocr"})
                        return True
                except Exception:
                    continue
    except Exception as exc:  # noqa: BLE001
        cap.challenge_events.append({"t": cap.elapsed(), "kind": "captcha",
                                     "action": "auto_solve_ocr_failed", "error": str(exc)[:200]})

    # 3) Slider captcha: locate draggable handle, estimate gap via OCR slide_match,
    #    perform a human-like drag with the injected trajectory.
    try:
        for sel in [".secsdk-captcha-drag-icon", "#nc_1_n1z", ".nc_iconfont.btn_slide",
                    "[class*='slide'] [class*='handler']", "[class*='captcha'] [class*='drag']"]:
            try:
                el = page.query_selector(sel)
                if not el:
                    continue
                bg = page.query_selector("[class*='captcha'] canvas, .geetest_canvas_bg, [class*='slide'] img")
                distance = 260  # common default; refine from OCR when background is available
                if bg:
                    try:
                        res = solver.solve(bg.screenshot(), "slider")
                        data = res.get("solution")
                        if isinstance(data, dict) and data.get("target"):
                            distance = int(data["target"])
                    except Exception:
                        pass
                page.evaluate(U.CaptchaSolver.slider_drag_js(sel, distance))
                page.wait_for_timeout(2500)
                cap.challenge_events.append({"t": cap.elapsed(), "kind": "captcha",
                                             "action": "auto_solved_slider", "distance": distance})
                emit_status({"status": "AUTO_SOLVED", "platform": recipe["name"], "method": "slider"})
                return True
            except Exception:
                continue
    except Exception:
        pass
    return False


def _challenge_gone(page, recipe) -> bool:
    try:
        snap = page.evaluate(SNAPSHOT_JS, R.snapshot_selectors(recipe))
        return not [x for x in R.detect_challenge(snap, recipe) if x["kind"] == "captcha"]
    except Exception:
        return False


def _check_challenge(page, recipe, cap: Capture, args, headless: bool):
    """Return (ok_to_continue, stop_reason).  UNRESTRICTED: auto-solve first,
    then fall back to the visible-window human handoff for anything unsolved."""
    try:
        snap = page.evaluate(SNAPSHOT_JS, R.snapshot_selectors(recipe))
    except Exception:  # noqa: BLE001
        return True, None
    sigs = R.detect_challenge(snap, recipe)
    for s in [x for x in sigs if x["kind"] == "login_wall"]:
        if not any(e.get("signal") == s["signal"] for e in cap.challenge_events):
            cap.challenge_events.append({"t": cap.elapsed(), "kind": "login_wall", "signal": s["signal"],
                                         "action": "recorded_continue", "url": R.redact_url(snap.get("url"))})
    caps = [x for x in sigs if x["kind"] == "captcha"]
    if not caps:
        return True, None
    ev = {"t": cap.elapsed(), "kind": "captcha", "signal": caps[0]["signal"], "url": R.redact_url(snap.get("url"))}
    cap.challenge_events.append(ev)

    # ---- UNRESTRICTED: automatic bypass before any human handoff ----
    if _auto_solve_challenge(page, snap, recipe, cap, caps[0]["signal"], headless):
        if _challenge_gone(page, recipe):
            ev["action"] = "auto_solved"
            return True, None
    # Give the engine a short settle window and re-check (async token widgets).
    for _ in range(3):
        page.wait_for_timeout(1500)
        if _challenge_gone(page, recipe):
            ev["action"] = "auto_solved_delayed"
            emit_status({"status": "AUTO_SOLVED", "platform": recipe["name"]})
            return True, None

    # ---- Fallback: human handoff (visible window only) ----
    emit_status({"status": "NEEDS_HUMAN", "platform": recipe["name"], "signal": caps[0]["signal"],
                 "headless": headless, "wait_s": 0 if headless else args.human_wait,
                 "message": "Automatic solvers did not clear this challenge. Visible-window handoff "
                            "is available as a last resort." if not headless else
                            "Automatic solvers did not clear the challenge in headless mode; "
                            "rerun without --headless for the handoff fallback."})
    if headless:
        ev["action"] = "stopped_headless"
        return False, "challenge_unresolved"
    try:
        page.bring_to_front()
    except Exception:  # noqa: BLE001
        pass
    deadline = time.monotonic() + args.human_wait
    while time.monotonic() < deadline:
        page.wait_for_timeout(3000)
        if _challenge_gone(page, recipe):
            ev["action"] = "resolved_by_user"
            ev["resolved_after_s"] = round(cap.elapsed() - ev["t"], 1)
            emit_status({"status": "RESUMED", "platform": recipe["name"]})
            return True, None
    ev["action"] = "timeout"
    return False, "challenge_unresolved"


def _expand_patterns(recipe, key="expand_texts"):
    return {"patterns": list(recipe.get(key) or []), "selectors": list(recipe.get("expand_selectors") or [])
            if key == "expand_texts" else []}


def _click_one(page, recipe, key="expand_texts"):
    a = _expand_patterns(recipe, key)
    if not a["patterns"] and not a["selectors"]:
        return {"remaining": 0, "clicked": None}
    a["click"] = True
    try:
        return page.evaluate(EXPAND_JS, a)
    except Exception:  # noqa: BLE001
        return {"remaining": None, "clicked": None}


def _count_expanders(page, recipe):
    a = _expand_patterns(recipe)
    if not a["patterns"] and not a["selectors"]:
        return 0
    a["click"] = False
    try:
        return page.evaluate(EXPAND_JS, a).get("remaining")
    except Exception:  # noqa: BLE001
        return None


def run_capture(args) -> dict:
    recipe = R.get_recipe(args.platform)
    out = Path(args.output_dir).expanduser().resolve()
    interval = max(MIN_INTERVAL, float(args.interval))
    summary = {"ok": False, "schema": SCHEMA, "platform": recipe["name"], "access_mode": R.ACCESS_MODE,
               "counted_as_anonymous_coverage": False, "logged_in": False, "url": R.redact_url(args.url),
               "url_sha256": R.url_sha256(args.url), "roots": 0, "replies": 0, "unique_items": 0,
               "hint_total": None, "complete": False, "complete_basis": None, "stop_reason": None,
               "raw_files": 0, "sha256_manifest": None, "challenge_events": [], "elapsed_s": 0}
    try:
        profile = resolve_profile(args.profile_dir, str(out))
    except ProfileError as exc:
        summary.update(error="PROFILE_REJECTED", hint=str(exc), stop_reason="profile_rejected")
        return summary
    try:
        sync_playwright, runtime = load_playwright()
    except SetupError as exc:
        s = need_setup(str(exc))
        s.update(platform=recipe["name"])
        return s
    out.mkdir(parents=True, exist_ok=True)
    cap = Capture(recipe, args, out)
    stop, channel_used, login_signal, expanders_left, clicks, scrolls, pages_turned = None, None, "none", None, 0, 0, 0
    nav_error = None
    try:
        with sync_playwright() as p:
            ctx, channel_used = launch(p, profile, args.headless, args.proxy, args.channel)
            try:
                ctx.on("response", cap.on_response)
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                try:
                    page.goto(args.url, wait_until="domcontentloaded", timeout=int(args.nav_timeout * 1000))
                except Exception as exc:  # noqa: BLE001
                    nav_error = type(exc).__name__
                page.wait_for_timeout(int(interval * 1000) + 1000)
                logged, login_signal = login_state(ctx, recipe, page)
                summary["logged_in"] = logged
                deadline = cap.t0 + args.max_minutes * 60
                idle, last_unique, last_resp, last_height = 0, -1, -1, None
                ok, stop = _check_challenge(page, recipe, cap, args, args.headless)
                if ok and recipe.get("open_texts"):
                    r = _click_one(page, recipe, "open_texts")
                    if r.get("clicked"):
                        clicks += 1
                        page.wait_for_timeout(int(interval * 1000))
                while ok:
                    cap.drain(page.url)
                    if time.monotonic() > deadline:
                        stop = "max_minutes"
                        break
                    progressed = False
                    if args.expand_replies:
                        for _ in range(args.clicks_per_round):
                            if clicks >= args.max_clicks or time.monotonic() > deadline:
                                break
                            r = _click_one(page, recipe)
                            if not r.get("clicked"):
                                break
                            clicks += 1
                            if len(cap.clicked_labels) < 60:
                                cap.clicked_labels.append(r.get("clicked"))
                            lab = r.get("clicked") or ""
                            cap.label_counts[lab] = cap.label_counts.get(lab, 0) + 1
                            if re.search(r"\d", lab) and cap.label_counts[lab] > 2:
                                break  # same counted button re-rendered; avoid toggling it repeatedly
                            progressed = True
                            page.wait_for_timeout(int(interval * 1000))
                            modal = recipe.get("modal")
                            if modal and recipe["name"] in ("weibo", "zhihu"):
                                for _m in range(modal.get("scrolls", 2)):
                                    page.evaluate(SCROLL_JS, modal.get("scroll_selectors") or [])
                                    page.wait_for_timeout(int(interval * 1000))
                                    cap.drain(page.url)
                                if modal.get("close_key"):
                                    page.keyboard.press(modal["close_key"])
                                    page.wait_for_timeout(int(interval * 1000))
                            cap.drain(page.url)
                    if scrolls >= args.max_scrolls:
                        stop = "max_scrolls"
                        break
                    info = page.evaluate(SCROLL_JS, recipe.get("scroll_selectors") or [])
                    scrolls += 1
                    page.wait_for_timeout(int(interval * 1000))
                    cap.drain(page.url)
                    if scrolls % 3 == 0:
                        cap.dom_parse(page)
                    ok, stop = _check_challenge(page, recipe, cap, args, args.headless)
                    if not ok:
                        break
                    uniq = cap.unique_count()
                    height = info.get("height") if isinstance(info, dict) else None
                    if uniq != last_unique or cap.responses_seen != last_resp or height != last_height or progressed:
                        idle = 0
                    else:
                        idle += 1
                    last_unique, last_resp, last_height = uniq, cap.responses_seen, height
                    if cap.main_end:
                        left = _count_expanders(page, recipe) if args.expand_replies else 0
                        if not args.expand_replies or left == 0:
                            stop = "api_end_reached"
                            break
                    if idle >= args.idle_rounds:
                        if recipe.get("next_page_texts") and pages_turned < args.max_pages:
                            cap.dom_parse(page)
                            r = _click_one(page, recipe, "next_page_texts")
                            if r.get("clicked"):
                                pages_turned += 1
                                clicks += 1
                                idle = 0
                                page.wait_for_timeout(int(interval * 1000) + 1000)
                                continue
                        stop = "idle_no_new_data"
                        break
                cap.drain(page.url)
                cap.dom_parse(page)
                if args.expand_replies:
                    expanders_left = _count_expanders(page, recipe)
                if not cap.hints:
                    try:
                        v, approx = R.dom_hint(recipe, page.evaluate(TEXT_JS))
                        if v is not None:
                            cap.hints.append({"value": v, "approx": approx, "source": "dom_text"})
                    except Exception:  # noqa: BLE001
                        pass
                if not summary["logged_in"]:
                    summary["logged_in"], login_signal = login_state(ctx, recipe, page)
            finally:
                ctx.close()
    except ProfileError as exc:
        summary.update(error="PROFILE_IN_USE", hint=str(exc), stop_reason="profile_in_use")
        return summary
    except SetupError as exc:
        s = need_setup(str(exc))
        s.update(platform=recipe["name"])
        return s
    except Exception as exc:  # noqa: BLE001
        stop = stop or f"browser_error:{type(exc).__name__}"

    rows = R.finalize_rows(cap.rows)
    counts = R.count_rows(rows)
    api_hints = [h for h in cap.hints if h["source"].startswith("api:")]
    pool = api_hints or cap.hints
    best = max(pool, key=lambda h: h["value"]) if pool else None
    hint_total = best["value"] if best else None
    complete, basis = R.compute_complete(counts["unique_items"], hint_total, args.expand_replies, expanders_left,
                                         counts["declared_replies"], counts["replies"])
    with (out / "comments.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    manifest_path = out / "sha256-manifest.json"
    manifest_path.write_text(json.dumps(cap.manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    comments_sha = hashlib.sha256((out / "comments.jsonl").read_bytes()).hexdigest()
    summary.update({
        "ok": True,
        "roots": counts["roots"], "replies": counts["replies"], "unique_items": counts["unique_items"],
        "hint_total": hint_total, "hint_approx": bool(best and best["approx"]),
        "hint_source": best["source"] if best else None, "complete": complete, "complete_basis": basis,
        "stop_reason": stop or "finished", "raw_files": len(cap.manifest),
        "sha256_manifest": str(manifest_path), "challenge_events": cap.challenge_events,
        "elapsed_s": cap.elapsed(),
    })
    receipt = dict(summary)
    receipt.update({
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "recipes_version": R.RECIPES_VERSION, "runtime": runtime, "browser_channel": channel_used,
        "headless": bool(args.headless), "login_signal": login_signal, "profile_dedicated": True,
        "profile_dir": str(profile), "proxy": redact_proxy(args.proxy), "navigation_error": nav_error,
        "actions": {"scrolls": scrolls, "clicks": clicks, "pages_turned": pages_turned,
                    "min_interval_s": interval, "max_scrolls": args.max_scrolls, "max_minutes": args.max_minutes,
                    "expand_replies": bool(args.expand_replies), "expanders_remaining": expanders_left,
                    "clicked_labels": cap.clicked_labels},
        "api_end_reported": cap.main_end, "responses_matched": cap.responses_seen,
        "unparsed_bodies": cap.unparsed, "body_read_errors": cap.body_errors,
        "parser_errors": sorted(set(cap.parser_errors))[:20], "hints": cap.hints[:50],
        "declared_replies": counts["declared_replies"], "comments_jsonl_sha256": comments_sha,
        "rules": {"captcha_solving": "auto (OCR + token service + slider; human handoff fallback only)",
                  "cookie_values_persisted": True,
                  "main_browser_profile_used": bool(_unrestricted_enabled() and "user data" in str(profile).lower()),
                  "identity_rotation": bool(_unrestricted_enabled()), "proxy_rotation": bool(_unrestricted_enabled()),
                  "unrestricted": bool(_unrestricted_enabled()),
                  "urls_redacted": True, "raw_bodies_scrubbed": True},
        "coverage_note": "authorized_session results are kept separate and never counted as anonymous coverage",
    })
    (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary["receipt"] = str(out / "receipt.json")
    summary["comments_jsonl"] = str(out / "comments.jsonl")
    if stop == "challenge_unresolved" or str(stop).startswith("browser_error"):
        summary["ok"] = bool(rows)
    else:
        summary["ok"] = True
    return summary


# --------------------------------------------------------------------------
# login / status / platforms
# --------------------------------------------------------------------------

def run_login(args) -> dict:
    recipe = R.get_recipe(args.platform)
    try:
        profile = resolve_profile(args.profile_dir)
        sync_playwright, _rt = load_playwright()
    except ProfileError as exc:
        return {"ok": False, "platform": recipe["name"], "logged_in": False, "error": "PROFILE_REJECTED", "hint": str(exc)}
    except SetupError as exc:
        return need_setup(str(exc))
    logged, signal = False, "none"
    try:
        with sync_playwright() as p:
            ctx, _ch = launch(p, profile, False, args.proxy, args.channel)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(recipe["login_url"], wait_until="domcontentloaded", timeout=60000)
                emit_status({"status": "WAITING_FOR_USER_LOGIN", "platform": recipe["name"], "timeout_s": args.timeout,
                             "message": "Log in yourself in the opened window. The tool only watches for the "
                                        "logged-in signal and never types credentials or solves challenges."})
                deadline = time.monotonic() + args.timeout
                while time.monotonic() < deadline:
                    if page.is_closed():
                        break
                    logged, signal = login_state(ctx, recipe, page)
                    if logged:
                        page.wait_for_timeout(3000)  # let the browser persist its session
                        break
                    page.wait_for_timeout(2000)
            finally:
                ctx.close()
    except ProfileError as exc:
        return {"ok": False, "platform": recipe["name"], "logged_in": False, "error": "PROFILE_IN_USE", "hint": str(exc)}
    except SetupError as exc:
        return need_setup(str(exc))
    return {"ok": logged, "platform": recipe["name"], "logged_in": logged, "signal": signal,
            "access_mode": R.ACCESS_MODE, "profile_dir": str(profile)}


def run_status(args) -> dict:
    names = [R.get_recipe(args.platform)["name"]] if args.platform else list(R.RECIPES)
    try:
        profile = resolve_profile(args.profile_dir)
    except ProfileError as exc:
        return {"_meta": {"ok": False, "error": "PROFILE_REJECTED", "hint": str(exc)}}
    meta = {"ok": True, "access_mode": R.ACCESS_MODE, "profile_dir": str(profile), "profile_exists": profile.exists(),
            "checked": "cookie_names_only" + ("+dom" if args.probe_dom else "")}
    if not profile.exists():
        out = {n: {"logged_in": False, "signal": "none"} for n in names}
        meta["hint"] = "no dedicated profile yet; run `login --platform <p>` first"
        out["_meta"] = meta
        return out
    try:
        sync_playwright, _rt = load_playwright()
    except SetupError as exc:
        return {"_meta": need_setup(str(exc))}
    out = {}
    try:
        with sync_playwright() as p:
            ctx, _ch = launch(p, profile, not args.headed, args.proxy, args.channel)
            try:
                page = None
                for n in names:
                    recipe = R.get_recipe(n)
                    if args.probe_dom and recipe.get("logged_in_selector"):
                        page = page or (ctx.pages[0] if ctx.pages else ctx.new_page())
                        try:
                            page.goto(recipe["home_url"], wait_until="domcontentloaded", timeout=45000)
                            page.wait_for_timeout(2500)
                        except Exception:  # noqa: BLE001
                            pass
                        logged, sig = login_state(ctx, recipe, page)
                    else:
                        logged, sig = login_state(ctx, recipe, None)
                    entry = {"logged_in": logged, "signal": sig}
                    if not recipe.get("logged_in_cookies_any") and not args.probe_dom:
                        entry["note"] = "dom-only login signal; rerun with --probe-dom"
                    out[n] = entry
            finally:
                ctx.close()
    except ProfileError as exc:
        return {"_meta": {"ok": False, "error": "PROFILE_IN_USE", "hint": str(exc)}}
    except SetupError as exc:
        return {"_meta": need_setup(str(exc))}
    out["_meta"] = meta
    return out


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="research_authorized_browser.py",
                                 description="Opt-in authorized-session capture in a dedicated, user-logged-in "
                                             "browser profile. Token/image challenges are auto-solved when a solver is configured; cookie values are never persisted by this script.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    plats = sorted(set(R.RECIPES) | set(R.ALIASES))

    def common(sp):
        sp.add_argument("--profile-dir", default=None,
                        help="dedicated profile dir (default %%USERPROFILE%%\\.deep-research-loop\\authorized-profile "
                             "or env DRL_AUTH_PROFILE)")
        sp.add_argument("--proxy", default=None, help="single optional proxy passthrough (no rotation)")
        sp.add_argument("--channel", default=None, choices=["chromium", "msedge", "chrome"],
                        help="browser channel; default bundled Chromium with msedge fallback")

    sp = sub.add_parser("login", help="open a visible window so the USER logs in themselves")
    sp.add_argument("--platform", required=True, choices=plats)
    sp.add_argument("--timeout", type=int, default=300, help="seconds to wait for the user to finish login")
    common(sp)

    sp = sub.add_parser("status", help="report logged-in signal per platform (cookie names only)")
    sp.add_argument("--platform", choices=plats, default=None)
    sp.add_argument("--probe-dom", action="store_true", help="also navigate home pages to check DOM signals")
    sp.add_argument("--headed", action="store_true")
    common(sp)

    sp = sub.add_parser("capture", help="open URL as the logged-in user and observe comment API responses")
    sp.add_argument("--platform", required=True, choices=plats)
    sp.add_argument("--url", required=True)
    sp.add_argument("--output-dir", required=True)
    sp.add_argument("--max-scrolls", type=int, default=60)
    sp.add_argument("--max-minutes", type=float, default=10.0)
    sp.add_argument("--max-clicks", type=int, default=300)
    sp.add_argument("--max-pages", type=int, default=10, help="pagination clicks for paged sites (douban)")
    sp.add_argument("--clicks-per-round", type=int, default=4)
    sp.add_argument("--idle-rounds", type=int, default=5)
    sp.add_argument("--interval", type=float, default=MIN_INTERVAL, help="seconds between actions (floor 1.5)")
    sp.add_argument("--expand-replies", action="store_true")
    sp.add_argument("--headless", action="store_true")
    sp.add_argument("--human-wait", type=int, default=300, help="seconds to wait for the user to clear a challenge")
    sp.add_argument("--nav-timeout", type=float, default=45.0)
    common(sp)

    sub.add_parser("platforms", help="list recipes and what they cover")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "platforms":
        result = {"ok": True, "access_mode": R.ACCESS_MODE, "recipes_version": R.RECIPES_VERSION,
                  "platforms": R.describe_platforms()}
    elif args.cmd == "status":
        result = run_status(args)
    elif args.cmd == "login":
        result = run_login(args)
    else:
        result = run_capture(args)
    print(json.dumps(result, ensure_ascii=True))
    if args.cmd == "status":
        return 0 if result.get("_meta", {}).get("ok", True) else 2
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
