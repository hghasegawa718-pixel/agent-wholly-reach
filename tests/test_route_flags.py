"""Every route flag must exist on its adapter, or argparse exits and get() reports it
as a timeout.

This is the regression guard for the YouTube `--max-pages` bug (0 comments, surfaced as
TIMEOUT) and the three flags found by the sweep: kuaishou `--pages`, xhs_dom `--limit`,
smzdm `--pages`. Each of those silently disabled a whole route.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from agent_wholly_reach import channels, routes

SCRIPT_DIRS = [
    Path.home() / ".codex/skills/deep-research-loop/scripts",
    Path.home() / ".codex/skills/agent-wholly-reach/scripts",
    Path(__file__).resolve().parents[1] / "scripts",
]

_help_cache: dict[str, set[str] | None] = {}


def _flags(script: str) -> set[str] | None:
    if script in _help_cache:
        return _help_cache[script]
    path = next((candidate for d in SCRIPT_DIRS if d.is_dir()
                 for candidate in d.rglob(script)), None)
    if path is None:
        _help_cache[script] = None
        return None
    import sys
    proc = subprocess.run([sys.executable, str(path), "--help"],
                          capture_output=True, timeout=60)
    text = (proc.stdout or b"").decode("utf-8", "replace") + \
           (proc.stderr or b"").decode("utf-8", "replace")
    _help_cache[script] = set(re.findall(r"(--[a-z0-9][a-z0-9\-]*)", text))
    return _help_cache[script]


def _routes_with_flags():
    script_by_channel = {c.name: c.script for c in channels.CHANNELS}
    for platform, chain in routes.PLATFORM_ROUTES.items():
        for route in chain:
            declared = [n for n, _ in (route.extra or ())] + \
                       [n for n, _ in (route.deep_extra or ())]
            if declared:
                yield platform, route, script_by_channel.get(route.channel), declared


def test_every_declared_flag_exists_on_its_adapter():
    bad = []
    probed = 0
    for platform, route, script, declared in _routes_with_flags():
        if not script:
            bad.append(f"{platform}/{route.channel}: channel has no script")
            continue
        flags = _flags(script)
        if flags is None:
            pytest.skip(f"{script} not found in any script dir")
        probed += 1
        for name in declared:
            if name not in flags:
                bad.append(f"{platform}/{route.channel}: {name} not in {script}")
    assert probed >= 10, f"only probed {probed} routes; audit is not covering the table"
    assert not bad, "route flags missing on their adapter:\n" + "\n".join(bad)


def test_kuaishou_number_budget_is_not_wasteful():
    """The adapter allows --number 1..500; passing 3 leaves 99% of it unused, which
    looks exactly like a platform ceiling of 3 comments."""
    chain = routes.chain_for("kuaishou")
    route = next(r for r in chain if r.channel == "kuaishou_amagi")
    shallow = int(dict(route.extra)["--number"])
    deep = int(dict(route.deep_extra)["--number"])
    assert shallow >= 50, f"--number {shallow} wastes the 500-row budget"
    assert deep > shallow
    assert deep <= 500, "adapter rejects values above 500"


def test_weibo_page_budget_stays_below_quota_ceiling():
    """weibo_light deliberately stays under the per-hour request quota (300-500/IP),
    so its --pages must not be pushed to the 700 maximum by a future edit."""
    chain = routes.chain_for("weibo")
    route = chain[0]
    deep = int(dict(route.deep_extra)["--pages"])
    assert 200 <= deep <= 300, (
        f"deep --pages {deep} exceeds the ~250 pages/hour the server tolerates")

    """The four concrete offenders, pinned by name."""
    pinned = {
        "youtube": ("youtube_innertube", "--pages"),
        "kuaishou": ("kuaishou_amagi", "--number"),
        "xiaohongshu": ("xhs_dom", "--scroll-steps"),
        "smzdm": ("smzdm_comments", "--max-pages"),
    }
    for platform, (channel, flag) in pinned.items():
        chain = routes.chain_for(platform)
        match = next((r for r in chain if r.channel == channel), None)
        assert match is not None, f"{channel} missing from {platform} chain"
        declared = {n for n, _ in (match.extra or ())}
        assert flag in declared, f"{channel} must declare {flag}"


def test_x_expansion_supports_resume():
    """Expansion hits http_429 on a large share of profiles. Without resume, a retry
    re-fetches the same head of the list and loses the earlier successes.

    Verified live: pass 1 captured 63 profiles, pass 2 with --resume-expansions added 25
    more with zero overlap (cumulative 88 distinct accounts).
    """
    from agent_wholly_reach.doctor import find_script

    found = find_script("research_x_following_public.py")
    text = found.read_text(encoding="utf-8") if found and found.is_file() else ""
    assert text, "x_following adapter not found"
    assert '"--resume-expansions"' in text, "resume flag missing"
    assert "done.add(" in text, "already-captured profiles must be collected"
    assert "in done:" in text, "the loop must skip them"


def test_x_following_reports_why_it_stopped():
    """A 22-page run and a throttled 1-page run must be distinguishable.

    Observed in one session: 1,034 accounts / 22 pages, then 70 / 1 page, then 0 with a
    URLError. All three used to report status=ok.
    """
    from agent_wholly_reach.doctor import find_script

    found = find_script("research_x_following_public.py")
    text = found.read_text(encoding="utf-8") if found and found.is_file() else ""
    assert text, "x_following adapter not found"
    for state in ("COMPLETE", "MAX_PAGES", "THROTTLED", "BLOCKED"):
        assert f"'{state}'" in text, f"stop_reason {state} missing"
    assert '"stop_reason"' in text, "receipt must carry stop_reason"
    assert '"following_pages_requested"' in text, "receipt must show the requested page budget"
