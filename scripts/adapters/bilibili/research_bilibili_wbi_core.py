"""Single source of truth for Bilibili WBI signing.

Consolidated 2026-12-12: bilibili_comments, bilibili_wbi_comments and
bilibili_wbi_typed_comments each carried a private copy of the mixin table and the signer.
This module is the one implementation; the three adapters import from it.

The nav endpoint returns wbi_img (img_url/sub_url, shortened from 32 to 24 hex chars in
2026-12), the mixin key is the reordered concatenation, and every signed request gets
wts + w_rid (md5 of the urlencoded params + mixin key).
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


import hashlib
import json
import time
from urllib.parse import urlencode

MIXIN_KEY_TABLE = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43,
    5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16,
    24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59,
    6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]


def wbi_mixin_key(nav):
    try:
        images = (nav or {}).get("data", {}).get("wbi_img", {})
        img = images["img_url"].rsplit("/", 1)[-1].split(".", 1)[0]
        sub = images["sub_url"].rsplit("/", 1)[-1].split(".", 1)[0]
        # bilibili shortened img_key/sub_key from 32 to 24 hex chars (measured 2026-12-12),
        # so requiring 32 rejected valid keys and every wbi-signed read returned None.
        if not img or not sub or len(img) < 16 or len(sub) < 16:
            return None
        return "".join((img + sub)[index] for index in MIXIN_KEY_TABLE)[:32]
    except (AttributeError, KeyError, IndexError, TypeError):
        return None


def wbi_sign(params, mixin):
    values = dict(params)
    values["wts"] = int(time.time())
    clean = {
        key: "".join(char for char in str(value) if char not in "!'()*")
        for key, value in values.items()
    }
    query = urlencode(sorted(clean.items()))
    values["w_rid"] = hashlib.md5((query + mixin).encode("utf-8")).hexdigest()
    return values


def page_params(aid, mode, page_size, offset=None, reply_type=1):
    params = {
        "type": reply_type, "oid": str(aid), "mode": mode, "ps": page_size,
        "web_location": 1315875,
    }
    if offset:
        params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
    return params


def read_root_page(aid, mode, page_size, offset, mixin, timeout, reply_type=1):
    # Lazy import: research_bilibili_comments itself imports this module's signers, so a
    # top-level import here would be circular.
    from research_bilibili_comments import api_get, error_for  # noqa: E402
    query = urlencode(wbi_sign(page_params(aid, mode, page_size, offset, reply_type), mixin))
    response = api_get("https://api.bilibili.com/x/v2/reply/wbi/main?" + query, timeout)
    failure = error_for(response)
    if failure:
        return response, None, failure
    data = (response.get("json") or {}).get("data") or {}
    return response, data, None
