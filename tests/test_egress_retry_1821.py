"""AWR twin of the direct-failure -> proxy retry contract (#1821).

Same measured fact as the DRL suite: a TLS EOF on the direct attempt is this host's exit
talking, not a platform verdict — but an HTTP answer (403/429/503) must never be retried
on another exit. Everything here is monkeypatched: no socket, no proxy, no network.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import agent_wholly_reach.bypass_kernel as bk  # noqa: E402
import agent_wholly_reach.egress as eg  # noqa: E402
import agent_wholly_reach.proxy as proxy_mod  # noqa: E402

ARTICLE = ("<html><body><article>" + "这是一篇关于匿名抓取边界的真实技术文章正文。" * 12
           + "</article></body></html>")
WALL = "<html><body><p>系统正在进行安全检测，请稍候</p></body></html>"
TARGET = "https://rsshub.ktachibana.party/instagram/user/cristiano"
SSL_EOF = ("URLError: <urlopen error [SSL: UNEXPECTED_EOF_WHILE_READING] "
           "EOF occurred in violation of protocol (_ssl.c:1006)>")


@pytest.fixture(autouse=True)
def _egress_enabled(monkeypatch):
    """Re-enable the retry this module tests; conftest disables it for the rest."""
    monkeypatch.delenv("AWR_NO_EGRESS_RETRY", raising=False)
    monkeypatch.delenv("DRL_NO_EGRESS_RETRY", raising=False)
    eg.reset_detect_cache()
    # No configured/system proxy: the discovery must be the thing that finds one.
    monkeypatch.setattr(proxy_mod, "system_proxy", lambda: "")
    monkeypatch.setattr(proxy_mod, "_read", lambda: {"proxies": []})
    yield
    eg.reset_detect_cache()


def _fake_http(monkeypatch, rule):
    """rule(url, proxy) -> result dict. Records every call."""
    calls: list[dict] = []

    def fake(url, *, timeout=20.0, headers=None, proxy=None, max_bytes=4_000_000):
        calls.append({"url": url, "proxy": proxy})
        return rule(url, proxy)

    monkeypatch.setattr(bk, "_http_get", fake)
    return calls


def _ok(status=200, body=ARTICLE):
    return {"ok": 200 <= status < 300, "status": status, "body": body,
            "content_type": "text/html; charset=utf-8", "final_url": TARGET,
            "error": "" if status == 200 else f"HTTP {status}", "error_kind": "",
            "bytes": len(body), "ms": 5, "proxy": False}


def _dead(message=SSL_EOF, kind="tls_error"):
    return {"ok": False, "status": None, "body": "", "content_type": "", "final_url": TARGET,
            "error": message, "error_kind": kind, "bytes": 0, "ms": 5, "proxy": False}


# ------------------------------------------------------------------ discovery

def test_detection_order_explicit_env_wininet_ports_none(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:7891")
    monkeypatch.setattr(eg, "wininet_proxy", lambda: "http://127.0.0.1:10809")
    monkeypatch.setattr(eg, "port_open", lambda *a, **k: True)

    assert eg.detect_proxy("127.0.0.1:9999") == {"proxy": "http://127.0.0.1:9999",
                                                  "source": "explicit"}
    assert eg.detect_proxy()["source"] == "env"

    monkeypatch.delenv("HTTPS_PROXY")
    eg.reset_detect_cache()
    assert eg.detect_proxy()["source"] == "wininet"

    monkeypatch.setattr(eg, "wininet_proxy", lambda: "")
    eg.reset_detect_cache()
    assert eg.detect_proxy() == {"proxy": "http://127.0.0.1:7890", "source": "port:7890"}

    monkeypatch.setattr(eg, "port_open", lambda *a, **k: False)
    eg.reset_detect_cache()
    assert eg.detect_proxy() == {"proxy": "", "source": "none"}


def test_port_probe_uses_the_documented_order(monkeypatch):
    probed = []

    def fake_open(host, port, timeout=0.3):
        probed.append(port)
        return port == 8080

    monkeypatch.setattr(eg, "port_open", fake_open)
    assert eg.port_proxy() == ("http://127.0.0.1:8080", "port:8080")
    assert probed == [7890, 7891, 10809, 8080]


def test_awr_switch_disables_the_retry(monkeypatch):
    monkeypatch.setenv("AWR_NO_EGRESS_RETRY", "1")
    assert eg.retry_disabled() is True
    monkeypatch.delenv("AWR_NO_EGRESS_RETRY")
    monkeypatch.setenv("DRL_NO_EGRESS_RETRY", "true")
    assert eg.retry_disabled() is True


# ------------------------------------------------------- fetch_with_bypass L1

def test_l1_direct_ssl_eof_retries_on_the_proxy(monkeypatch):
    monkeypatch.setattr(eg, "port_open", lambda *a, **k: True)
    calls = _fake_http(monkeypatch, lambda url, proxy: _ok() if proxy else _dead())

    result = bk.fetch_with_bypass(TARGET, max_levels=1, timeout=5)

    assert result["ok"] is True
    assert result["status"] == 200
    assert result["egress_used"] == "proxy:7890"
    assert "UNEXPECTED_EOF" in (result["direct_error"] or "")
    assert [row["egress"] for row in result["egress_attempts"]] == ["direct", "proxy:7890"]
    assert result["egress_attempts"][1]["source"] in ("port:7890", "wininet", "env", "explicit")
    assert calls[0]["proxy"] is None
    assert calls[1]["proxy"] == "http://127.0.0.1:7890"


def test_l1_records_both_attempts_when_the_proxy_fails_too(monkeypatch):
    monkeypatch.setattr(eg, "port_open", lambda *a, **k: True)

    def rule(url, proxy):
        return _dead(SSL_EOF, "tls_error") if proxy is None else \
            _dead("TimeoutError: The read operation timed out", "timeout")

    _fake_http(monkeypatch, rule)

    result = bk.fetch_with_bypass(TARGET, max_levels=1, timeout=5, hosts=False)

    assert result["ok"] is False
    assert result["egress_used"] == "direct"
    assert [row["egress"] for row in result["egress_attempts"]] == ["direct", "proxy:7890"]
    assert result["both_egress_failed"] is True
    assert result["stop_reason"] == "UNREACHABLE_TLS"


def test_l1_does_not_retry_an_http_wall(monkeypatch):
    monkeypatch.setattr(eg, "port_open", lambda *a, **k: pytest.fail("a 429 must not re-egress"))
    calls = _fake_http(monkeypatch, lambda url, proxy: _ok(429, WALL))

    result = bk.fetch_with_bypass(TARGET, max_levels=1, timeout=5, hosts=False)

    assert result["ok"] is False
    assert result["stop_reason"] == "WALL_SECURITY_CHECK"
    assert len(result["egress_attempts"]) == 1
    assert len(calls) == 1
    assert result["egress_used"] == "direct"


def test_l1_explicit_proxy_is_not_overridden(monkeypatch):
    monkeypatch.setattr(eg, "port_open", lambda *a, **k: pytest.fail("explicit pin must not discover"))
    calls = _fake_http(monkeypatch, lambda url, proxy: _dead() if proxy else _ok())

    result = bk.fetch_with_bypass(TARGET, max_levels=1, timeout=5, hosts=False,
                                  proxy="http://127.0.0.1:9999")

    assert [row["proxy"] for row in calls] == ["http://127.0.0.1:9999"]
    assert result["egress_used"] == "proxy:9999"
    assert "egress_proxy" not in result


def test_l1_retry_switch_off(monkeypatch):
    monkeypatch.setattr(eg, "port_open", lambda *a, **k: pytest.fail("switch off must not discover"))
    calls = _fake_http(monkeypatch, lambda url, proxy: _dead())
    monkeypatch.setenv("AWR_NO_EGRESS_RETRY", "1")

    result = bk.fetch_with_bypass(TARGET, max_levels=1, timeout=5, hosts=False)

    assert calls and all(row["proxy"] is None for row in calls)
    assert [row["egress"] for row in result["egress_attempts"]] == ["direct"]
    assert result["stop_reason"] == "UNREACHABLE_TLS"


# ------------------------------------------------------------- egress module

def test_error_classification_and_retry_policy():
    assert eg.classify_error(SSL_EOF) == "ssl_eof"
    assert eg.classify_error("ConnectionResetError: [WinError 10054]") == "reset"
    assert eg.classify_error("URLError: [Errno 11001] getaddrinfo failed") == "dns"
    assert eg.should_retry("ssl_eof") is True
    assert eg.should_retry("http") is False
    assert eg.should_retry("refused") is False
    assert eg.direct_token("ssl_eof") == "SSL_EOF"
    assert eg.proxy_label("http://127.0.0.1:7890") == "proxy:7890"
    assert eg.proxy_label(None) == "direct"


def test_open_with_egress_surfaces_the_proxy_status(monkeypatch):
    class _Resp:
        status = 429
        headers = {"Content-Type": "text/html"}

        def read(self, _n=None):
            return WALL.encode("utf-8")

        def geturl(self):
            return TARGET

        def getcode(self):
            return 429

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class _Opener:
        def __init__(self, proxy):
            self.proxy = proxy

        def open(self, request, timeout=None, **_k):
            if self.proxy is None:
                raise OSError("SSL: UNEXPECTED_EOF_WHILE_READING: EOF occurred")
            return _Resp()

    monkeypatch.setattr(eg, "_opener", lambda proxy=None: _Opener(proxy))
    monkeypatch.setattr(eg, "port_open", lambda *a, **k: True)
    monkeypatch.setattr(eg, "wininet_proxy", lambda: "")

    got = eg.open_with_egress(TARGET, timeout=5)

    assert got["status"] == 429
    assert got["egress"] == "proxy:7890"
    assert got["direct_status"] is None
    assert "UNEXPECTED_EOF" in got["direct_error"]
    assert [row["egress"] for row in got["attempts"]] == ["direct", "proxy:7890"]
    assert got["ok"] is False
