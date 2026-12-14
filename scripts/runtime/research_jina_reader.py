"""Public Jina Reader transport with the official China mirror first.

Jina's public issue documents DNS pollution of jina.ai in mainland China and
recommends r.jinaai.cn for Reader and s.jinaai.cn for Search. Both endpoints
are publicly documented as having the same Reader API. This adapter makes one
attempt per endpoint, falls back only on transport-level failures, and records
the endpoint and error class in every receipt. It never sends credentials,
cookies, tokens or browser-profile state, and never retries the same endpoint.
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


import socket
import ssl
import urllib.error
import urllib.request
from typing import Any, Callable

PRIMARY_READER = "https://r.jinaai.cn/"
FALLBACK_READERS = ("https://r.jina.ai/",)
READER_ENDPOINTS = (PRIMARY_READER,) + FALLBACK_READERS
READER = PRIMARY_READER


def build_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def transport_error_class(exc: BaseException) -> str | None:
    """Return a static error class only when an endpoint failover is allowed."""
    if isinstance(exc, urllib.error.HTTPError):
        return None
    reasons = ()
    if isinstance(exc, urllib.error.URLError):
        reasons = (exc.reason,)
    elif isinstance(exc, (TimeoutError, ConnectionError, socket.timeout, ssl.SSLError)):
        reasons = (exc,)
    for reason in reasons:
        if isinstance(reason, (TimeoutError, ConnectionError, socket.timeout, ssl.SSLError)):
            return type(reason).__name__
        if isinstance(reason, OSError):
            return type(reason).__name__
    return None


def fetch_reader(url: str, proxy: str | None, timeout: int, *,
                 opener_factory: Callable[[str | None], Any] | None = None,
                 max_bytes: int = 4_000_000) -> dict[str, Any]:
    """Fetch one public URL through one or two official Jina Reader endpoints."""
    attempts: list[dict[str, Any]] = []
    opener = (opener_factory or build_opener)(proxy)
    for endpoint in READER_ENDPOINTS:
        request = urllib.request.Request(endpoint + url, headers={
            "User-Agent": "Mozilla/5.0", "Accept": "text/plain",
        })
        try:
            with opener.open(request, timeout=timeout) as response:
                try:
                    raw = response.read(max_bytes + 1)
                except TypeError:
                    raw = response.read()
                truncated = len(raw) > max_bytes
                attempts.append({
                    "reader": endpoint, "status": "ok",
                    "http_status": getattr(response, "status", None),
                })
                return {
                    "status": "ok",
                    "http_status": getattr(response, "status", None),
                    "final_url": response.geturl(),
                    "raw": raw[:max_bytes],
                    "text": raw[:max_bytes].decode("utf-8", "replace"),
                    "bytes": min(len(raw), max_bytes),
                    "error": None,
                    "reader": endpoint,
                    "reader_attempts": attempts,
                    "endpoint_failover_attempts": len(attempts) - 1,
                    "truncated": truncated,
                }
        except Exception as exc:
            http_status = getattr(exc, "code", None)
            failover = transport_error_class(exc)
            attempts.append({
                "reader": endpoint, "status": "failed",
                "error": type(exc).__name__, "http_status": http_status,
                "endpoint_failover": failover is not None,
            })
            if failover is None:
                break
    return {
        "status": "failed", "http_status": attempts[-1]["http_status"] if attempts else None,
        "final_url": None,
        "raw": b"", "text": "", "bytes": 0,
        "error": attempts[-1]["error"] if attempts else "fetch_not_attempted",
        "reader": None, "reader_attempts": attempts,
        "endpoint_failover_attempts": len(attempts) - 1,
        "truncated": False,
    }
