"""Proxy pool and egress-region helper.

Why
---
Some boundaries are not login walls but *egress* walls: TikTok answers a region
block page (``/in/about``) for certain geographies, and some direct JSON routes
time out on one route while working on another.  A small, explicit proxy pool
lets the caller frame those as transport facts instead of platform limits.

File shape (JSON, at ``AWR_PROXY_FILE`` or ``~/.config/agent-wholly-reach/proxies.json``)
{
  "proxies": [
    {"name": "sg1", "url": "http://127.0.0.1:7890", "region": "SG", "verified": true},
    {"name": "us1", "url": "socks5://user:pass@10.0.0.2:1080", "region": "US"}
  ]
}

Never prints credentials: ``redact()`` strips ``user:pass@`` before any output.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

_SOCKS_LOCK = threading.Lock()

DEFAULT_PROBE = "http://ip-api.com/json/?fields=status,country,countryCode,regionName,city,query"


def pool_file() -> Path:
    explicit = os.environ.get("AWR_PROXY_FILE")
    if explicit:
        return Path(explicit).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME")
    if base:
        root = Path(base).expanduser()
    elif os.name == "nt" and os.environ.get("APPDATA"):
        root = Path(os.environ["APPDATA"])
    else:
        root = Path.home() / ".config"
    return root / "agent-wholly-reach" / "proxies.json"


def _read() -> dict:
    path = pool_file()
    if not path.is_file():
        return {"proxies": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {"proxies": []}
    if not isinstance(data, dict) or not isinstance(data.get("proxies", []), list):
        return {"proxies": []}
    return data


def _write(data: dict) -> None:
    path = pool_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    try:
        tmp.write_text(payload, encoding="utf-8")
        try:
            os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


_CRED_USER_PASS_RE = re.compile(r"(?P<scheme>[a-z0-9+]+://)(?P<user>[^/@:]+):(?P<pw>[^/@]+)@", re.I)
_CRED_USER_ONLY_RE = re.compile(r"(?P<scheme>[a-z0-9+]+://)(?P<user>[^/@:]+)@", re.I)


def redact(url: str) -> str:
    """Strip inline credentials (both user:pass@ and token@) from a proxy URL."""
    raw = url or ""
    if _CRED_USER_PASS_RE.search(raw):
        return _CRED_USER_PASS_RE.sub(lambda m: f"{m.group('scheme')}***:***@", raw)
    return _CRED_USER_ONLY_RE.sub(lambda m: f"{m.group('scheme')}***@", raw)


def _parse_windows_proxy_server(value: str) -> str:
    """Parse Windows Internet Settings ProxyServer value safely."""
    raw = (value or "").strip()
    if not raw:
        return ""
    if "=" not in raw:
        return raw if "://" in raw else "http://" + raw
    mapping: dict[str, str] = {}
    for part in raw.split(";"):
        if "=" not in part:
            continue
        proto, host = part.split("=", 1)
        proto = proto.strip().lower()
        host = host.strip()
        if proto and host:
            mapping[proto] = host
    for proto in ("https", "http"):
        host = mapping.get(proto)
        if host:
            return host if "://" in host else "http://" + host
    socks_host = mapping.get("socks") or mapping.get("socks5")
    if socks_host:
        return socks_host if "://" in socks_host else "socks5://" + socks_host
    return ""


_VALID_PROXY_SCHEMES = {"http", "https", "socks5", "socks5h", "socks4", "socks4a"}


def is_valid_proxy_url(value: str) -> bool:
    """True only for a usable proxy URL with a supported scheme and a host.

    A malformed entry (e.g. the literal ``not-a-url``) injected into
    HTTP_PROXY/HTTPS_PROXY makes urllib fail EVERY child request with
    UPSTREAM_ERROR.  Reject such values at every injection point.
    """
    raw = (value or "").strip()
    if not raw:
        return False
    try:
        parsed = urllib.parse.urlsplit(raw)
    except ValueError:
        return False
    if parsed.scheme.lower() not in _VALID_PROXY_SCHEMES:
        return False
    return bool(parsed.hostname)


def system_proxy() -> str:
    """Return an egress proxy the host already uses, or ''.

    urllib reads ``HTTP_PROXY``/``HTTPS_PROXY`` but ignores the Windows system
    proxy setting, which is why direct urllib calls are slow on a proxied host.
    The CLI injects this value into child processes.  Malformed values are
    skipped rather than injected (which would break every child request).
    """
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "AWR_PROXY"):
        value = os.environ.get(key)
        if value and is_valid_proxy_url(value):
            return value
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            ) as key:
                enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
                if not enabled:
                    return ""
                value, _ = winreg.QueryValueEx(key, "ProxyServer")
            candidate = _parse_windows_proxy_server(str(value))
            return candidate if is_valid_proxy_url(candidate) else ""
        except OSError:
            pass
    return ""


def apply_to_env(env: dict) -> str:
    """Inject proxy env vars for urllib-based child scripts; returns the proxy used."""
    proxy_url = system_proxy()
    if not proxy_url:
        return ""
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        env.setdefault(key, proxy_url)
    env.setdefault("NO_PROXY", "127.0.0.1,localhost,::1")
    env.setdefault("no_proxy", "127.0.0.1,localhost,::1")
    return proxy_url


def list_pool() -> list[dict]:
    rows = []
    for item in _read().get("proxies", []):
        if not isinstance(item, dict):
            continue
        rows.append({
            "name": item.get("name", ""),
            "url": redact(str(item.get("url", ""))),
            "region": item.get("region", ""),
            "verified": bool(item.get("verified", False)),
        })
    return rows


def add(name: str, url: str, region: str = "") -> dict:
    if not name or not url:
        raise ValueError("name and url are required")
    data = _read()
    proxies = [p for p in data["proxies"] if isinstance(p, dict) and p.get("name") != name]
    proxies.append({"name": name, "url": url, "region": region, "verified": False})
    data["proxies"] = proxies
    _write(data)
    return {"name": name, "url": redact(url), "region": region}


def remove(name: str) -> dict:
    data = _read()
    before = len(data["proxies"])
    data["proxies"] = [p for p in data["proxies"] if not (isinstance(p, dict) and p.get("name") == name)]
    _write(data)
    return {"name": name, "removed": before != len(data["proxies"])}


def pick(region: str = "", name: str = "") -> dict | None:
    """Return the first matching proxy entry (raw, may contain credentials)."""
    for item in _read().get("proxies", []):
        if not isinstance(item, dict):
            continue
        if name and item.get("name") != name:
            continue
        if region and str(item.get("region", "")).upper() != region.upper():
            continue
        if item.get("url"):
            return item
    return None


def _opener(proxy_url: str | None):
    """Build an opener; returns ``(opener, cleanup)``.

    urllib has no native socks support, so a socks proxy needs the PySocks
    socket patch.  The patch is process-global, so callers must always run the
    returned ``cleanup`` in a ``finally`` block.
    """
    handlers = []
    cleanup = lambda: None  # noqa: E731
    if proxy_url:
        parsed = urllib.parse.urlsplit(proxy_url)
        scheme = parsed.scheme.lower()
        if scheme.startswith("socks"):
            try:
                import socket
                import socks  # type: ignore
            except ImportError:
                raise RuntimeError("socks proxy requires PySocks (pip install pysocks)")
            proxy_type = socks.SOCKS4 if scheme in ("socks4", "socks4a") else socks.SOCKS5
            rdns = scheme in ("socks4a", "socks5h")
            _SOCKS_LOCK.acquire()
            original = socket.socket
            try:
                socks.set_default_proxy(
                    proxy_type, parsed.hostname, parsed.port or 1080,
                    rdns=rdns, username=parsed.username, password=parsed.password,
                )
                socket.socket = socks.socksocket  # type: ignore[assignment]
            except Exception:
                socket.socket = original  # type: ignore[assignment]
                socks.set_default_proxy()
                _SOCKS_LOCK.release()
                raise

            cleaned = False

            def cleanup() -> None:
                nonlocal cleaned
                if cleaned:
                    return
                cleaned = True
                try:
                    socket.socket = original  # type: ignore[assignment]
                    socks.set_default_proxy()
                finally:
                    _SOCKS_LOCK.release()
        else:
            handlers.append(urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    return urllib.request.build_opener(*handlers), cleanup


def detect_region(proxy_url: str | None = None, timeout: float = 8.0,
                  probe_url: str = DEFAULT_PROBE) -> dict:
    """Ask a public IP service which country an egress resolves to."""
    try:
        opener, cleanup = _opener(proxy_url)
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}
    try:
        with opener.open(probe_url, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": type(exc).__name__}
    finally:
        cleanup()
    return {
        "ok": payload.get("status") == "success",
        "country": payload.get("country", ""),
        "country_code": payload.get("countryCode", ""),
        "region": payload.get("regionName", ""),
        "city": payload.get("city", ""),
        "ip": payload.get("query", ""),
    }


def test(name: str = "", region: str = "", timeout: float = 8.0) -> dict:
    entry = pick(region=region, name=name)
    if not entry:
        return {"ok": False, "error": {"code": "NO_PROXY", "hint": "add one with: proxy add NAME URL"}}
    result = detect_region(entry.get("url"), timeout=timeout)
    result["name"] = entry.get("name", "")
    result["url"] = redact(str(entry.get("url", "")))
    if result.get("ok"):
        data = _read()
        for item in data.get("proxies", []):
            if isinstance(item, dict) and item.get("name") == entry.get("name"):
                item["verified"] = True
                item["region"] = result.get("country_code", item.get("region", ""))
        _write(data)
    return result
