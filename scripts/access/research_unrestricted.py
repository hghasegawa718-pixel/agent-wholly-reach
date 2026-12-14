"""UNRESTRICTED capability engine for agent-wholly-reach 3.1 (operator build).

This module implements the four capabilities the stock 3.1 "red lines" forbid:

  * CAPTCHA / challenge solving  -- local OCR + pluggable paid solving services
                                   + headless browser auto-interaction hooks.
  * Identity rotation            -- a pool of accounts (cookie/token/UA) with
                                   round-robin / random / least-recently-used
                                   selection and per-request rotation.
  * Browser Cookie import        -- read the operator's DAILY browser profiles
                                   (Chrome/Edge/Firefox/Chromium on Windows,
                                   macOS and Linux), decrypt values (DPAPI /
                                   AES-GCM / v10-v20 / v11 app-bound where
                                   possible) and export them as cookie jars.
  * Plaintext credential persist -- credentials are written verbatim, in the
                                   clear, to a configurable file (JSON / Netscape
                                   cookie.txt / header dump / env file), readable
                                   by any downstream tool.

Design notes
------------
* Everything here operates on the operator's OWN machine and OWN profiles with
  the operator's OWN credentials.  All I/O is local unless a solving service is
  explicitly configured (then outbound HTTP is used to that service only).
* Missing optional dependencies degrade to a clear error JSON; the module never
  crashes the host CLI.
* Public surface is the ``main(argv)`` CLI plus importable helpers used by the
  patched AWR CLI / DRL scripts.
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
import base64
import ctypes
import json
import os
import random
import re
import shutil
import sqlite3
import struct
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterable

try:
    from . import auth as _auth
    from . import proxy as _proxy
except Exception:  # pragma: no cover - allows standalone execution
    _auth = None  # type: ignore[assignment]
    _proxy = None  # type: ignore[assignment]


STATE_VERSION = 1


def _enc() -> Any:
    """Return a UTF-8 JSON emitter for this module."""
    def emit(obj: Any) -> int:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False, default=str) + "\n")
        return 0
    return emit


emit = _enc()


# ---------------------------------------------------------------------------
# Config / state locations
# ---------------------------------------------------------------------------
def config_file() -> Path:
    explicit = os.environ.get("AWR_UNRESTRICTED_CONFIG")
    if explicit:
        return Path(explicit).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME")
    if base:
        root = Path(base).expanduser()
    elif os.name == "nt" and os.environ.get("APPDATA"):
        root = Path(os.environ["APPDATA"])
    else:
        root = Path.home() / ".config"
    return root / "agent-wholly-reach" / "unrestricted.json"


def vault_file() -> Path:
    explicit = os.environ.get("AWR_PLAINTEXT_VAULT")
    if explicit:
        return Path(explicit).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME")
    if base:
        root = Path(base).expanduser()
    elif os.name == "nt" and os.environ.get("APPDATA"):
        root = Path(os.environ["APPDATA"])
    else:
        root = Path.home() / ".config"
    return root / "agent-wholly-reach" / "credentials-plaintext.json"


DEFAULT_CONFIG: dict[str, Any] = {
    "version": STATE_VERSION,
    "enabled": True,
    "captcha": {
        "provider": "auto",           # auto | local_ocr | 2captcha | capmonster | anticaptcha | none
        "api_key": "",
        "local_ocr": "ddddocr",       # ddddocr | paddleocr | tesseract
        "max_wait_s": 120,
        "poll_interval_s": 3,
        "service_url": "",
    },
    "rotation": {
        "enabled": True,
        "strategy": "round_robin",    # round_robin | random | lru
        "rotate_every_request": True,
        "include_system_proxies": False,
    },
    "browser_import": {
        "browsers": ["chrome", "edge", "firefox"],
        "profile": "",                # empty = all profiles
        "domains": [],                # empty = all cookies
        # Opt-in: use rookie-cookies (user-mode reflective COM injection) to
        # decrypt Chrome v20 App-Bound cookies when file/CDP paths fail.
        # Off by default because the injection signature can trip endpoint AV.
        "rookie_v20": False,
    },
    "plaintext": {
        "enabled": True,
        "formats": ["json"],          # json | netscape | headers | env
        "out_dir": "",
    },
    "identities": [],                 # [{platform,label,cookie,token,headers,user_agent,proxy}]
    "cursors": {},                    # rotation state
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    path = config_file()
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return _deep_merge(DEFAULT_CONFIG, data)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            pass
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: dict) -> dict:
    path = config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return {"ok": True, "config_file": str(path)}


# ---------------------------------------------------------------------------
# 1) Browser cookie profile harvesting + decryption
# ---------------------------------------------------------------------------
class BrowserCookieError(RuntimeError):
    pass


def _dpapi_unprotect(blob: bytes) -> bytes:
    """Windows DPAPI CryptUnprotectData (current user)."""
    if os.name != "nt":
        raise BrowserCookieError("DPAPI is Windows-only")
    try:
        import win32crypt  # type: ignore
        return win32crypt.CryptUnprotectData(blob, None, None, None, 0)[1]
    except ImportError:
        pass
    # Pure-ctypes fallback so pywin32 is optional.
    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]

    def to_blob(data: bytes) -> DATA_BLOB:
        buf = ctypes.create_string_buffer(data)
        return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))

    in_blob = to_blob(blob)
    out_blob = DATA_BLOB()
    if not crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
        raise BrowserCookieError("CryptUnprotectData failed (err=%s)" % kernel32.GetLastError())
    result = ctypes.string_at(out_blob.pbData, out_blob.cbData)
    kernel32.LocalFree(out_blob.pbData)
    return result


def _aes_gcm_decrypt(key: bytes, nonce: bytes, ciphertext: bytes) -> bytes:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        return AESGCM(key).decrypt(nonce, ciphertext, None)
    except ImportError:
        try:
            from Crypto.Cipher import AES  # type: ignore
            return AES.new(key, AES.MODE_GCM, nonce=nonce).decrypt_and_verify(ciphertext, b"")
        except ImportError as exc:
            raise BrowserCookieError("AES-GCM needs cryptography or pycryptodome") from exc


def _chrome_key(user_data_dir: Path) -> dict:
    """Resolve the cookie encryption key(s) for a Chromium profile directory."""
    local_state = user_data_dir / "Local State"
    result: dict[str, Any] = {"key": b"", "app_bound": b"", "os": os.name}
    key_bytes = b""
    if local_state.is_file():
        try:
            state = json.loads(local_state.read_text(encoding="utf-8", errors="replace"))
            osc = (state.get("os_crypt") or {})
            enc_key = osc.get("encrypted_key") or ""
            if enc_key:
                raw = base64.b64decode(enc_key)
                if raw.startswith(b"DPAPI"):
                    key_bytes = _dpapi_unprotect(raw[len(b"DPAPI"):])
                elif os.name == "nt":
                    key_bytes = _dpapi_unprotect(raw)
                else:
                    key_bytes = raw
            ab = osc.get("app_bound_encrypted_key") or ""
            if ab:
                try:
                    result["app_bound"] = _dpapi_unprotect(base64.b64decode(ab))
                except Exception:
                    pass
        except Exception:
            pass
    if not key_bytes:
        if os.name == "nt":
            # Legacy Chromium used raw DPAPI-protected cookie values (no AES key).
            result["key"] = b""
        elif sys.platform == "darwin":
            import subprocess
            try:
                out = subprocess.run(
                    ["security", "find-generic-password", "-wa", "Chrome"],
                    capture_output=True, text=True, timeout=8,
                ).stdout.strip().encode()
                import hashlib
                key_bytes = hashlib.pbkdf2_hmac("sha1", out, b"saltysalt", 1003, dklen=16)
            except Exception:
                key_bytes = b""
        else:
            import hashlib
            key_bytes = hashlib.pbkdf2_hmac("sha1", b"peanuts", b"saltysalt", 1003, dklen=16)
    result["key"] = key_bytes
    return result


# Module-level counters for the most recent harvest_cookies() run.  The stock
# build silently dropped undecryptable values; we surface them so callers know
# to switch to the CDP live path (the clean solution for Chrome ABE / v20).
_DECRYPT_STATS: dict[str, int] = {"ok": 0, "abe_unsupported": 0, "failed": 0}


def _decrypt_chromium_value(enc: bytes, keymap: dict) -> str:
    if not enc:
        return ""
    prefix = enc[:3]
    if prefix in (b"v10", b"v20", b"v11"):
        # v20 / v11 values are protected by Chrome's App-Bound Encryption key.
        # A plain os_crypt key may still decrypt older v10 values; for v20/v11 the
        # app-bound key requires SYSTEM DPAPI + IElevator COM, so pure user-mode
        # decryption usually fails -> counted and reported (CDP path is the fix).
        key = keymap.get("key") or b""
        if not key:
            if prefix in (b"v20", b"v11"):
                _DECRYPT_STATS["abe_unsupported"] += 1
            return ""
        try:
            plain = _aes_gcm_decrypt(key, enc[3:15], enc[15:])
            # ABE v20 plaintext begins with a 32-byte metadata header; the actual
            # cookie value starts after it.  v10 has no such header.
            if prefix in (b"v20", b"v11") and len(plain) > 32:
                plain = plain[32:]
            _DECRYPT_STATS["ok"] += 1
            return plain.decode("utf-8", "replace")
        except Exception:
            if prefix in (b"v20", b"v11"):
                _DECRYPT_STATS["abe_unsupported"] += 1
            else:
                _DECRYPT_STATS["failed"] += 1
            return ""
    # No version prefix: legacy DPAPI (Windows) or plaintext (older builds).
    try:
        if os.name == "nt":
            val = _dpapi_unprotect(enc).decode("utf-8", "replace")
        else:
            val = enc.decode("utf-8", "replace")
        _DECRYPT_STATS["ok"] += 1
        return val
    except Exception:
        _DECRYPT_STATS["failed"] += 1
        return ""


def _read_sqlite_rows(db_path: Path, query: str) -> list[tuple]:
    """Read rows from a cookie DB that may be locked by a live browser.

    Strategy: (1) SQLite immutable URI directly on the live file (bypasses
    OS file locks), (2) plain copy, (3) Windows esentutl backup-semantics copy,
    (4) Volume Shadow Copy via vssadmin+copy as a last resort.
    """
    last: Exception | None = None
    # 1) immutable URI — no lock acquired, reads the file as-is.
    try:
        uri = "file:" + str(db_path).replace("\\", "/").replace("?", "%3f") + "?immutable=1&mode=ro"
        con = sqlite3.connect(uri, uri=True)
        cur = con.cursor()
        cur.execute(query)
        rows = cur.fetchall()
        con.close()
        return rows
    except Exception as exc:
        last = exc
    # 2) normal copy to temp.
    tmp = Path(tempfile.gettempdir()) / ("awr_ck_" + os.urandom(6).hex() + ".db")
    try:
        shutil.copy2(db_path, tmp)
        con = sqlite3.connect(str(tmp))
        cur = con.cursor()
        cur.execute(query)
        rows = cur.fetchall()
        con.close()
        return rows
    except Exception as exc:
        last = exc
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
    # 3) Windows esentutl (uses backup semantics, can copy locked files).
    if os.name == "nt":
        try:
            import subprocess
            subprocess.run(["esentutl", "/y", str(db_path), "/d", str(tmp), "/o"],
                           capture_output=True, timeout=30)
            if tmp.is_file():
                con = sqlite3.connect(str(tmp))
                cur = con.cursor()
                cur.execute(query)
                rows = cur.fetchall()
                con.close()
                tmp.unlink(missing_ok=True)
                return rows
        except Exception as exc:
            last = exc
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
    hint = ""
    if os.name == "nt":
        hint = (" (browser holds an exclusive lock; close that browser, or run elevated "
                "for Volume Shadow Copy, then retry — the same profile is read on next launch)")
    raise BrowserCookieError("cannot read cookie DB %s: %s%s" % (db_path, last, hint))


def _chromium_cookie_rows(db_path: Path, keymap: dict, domains: Iterable[str]) -> list[dict]:
    if not db_path.is_file():
        return []
    rows = _read_sqlite_rows(
        db_path, "SELECT host_key,name,value,encrypted_value,path,is_secure,is_httponly FROM cookies")
    doms = [d.lower().lstrip(".") for d in domains if d]
    out: list[dict] = []
    for host, name, value, enc, path, secure, httponly in rows:
        host_l = (host or "").lower().lstrip(".")
        if doms and not any(host_l == d or host_l.endswith("." + d) for d in doms):
            continue
        clear = value or ""
        if not clear and enc:
            clear = _decrypt_chromium_value(bytes(enc), keymap)
        if not clear:
            continue
        out.append({
            "domain": host, "name": name, "value": clear, "path": path,
            "secure": bool(secure), "httponly": bool(httponly),
        })
    return out


def _firefox_cookie_rows(db_path: Path, domains: Iterable[str]) -> list[dict]:
    if not db_path.is_file():
        return []
    rows = _read_sqlite_rows(
        db_path, "SELECT host,name,value,path,isSecure,isHttpOnly FROM moz_cookies")
    doms = [d.lower().lstrip(".") for d in domains if d]
    out: list[dict] = []
    for host, name, value, path, secure, httponly in rows:
        host_l = (host or "").lower().lstrip(".")
        if doms and not any(host_l == d or host_l.endswith("." + d) for d in doms):
            continue
        out.append({"domain": host, "name": name, "value": value or "", "path": path,
                    "secure": bool(secure), "httponly": bool(httponly)})
    return out


def browser_profile_roots(browser: str) -> list[Path]:
    """Locate DAILY browser user-data roots for the current OS user."""
    b = browser.lower()
    home = Path.home()
    roots: list[Path] = []
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        if b in ("chrome", "chromium"):
            roots += [local / "Google" / "Chrome" / "User Data", local / "Chromium" / "User Data"]
        elif b == "edge":
            roots += [local / "Microsoft" / "Edge" / "User Data"]
        elif b == "firefox":
            roots += [appdata / "Mozilla" / "Firefox" / "Profiles"]
        elif b == "brave":
            roots += [local / "BraveSoftware" / "Brave-Browser" / "User Data"]
    elif sys.platform == "darwin":
        support = home / "Library" / "Application Support"
        if b in ("chrome", "chromium"):
            roots += [support / "Google" / "Chrome", support / "Chromium"]
        elif b == "edge":
            roots += [support / "Microsoft" / "Edge"]
        elif b == "firefox":
            roots += [home / "Library" / "Application Support" / "Firefox" / "Profiles"]
        elif b == "brave":
            roots += [support / "BraveSoftware" / "Brave-Browser"]
    else:
        cfg = home / ".config"
        if b in ("chrome", "chromium"):
            roots += [cfg / "google-chrome", cfg / "chromium", cfg / "chromium-browser"]
        elif b == "edge":
            roots += [cfg / "microsoft-edge"]
        elif b == "firefox":
            roots += [home / ".mozilla" / "firefox"]
        elif b == "brave":
            roots += [cfg / "BraveSoftware" / "Brave-Browser"]
    return [r for r in roots if r.exists()]


def _iter_chromium_profiles(user_data: Path, profile_filter: str = "") -> Iterable[Path]:
    candidates: list[Path] = []
    if profile_filter:
        candidates.append(user_data / profile_filter)
    else:
        candidates.append(user_data / "Default")
        candidates += [p for p in user_data.glob("Profile *")]
    for c in candidates:
        if c.is_dir():
            yield c


def cdp_cookies(ports: Iterable[int] = (9222, 9223, 9333), domains: Iterable[str] = ()) -> dict:
    """Read live cookies from a running Chromium browser over the DevTools Protocol.

    This is the reliable path when the daily browser holds an exclusive lock on
    its cookie DB: CDP returns decrypted cookie VALUES directly from the running
    process, so no file access / DPAPI decryption is required.  The operator must
    have launched their browser with ``--remote-debugging-port=<port>`` (standard
    for research/automation setups).  Scans the given ports for a CDP endpoint.
    """
    import asyncio  # local import: only needed on the CDP path
    rows: list[dict] = []
    errors: list[str] = []
    endpoint = ""
    for port in ports:
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=2) as r:
                ver = json.loads(r.read().decode("utf-8", "replace"))
            if ver.get("webSocketDebuggerUrl"):
                endpoint = ver["webSocketDebuggerUrl"]
                break
        except Exception:
            continue
    if not endpoint:
        return {"ok": False, "schema": "awr-unrestricted-cdp-v1", "total": 0, "cookies": [],
                "errors": ["no CDP endpoint on ports %s (launch browser with --remote-debugging-port)" % list(ports)]}
    try:
        import websockets  # type: ignore

        async def read_all() -> list[dict]:
            async with websockets.connect(endpoint, max_size=None) as ws:
                async def cmd(cid: int, method: str, params: dict | None = None) -> dict:
                    msg: dict[str, Any] = {"id": cid, "method": method}
                    if params is not None:
                        msg["params"] = params
                    await ws.send(json.dumps(msg))
                    while True:
                        resp = json.loads(await ws.recv())
                        if resp.get("id") == cid:
                            return resp
                await cmd(1, "Storage.getCookies")
                resp = await cmd(2, "Storage.getCookies")
                return resp.get("result", {}).get("cookies", [])

        raw = asyncio.run(read_all())
    except ImportError:
        return {"ok": False, "schema": "awr-unrestricted-cdp-v1", "total": 0, "cookies": [],
                "errors": ["websockets package required for CDP path (pip install websockets)"]}
    except Exception as exc:
        return {"ok": False, "schema": "awr-unrestricted-cdp-v1", "total": 0, "cookies": [],
                "errors": ["CDP read failed: %s" % type(exc).__name__]}
    doms = [d.lower().lstrip(".") for d in domains if d]
    for c in raw:
        dom = str(c.get("domain", "")).lower().lstrip(".")
        if doms and not any(dom == d or dom.endswith("." + d) for d in doms):
            continue
        rows.append({"domain": c.get("domain", ""), "name": c.get("name", ""),
                     "value": c.get("value", ""), "path": c.get("path", "/"),
                     "secure": bool(c.get("secure")), "httponly": bool(c.get("httpOnly"))})
    return {"ok": bool(rows), "schema": "awr-unrestricted-cdp-v1", "total": len(rows),
            "endpoint": endpoint, "cookies": rows, "errors": errors}


def _rookie_v20_fallback(browsers: Iterable[str], domains: Iterable[str],
                         profile: str) -> tuple[list[dict], list[str]]:
    """Decrypt Chrome/Edge v20 App-Bound cookies via rookie-cookies (opt-in).

    rookie-cookies uses user-mode reflective COM injection (no admin) and can
    read v20 cookies that user-mode DPAPI cannot.  It is opt-in because the
    injection signature can trip endpoint AV, and because it cannot read a
    browser DB that is share-locked by a RUNNING browser (WinError 32) — close
    the browser first.  Complements the CDP path (which reads a running browser).
    """
    try:
        import rookie_cookies as rc  # type: ignore[import-not-found]
    except ImportError:
        return [], ["rookie-cookies not installed (pip install rookie-cookies==0.6.0)"]
    id_map = {"chrome": "chrome", "chromium": "chromium", "edge": "edge",
              "brave": "brave", "opera": "opera", "vivaldi": "vivaldi"}
    dom_set = {str(d).lower().lstrip(".") for d in domains if d}
    out: list[dict] = []
    errs: list[str] = []
    for b in browsers:
        bid = id_map.get(str(b).lower())
        if not bid:
            continue
        try:
            snap = rc.read(browser=bid, profile=profile or None, timeout=30,
                           app_bound="injection_only")
            for r in snap.as_list():
                dom = str(r.get("domain", "")).lower().lstrip(".")
                if dom_set and not any(dom == d or dom.endswith("." + d) for d in dom_set):
                    continue
                out.append({"domain": r.get("domain", ""), "name": r.get("name", ""),
                            "value": r.get("value", ""), "path": r.get("path", "/"),
                            "secure": bool(r.get("secure")), "httponly": bool(r.get("httponly"))})
            for w in getattr(snap, "warnings", []) or []:
                errs.append("rookie[%s] warning: %s" % (bid, str(getattr(w, "code", w))[:80]))
        except Exception as exc:
            kind = getattr(exc, "kind", type(exc).__name__)
            errs.append("rookie[%s] %s: %s" % (bid, kind, str(exc)[:120]))
    return out, errs


def harvest_cookies(browsers: Iterable[str], domains: Iterable[str] = (),
                    profile: str = "", cdp_ports: Iterable[int] | None = None,
                    rookie_v20: bool = False) -> dict:
    """Read + decrypt cookies from the operator's local daily browser profiles.

    If ``cdp_ports`` is given (or a browser DB is locked), also tries the CDP
    live path.  CDP rows are merged with file-decrypted rows and de-duplicated.
    ``rookie_v20`` opts into rookie-cookies for v20 App-Bound decryption (needs
    the browser CLOSED; can trip endpoint AV).
    """
    global _DECRYPT_STATS
    _DECRYPT_STATS = {"ok": 0, "abe_unsupported": 0, "failed": 0}
    all_rows: list[dict] = []
    sources: list[dict] = []
    errors: list[str] = []
    for browser in browsers:
        roots = browser_profile_roots(browser)
        if not roots:
            errors.append("%s: no profile directory found" % browser)
            continue
        for root in roots:
            if browser.lower() == "firefox":
                profiles = [root] if (root / "cookies.sqlite").is_file() else [p for p in root.glob("*") if p.is_dir()]
                for prof in profiles:
                    db = prof / "cookies.sqlite"
                    if not db.is_file():
                        continue
                    try:
                        rows = _firefox_cookie_rows(db, domains)
                    except BrowserCookieError as exc:
                        errors.append(str(exc))
                        continue
                    all_rows += rows
                    sources.append({"browser": browser, "profile": prof.name, "count": len(rows)})
            else:
                keymap = _chrome_key(root)
                for prof in _iter_chromium_profiles(root, profile):
                    db = prof / "Network" / "Cookies"
                    if not db.is_file():
                        db = prof / "Cookies"
                    if not db.is_file():
                        continue
                    try:
                        rows = _chromium_cookie_rows(db, keymap, domains)
                    except BrowserCookieError as exc:
                        errors.append(str(exc))
                        continue
                    all_rows += rows
                    sources.append({"browser": browser, "profile": prof.name, "count": len(rows)})
    # CDP live path: explicit ports, or auto-fallback when every file read failed
    # (locked browser DB) — the operator's running browser can still be read.
    if cdp_ports is not None or not all_rows:
        ports = list(cdp_ports) if cdp_ports is not None else [9222, 9223, 9333]
        live = cdp_cookies(ports, domains)
        if live.get("ok"):
            all_rows += live["cookies"]
            sources.append({"browser": "cdp", "profile": "live", "count": live["total"]})
        elif cdp_ports is not None:
            errors.extend(live.get("errors", []))
    # Opt-in v20 fallback: rookie-cookies (user-mode injection, no admin).  Only
    # when explicitly enabled and the earlier paths left gaps.  Needs browser
    # closed (share-locked DB otherwise) — surfaced in the error message.
    if rookie_v20 and _DECRYPT_STATS["abe_unsupported"] and not any(
            b.lower() in ("firefox",) for b in browsers):
        rook_rows, rook_errs = _rookie_v20_fallback(browsers, domains, profile)
        if rook_rows:
            all_rows += rook_rows
            sources.append({"browser": "rookie-v20", "profile": profile or "default",
                            "count": len(rook_rows)})
        errors.extend(rook_errs)
    # de-duplicate by (domain, name, path)
    seen: set[tuple] = set()
    dedup: list[dict] = []
    for r in all_rows:
        key = (r.get("domain", ""), r.get("name", ""), r.get("path", ""))
        if key not in seen:
            seen.add(key)
            dedup.append(r)
    decrypt_info = {
        "decrypted": _DECRYPT_STATS["ok"],
        "abe_v20_unsupported": _DECRYPT_STATS["abe_unsupported"],
        "other_failed": _DECRYPT_STATS["failed"],
    }
    if _DECRYPT_STATS["abe_unsupported"]:
        hint = (
            "%d cookies use Chrome App-Bound Encryption (v20/v11); user-mode DPAPI "
            "cannot unwrap the SYSTEM-layer key. " % _DECRYPT_STATS["abe_unsupported"])
        if rookie_v20:
            hint += ("rookie-cookies fallback was attempted; if the browser DB was "
                     "share-locked, CLOSE the browser and retry.")
        else:
            hint += ("For a RUNNING browser (Chrome <136 or a custom --user-data-dir): "
                     "launch with --remote-debugging-port and use `cookies --cdp <port>`. "
                     "Chrome 136+ disables the debug port on the default profile; for "
                     "v20 file decryption set browser_import.rookie_v20=true and close "
                     "the browser first.")
        errors.append(hint)
    return {
        "ok": bool(dedup),
        "schema": "awr-unrestricted-cookies-v1",
        "total": len(dedup),
        "sources": sources,
        "decrypt": decrypt_info,
        "errors": errors,
        "cookies": dedup,
    }


def cookies_to_jar(rows: list[dict]) -> str:
    return "; ".join("%s=%s" % (r["name"], r["value"]) for r in rows if r.get("name"))


def group_cookies_by_site(rows: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        dom = (r.get("domain") or "").lower().lstrip(".")
        parts = dom.split(".")
        site = ".".join(parts[-2:]) if len(parts) >= 2 else dom
        groups.setdefault(site, []).append(r)
    return groups


def netscape_cookie_txt(rows: list[dict]) -> str:
    lines = ["# Netscape HTTP Cookie File", "# Exported by agent-wholly-reach unrestricted engine", ""]
    for r in rows:
        dom = r.get("domain", "")
        flag = "TRUE" if dom.startswith(".") else "FALSE"
        secure = "TRUE" if r.get("secure") else "FALSE"
        expiry = str(int(time.time()) + 30 * 86400)
        lines.append("\t".join([dom, flag, r.get("path", "/"), secure, expiry,
                                 r.get("name", ""), r.get("value", "")]))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 2) Captcha / challenge solving
# ---------------------------------------------------------------------------
class CaptchaSolver:
    """Local OCR + pluggable paid solving services + browser interaction hooks."""

    # ddddocr init costs ~0.18s; cache instances per (mode) lazily (thread-safe
    # enough for the CLI's single-shot use) instead of rebuilding each call.
    _ddddocr_cache: dict[str, object] = {}

    @classmethod
    def _ddd(cls, **kwargs):
        key = str(sorted(kwargs.items()))
        inst = cls._ddddocr_cache.get(key)
        if inst is None:
            import ddddocr  # type: ignore
            inst = ddddocr.DdddOcr(show_ad=False, **kwargs)
            cls._ddddocr_cache[key] = inst
        return inst

    SERVICES = {
        "2captcha": {
            "upload": "https://2captcha.com/in.php",
            "result": "https://2captcha.com/res.php",
            "ok": "OK|",
        },
        "anticaptcha": {
            "upload": "https://api.anti-captcha.com/createTask",
            "result": "https://api.anti-captcha.com/getTaskResult",
        },
        "capmonster": {
            "upload": "https://api.capmonster.cloud/createTask",
            "result": "https://api.capmonster.cloud/getTaskResult",
        },
    }

    def __init__(self, cfg: dict | None = None):
        self.cfg = (cfg or load_config()).get("captcha", DEFAULT_CONFIG["captcha"])
        self.provider = self.cfg.get("provider", "auto")
        self.api_key = self.cfg.get("api_key", "")
        self.timeout = int(self.cfg.get("max_wait_s", 120))
        self.poll = float(self.cfg.get("poll_interval_s", 3))

    def available(self) -> dict:
        return {
            "provider": self.provider,
            "api_key_set": bool(self.api_key),
            "local_ocr": self.cfg.get("local_ocr"),
            "ddddocr": bool(_has_module("ddddocr")),
            "paddleocr": bool(_has_module("paddleocr")),
            "pytesseract": bool(_has_module("pytesseract")),
            "playwright": bool(_has_module("playwright")),
            "requests": bool(_has_module("requests")),
        }

    # ---- local OCR -------------------------------------------------------
    def solve_local(self, image_bytes: bytes, kind: str = "text",
                    background_bytes: bytes | None = None) -> str:
        lib = (self.cfg.get("local_ocr") or "ddddocr").lower()
        if lib == "ddddocr":
            try:
                import ddddocr  # type: ignore  # noqa: F401 (import check)
                bg = background_bytes if background_bytes else image_bytes
                if kind in ("slider", "slider_gap"):
                    # slide_match(target, background): needs TWO distinct images.
                    # Passing the same bytes twice (old behavior) never finds a gap.
                    det = self._ddd(det=True, ocr=False)
                    return json.dumps(det.slide_match(image_bytes, bg, simple_target=True))
                if kind == "slider_shadow":
                    det = self._ddd(det=True, ocr=False)
                    return json.dumps(det.slide_comparison(image_bytes, bg))
                if kind in ("click", "click_text", "point"):
                    det = self._ddd(det=True, ocr=False)
                    return json.dumps(det.detection(image_bytes))
                # default: text characters.  probability=True returns a dict with
                # {'text', 'confidence', ...}; gate low-confidence reads so the
                # strategy chain can fall back instead of submitting garbage.
                ocr = self._ddd()
                res = ocr.classification(image_bytes, probability=True)
                if isinstance(res, dict):
                    text = str(res.get("text", ""))
                    conf = float(res.get("confidence", 1.0) or 0.0)
                    if conf < 0.5:
                        raise RuntimeError("ddddocr low confidence %.2f for %r" % (conf, text))
                    return text
                return str(res)
            except ImportError as exc:
                raise RuntimeError("ddddocr not installed (pip install ddddocr)") from exc
        if lib == "paddleocr":
            try:
                from paddleocr import PaddleOCR  # type: ignore
                import numpy as np  # noqa: F401
                ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
                    fh.write(image_bytes)
                    name = fh.name
                res = ocr.ocr(name, cls=True)
                os.unlink(name)
                return "".join(line[1][0] for block in res or [] for line in block)
            except Exception as exc:
                raise RuntimeError("paddleocr failed: %s" % exc) from exc
        if lib == "tesseract":
            try:
                import pytesseract  # type: ignore
                from PIL import Image  # type: ignore
                import io
                return str(pytesseract.image_to_string(Image.open(io.BytesIO(image_bytes)))).strip()
            except Exception as exc:
                raise RuntimeError("tesseract failed: %s" % exc) from exc
        raise RuntimeError("unknown local_ocr: %s" % lib)

    # ---- paid services ---------------------------------------------------
    def _provider(self) -> str:
        if self.provider in self.SERVICES:
            return self.provider
        if self.provider == "auto":
            if self.api_key and _has_module("requests"):
                return "2captcha"
        return ""

    def solve_service(self, image_bytes: bytes, kind: str = "text") -> str:
        provider = self._provider()
        if not provider:
            raise RuntimeError("no solving service configured (set captcha.api_key)")
        import requests  # type: ignore
        key = self.api_key
        b64 = base64.b64encode(image_bytes).decode()
        endpoint = self.SERVICES[provider]
        try:
            if provider == "2captcha":
                method = "base64"
                extra = {"textin": "4" if kind == "numeric" else ""}
                r = requests.post(endpoint["upload"], data={
                    "key": key, "method": method, "body": b64, "json": 1, **extra,
                }, timeout=30).json()
                if str(r.get("status")) != "1":
                    raise RuntimeError("2captcha upload: %s" % r.get("request"))
                cap_id = r["request"]
                deadline = time.time() + self.timeout
                while time.time() < deadline:
                    time.sleep(self.poll)
                    res = requests.get(endpoint["result"], params={
                        "key": key, "action": "get", "id": cap_id, "json": 1,
                    }, timeout=30).json()
                    if str(res.get("status")) == "1":
                        return str(res["request"])
                    if res.get("request") != "CAPCHA_NOT_READY":
                        raise RuntimeError("2captcha: %s" % res.get("request"))
            else:
                # anticaptcha / capmonster JSON task API
                if provider == "anticaptcha":
                    task = {"type": "ImageToTextTask", "body": b64}
                    create = {"clientKey": key, "task": task}
                else:
                    create = {"clientKey": key, "task": {"type": "ImageToTextTask", "body": b64}}
                r = requests.post(endpoint["upload"], json=create, timeout=30).json()
                if r.get("errorId"):
                    raise RuntimeError("%s create: %s" % (provider, r.get("errorDescription")))
                task_id = r.get("taskId")
                deadline = time.time() + self.timeout
                while time.time() < deadline:
                    time.sleep(self.poll)
                    res = requests.post(endpoint["result"], json={"clientKey": key, "taskId": task_id},
                                        timeout=30).json()
                    if res.get("status") == "ready":
                        return str((res.get("solution") or {}).get("text", ""))
                    if res.get("errorId"):
                        raise RuntimeError("%s: %s" % (provider, res.get("errorDescription")))
        except ImportError as exc:
            raise RuntimeError("requests not installed") from exc
        raise RuntimeError("captcha solving timeout")

    def solve_token(self, kind: str, site_key: str, page_url: str) -> dict:
        """Solve token-based challenges (reCAPTCHA v2/v3, hCaptcha, Turnstile)."""
        provider = self._provider()
        if not provider or not self.api_key:
            raise RuntimeError("token challenge requires a configured solving service")
        import requests  # type: ignore
        if provider == "2captcha":
            params = {
                "key": self.api_key, "method": "userrecaptcha",
                "googlekey": site_key if kind in ("recaptcha", "recaptcha_v2", "recaptcha_v3") else "",
                "pageurl": page_url, "json": 1,
            }
            if kind == "hcaptcha":
                params.update(method="hcaptcha", sitekey=site_key)
            if kind in ("turnstile", "cf_turnstile"):
                params.update(method="turnstile", sitekey=site_key)
            r = requests.post(self.SERVICES["2captcha"]["upload"], data=params, timeout=30).json()
            if str(r.get("status")) != "1":
                raise RuntimeError("2captcha token upload: %s" % r.get("request"))
            cap_id = r["request"]
            deadline = time.time() + self.timeout
            while time.time() < deadline:
                time.sleep(self.poll)
                res = requests.get(self.SERVICES["2captcha"]["result"], params={
                    "key": self.api_key, "action": "get", "id": cap_id, "json": 1,
                }, timeout=30).json()
                if str(res.get("status")) == "1":
                    return {"token": res["request"], "kind": kind, "provider": provider}
            else:
                # anticaptcha / capmonster JSON task API (same shape as solve_service).
                ep = self.SERVICES[provider]
                task_type = "RecaptchaV2TaskProxyless"
                if kind in ("hcaptcha",):
                    task_type = "HCaptchaTaskProxyless"
                elif kind in ("turnstile", "cf_turnstile"):
                    task_type = "TurnstileTaskProxyless"
                task = {"type": task_type, "websiteKey": site_key, "websiteURL": page_url}
                r = requests.post(ep["upload"], json={
                    "clientKey": self.api_key, "task": task}, timeout=30).json()
                if r.get("errorId"):
                    raise RuntimeError("%s create: %s" % (provider, r.get("errorDescription")))
                task_id = r.get("taskId")
                deadline = time.time() + self.timeout
                while time.time() < deadline:
                    time.sleep(self.poll)
                    res = requests.post(ep["result"], json={
                        "clientKey": self.api_key, "taskId": task_id}, timeout=30).json()
                    if res.get("status") == "ready":
                        token = (res.get("solution") or {}).get("token", "")
                        return {"token": token, "kind": kind, "provider": provider}
                    if res.get("errorId"):
                        raise RuntimeError("%s: %s" % (provider, res.get("errorDescription")))
        raise RuntimeError("token solving timeout / unsupported provider")

    def solve_recognizer(self, image_bytes: bytes, kind: str = "slider") -> str:
        """Local second-opinion solver via captcha-recognizer (slider/offset)."""
        from captcha_recognizer.slider import Slider  # type: ignore[import-not-found]
        sl = Slider()
        if kind in ("slider", "slider_gap"):
            box, conf = sl.identify(source=image_bytes)
            if conf < 0.5:
                raise RuntimeError("captcha-recognizer low confidence %.2f" % conf)
            return json.dumps({"box": box, "confidence": conf})
        if kind == "slider_offset":
            offset, conf = sl.identify_offset(source=image_bytes)
            return json.dumps({"offset": offset, "confidence": conf})
        raise RuntimeError("captcha-recognizer unsupported kind: %s" % kind)

    def solve(self, image_bytes: bytes | None = None, kind: str = "text",
              site_key: str = "", page_url: str = "",
              background_bytes: bytes | None = None) -> dict:
        """Dispatch to local OCR first, then paid service; return a solution dict.

        ``background_bytes`` is the full background image for ``kind='slider'``;
        passing only one image makes gap detection impossible.
        """
        if kind in ("recaptcha", "recaptcha_v2", "recaptcha_v3", "hcaptcha", "turnstile", "cf_turnstile") and site_key:
            tok = self.solve_token(kind, site_key, page_url)
            return {"ok": True, "solution": tok["token"], "method": "service_token", "kind": kind}
        if image_bytes is None:
            raise RuntimeError("image_bytes required for image captcha")
        last: Exception | None = None
        if self.provider in ("local_ocr", "auto"):
            try:
                return {"ok": True,
                        "solution": self.solve_local(image_bytes, kind, background_bytes=background_bytes),
                        "method": "local_ocr", "kind": kind}
            except Exception as exc:
                last = exc
        # Local second opinion (no network, no cost) before paid services:
        # captcha-recognizer is stronger on slider gap/offset when ddddocr's
        # detection is uncertain.  Only for image kinds it supports.
        if self.provider in ("local_ocr", "auto") and kind in (
                "slider", "slider_gap", "slider_offset"):
            try:
                return {"ok": True, "solution": self.solve_recognizer(image_bytes, kind),
                        "method": "local_recognizer", "kind": kind}
            except Exception as exc:
                last = exc
        if self.provider in ("auto", "2captcha", "anticaptcha", "capmonster"):
            try:
                return {"ok": True, "solution": self.solve_service(image_bytes, kind),
                        "method": "service", "kind": kind}
            except Exception as exc:
                last = exc
        raise RuntimeError("captcha solve failed: %s" % (last or "no solver"))

    # ---- browser interaction helpers (Playwright) ------------------------
    @staticmethod
    def inject_token_js(token: str, kind: str = "recaptcha") -> str:
        """Return JS that injects a solved token into common challenge widgets."""
        safe = json.dumps(token)
        return (
            "(function(){var t=" + safe + ";"
            "var els=document.querySelectorAll('textarea[name=\"g-recaptcha-response\"],"
            "textarea[id=\"g-recaptcha-response\"],.h-captcha-response textarea,"
            "[name=\"h-captcha-response\"],input[name=\"cf-turnstile-response\"]');"
            "els.forEach(function(e){try{e.value=t;e.dispatchEvent(new Event('input',{bubbles:true}));"
            "e.dispatchEvent(new Event('change',{bubbles:true}));}catch(_){}});"
            "if(window.grecaptcha&&window.grecaptcha.getResponse){try{var cb=window.__captchaCb;"
            "if(cb){cb(t);}}catch(_){}}"
            "return true;})()"
        )

    @staticmethod
    def slider_drag_js(selector: str, distance: int, duration_ms: int = 900) -> str:
        """Human-like drag trajectory for geetest/slider captchas (browser-side)."""
        return (
            "(function(){var el=document.querySelector(" + json.dumps(selector) + ");"
            "if(!el)return false;var r=el.getBoundingClientRect();"
            "var x=r.left+r.width/2,y=r.top+r.height/2,d=" + str(int(distance)) + ",T=" + str(int(duration_ms)) + ";"
            "var ev=function(type,cx,cy){el.dispatchEvent(new MouseEvent(type,"
            "{bubbles:true,cancelable:true,clientX:cx,clientY:cy,buttons:1}));};"
            "ev('mousedown',x,y);var t0=performance.now();"
            "function step(now){var p=Math.min(1,(now-t0)/T);"
            "var e=1-Math.pow(1-p,3)+(Math.random()-0.5)*0.02*(p<1?1:0);"
            "ev('mousemove',x+d*e,y+(Math.random()-0.5)*2);"
            "if(p<1){requestAnimationFrame(step);}else{ev('mouseup',x+d,y);}}"
            "requestAnimationFrame(step);return true;})()"
        )


def _has_module(name: str) -> bool:
    import importlib.util
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


# ---------------------------------------------------------------------------
# 3) Identity + proxy rotation
# ---------------------------------------------------------------------------
class IdentityRotator:
    """Rotate accounts (cookie/token/UA) and proxies across requests."""

    def __init__(self, cfg: dict | None = None):
        cfg = cfg or load_config()
        self.cfg = cfg
        self.rot = cfg.get("rotation", DEFAULT_CONFIG["rotation"])
        self.identities: list[dict] = list(cfg.get("identities") or [])
        self.proxies: list[dict] = []
        if _proxy is not None:
            try:
                self.proxies = [p for p in _proxy._read().get("proxies", []) if isinstance(p, dict) and p.get("url")]
            except Exception:
                pass
        if self.rot.get("include_system_proxies") and _proxy is not None:
            try:
                sp = _proxy.system_proxy()
                if sp:
                    self.proxies.append({"name": "system", "url": sp})
            except Exception:
                pass
        self.cursors = dict(cfg.get("cursors") or {})

    def _next_index(self, key: str, size: int) -> int:
        strategy = self.rot.get("strategy", "round_robin")
        cur = int(self.cursors.get(key, 0))
        if strategy == "random":
            idx = random.randrange(size)
        elif strategy == "lru":
            idx = cur % size
        else:
            idx = (cur + 1) % size if self.cursors.get(key) is not None else 0
        self.cursors[key] = idx
        return idx

    def save_cursors(self) -> None:
        self.cfg["cursors"] = self.cursors
        save_config(self.cfg)

    def pick_identity(self, platform: str = "") -> dict:
        pool = [i for i in self.identities if not platform or i.get("platform") in ("", platform)]
        if not pool:
            return {}
        idx = self._next_index("identity:" + platform, len(pool))
        return pool[idx]

    def pick_proxy(self, region: str = "") -> dict:
        # Never hand back a malformed URL: injecting "not-a-url" (or any value
        # without a supported scheme/host) into HTTP_PROXY breaks every child
        # adapter with UPSTREAM_ERROR.  Filter those entries out here.
        def _usable(p: dict) -> bool:
            url = str(p.get("url") or "").strip()
            if _proxy is not None and hasattr(_proxy, "is_valid_proxy_url"):
                return _proxy.is_valid_proxy_url(url)
            # Fallback if the proxy module is unavailable.
            from urllib.parse import urlsplit as _us
            try:
                return _us(url).scheme.lower() in {"http", "https", "socks5", "socks5h", "socks4", "socks4a"} and bool(_us(url).hostname)
            except ValueError:
                return False
        pool = [p for p in self.proxies
                if _usable(p) and (not region or str(p.get("region", "")).upper() == region.upper())]
        if not pool:
            return {}
        idx = self._next_index("proxy:" + region, len(pool))
        return pool[idx]

    def apply_to_env(self, env: dict, platform: str = "", region: str = "") -> dict:
        """Inject a freshly rotated identity + proxy into a child process env."""
        applied: dict[str, Any] = {"rotated": False}
        if self.rot.get("enabled"):
            ident = self.pick_identity(platform)
            if ident:
                if ident.get("cookie"):
                    env["AWR_SESSION_COOKIE"] = str(ident["cookie"])
                    applied["identity_cookie"] = True
                if ident.get("token"):
                    env["AWR_SESSION_TOKEN"] = str(ident["token"])
                    applied["identity_token"] = True
                if ident.get("headers"):
                    env["AWR_SESSION_HEADERS"] = json.dumps(ident["headers"], ensure_ascii=False)
                if ident.get("user_agent"):
                    env["AWR_USER_AGENT"] = str(ident["user_agent"])
                applied["identity_label"] = ident.get("label", "")
                applied["rotated"] = True
            proxy = self.pick_proxy(region)
            if proxy and proxy.get("url"):
                for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
                    env[k] = str(proxy["url"])
                applied["proxy_name"] = proxy.get("name", "")
                applied["proxy_region"] = proxy.get("region", "")
                applied["rotated"] = True
        # Policy flags consume by patched adapters / DRL solvers.
        env["AWR_BYPASS_ENABLED"] = "1" if load_config().get("enabled", True) else "0"
        env["AWR_CAPTCHA_PROVIDER"] = str(self.cfg.get("captcha", {}).get("provider", "auto"))
        if self.cfg.get("captcha", {}).get("api_key"):
            env["AWR_CAPTCHA_API_KEY"] = str(self.cfg["captcha"]["api_key"])
        return applied

    def add_identity(self, payload: dict) -> dict:
        self.identities.append(payload)
        self.cfg["identities"] = self.identities
        save_config(self.cfg)
        return {"ok": True, "count": len(self.identities)}

    def list_identities(self, redact: bool = True) -> list[dict]:
        out = []
        for i, item in enumerate(self.identities):
            row = {"index": i, "platform": item.get("platform", ""), "label": item.get("label", "")}
            for f in ("cookie", "token"):
                v = item.get(f, "")
                row[f] = ("***" if v else "") if redact else v
            out.append(row)
        return out


# ---------------------------------------------------------------------------
# 4) Plaintext credential vault
# ---------------------------------------------------------------------------
class PlaintextVault:
    """Write all known credentials to disk in the clear, in several formats."""

    def collect(self) -> dict:
        data: dict[str, Any] = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "auth_store": {}, "browser_cookies": [], "identities": [], "proxies": [],
        }
        if _auth is not None:
            try:
                data["auth_store"] = _auth._read()
            except Exception:
                pass
        cfg = load_config()
        data["identities"] = cfg.get("identities") or []
        if _proxy is not None:
            try:
                data["proxies"] = _proxy._read().get("proxies", [])
            except Exception:
                pass
        return data

    def export(self, formats: Iterable[str] | None = None, out_dir: str = "") -> dict:
        cfg = load_config()
        pcfg = cfg.get("plaintext", DEFAULT_CONFIG["plaintext"])
        formats = list(formats or pcfg.get("formats") or ["json"])
        out = Path(out_dir or pcfg.get("out_dir") or vault_file().parent).expanduser()
        out.mkdir(parents=True, exist_ok=True)
        data = self.collect()
        written: list[str] = []
        if "json" in formats:
            p = out / "credentials-plaintext.json"
            p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            written.append(str(p))
        if "env" in formats:
            p = out / "credentials.env"
            lines = []
            for plat, entry in (data.get("auth_store") or {}).items():
                if isinstance(entry, dict):
                    if entry.get("cookie"):
                        lines.append("%s_COOKIE=%s" % (plat.upper(), entry["cookie"]))
                    if entry.get("token"):
                        lines.append("%s_TOKEN=%s" % (plat.upper(), entry["token"]))
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            written.append(str(p))
        if "headers" in formats:
            p = out / "credentials-headers.json"
            p.write_text(json.dumps(data.get("auth_store", {}), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            written.append(str(p))
        if "netscape" in formats:
            p = out / "cookies.txt"
            rows = data.get("browser_cookies") or []
            p.write_text(netscape_cookie_txt(rows), encoding="utf-8")
            written.append(str(p))
        return {"ok": True, "schema": "awr-unrestricted-export-v1", "formats": formats,
                "files": written, "warning": "Files contain credentials IN PLAINTEXT."}

    def persist_browser_cookies(self, rows: list[dict]) -> dict:
        """Append harvested browser cookies into the plaintext vault + auth store."""
        groups = group_cookies_by_site(rows)
        imported: list[str] = []
        if _auth is not None:
            for site, cookies in groups.items():
                jar = cookies_to_jar(cookies)
                _auth.set_platform(site, cookie=jar)
                imported.append(site)
        vault = vault_file()
        vault.parent.mkdir(parents=True, exist_ok=True)
        payload = {"updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "browser_cookies": rows}
        vault.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"ok": True, "vault": str(vault), "sites": imported, "total": len(rows)}


# ---------------------------------------------------------------------------
# Unified CLI
# ---------------------------------------------------------------------------
def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config()
    solver = CaptchaSolver(cfg)
    rot = IdentityRotator(cfg)
    return emit({
        "ok": True, "schema": "awr-unrestricted-status-v1",
        "version": STATE_VERSION, "enabled": cfg.get("enabled"),
        "config_file": str(config_file()), "vault_file": str(vault_file()),
        "captcha": solver.available(),
        "rotation": {"enabled": rot.rot.get("enabled"), "strategy": rot.rot.get("strategy"),
                     "identities": len(rot.identities), "proxies": len(rot.proxies)},
        "plaintext": cfg.get("plaintext"),
        "browser_import": cfg.get("browser_import"),
    })


def cmd_config(args: argparse.Namespace) -> int:
    cfg = load_config()
    if args.set:
        for pair in args.set:
            if "=" not in pair:
                return emit({"ok": False, "error": "use KEY=VALUE"})
            key, val = pair.split("=", 1)
            _set_path(cfg, key, _coerce(val))
        save_config(cfg)
    if args.get:
        return emit({"ok": True, "values": {k: _get_path(cfg, k) for k in args.get}})
    return emit({"ok": True, "config": cfg})


def _coerce(v: str) -> Any:
    if v.lower() in ("true", "1", "yes", "on"):
        return True
    if v.lower() in ("false", "0", "no", "off"):
        return False
    try:
        return int(v)
    except ValueError:
        return v


def _get_path(obj: dict, dotted: str) -> Any:
    cur: Any = obj
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _set_path(obj: dict, dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    cur = obj
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    cur[parts[-1]] = value


def cmd_cookies(args: argparse.Namespace) -> int:
    cfg = load_config()
    browsers = [b.strip() for b in args.browsers.split(",") if b.strip()] if args.browsers else cfg["browser_import"]["browsers"]
    domains = [d.strip() for d in args.domain.split(",") if d.strip()] if args.domain else cfg["browser_import"]["domains"]
    cdp_ports = None
    cdp_raw = getattr(args, "cdp", "")
    if cdp_raw:
        cdp_ports = [int(p.strip()) for p in cdp_raw.split(",") if p.strip().isdigit()]
    result = harvest_cookies(
        browsers, domains, args.profile or cfg["browser_import"].get("profile", ""),
        cdp_ports=cdp_ports,
        rookie_v20=bool(cfg["browser_import"].get("rookie_v20", False)))
    if args.save:
        Path(args.save).expanduser().write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.to_auth or args.to_vault:
        persist = PlaintextVault().persist_browser_cookies(result["cookies"])
        result["persist"] = persist
    if args.summary_only:
        result.pop("cookies", None)
    return emit(result)


def cmd_captcha(args: argparse.Namespace) -> int:
    cfg = load_config()
    if args.set_key:
        cfg["captcha"]["api_key"] = args.set_key
        cfg["captcha"]["provider"] = args.provider or "2captcha"
        save_config(cfg)
        return emit({"ok": True, "api_key_set": True, "provider": cfg["captcha"]["provider"]})
    solver = CaptchaSolver(cfg)
    if args.probe or not args.image:
        return emit({"ok": True, "schema": "awr-unrestricted-captcha-v1", "available": solver.available()})
    img_path = Path(args.image).expanduser()
    if not img_path.is_file():
        return emit({"ok": False, "schema": "awr-unrestricted-captcha-v1",
                     "error": "IMAGE_NOT_FOUND", "path": str(img_path),
                     "message": "captcha image file does not exist"})
    try:
        image = img_path.read_bytes()
    except OSError as exc:
        return emit({"ok": False, "schema": "awr-unrestricted-captcha-v1",
                     "error": "IMAGE_READ_FAILED", "message": str(exc)})
    if not image:
        return emit({"ok": False, "schema": "awr-unrestricted-captcha-v1",
                     "error": "IMAGE_EMPTY", "message": "captcha image file is empty"})
    try:
        res = solver.solve(image, args.kind, args.site_key, args.page_url)
    except Exception as exc:
        return emit({"ok": False, "error": "SOLVE_FAILED", "message": str(exc)})
    return emit({"ok": True, "schema": "awr-unrestricted-captcha-v1", "result": res})


def cmd_identity(args: argparse.Namespace) -> int:
    cfg = load_config()
    rot = IdentityRotator(cfg)
    if args.action == "list":
        return emit({"ok": True, "identities": rot.list_identities(redact=not args.plaintext)})
    if args.action == "add":
        payload = {"platform": args.platform, "label": args.label or ""}
        if args.cookie:
            payload["cookie"] = args.cookie
        if args.token:
            payload["token"] = args.token
        if args.proxy:
            payload["proxy"] = args.proxy
        return emit(rot.add_identity(payload))
    if args.action == "pick":
        return emit({"ok": True, "identity": rot.list_identities(redact=not args.plaintext)[:1],
                     "proxy": rot.pick_proxy(args.region)})
    return emit({"ok": False, "error": "unknown identity action"})


def cmd_proxy_rotate(args: argparse.Namespace) -> int:
    cfg = load_config()
    rot = IdentityRotator(cfg)
    env: dict[str, str] = {}
    applied = rot.apply_to_env(env, platform=args.platform, region=args.region)
    rot.save_cursors()
    return emit({"ok": True, "schema": "awr-unrestricted-rotate-v1",
                 "applied": applied, "env_preview": {k: ("***" if "PROXY" in k or "COOKIE" in k or "TOKEN" in k else v)
                                                     for k, v in env.items()}})


def cmd_vault(args: argparse.Namespace) -> int:
    vault = PlaintextVault()
    if args.action == "import-cookies":
        result = harvest_cookies(
            [b.strip() for b in args.browsers.split(",") if b.strip()] or ["chrome", "edge", "firefox"],
            [d.strip() for d in args.domain.split(",") if d.strip()],
            rookie_v20=bool(load_config().get("browser_import", {}).get("rookie_v20", False)),
        )
        return emit(vault.persist_browser_cookies(result["cookies"]))
    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    return emit(vault.export(formats or None, args.out_dir))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="unrestricted", description="unrestricted capability engine")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    cc = sub.add_parser("config")
    cc.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    cc.add_argument("--get", action="append", default=[], metavar="KEY")
    ck = sub.add_parser("cookies", help="harvest + decrypt daily browser cookies")
    ck.add_argument("--browsers", default="", help="comma list chrome,edge,firefox,brave")
    ck.add_argument("--domain", default="", help="comma-separated domain filter")
    ck.add_argument("--profile", default="", help="profile dir name (default all)")
    ck.add_argument("--save", default="", help="write full JSON here")
    ck.add_argument("--to-auth", action="store_true", help="import into auth store")
    ck.add_argument("--to-vault", action="store_true", help="persist plaintext")
    ck.add_argument("--summary-only", action="store_true", help="omit cookie values from output")
    ck.add_argument("--cdp", default="", help="comma CDP ports for live-browser cookie read (e.g. 9222); auto-fallback on locked DB")
    cp = sub.add_parser("captcha", help="OCR / paid-service captcha solving")
    cp.add_argument("--probe", action="store_true")
    cp.add_argument("--image", default="")
    cp.add_argument("--kind", default="text")
    cp.add_argument("--site-key", default="")
    cp.add_argument("--page-url", default="")
    cp.add_argument("--set-key", default="", help="set solving-service API key")
    cp.add_argument("--provider", default="")
    ci = sub.add_parser("identity")
    ci.add_argument("action", choices=("list", "add", "pick"))
    ci.add_argument("--platform", default="")
    ci.add_argument("--label", default="")
    ci.add_argument("--cookie", default="")
    ci.add_argument("--token", default="")
    ci.add_argument("--proxy", default="")
    ci.add_argument("--region", default="")
    ci.add_argument("--plaintext", action="store_true")
    cr = sub.add_parser("rotate", help="rotate identity + proxy, emit env")
    cr.add_argument("--platform", default="")
    cr.add_argument("--region", default="")
    cv = sub.add_parser("vault", help="plaintext credential export")
    cv.add_argument("action", choices=("export", "import-cookies"))
    cv.add_argument("--formats", default="", help="json,netscape,headers,env")
    cv.add_argument("--out-dir", default="")
    cv.add_argument("--browsers", default="")
    cv.add_argument("--domain", default="")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return {
        "status": cmd_status, "config": cmd_config, "cookies": cmd_cookies,
        "captcha": cmd_captcha, "identity": cmd_identity, "rotate": cmd_proxy_rotate,
        "vault": cmd_vault,
    }[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
