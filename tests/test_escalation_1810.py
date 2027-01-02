"""Round 1810: `awr get` climbs the escalation ladder instead of handing back a chain.

Everything here is local: a fake platform on 127.0.0.1 serves the home page (with
an anonymous visitor cookie), a walled note, and a note that only opens with the
operator's own session.  The adapter chain is monkeypatched to bottom out on
``LOGIN_REQUIRED``; the browser profile read is monkeypatched to a fake jar, so no
real browser profile is ever touched and no external host is contacted.

Covered:
1. L0 LOGIN_REQUIRED -> L1 anonymous visitor cookie is enough  (won_at=anon_cookie,
   access_mode=anonymous: the visitor cookie is still anonymous coverage);
2. L1 fails -> L2 own browser session wins (access_mode=authorized_session,
   cookie_names_only present and cookie VALUES absent);
3. every rung fails -> `next` hands over an executable `awr auth set` command and
   access_mode stays anonymous;
4. UNREACHABLE_DNS -> no L1/L2, `next` suggests a different egress;
5. --no-escalate / --max-escalation 0 do no cookie work at all.
"""
from __future__ import annotations

import json
import socket
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent_wholly_reach import cli, escalation

# Distinctive strings: any leak of a cookie VALUE into the envelope is a failure.
ANON_VALUE = "ANON-VISITOR-1810"
SECRET = "SECRET-SESSION-VALUE-1810"
SUBP_SECRET = "SECRET-SUBP-VALUE-1810"

PROSE = ("这一段用来验证升级阶梯的正文内容。平台在匿名状态下要求会话，"
         "带上看客 cookie 之后就能读到完整段落，正文长度足够通过可读性判定。")
GOOD_BODY = ("<html><body><article>"
             + "".join(f"<p>{PROSE}</p>" for _ in range(5))
             + "</article></body></html>")
LOGIN_BODY = "<html><body><div class='tip'>请登录后查看</div></body></html>"


class _FakePlatform:
    """A tiny HTTP platform: cookie-setting home + walled notes."""

    def __init__(self) -> None:
        self.hits: list[str] = []
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _handler(self):
        platform = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):  # keep pytest output clean
                return

            def _send(self, status: int, body: str, cookies=()) -> None:
                payload = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                for cookie in cookies:
                    self.send_header("Set-Cookie", cookie)
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):  # noqa: N802 - http.server API
                path = self.path.split("?")[0]
                platform.hits.append(path)
                cookie = self.headers.get("Cookie", "")
                if path == "/":
                    return self._send(200, "<html><body>home</body></html>",
                                      (f"visitor={ANON_VALUE}; Path=/",
                                       "visitorId=VID-1810; Path=/"))
                if path == "/note/ok":
                    body = GOOD_BODY if f"visitor={ANON_VALUE}" in cookie else LOGIN_BODY
                    return self._send(200, body)
                if path == "/note/browser":
                    body = GOOD_BODY if f"SUB={SECRET}" in cookie else LOGIN_BODY
                    return self._send(200, body)
                if path == "/note/dead":
                    return self._send(200, LOGIN_BODY)
                return self._send(404, "<html><body>no</body></html>")

        return Handler


@pytest.fixture
def fake():
    platform = _FakePlatform()
    try:
        yield platform
    finally:
        platform.close()


@dataclass
class _FakeRoute:
    """The one anonymous route `_do_get` will run (its script is mocked)."""

    channel: str = "fake_route"
    note: str = "fake route for the ladder test"
    extra: tuple = ()
    deep_extra: tuple = ()

    def build(self, url: str) -> list:
        return ["--url", url]


@pytest.fixture
def wired(monkeypatch):
    """Point `_do_get` at a fake platform whose only route walls at LOGIN_REQUIRED."""
    monkeypatch.delenv("AWR_NO_ESCALATE", raising=False)
    monkeypatch.delenv("AWR_ESCALATE_BROWSER", raising=False)
    monkeypatch.setattr(cli.read, "resolve", lambda url: ("fake_route", ""))
    monkeypatch.setattr(cli, "platform_for", lambda name: "fakeplatform")
    monkeypatch.setattr(cli.routes, "chain_for", lambda platform: [_FakeRoute()])
    monkeypatch.setattr(cli, "_channel_or_script", lambda token: ("fake.py", "fake"))
    monkeypatch.setattr(cli, "_supports", lambda script, flag: False)
    monkeypatch.setattr(cli, "assess_script", lambda *a, **k: {
        "status": "READY", "reason": "test fixture", "missing": [], "evidence": []})

    def _run_script(script, argv, **kwargs):
        return {"ok": False, "script": script,
                "result": {"ok": False, "stop_reason": "LOGIN_REQUIRED",
                           "error": {"code": "LOGIN_REQUIRED"}}}

    monkeypatch.setattr(cli, "_run_script", _run_script)
    return True


def _get(capsys, url, *extra):
    code = cli.main(["get", url, "--no-bypass", "--no-cache", *extra])
    payload = json.loads(capsys.readouterr().out)
    return code, payload


def _attempts(block, level):
    return [row for row in block["attempts"] if row["level"] == level]


def test_l1_anonymous_cookie_turns_the_wall_into_a_read(fake, wired, capsys):
    """L0 LOGIN_REQUIRED -> L1 visitor cookie -> readable body, still anonymous."""
    code, env = _get(capsys, fake.url("/note/ok"))

    assert code == 0 and env["status"] == "ok", env.get("stop_reason")
    block = env["escalation"]
    assert block["enabled"] is True and block["max_level"] == 2
    assert block["won_at"] == "anon_cookie"
    assert block["levels_tried"] == ["anonymous", "anon_cookie"]
    # L1 is anonymous coverage: the cookie is the one every visitor gets.
    assert env["access_mode"] == "anonymous"
    assert env["counts_as_anonymous"] is True
    assert env["login_free"] is True
    assert env["stop_reason"] is None

    first = _attempts(block, "anonymous")[0]
    assert first["ok"] is False and first["reason"] == "LOGIN_REQUIRED"
    won = _attempts(block, "anon_cookie")[0]
    assert won["ok"] is True
    assert "visitor" in won["cookie_names_only"]
    assert won["sources_used"] and any(s.startswith("home:") for s in won["sources_used"])
    assert won["http_status"] == 200 and won["chars"] > 200

    # The body actually became readable, and the home page really was visited.
    assert env["documents"], env
    assert env["documents"][0]["chars"] > 200
    assert env["documents"][0]["via"] == "escalation:anon_cookie"
    assert "/" in fake.hits

    # No cookie VALUE may ever reach the envelope.
    blob = json.dumps(env, ensure_ascii=False)
    assert ANON_VALUE not in blob and SECRET not in blob


def test_l2_own_browser_session_wins_and_is_not_anonymous(fake, wired, monkeypatch, capsys):
    """L1 cannot pass the wall; L2 replays with the operator's own session."""

    def _harvest(platform, domains, *, timeout=8.0):
        return {"ok": True,
                "rows": [{"domain": ".weibo.com", "name": "SUB", "value": SECRET},
                         {"domain": ".weibo.com", "name": "SUBP", "value": SUBP_SECRET}],
                "sources": ["daily_browser:chrome/Default"], "reason": "", "errors": []}

    monkeypatch.setattr(escalation, "_harvest_browser", _harvest)

    code, env = _get(capsys, fake.url("/note/browser"))
    assert code == 0 and env["status"] == "ok"
    block = env["escalation"]
    assert block["won_at"] == "browser_profile"
    assert block["levels_tried"] == ["anonymous", "anon_cookie", "browser_profile"]
    # L2 uses the user's own logged-in session: authorized, never anonymous coverage.
    assert env["access_mode"] == "authorized_session"
    assert env["counts_as_anonymous"] is False
    assert env["login_free"] is False

    assert _attempts(block, "anon_cookie")[0]["ok"] is False
    won = _attempts(block, "browser_profile")[0]
    assert won["ok"] is True
    assert won["cookie_names_only"] == ["SUB", "SUBP"]
    assert any("daily_browser:chrome/Default" in src for src in won["sources_used"])

    blob = json.dumps(env, ensure_ascii=False)
    assert SECRET not in blob and SUBP_SECRET not in blob and ANON_VALUE not in blob
    assert env["documents"] and env["documents"][0]["chars"] > 200


def test_all_rungs_fail_hand_over_the_authorized_command(fake, wired, monkeypatch, capsys):
    """Nothing wins -> `next` is an executable `awr auth set` command, mode stays anonymous."""
    monkeypatch.setattr(escalation, "_harvest_browser",
                        lambda *a, **k: {"ok": False, "rows": [], "sources": [],
                                         "reason": "no_matching_cookie", "errors": []})

    code, env = _get(capsys, fake.url("/note/dead"))
    block = env["escalation"]
    assert block["won_at"] is None
    assert block["levels_tried"] == ["anonymous", "anon_cookie", "browser_profile"]
    assert env["access_mode"] == "anonymous"
    assert env["counts_as_anonymous"] is True
    assert env["stop_reason"] == "LOGIN_REQUIRED"
    assert env["status"] == "empty" and code == 1

    nxt = block["next"]
    assert nxt["level"] == "authorized"
    assert nxt["how"].startswith("awr auth set ") and "--cookie" in nxt["how"]
    assert "--max-escalation 3" in nxt["then"]
    assert nxt["needs"] == "user_credential"


def test_unreachable_dns_skips_the_cookie_rungs(fake, wired, monkeypatch, capsys):
    """A transport failure is not a wall: no L1/L2, and the advice is about egress."""
    def _no_dns(host, port):
        raise socket.gaierror("name or service not known")

    monkeypatch.setattr(escalation, "_dns_resolve", _no_dns)

    code, env = _get(capsys, fake.url("/note/ok"))
    block = env["escalation"]
    assert block["levels_tried"] == ["anonymous"]
    assert block["won_at"] is None
    assert block["reachable"]["stop_reason"] == "UNREACHABLE_DNS"
    assert block["reachable"]["ok"] is False
    assert block["next"]["level"] == "egress"
    assert "proxy" in block["next"]["how"]
    assert "UNREACHABLE_DNS" in block["next"]["reason"]
    # No cookie work happened: the home page was never fetched.
    assert "/" not in fake.hits
    assert env["stop_reason"] == "LOGIN_REQUIRED"


def test_no_escalate_and_zero_ceiling_do_no_cookie_work(fake, wired, capsys):
    """--no-escalate and --max-escalation 0 both refuse to touch cookies."""
    code, env = _get(capsys, fake.url("/note/ok"), "--no-escalate")
    block = env["escalation"]
    assert block["enabled"] is False
    assert block["levels_tried"] == [] and block["attempts"] == []
    assert block["next"] is None
    assert env["access_mode"] == "anonymous"
    assert fake.hits == []

    code, env0 = _get(capsys, fake.url("/note/ok"), "--max-escalation", "0")
    block0 = env0["escalation"]
    assert block0["enabled"] is True and block0["max_level"] == 0
    assert block0["levels_tried"] == ["anonymous"]
    assert block0["won_at"] is None
    assert block0["next"]["level"] == "authorized"
    assert fake.hits == []


def test_get_many_carries_the_batch_escalation_accounting(fake, wired, monkeypatch, capsys):
    """Each URL keeps its own rung trace; the batch block aggregates them."""
    monkeypatch.setattr(
        cli.bypass_kernel, "fetch_with_bypass",
        lambda *a, **k: {"ok": False, "via": "", "wall": None, "stop_reason": "LOGIN_REQUIRED",
                         "chars": 0, "levels_tried": 0, "attempts": [], "egress_attempts": [],
                         "url_variants": [], "reachability": {}})

    code = cli.main(["get-many", fake.url("/note/ok")])
    env = json.loads(capsys.readouterr().out)
    assert env["schema"] == "awr-get-many-v1"
    row = env["results"][0]
    assert row["escalation"]["won_at"] == "anon_cookie"
    assert row["access_mode"] == "anonymous"
    assert env["escalation"]["won_by_level"] == {"anon_cookie": 1}
    assert env["escalation"]["authorized_reads"] == 0
    assert env["escalation"]["counts_as_anonymous"] is True


def test_cookie_names_only_never_carries_values():
    """The sanitizer is the single gate between a cookie and the envelope."""
    assert escalation.cookie_names(f"SUB={SECRET}; SUBP={SUBP_SECRET}") == ["SUB", "SUBP"]
    row = escalation._attempt("browser_profile", True, cookie_names_only=f"SUB={SECRET}")
    assert row["cookie_names_only"] == ["SUB"]
    assert SECRET not in json.dumps(row)


def test_a_non_wall_stop_reason_does_not_escalate():
    """NOT_FOUND has no peer wall to climb: the ladder stays untouched."""
    out = escalation.escalate("http://127.0.0.1:9/x", "fakeplatform", stop_reason="NOT_FOUND")
    block = out["escalation"]
    assert block["levels_tried"] == [] and block["won_at"] is None and block["attempts"] == []
    assert out["documents"] == [] and out["items"] == []
