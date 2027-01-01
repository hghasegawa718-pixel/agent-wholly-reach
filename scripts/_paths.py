"""Shared script locator: resolves research_*.py under the scripts tree.

Scripts live in subdirectories (engine/access/runtime/tools/adapters/...). Callers that used
to say `X / "scripts" / "research_y.py"` should call find_script(X / "scripts",
"research_y.py"); the rglob fallback finds the file wherever it moved.
"""
from pathlib import Path


def find_script(base, name):
    """

Return the path of `name` under `base`; falls back to a recursive search.

    `name` may carry a relative subpath ("scripts/research_x.py") for the direct lookup;
    the recursive fallback searches by basename only.
    """
    base = Path(base)
    direct = base / name
    if direct.is_file():
        return direct
    hits = list(base.rglob(Path(name).name))
    return hits[0] if hits else direct

