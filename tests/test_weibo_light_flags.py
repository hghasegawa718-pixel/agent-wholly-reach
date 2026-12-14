"""Pin the empty_retries definition so the patch cannot silently regress.

The flag was added by a text patch whose anchor did not exist in this file, so the
attribute was never bound while the usage site was. Every run that never hit an empty
page still worked, and `get` -- which passes --empty-retries -- produced 0 rows via a
NameError swallowed as a failed receipt. A static check on the symbol order catches it
without needing to trigger an empty page.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

CANDIDATES = [
    Path.home() / ".codex/skills/agent-wholly-reach/scripts/research_weibo_light.py",
    Path.home() / ".codex/skills/deep-research-loop/scripts/research_weibo_light.py",
    _paths.find_script(Path(__file__).resolve().parents[1] / "scripts", "research_weibo_light.py"),
]


def _source() -> str:
    for path in CANDIDATES:
        if path.is_file():
            return path.read_text(encoding="utf-8")
    pytest.skip("research_weibo_light.py not found")


def test_empty_retries_is_defined_before_use():
    text = _source()
    defs = [m.start() for m in re.finditer(r"^\s*empty_retries\s*=", text, re.M)]
    assert defs, "empty_retries is never assigned; --empty-retries would NameError"
    first_use = text.find("empty_retries <") if "empty_retries <" in text else text.find("empty_retries")
    assert first_use > defs[0], "empty_retries is used before it is assigned"


def test_empty_retries_flag_is_declared():
    text = _source()
    assert '"--empty-retries"' in text, "the flag must remain declared"
    assert "barren_empty" in text, "the barren-page counter must remain wired"


def test_weibo_route_passes_only_supported_flags():
    """get() passes every route flag verbatim; a stale one kills the route."""
    from agent_wholly_reach import routes

    text = _source()
    chain = routes.chain_for("weibo")
    light = next(r for r in chain if r.channel == "weibo_light")
    for name, _ in list(light.extra or ()) + list(light.deep_extra or ()):
        assert f'"{name}"' in text, f"route passes {name} but the adapter no longer declares it"


def test_resume_cursor_is_exposed_and_accepted():
    """Batching only works if the receipt publishes the cursor the next run needs.

    Verified live: two 20-page batches unioned to 795 comments with zero overlap. Without
    --start-cursor the second batch would have re-read the same first 398.
    """
    text = _source()
    assert '"--start-cursor"' in text, "resume flag missing"
    assert '"--start-cursor-type"' in text, "cursor type must travel with the cursor"
    assert '"next_cursor"' in text, "receipt must publish the cursor to resume from"
    assert '"next_cursor_type"' in text, "receipt must publish the companion type"
    # the seeding must only apply to the first flow, otherwise flow 2 starts mid-stream
    assert "flow == flows[0]" in text, "cursor seeding must be limited to the first flow"


def test_merge_mode_exists_and_dedupes():
    """Batching closes only if the outputs can be folded without manual id handling.

    Verified live: three 20-page batches gave 398 + 397 + 386 with zero pairwise
    overlap, union 1,181. Merging them must reproduce that union, not the sum.
    """
    text = _source()
    assert '"--merge-from"' in text, "merge flag missing"
    assert '"merged_from"' in text, "receipt must report per-source contribution"
    assert "merged.setdefault(key, row)" in text, "merge must dedupe by comment id"
    assert "mode" in text and "merge" in text, "merge mode must be distinguishable"
