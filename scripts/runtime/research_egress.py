"""Direct-vs-egress disambiguation: one dead TLS connection is not a platform verdict.

Measured on this host (2026-12), same URL, same second:

    direct   rsshub.ktachibana.party  -> URLError  SSL: UNEXPECTED_EOF_WHILE_READING
    via 7890 rsshub.ktachibana.party  -> HTTP 429
    direct   api.fxtwitter.com        -> HTTP 200        (not interfered with)
    direct   raw.githubusercontent.com-> SSL UNEXPECTED_EOF_WHILE_READING

Before this module, every one of those direct failures was recorded as
``unreachable_from_here`` / ``WALL_*``, which merges two very different facts:

* *the platform refused this request*  (403/429/451/503 — another IP changes nothing), and
* *this host's exit was interfered with* (TLS EOF / reset / DNS) — retried on another
  egress, the same URL answers something.

So: **a transport-layer failure is retried once through the host's own proxy; an HTTP
answer from the peer is never retried** (see :func:`should_retry`). The retry is always
recorded, never silent: ``egress`` says which exit produced the payload and
``direct_error`` keeps the first failure verbatim.

Proxy discovery order (first hit wins, no hard-coded requirement that any port exists):

1. caller's explicit proxy (``--proxy`` / function argument)
2. environment: ``HTTPS_PROXY`` / ``https_proxy`` / ``ALL_PROXY`` / ``all_proxy``
3. Windows Internet Settings (``HKCU\\...\\Internet Settings``, only when ``ProxyEnable=1``)
4. well-known local ports: 7890, 7891, 10809, 8080, 1080 (TCP connect, 0.3 s)
5. nothing found -> no proxy retry at all

Environment switch ``DRL_NO_EGRESS_RETRY=1`` (or ``AWR_NO_EGRESS_RETRY=1``) turns the
automatic retry off entirely — the unit tests set it, so no test ever opens a socket.

Stdlib only.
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


import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

SCHEMA = "research-egress-v1"

#: Checked in this order; the first non-empty valid value wins.
PROXY_ENV_KEYS = ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")

#: Local proxies actually seen in the wild on this class of host. Clash 7890/7891,
#: v2rayN 10809/10808, generic 8080, socks 1080.
DEFAULT_PORTS: tuple[int, ...] = (7890, 7891, 10809, 8080, 1080)
PORT_CONNECT_TIMEOUT = 0.3

#: Transport failures worth retrying on another exit. Note what is *absent*:
#: an HTTP status is never a reason to change egress, and ``refused`` (the port is
#: closed, not filtered) stays a local verdict until the caller asks otherwise.
DEFAULT_RETRY_ON: tuple[str, ...] = ("ssl", "eof", "reset", "timeout", "dns")

#: Either switch disables the automatic retry (DRL and AWR share the policy).
RETRY_ENV_KEYS = ("DRL_NO_EGRESS_RETRY", "AWR_NO_EGRESS_RETRY")
_TRUTHY = ("1", "true", "yes", "on")

VALID_SCHEMES = frozenset({"http", "https", "socks5", "socks5h", "socks4", "socks4a"})

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

#: ``kind`` -> markers. Order matters: the SSL-EOF shape also contains the generic
#: eof marker, and a proxy error must not be read as a TLS verdict.
_ERROR_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ssl_eof", ("unexpected_eof", "unexpected eof",
                 "eof occurred in violation of protocol")),
    ("eof", ("remote end closed connection without response", "remotedisconnected",
             "connection closed", "connection aborted", "eof occurred")),
    ("reset", ("connection reset", "econnreset", "10054", "10053", "wsarecv")),
    ("timeout", ("timed out", "timeout", "10060")),
    ("dns", ("getaddrinfo failed", "nodename nor servname", "no address associated",
             "name or service not known", "temporary failure in name resolution",
             "name resolution", "errno -2", "errno -3", "11001")),
    ("ssl", ("ssl:", "sslerror", "certificate_verify_failed", "certificate verify failed",
             "wrong_version_number", "tlsv1", "handshake failure")),
    ("refused", ("connection refused", "econnrefused", "10061")),
    ("unreachable", ("no route to host", "network is unreachable", "errno 101", "10065")),
    ("proxy", ("tunnel connection failed", "cannot connect to proxy", "proxy error")),
    # A bug in our own call (wrong kwarg, None where a str belongs) is not an egress
    # problem: replaying it through a proxy would only reproduce it.
    ("local", ("typeerror:", "attributeerror:", "nameerror:", "keyerror:")),
)

#: ``kind`` -> the families a ``retry_on`` tuple is matched against.
_FAMILIES: dict[str, tuple[str, ...]] = {
    "ssl_eof": ("ssl", "eof", "eof_ssl"),
    "eof": ("eof",),
    "ssl": ("ssl",),
    "reset": ("reset", "eof"),
    "timeout": ("timeout",),
    "dns": ("dns", "timeout"),
    "refused": ("refused", "connect"),
    "unreachable": ("unreachable", "connect"),
    "proxy": ("proxy",),
    "local": ("local",),
    "http": ("http",),
    "": ("",),
}

#: Other modules' error-kind vocabularies folded into this one's (bypass_kernel's
#: ``tls_error``/``dns_fail``… and the probe's ``TLS_ERROR`` style names).
_KIND_ALIASES: dict[str, str] = {
    "tls_error": "ssl",
    "dns_fail": "dns",
    "connect_reset": "reset",
    "connect_refused": "refused",
    "proxy_error": "proxy",
    "egress_blocked": "http",
    "network_error": "unknown",
    "tls": "ssl",
    "ssl_error": "ssl",
    "eof_error": "eof",
    "connect_timeout": "timeout",
    "dns_error": "dns",
}

#: ``kind`` -> the token that shows up in a probe ``reason`` (DIRECT_SSL_EOF_PROXY_OK).
_TOKENS: dict[str, str] = {
    "ssl_eof": "SSL_EOF",
    "eof": "EOF",
    "ssl": "TLS",
    "reset": "RESET",
    "timeout": "TIMEOUT",
    "dns": "DNS",
    "refused": "CONNECT_REFUSED",
    "unreachable": "UNREACHABLE",
    "proxy": "PROXY_ERROR",
    "local": "LOCAL_ERROR",
    "http": "HTTP",
}

#: ``detect_proxy`` is a host property, not a per-request one: one TCP sweep per minute.
_DETECT_CACHE: dict[str, object] = {"at": 0.0, "value": None}
DETECT_CACHE_TTL = 60.0


# ---------------------------------------------------------------------------
# environment switch
# ---------------------------------------------------------------------------

def retry_disabled(environ: dict | None = None) -> bool:
    """True when the caller/CI turned the automatic proxy retry off."""
    env = os.environ if environ is None else environ
    for key in RETRY_ENV_KEYS:
        if str(env.get(key, "")).strip().lower() in _TRUTHY:
            return True
    return False


# ---------------------------------------------------------------------------
# proxy discovery
# ---------------------------------------------------------------------------

def is_valid_proxy(value: str | None) -> bool:
    """A usable proxy URL: supported scheme and a host. ``not-a-url`` is not one."""
    raw = str(value or "").strip()
    if not raw:
        return False
    try:
        parsed = urllib.parse.urlsplit(raw if "://" in raw else "http://" + raw)
    except ValueError:
        return False
    return parsed.scheme.lower() in VALID_SCHEMES and bool(parsed.hostname)


def normalize_proxy(value: str | None) -> str:
    """``127.0.0.1:7890`` -> ``http://127.0.0.1:7890``; invalid -> ``""``."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "http://" + raw
    return raw if is_valid_proxy(raw) else ""


def _parse_wininet_server(value: str) -> str:
    """Parse the ``ProxyServer`` registry value (``host:port`` or ``k=v;k=v``)."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if "=" not in raw:
        return normalize_proxy(raw)
    mapping: dict[str, str] = {}
    for part in raw.split(";"):
        if "=" not in part:
            continue
        proto, host = part.split("=", 1)
        proto, host = proto.strip().lower(), host.strip()
        if proto and host:
            mapping[proto] = host
    for proto in ("https", "http"):
        if mapping.get(proto):
            return normalize_proxy(mapping[proto])
    for proto in ("socks", "socks5"):
        if mapping.get(proto):
            return normalize_proxy("socks5://" + mapping[proto])
    return ""


def wininet_proxy() -> str:
    """The Windows system proxy, only when it is actually enabled.

    ``ProxyEnable=0`` with a stale ``ProxyServer`` value is the normal state of a host
    whose proxy client is installed but not routing — trusting it would send every
    request at a port nobody listens on.
    """
    if os.name != "nt":
        return ""
    try:
        import winreg
    except ImportError:
        return ""
    path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
            if not int(enabled or 0):
                return ""
            value, _ = winreg.QueryValueEx(key, "ProxyServer")
    except (OSError, ValueError, TypeError):
        return ""
    return _parse_wininet_server(str(value))


def port_open(host: str, port: int, timeout: float = PORT_CONNECT_TIMEOUT) -> bool:
    """One TCP connect. No payload is sent: this only answers "is something listening"."""
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def port_proxy(host: str = "127.0.0.1", ports: tuple[int, ...] | None = None,
               timeout: float = PORT_CONNECT_TIMEOUT) -> tuple[str, str]:
    """First listening local port from the known set -> ``(proxy_url, "port:7890")``."""
    for port in (DEFAULT_PORTS if ports is None else tuple(ports)):
        if port_open(host, port, timeout=timeout):
            return f"http://{host}:{int(port)}", f"port:{int(port)}"
    return "", "none"


def detect_proxy(explicit: str | None = None, *, ports: tuple[int, ...] | None = None,
                 use_env: bool = True, use_wininet: bool = True, use_ports: bool = True,
                 refresh: bool = False, cache_ttl: float = DETECT_CACHE_TTL) -> dict:
    """Find the egress proxy to fall back to. Returns ``{"proxy", "source"}``.

    ``source`` is one of ``explicit`` / ``env`` / ``wininet`` / ``port:7890`` / ``none``.
    The host part (env -> wininet -> ports) is cached for a minute: the answer is a
    property of the machine, and five TCP connects per request would be absurd.
    """
    found = normalize_proxy(explicit)
    if found:
        return {"proxy": found, "source": "explicit"}

    restricted = not (use_env and use_wininet and use_ports)
    if not restricted and not refresh:
        cached = _DETECT_CACHE.get("value")
        age = time.monotonic() - float(_DETECT_CACHE.get("at") or 0)
        if cached is not None and age < cache_ttl:
            return dict(cached)  # type: ignore[arg-type]

    value = {"proxy": "", "source": "none"}
    if use_env:
        for key in PROXY_ENV_KEYS:
            candidate = normalize_proxy(os.environ.get(key))
            if candidate:
                value = {"proxy": candidate, "source": "env"}
                break
    if not value["proxy"] and use_wininet:
        candidate = wininet_proxy()
        if candidate:
            value = {"proxy": candidate, "source": "wininet"}
    if not value["proxy"] and use_ports:
        candidate, source = port_proxy(ports=ports)
        if candidate:
            value = {"proxy": candidate, "source": source}

    if restricted:
        return value  # a narrowed search is not the host's cached answer
    _DETECT_CACHE.update(at=time.monotonic(), value=dict(value))
    return value


def reset_detect_cache() -> None:
    """Forget the cached discovery (tests, long-lived processes, proxy restarts)."""
    _DETECT_CACHE.update(at=0.0, value=None)


def proxy_label(proxy: str | None) -> str:
    """``http://127.0.0.1:7890`` -> ``proxy:7890`` (the label every receipt carries)."""
    raw = str(proxy or "").strip()
    if not raw:
        return "direct"
    try:
        parsed = urllib.parse.urlsplit(raw if "://" in raw else "http://" + raw)
    except ValueError:
        return "proxy"
    if parsed.port:
        return f"proxy:{parsed.port}"
    return f"proxy:{parsed.hostname or 'unknown'}"


# ---------------------------------------------------------------------------
# error classification
# ---------------------------------------------------------------------------

def classify_error(message: str | BaseException | None) -> str:
    """Map a transport error to a stable ``kind`` (``ssl_eof`` / ``dns`` / ...)."""
    if isinstance(message, BaseException):
        text = f"{type(message).__name__}: {message}"
        inner = getattr(message, "reason", None)
        if inner is not None and str(inner) not in text:
            text = f"{text} | {inner}"
    else:
        text = str(message or "")
    low = text.lower()
    if not low:
        return ""
    for kind, markers in _ERROR_MARKERS:
        for marker in markers:
            if marker in low:
                return kind
    return "unknown"


def error_families(kind: str) -> tuple[str, ...]:
    return _FAMILIES.get(kind or "", (kind or "",))


def normalize_kind(kind: str) -> str:
    """Fold another module's error-kind vocabulary into this one's (``tls_error``->``ssl``)."""
    return _KIND_ALIASES.get(kind or "", kind or "")


def should_retry(kind: str, retry_on: tuple[str, ...] | list[str] | None = None) -> bool:
    """Is this failure a reason to try the same URL on another exit?

    Transport-layer verdicts only (see :data:`DEFAULT_RETRY_ON`). An unclassified
    socket error is retried too: the proxy resolves the name and terminates the TLS
    handshake itself, so it is the cheapest way to learn what the URL says.
    """
    kind = normalize_kind(kind)
    wanted = tuple(DEFAULT_RETRY_ON if retry_on is None else retry_on)
    family = error_families(kind)
    if any(item in wanted for item in family):
        return True
    return not kind or kind == "unknown"


def direct_token(kind: str) -> str:
    """``ssl_eof`` -> ``SSL_EOF``; used in ``DIRECT_SSL_EOF_PROXY_OK`` style reasons."""
    return _TOKENS.get(kind or "", "UNKNOWN")


# ---------------------------------------------------------------------------
# one request, optionally re-run on another exit
# ---------------------------------------------------------------------------

def _opener(proxy: str | None):
    if not proxy:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy}))


def _decode(raw: bytes, content_type: str = "") -> str:
    import re

    match = re.search(r"charset=([\w\-]+)", content_type or "", re.I)
    candidates = [match.group(1)] if match else []
    candidates += ["utf-8", "gb18030", "latin-1"]
    for encoding in candidates:
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", "replace")


def fetch_once(url: str, *, headers: dict | None = None, timeout: float = 20.0,
               proxy: str | None = None, method: str = "GET", data: bytes | None = None,
               max_bytes: int = 4_000_000) -> dict:
    """One request. Never raises: a dead socket comes back as ``status=None`` + ``kind``."""
    started = time.monotonic()
    merged = {"User-Agent": _UA}
    if headers:
        merged.update({str(k): str(v) for k, v in headers.items() if v is not None})
    request = urllib.request.Request(url, data=data, headers=merged, method=method)
    try:
        with _opener(proxy).open(request, timeout=timeout) as response:
            body = response.read(max_bytes + 1)
            content_type = ""
            try:
                content_type = response.headers.get("Content-Type", "") or ""
            except (AttributeError, TypeError):
                content_type = ""
            return {"status": getattr(response, "status", None) or response.getcode(),
                    "raw": body[:max_bytes], "text": _decode(body[:max_bytes], content_type),
                    "error": "", "kind": "", "final_url": response.geturl(),
                    "truncated": len(body) > max_bytes,
                    "ms": int((time.monotonic() - started) * 1000)}
    except urllib.error.HTTPError as exc:
        body = b""
        try:
            body = exc.read(max_bytes) if exc.fp else b""
        except OSError:
            body = b""
        content_type = ""
        try:
            content_type = exc.headers.get("Content-Type", "") if exc.headers else ""
        except (AttributeError, TypeError):
            content_type = ""
        return {"status": exc.code, "raw": body, "text": _decode(body, content_type),
                "error": f"HTTP {exc.code}", "kind": "http", "final_url": url,
                "truncated": False, "ms": int((time.monotonic() - started) * 1000)}
    except (urllib.error.URLError, OSError, ValueError, RuntimeError) as exc:
        message = f"{type(exc).__name__}: {exc}"
        inner = getattr(exc, "reason", None)
        if inner is not None and str(inner) not in message:
            message = f"{message} | {inner}"
        message = message[:300]
        return {"status": None, "raw": b"", "text": "", "error": message,
                "kind": classify_error(message), "final_url": url, "truncated": False,
                "ms": int((time.monotonic() - started) * 1000)}


def _attempt_row(label: str, got: dict, *, source: str = "") -> dict:
    row = {"egress": label, "ok": bool(got.get("status") is not None
                                       and 200 <= int(got["status"]) < 300),
           "status": got.get("status"), "bytes": len(got.get("raw") or b""),
           "error": (got.get("error") or "")[:200], "kind": got.get("kind", ""),
           "ms": got.get("ms", 0)}
    if source:
        row["source"] = source
    return row


def open_with_egress(url: str, *, headers: dict | None = None, timeout: float = 20.0,
                     explicit_proxy: str | None = None,
                     retry_on: tuple[str, ...] | list[str] | None = None,
                     method: str = "GET", data: bytes | None = None,
                     max_bytes: int = 4_000_000, skip_direct: bool = False,
                     direct_error: str | None = None,
                     direct_status: int | None = None) -> dict:
    """GET ``url`` direct; on a *transport* failure retry the same URL on the proxy once.

    ``skip_direct`` lets a caller that already made the direct attempt hand its failure
    in (``direct_error`` / ``direct_status``) instead of paying for the request twice.

    Returned dict::

        {"ok", "status", "bytes", "text", "egress": "direct"|"proxy:7890",
         "direct_error": str|None, "direct_status": int|None,
         "proxy": str|None, "proxy_source": "explicit|env|wininet|port:7890|none",
         "retry_skipped": "", "kind", "direct_kind", "attempts": [...], "final_url"}

    ``retry_skipped`` names the reason no second exit was used — the honest answer when
    the peer already gave us an HTTP status (``direct_answered_http``), the switch is off
    (``disabled``), the failure is not retryable (``not_retryable:<kind>``) or nothing is
    listening anywhere (``no_proxy_found``).
    """
    attempts: list[dict] = []
    if skip_direct:
        direct = {"status": direct_status, "raw": b"", "text": "",
                  "error": direct_error or "direct_skipped",
                  "kind": classify_error(direct_error or ""), "final_url": url,
                  "truncated": False, "ms": 0}
    else:
        direct = fetch_once(url, headers=headers, timeout=timeout, proxy=None,
                            method=method, data=data, max_bytes=max_bytes)
    attempts.append(_attempt_row("direct", direct))

    status = direct.get("status")
    result: dict = {
        "ok": bool(status is not None and 200 <= int(status) < 300 and bool(direct.get("raw"))),
        "status": status,
        "bytes": len(direct.get("raw") or b""),
        "text": direct.get("text") or "",
        "egress": "direct",
        "direct_error": direct.get("error") or None,
        "direct_status": status,
        "proxy": None,
        "proxy_source": "none",
        "retry_skipped": "",
        "kind": direct.get("kind") or "",
        "direct_kind": direct.get("kind") or "",
        "attempts": attempts,
        "final_url": direct.get("final_url") or url,
        "truncated": bool(direct.get("truncated")),
        "schema": SCHEMA,
    }
    if status is not None:
        result["retry_skipped"] = "direct_answered_http"
        return result
    if retry_disabled():
        result["retry_skipped"] = "disabled"
        return result
    if not should_retry(result["direct_kind"], retry_on):
        result["retry_skipped"] = f"not_retryable:{result['direct_kind'] or 'unknown'}"
        return result

    found = detect_proxy(explicit_proxy)
    if not found["proxy"]:
        result["retry_skipped"] = "no_proxy_found"
        return result

    label = proxy_label(found["proxy"])
    result["proxy"] = found["proxy"]
    result["proxy_source"] = found["source"]
    proxied = fetch_once(url, headers=headers, timeout=timeout, proxy=found["proxy"],
                         method=method, data=data, max_bytes=max_bytes)
    attempts.append(_attempt_row(label, proxied, source=found["source"]))
    result["kind"] = proxied.get("kind") or ""
    if proxied.get("status") is None:
        result["retry_skipped"] = f"proxy_transport_failed:{proxied.get('kind') or 'unknown'}"
        return result
    result.update({
        "ok": bool(200 <= int(proxied["status"]) < 300 and bool(proxied.get("raw"))),
        "status": proxied["status"],
        "bytes": len(proxied.get("raw") or b""),
        "text": proxied.get("text") or "",
        "egress": label,
        "final_url": proxied.get("final_url") or url,
        "truncated": bool(proxied.get("truncated")),
    })
    return result


def describe(detected: dict | None = None) -> dict:
    """Small receipt about the egress policy in force (for a probe/doctor report)."""
    found = detected or detect_proxy()
    return {
        "schema": SCHEMA,
        "retry_enabled": not retry_disabled(),
        "proxy": found.get("proxy") or None,
        "proxy_source": found.get("source") or "none",
        "egress_label": proxy_label(found.get("proxy")),
        "env_keys": list(PROXY_ENV_KEYS),
        "known_ports": list(DEFAULT_PORTS),
        "retry_on": list(DEFAULT_RETRY_ON),
        "policy": "只有传输层失败（TLS/EOF/RESET/TIMEOUT/DNS）才换出口重试；"
                  "对端已给 HTTP 状态（403/429/503…）不换出口——那是平台判定，换 IP 不会变",
    }


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description="Egress proxy discovery / direct-vs-proxy check")
    parser.add_argument("--detect", action="store_true", help="print the discovery result")
    parser.add_argument("--url", default=None, help="open this URL direct, then via the proxy")
    parser.add_argument("--proxy", default=None, help="explicit proxy (overrides discovery)")
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args(argv)

    if args.url:
        got = open_with_egress(args.url, timeout=args.timeout, explicit_proxy=args.proxy)
        report = {k: got[k] for k in ("ok", "status", "egress", "direct_error", "direct_status",
                                      "proxy", "proxy_source", "retry_skipped", "kind",
                                      "direct_kind", "bytes", "attempts")}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if got["ok"] else 3
    print(json.dumps(describe(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
