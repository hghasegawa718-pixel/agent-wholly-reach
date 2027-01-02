"""Round 15 tests: get-many batch command."""
from pathlib import Path

import pytest


def test_get_many_wired():
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert "def _cmd_get_many" in src
    assert 'add_parser("get-many"' in src
    assert 'args.cmd == "get-many"' in src
    assert "awr-get-many-v1" in src


@pytest.mark.external_live
def test_get_many_isolates_failures():
    """Each URL is an independent envelope; one failure does not abort the batch."""
    import json
    import os
    import subprocess
    exe = Path.home() / ".codex/skills/agent-wholly-reach/.venv/Scripts/agent-wholly-reach.exe"
    if not exe.is_file():
        pytest.skip("agent-wholly-reach console script not installed")
    env = dict(os.environ); env["AWR_NO_CACHE"] = "1"
    p = subprocess.run([str(exe), "get-many", "https://en.wikipedia.org/wiki/Logic",
                        "https://zzz-nonexist-abc.invalid", "--max", "1"],
                       capture_output=True, timeout=180, env=env)
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["schema"] == "awr-get-many-v1"
    # Isolation, not live-network success: both rows present with a status,
    # regardless of whether the live URL succeeded this run.
    assert j["requested"] == 2 and len(j["results"]) == 2
    assert all(r.get("status") in ("ok", "empty", "error") for r in j["results"])


@pytest.mark.external_live
def test_get_many_brief_output():
    """--brief keeps only agent-decision fields per URL."""
    import json
    import os
    import subprocess
    exe = Path.home() / ".codex/skills/agent-wholly-reach/.venv/Scripts/agent-wholly-reach.exe"
    if not exe.is_file():
        pytest.skip("agent-wholly-reach console script not installed")
    env = dict(os.environ); env["AWR_NO_CACHE"] = "1"
    p = subprocess.run([str(exe), "get-many", "https://en.wikipedia.org/wiki/Logic",
                        "https://en.wikipedia.org/wiki/Reason", "--max", "1", "--brief"],
                       capture_output=True, timeout=240, env=env)
    j = json.loads(p.stdout.decode("utf-8"))
    keys = set(j["results"][0].keys())
    assert {"url", "status", "schema", "items"} <= keys
    assert "routes" not in keys and "note" not in keys


@pytest.mark.external_live
def test_get_many_malformed_url_isolated():
    """A malformed URL yields an error row but does not abort the batch."""
    import json, os, subprocess
    exe = Path.home() / ".codex/skills/agent-wholly-reach/.venv/Scripts/agent-wholly-reach.exe"
    if not exe.is_file():
        pytest.skip("agent-wholly-reach console script not installed")
    env = dict(os.environ); env["AWR_NO_CACHE"] = "1"
    p = subprocess.run([str(exe), "get-many", "not-a-url",
                        "https://en.wikipedia.org/wiki/Logic", "--max", "1", "--brief"],
                       capture_output=True, timeout=180, env=env)
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["requested"] == 2 and len(j["results"]) == 2
    assert j["results"][0]["status"] in ("error", "empty")
    assert j["results"][0]["url"] == "not-a-url"
    # second result may be ok/empty/error depending on live network; the point
    # is that it exists and the batch was not aborted by the malformed URL.
    assert len(j["results"]) == 2 and j["results"][1]["url"].startswith("http")


def test_get_many_has_jobs_option():
    """Concurrency is configurable and reported."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert 'add_argument("--jobs"' in src
    assert "ThreadPoolExecutor" in src
    assert '"jobs": jobs' in src


@pytest.mark.external_live
def test_get_many_meta_only():
    """--meta-only drops bodies, keeps per-URL status/count for least tokens."""
    import json, os, subprocess
    exe = Path.home() / ".codex/skills/agent-wholly-reach/.venv/Scripts/agent-wholly-reach.exe"
    if not exe.is_file():
        pytest.skip("agent-wholly-reach console script not installed")
    env = dict(os.environ); env["AWR_NO_CACHE"] = "1"
    p = subprocess.run([str(exe), "get-many", "https://en.wikipedia.org/wiki/Logic",
                        "--max", "1", "--meta-only"], capture_output=True, timeout=120, env=env)
    j = json.loads(p.stdout.decode("utf-8"))
    row = j["results"][0]
    assert "items" not in row and "status" in row and "result_count" in row
    assert row["url"] == "https://en.wikipedia.org/wiki/Logic"


@pytest.mark.external_live
def test_get_many_all_empty_is_boundary_not_error():
    """All URLs with no data => status=empty/exit=1, not a system error."""
    import json, os, subprocess
    exe = Path.home() / ".codex/skills/agent-wholly-reach/.venv/Scripts/agent-wholly-reach.exe"
    if not exe.is_file():
        pytest.skip("agent-wholly-reach console script not installed")
    env = dict(os.environ); env["AWR_NO_CACHE"] = "1"
    p = subprocess.run([str(exe), "get-many", "bad1.invalid", "bad2.invalid", "--meta-only"],
                       capture_output=True, timeout=120, env=env)
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["status"] == "empty" and p.returncode == 1
    assert j["succeeded"] == 0 and j["stop_reason"] == "NO_DATA"
