"""Smoke the core adapters for runtime symbol errors.

A static flag check cannot catch a NameError that only fires on one branch (the
empty_retries case). These five adapters back the channels this project actually relies
on, so they get executed once with placeholder input. Network failure is expected and
ignored; a Python-level exception is a defect.

The full-width sweep (173 adapters) lives in reverse-engineering/smoke_all_adapters.py;
this keeps the suite fast while still guarding the paths that matter.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from agent_wholly_reach.doctor import find_script

CRASH = re.compile(r"(NameError|AttributeError|ImportError|UnboundLocalError|"
                   r"SyntaxError|IndentationError|ZeroDivisionError)")
pytestmark = pytest.mark.external_live

CASES = [
    ("research_weibo_light.py", ["--post", "5352434046339577", "--pages", "1"]),
    ("research_x_following_public.py", ["--target", "sama", "--following-pages", "1"]),
    ("research_bilibili_comments.py", ["--url", "https://www.bilibili.com/video/BV1atse6EEfx",
                                       "--pages", "1"]),
    ("research_youtube_comments_api.py", ["--url", "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                                          "--pages", "1"]),
    ("research_wechat_channels_wxdl_api.py", ["--oid", "AYtAz05zXv", "--nid", "1357924680"]),
]


@pytest.mark.parametrize("script,args", CASES)
def test_adapter_does_not_raise_python_error(tmp_path, script, args):
    target = find_script(script)
    if target is None:
        pytest.skip(f"{script} not installed here")
    proc = subprocess.run([sys.executable, str(target), *args,
                           "--output-dir", str(tmp_path)],
                          capture_output=True, timeout=90)
    stderr = (proc.stderr or b"").decode("utf-8", "replace")
    hit = CRASH.search(stderr)
    assert not hit, (
        f"{script} raised {hit.group(1)}; a runtime symbol error makes the whole "
        f"channel unusable:\n" +
        "\n".join(l for l in stderr.splitlines() if hit.group(1) in l)[:600])
