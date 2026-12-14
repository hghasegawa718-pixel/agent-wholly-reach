"""Information Gain / Anti-Spin Monitor and Living Research Diff (stdlib only).

Defect 1804 — 计数口径与"连续 N 轮无新证据"要求冲突：
旧版只按 ``origin_family`` / ``measurement_family`` 的**字符串新颖度**计数，
只要账本里出现任何新来源（哪怕只是"另一家媒体转述同一事实"）计数器就重置，
"十轮无新证据"永远触发不了，最后只能靠空动作收敛。

现在的口径：**事实签名（fact signature）优先，origin/measurement 降级为辅助指标**。

* ``fact_signature(source)`` = sha1(归一标题 + 数字集合 + top-8 3-gram/词)[:16]
  - 归一标题：去 URL、去 ``【】``/``（附链接）``、去媒体前后缀（`` - 36氪`` /
    ``_新浪财经`` / ``| TechCrunch`` ...）、去全半角标点、小写、空白归一
  - 数字集合：``\\d[\\d,\\.]*`` 归一（去千分位 / 去尾零），丢掉单字符序号；
    标题无数字时才退到 ``note`` / ``quote`` 取数字（区分"同名不同事"）
  - 3-gram：中文按字符 3-gram、英文按 ``[A-Za-z]{2,}`` 词，取 top-8 排序
* 同一签名再现 → 记进 ``duplicate_transcriptions``（带 ``duplicate_of``），
  **不计入** ``new_fact_signatures``；转载带来的新家族字符串也不再重置计数器
* ``stagnant`` = 最近 ``window`` 个 completed search/read 里
  ``new_fact_signatures == 0`` 且 ``new_origin_families == 0`` 且
  ``new_measurement_families == 0`` 且 ``new_contradictions == 0``
* 转载占比高时追加 ``de_duplicate_syndication`` 建议：换证据谱系，不是换关键词
* ``--ignore-duplicates`` 回退旧的纯字符串新颖语义（用于对照 / 历史复现）

``diff`` 子命令的行为完全不变。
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


import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

FULL_CONTENT_ACCESS = {"opened", "fulltext_via_search"}
SEARCH_READ_KINDS = {"search", "read"}

# ---------------------------------------------------------------------------
# Fact signature helpers
# ---------------------------------------------------------------------------

# 常见媒体品牌（出现在标题尾部/头部时剥离，避免"哪家转载"污染事实签名）。
MEDIA_BRANDS: tuple[str, ...] = (
    "36氪", "36kr", "新浪财经", "新浪科技", "腾讯新闻", "腾讯科技", "网易财经", "网易科技",
    "搜狐财经", "澎湃新闻", "财新网", "财新", "第一财经", "华尔街见闻", "界面新闻", "钛媒体",
    "虎嗅网", "虎嗅", "观察者网", "人民网", "新华网", "央视新闻", "央视网", "凤凰网",
    "凤凰财经", "东方财富", "雪球", "格隆汇", "证券时报", "上海证券报", "中国证券报",
    "每日经济新闻", "经济观察报", "21世纪经济报道", "南方周末", "三联生活周刊",
    "日本経済新聞", "日经中文网", "路透社", "彭博社", "纽约时报", "华盛顿邮报", "经济学人",
    "techcrunch", "bloomberg", "reuters", "the verge", "wired", "cnn", "bbc", "forbes",
    "fortune", "financial times", "wsj", "cnbc", "nikkei asia", "nikkei", "ars technica",
    "engadget", "zdnet", "venturebeat", "the information", "the new york times",
    "the guardian", "associated press", "ap news", "business insider", "axios",
    "the economist", "the atlantic", "rest of world", "mit technology review",
)

_BRAND_ALT = "|".join(
    re.escape(brand) for brand in sorted(MEDIA_BRANDS, key=len, reverse=True)
)
_MEDIA_SUFFIX_RE = re.compile(
    rf"[\s\-_|｜—–·:：/]+(?:{_BRAND_ALT})(?:\s*(?:\.com|\.cn|\.net|网|中文网|客户端|app))?\s*$",
    re.IGNORECASE,
)
_MEDIA_PREFIX_RE = re.compile(rf"^(?:{_BRAND_ALT})\s*[|｜\-—:：]\s*", re.IGNORECASE)
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_BRACKET_RE = re.compile(r"[【〖][^】〗]{0,40}[】〗]")
_PAREN_NOISE_RE = re.compile(
    r"[（(]\s*(?:附[^）)]{0,12}|多图|组图|视频版|视频|图解|原文|全文|转载|独家|深度|updated|update|live|图)\s*[）)]",
    re.IGNORECASE,
)
_CJK_CLASS = r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"
_CJK_SPACE_RE = re.compile(
    rf"(?<={_CJK_CLASS})(?=[0-9a-z])|(?<=[0-9a-z])(?={_CJK_CLASS})"
)
_CJK_RUN_RE = re.compile(rf"{_CJK_CLASS}+")
_LATIN_WORD_RE = re.compile(r"[a-z]{2,}")
_NUMBER_RE = re.compile(r"\d[\d,\.]*")


def _strip_media_noise(text: str) -> str:
    """去 URL / 括号噪声 / 媒体前后缀，标点保留（供数字抽取复用）。"""
    value = unicodedata.normalize("NFKC", text)
    value = _URL_RE.sub(" ", value)
    value = _BRACKET_RE.sub(" ", value)
    value = _PAREN_NOISE_RE.sub(" ", value)
    value = value.lower().replace("…", " ").replace("•", " ")
    previous = None
    while previous != value:
        previous = value
        value = _MEDIA_SUFFIX_RE.sub(" ", value)
        value = _MEDIA_PREFIX_RE.sub(" ", value)
        value = re.sub(r"\s+", " ", value).strip()
    return value


def normalize_title(text: Any) -> str:
    """标题归一：媒体噪声、标点、大小写、空白全部抹平，中英/数字边界统一加空格。"""
    if not isinstance(text, str) or not text.strip():
        return ""
    value = _strip_media_noise(text)
    if not value:
        return ""
    value = "".join(ch if (ch.isalnum() or ch.isspace()) else " " for ch in value)
    value = _CJK_SPACE_RE.sub(" ", value)
    return re.sub(r"\s+", " ", value).strip()


def _canon_number(token: str) -> str | None:
    """数字归一：去千分位与尾零；丢掉单字符序号（0-9）。"""
    value = token.strip().rstrip(".,")
    if not value:
        return None
    value = value.replace(",", "")
    if "." in value:
        head, _, tail = value.partition(".")
        tail = tail.rstrip("0")
        value = f"{head}.{tail}" if tail else head
    if not value:
        return None
    if value.isdigit() and len(value) < 2 and int(value) < 10:
        return None
    return value


def extract_numbers(text: Any) -> list[str]:
    """抽数字集合（已归一、排序、去重、去掉纯序号）。"""
    if not isinstance(text, str) or not text.strip():
        return []
    raw = _strip_media_noise(text)
    numbers: set[str] = set()
    for token in _NUMBER_RE.findall(raw):
        canon = _canon_number(token)
        if canon:
            numbers.add(canon)
    return sorted(numbers)


def ngram_fingerprint(text: Any, limit: int = 8) -> list[str]:
    """中文取 top-``limit`` 字符 3-gram，英文取 top-``limit`` 词，排序后返回。"""
    if not isinstance(text, str) or not text.strip():
        return []
    counts: Counter[str] = Counter()
    for run in _CJK_RUN_RE.findall(text):
        for idx in range(len(run) - 2):
            counts[run[idx : idx + 3]] += 1
    for word in _LATIN_WORD_RE.findall(text):
        counts[word] += 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]
    return sorted(token for token, _ in ranked)


def fact_signature_parts(source: dict[str, Any]) -> dict[str, Any]:
    """拆出签名成分，便于人工诊断"两条不同事实为何同签名"。"""
    if not isinstance(source, dict):
        return {"title_core": "", "numbers": [], "ngrams": [], "signature": ""}
    raw_title = source.get("title")
    title_text = raw_title if isinstance(raw_title, str) else ""
    title_core = normalize_title(title_text)

    numbers = extract_numbers(title_text)
    detail_parts = [
        str(source[key]).strip()
        for key in ("note", "quote", "about")
        if isinstance(source.get(key), str) and str(source.get(key)).strip()
    ]
    detail = " ".join(detail_parts)
    if not numbers and detail:
        # 标题没有数字时才让 note/quote 补位：既保留"同名不同事"的区分力，
        # 又不会被"转述自 2026-12-05"这类附注日期打散同一事实的转述簇。
        numbers = extract_numbers(detail)

    ngrams = ngram_fingerprint(title_core) or ngram_fingerprint(detail)
    material = "\x1f".join([title_core, ",".join(numbers), ",".join(ngrams)])
    return {
        "title_core": title_core,
        "numbers": numbers,
        "ngrams": ngrams,
        "signature": hashlib.sha1(material.encode("utf-8")).hexdigest()[:16],
    }


def fact_signature(source: dict[str, Any]) -> str:
    """事实签名：sha1(归一标题 + 数字集合 + 3-gram/词)[:16]。

    同一事实的多家媒体转述会落到同一签名；标题/数字任一处不同则是新事实。
    """
    return str(fact_signature_parts(source)["signature"])


def fact_identity(source: dict[str, Any]) -> str:
    """事实身份：优先用账本显式声明的 ``fact_key``，否则退回字符串签名。

    签名只能识别"标题几乎相同、只差媒体名"的转载；"一手报道 / 转述A1 / 转述A2"
    这种标题完全不同的转述必须靠人判定，所以账本允许写

        {"id": "S102", "fact_key": "rate_2026q4_usdcny", "title": "..."}

    同一个 ``fact_key`` 只算一条事实。这是语义层判定，机器不猜。
    """
    if isinstance(source, dict):
        declared = source.get("fact_key")
        if isinstance(declared, str) and declared.strip():
            return "key:" + re.sub(r"\s+", "", declared.strip().lower())
    return fact_signature(source)


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _load_state(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"State file must be a JSON object: {path}")
    return data


def compute_info_gain(
    state: dict[str, Any],
    window: int = 2,
    ignore_duplicates: bool = False,
) -> dict[str, Any]:
    """边际信息增益 / 防空转监控。

    ``ignore_duplicates=True`` 回退旧的"纯字符串新颖度"口径（对照用）。
    """
    if window < 1:
        raise ValueError("--window must be >= 1")

    sources_list = state.get("sources", [])
    claims_list = state.get("claims", [])
    actions_list = state.get("actions", [])
    if not isinstance(sources_list, list) or not isinstance(claims_list, list) or not isinstance(actions_list, list):
        raise ValueError("State must contain 'sources', 'claims', and 'actions' arrays")

    sources_by_id: dict[str, dict[str, Any]] = {
        s["id"]: s for s in sources_list if isinstance(s, dict) and s.get("id")
    }
    claims_by_id: dict[str, dict[str, Any]] = {
        c["id"]: c for c in claims_list if isinstance(c, dict) and c.get("id")
    }

    # Map source_id -> set of (claim_id, source_id) contradiction edges.
    contradictions_by_source: dict[str, set[tuple[str, str]]] = {}
    contradictions_by_claim: dict[str, set[tuple[str, str]]] = {}
    all_contradictions: set[tuple[str, str]] = set()
    for cid, claim in claims_by_id.items():
        for edge in claim.get("evidence", []):
            if isinstance(edge, dict) and edge.get("relation") == "contradicts" and edge.get("source_id"):
                pair = (cid, edge["source_id"])
                all_contradictions.add(pair)
                contradictions_by_claim.setdefault(cid, set()).add(pair)
                contradictions_by_source.setdefault(edge["source_id"], set()).add(pair)

    seen_origin: set[str] = set()
    seen_measurement: set[str] = set()
    seen_opened: set[str] = set()
    seen_contradictions: set[tuple[str, str]] = set()
    seen_signatures: dict[str, str] = {}
    seen_sources: set[str] = set()
    signature_by_source: dict[str, str] = {}
    duplicate_transcriptions: list[dict[str, Any]] = []

    per_action: list[dict[str, Any]] = []
    completed_search_read: list[dict[str, Any]] = []

    effective_actions = list(actions_list)
    # Fallback for lightweight round-tagged states where actions[] has no completed search/read records
    # but sources[] carry integer round numbers (round: 1, 2, 3...).
    has_completed_sr = any(
        isinstance(a, dict)
        and str(a.get("status") or "").lower() == "completed"
        and str(a.get("kind") or "").lower() in SEARCH_READ_KINDS
        for a in effective_actions
    )
    if not has_completed_sr:
        by_round: dict[int, list[str]] = {}
        for s in sources_list:
            if isinstance(s, dict) and s.get("id") and isinstance(s.get("round"), int):
                by_round.setdefault(s["round"], []).append(str(s["id"]))
        if not by_round:
            # Neither actions nor round tags: a ledger appended in one go (the common case
            # for a scripted run) used to produce zero signatures and a meaningless
            # `unique_fact_signatures=0` with `stagnant=False`. Treat the whole ledger as a
            # single batch so dedup still reports what the sources actually are.
            loose = [str(s["id"]) for s in sources_list
                     if isinstance(s, dict) and s.get("id")]
            if loose:
                by_round[0] = loose
        for rnd in sorted(by_round):
            effective_actions.append({
                "id": f"R{rnd}",
                "kind": "search",
                "status": "completed",
                "result_source_ids": by_round[rnd],
            })

    for action in effective_actions:
        if not isinstance(action, dict):
            continue
        aid = action.get("id")
        kind = str(action.get("kind") or "").lower()
        status = str(action.get("status") or "").lower()

        new_origins: list[str] = []
        new_measurements: list[str] = []
        new_opened: list[str] = []
        new_contras: list[dict[str, str]] = []
        new_fact_sources: list[str] = []
        duplicates: list[dict[str, Any]] = []
        syndicated_origins: list[str] = []
        syndicated_measurements: list[str] = []
        new_distinct_sources = 0

        if status == "completed":
            for sid in action.get("result_source_ids", []) or []:
                src = sources_by_id.get(sid)
                if not src:
                    continue

                is_new_source = sid not in seen_sources
                if is_new_source:
                    seen_sources.add(sid)
                    new_distinct_sources += 1

                signature = signature_by_source.get(sid)
                if signature is None:
                    signature = fact_identity(src)
                    signature_by_source[sid] = signature

                # 事实签名优先：同一事实的第 2、第 3 家转述不算新证据。
                is_duplicate = False
                if not ignore_duplicates and is_new_source:
                    first_source = seen_signatures.get(signature)
                    if first_source is None:
                        seen_signatures[signature] = sid
                        new_fact_sources.append(sid)
                    elif first_source != sid:
                        is_duplicate = True
                        record = {
                            "source_id": sid,
                            "duplicate_of": first_source,
                            "signature": signature,
                            "title": src.get("title"),
                            "action_id": aid,
                        }
                        duplicates.append(record)
                        duplicate_transcriptions.append(record)

                # origin/measurement 家族降级为辅助指标：转载带来的新家族字符串
                # 只记进 syndicated_*，不再重置防空转计数器。
                ofam = src.get("origin_family")
                if isinstance(ofam, str) and ofam.strip():
                    key = ofam.strip()
                    if key not in seen_origin:
                        seen_origin.add(key)
                        (syndicated_origins if is_duplicate else new_origins).append(key)
                mfam = src.get("measurement_family")
                if isinstance(mfam, str) and mfam.strip():
                    key = mfam.strip()
                    if key not in seen_measurement:
                        seen_measurement.add(key)
                        (syndicated_measurements if is_duplicate else new_measurements).append(key)

                if src.get("access") in FULL_CONTENT_ACCESS and sid not in seen_opened:
                    seen_opened.add(sid)
                    new_opened.append(sid)
                for pair in sorted(contradictions_by_source.get(sid, set())):
                    if pair not in seen_contradictions:
                        seen_contradictions.add(pair)
                        new_contras.append({"claim_id": pair[0], "source_id": pair[1]})

            linked_claims = list(action.get("new_claim_ids", []) or []) + list(
                action.get("changed_claim_ids", []) or []
            )
            for cid in linked_claims:
                for pair in sorted(contradictions_by_claim.get(cid, set())):
                    if pair not in seen_contradictions:
                        seen_contradictions.add(pair)
                        new_contras.append({"claim_id": pair[0], "source_id": pair[1]})

        entry = {
            "action_id": aid,
            "kind": kind,
            "status": status,
            "marginal": {
                "new_fact_signatures": None if ignore_duplicates else len(new_fact_sources),
                "new_distinct_sources": new_distinct_sources,
                "new_origin_families": len(new_origins),
                "new_measurement_families": len(new_measurements),
                "newly_opened_sources": len(new_opened),
                "new_contradictions": len(new_contras),
                "fact_signatures_added": new_fact_sources,
                "origin_families_added": new_origins,
                "measurement_families_added": new_measurements,
                "duplicate_transcriptions": duplicates,
                "syndicated_origin_families": syndicated_origins,
                "syndicated_measurement_families": syndicated_measurements,
                "opened_sources_added": new_opened,
                "contradictions_added": new_contras,
            },
            "cumulative": {
                "fact_signatures": len(seen_signatures),
                "origin_families": len(seen_origin),
                "measurement_families": len(seen_measurement),
                "opened_sources": len(seen_opened),
                "contradictions": len(seen_contradictions),
            },
        }
        per_action.append(entry)
        if status == "completed" and kind in SEARCH_READ_KINDS:
            completed_search_read.append(entry)

    # Stagnation check: last `window` completed search/read actions added 0 new fact
    # signatures / 0 new families / 0 new contradictions.
    recent_window = completed_search_read[-window:] if len(completed_search_read) >= window else []

    def _is_stagnant(item: dict[str, Any]) -> bool:
        marginal = item["marginal"]
        if not ignore_duplicates and marginal["new_fact_signatures"]:
            return False
        return (
            marginal["new_origin_families"] == 0
            and marginal["new_measurement_families"] == 0
            and marginal["new_contradictions"] == 0
        )

    stagnant = bool(recent_window) and all(_is_stagnant(a) for a in recent_window)

    # Overall state-level totals (in case some sources weren't linked to an action).
    all_origin_families = sorted(
        {
            s["origin_family"].strip()
            for s in sources_by_id.values()
            if isinstance(s.get("origin_family"), str) and s["origin_family"].strip()
        }
    )
    all_measurement_families = sorted(
        {
            s["measurement_family"].strip()
            for s in sources_by_id.values()
            if isinstance(s.get("measurement_family"), str) and s["measurement_family"].strip()
        }
    )
    inaccessible_or_snippet = [
        sid
        for sid, s in sources_by_id.items()
        if s.get("access") in {"snippet_only", "inaccessible"}
    ]

    tracked_signatures = {
        signature_by_source[sid] for sid in seen_sources if sid in signature_by_source
    }

    pivot_recommendations: list[dict[str, str]] = []
    if stagnant:
        pivot_recommendations.append({
            "strategy": "cross_lingual_primary_query",
            "reason": f"最近 {window} 轮检索/阅读未带来新独立来源族或新反证，当前关键词空间可能已饱和。",
            "action": "切换至外文/原产地语言、官方术语或标准编号（如 SEC/公告号/专利号/论文 DOI）重搜一手源。",
        })
        pivot_recommendations.append({
            "strategy": "citation_snowballing",
            "reason": "停留在二次转述层容易重复命中同一信息谱系。",
            "action": "沿已有高质量来源的参考文献、脚注或数据表反向追索原始数据集与前置研究。",
        })
        pivot_recommendations.append({
            "strategy": "primary_structured_db",
            "reason": "通用网页搜索的边际信息增益已归零。",
            "action": "转向结构化一手库（政府统计局、监管披露库、学术预印本库、代码仓 release/issue 或行业年报）。",
        })
        if len(all_contradictions) == 0:
            pivot_recommendations.append({
                "strategy": "red_team_counter_search",
                "reason": "当前账本尚无任何 contradicts 反证边，存在确认偏误风险。",
                "action": "主动构造反假设检索词（如批评、失败案例、方法论质疑、监管处罚、不同口径数据）寻找反证。",
            })
        if inaccessible_or_snippet:
            pivot_recommendations.append({
                "strategy": "access_ladder_escalation",
                "reason": f"存在 {len(inaccessible_or_snippet)} 条仅摘要或不可访问来源（{', '.join(inaccessible_or_snippet[:5])}）。",
                "action": "按访问升级梯队尝试官方镜像、开放存档、授权 API 或浏览器会话读取全文，避免基于 snippet 下结论。",
            })
        if duplicate_transcriptions:
            pivot_recommendations.append({
                "strategy": "de_duplicate_syndication",
                "reason": (
                    f"近期新增来源里有 {len(duplicate_transcriptions)} 条与既有来源事实签名相同"
                    f"（同一事实的转载/转述），不构成新证据。"
                ),
                "action": (
                    "换证据谱系而不是换关键词：回到原始发布方（一手口径、监管披露、原始数据集），"
                    "或换测量方式（自采/自算/独立抽样）。同族转载只保留一份，其余标注 duplicate_of 不入账。"
                ),
            })

    return {
        "ok": True,
        "schema": "research-info-gain-v3.2",
        "window": window,
        "fact_signature_mode": "disabled" if ignore_duplicates else "enabled",
        "ignore_duplicates": bool(ignore_duplicates),
        "stagnant": stagnant,
        "stagnant_window_actions": [a["action_id"] for a in recent_window] if stagnant else [],
        "totals": {
            "completed_search_read_actions": len(completed_search_read),
            "tracked_origin_families": len(seen_origin),
            "tracked_measurement_families": len(seen_measurement),
            "tracked_opened_sources": len(seen_opened),
            "tracked_contradictions": len(seen_contradictions),
            "unique_fact_signatures": len(tracked_signatures),
            "duplicate_source_count": len(duplicate_transcriptions),
            "state_origin_families": len(all_origin_families),
            "state_measurement_families": len(all_measurement_families),
            "state_contradictions": len(all_contradictions),
            "inaccessible_or_snippet_sources": len(inaccessible_or_snippet),
        },
        "duplicate_transcriptions": duplicate_transcriptions,
        "fact_signatures": {
            sid: signature_by_source[sid] for sid in sorted(signature_by_source)
        },
        "per_action": per_action,
        "pivot_recommendations": pivot_recommendations,
    }


def _collect_contradictions(state: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    result: dict[tuple[str, str], dict[str, Any]] = {}
    for c in state.get("claims", []) or []:
        if not isinstance(c, dict) or not c.get("id"):
            continue
        cid = c["id"]
        for edge in c.get("evidence", []) or []:
            if isinstance(edge, dict) and edge.get("relation") == "contradicts" and edge.get("source_id"):
                result[(cid, edge["source_id"])] = {
                    "claim_id": cid,
                    "claim_text": c.get("text"),
                    "source_id": edge["source_id"],
                    "note": edge.get("note"),
                    "resolution": c.get("resolution"),
                }
    return result


def compute_diff(old_state: dict[str, Any], new_state: dict[str, Any]) -> dict[str, Any]:
    old_as_of = old_state.get("task", {}).get("as_of")
    new_as_of = new_state.get("task", {}).get("as_of")

    old_sources = {s["id"]: s for s in old_state.get("sources", []) or [] if isinstance(s, dict) and s.get("id")}
    new_sources = {s["id"]: s for s in new_state.get("sources", []) or [] if isinstance(s, dict) and s.get("id")}

    added_sources = [
        {"id": sid, "title": new_sources[sid].get("title"), "url": new_sources[sid].get("url"), "access": new_sources[sid].get("access")}
        for sid in sorted(set(new_sources) - set(old_sources))
    ]
    removed_sources = [
        {"id": sid, "title": old_sources[sid].get("title"), "url": old_sources[sid].get("url"), "access": old_sources[sid].get("access")}
        for sid in sorted(set(old_sources) - set(new_sources))
    ]
    changed_sources = []
    for sid in sorted(set(old_sources) & set(new_sources)):
        o, n = old_sources[sid], new_sources[sid]
        if o.get("access") != n.get("access") or o.get("content") != n.get("content"):
            changed_sources.append({
                "id": sid,
                "title": n.get("title"),
                "old_access": o.get("access"),
                "new_access": n.get("access"),
                "old_content": o.get("content"),
                "new_content": n.get("content"),
            })

    old_claims = {c["id"]: c for c in old_state.get("claims", []) or [] if isinstance(c, dict) and c.get("id")}
    new_claims = {c["id"]: c for c in new_state.get("claims", []) or [] if isinstance(c, dict) and c.get("id")}

    added_claims = [
        {"id": cid, "text": new_claims[cid].get("text"), "decision": new_claims[cid].get("decision"), "kind": new_claims[cid].get("kind")}
        for cid in sorted(set(new_claims) - set(old_claims))
    ]
    removed_claims = [
        {"id": cid, "text": old_claims[cid].get("text"), "decision": old_claims[cid].get("decision"), "kind": old_claims[cid].get("kind")}
        for cid in sorted(set(old_claims) - set(new_claims))
    ]
    decision_transitions = []
    for cid in sorted(set(old_claims) & set(new_claims)):
        o_dec = old_claims[cid].get("decision")
        n_dec = new_claims[cid].get("decision")
        if o_dec != n_dec:
            decision_transitions.append({
                "id": cid,
                "text": new_claims[cid].get("text"),
                "from": o_dec,
                "to": n_dec,
            })

    old_contras = _collect_contradictions(old_state)
    new_contras = _collect_contradictions(new_state)

    added_contradictions = [
        new_contras[k] for k in sorted(set(new_contras) - set(old_contras))
    ]
    resolved_contradictions = []
    for k in sorted(set(old_contras) - set(new_contras)):
        item = dict(old_contras[k])
        item["resolution_type"] = "edge_removed"
        resolved_contradictions.append(item)
    for k in sorted(set(old_contras) & set(new_contras)):
        old_res = str(old_contras[k].get("resolution") or "").strip()
        new_res = str(new_contras[k].get("resolution") or "").strip()
        if not old_res and new_res:
            item = dict(new_contras[k])
            item["resolution_type"] = "resolution_added"
            resolved_contradictions.append(item)

    old_questions = {q["id"]: q for q in old_state.get("questions", []) or [] if isinstance(q, dict) and q.get("id")}
    new_questions = {q["id"]: q for q in new_state.get("questions", []) or [] if isinstance(q, dict) and q.get("id")}

    open_critical = []
    answered_critical = []
    question_transitions = []
    for qid in sorted(new_questions):
        nq = new_questions[qid]
        if nq.get("critical"):
            rec = {"id": qid, "text": nq.get("text"), "status": nq.get("status")}
            if nq.get("status") == "answered":
                answered_critical.append(rec)
            else:
                open_critical.append(rec)
        if qid in old_questions and old_questions[qid].get("status") != nq.get("status"):
            question_transitions.append({
                "id": qid,
                "text": nq.get("text"),
                "critical": bool(nq.get("critical")),
                "from": old_questions[qid].get("status"),
                "to": nq.get("status"),
            })

    return {
        "ok": True,
        "schema": "research-living-diff-v3.0",
        "as_of": {"old": old_as_of, "new": new_as_of},
        "sources": {
            "added": added_sources,
            "removed": removed_sources,
            "access_changed": changed_sources,
        },
        "claims": {
            "added": added_claims,
            "removed": removed_claims,
            "decision_transitions": decision_transitions,
        },
        "contradictions": {
            "added": added_contradictions,
            "resolved": resolved_contradictions,
        },
        "critical_questions": {
            "open": open_critical,
            "answered": answered_critical,
            "transitions": question_transitions,
        },
        "summary": {
            "sources_added": len(added_sources),
            "sources_removed": len(removed_sources),
            "decision_transitions": len(decision_transitions),
            "contradictions_added": len(added_contradictions),
            "contradictions_resolved": len(resolved_contradictions),
            "open_critical_questions": len(open_critical),
            "answered_critical_questions": len(answered_critical),
        },
    }


def render_diff_markdown(diff: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Living Research Diff（研究演进对比报告）")
    lines.append("")
    lines.append(f"- 旧快照时间（as_of）：`{diff['as_of']['old']}`")
    lines.append(f"- 新快照时间（as_of）：`{diff['as_of']['new']}`")
    lines.append("")

    lines.append("## 1. 结论状态翻转（Claim Decision Transitions）")
    lines.append("")
    transitions = diff["claims"]["decision_transitions"]
    if transitions:
        lines.append("| 结论 ID | 状态变化 | 结论摘要 |")
        lines.append("|---|---|---|")
        for t in transitions:
            text = str(t.get("text") or "").replace("|", "\\|")
            lines.append(f"| {t['id']} | `{t['from']}` -> `{t['to']}` | {text} |")
    else:
        lines.append("无已有结论的状态变化。")
    lines.append("")

    lines.append("## 2. 反证变化（Contradictions）")
    lines.append("")
    added_c = diff["contradictions"]["added"]
    resolved_c = diff["contradictions"]["resolved"]
    lines.append(f"- 新增反证：{len(added_c)} 条")
    for item in added_c:
        lines.append(f"  - `{item['claim_id']}` vs `{item['source_id']}`：{item.get('note') or ''}")
    lines.append(f"- 已消解反证：{len(resolved_c)} 条")
    for item in resolved_c:
        lines.append(f"  - `{item['claim_id']}` vs `{item['source_id']}`（{item.get('resolution_type')}）：{item.get('resolution') or ''}")
    lines.append("")

    lines.append("## 3. 来源变动（Sources）")
    lines.append("")
    lines.append(f"- 新增来源：{len(diff['sources']['added'])} 条")
    for s in diff["sources"]["added"]:
        lines.append(f"  - `{s['id']}` ({s.get('access')}): {s.get('title')}")
    lines.append(f"- 移除来源：{len(diff['sources']['removed'])} 条")
    for s in diff["sources"]["removed"]:
        lines.append(f"  - `{s['id']}`: {s.get('title')}")
    lines.append(f"- 访问状态变化：{len(diff['sources']['access_changed'])} 条")
    for s in diff["sources"]["access_changed"]:
        lines.append(f"  - `{s['id']}`: `{s['old_access']}` -> `{s['new_access']}`")
    lines.append("")

    lines.append("## 4. 关键问题进展（Critical Questions）")
    lines.append("")
    lines.append(f"- 已回答关键问题：{len(diff['critical_questions']['answered'])} 个")
    lines.append(f"- 未闭环关键问题：{len(diff['critical_questions']['open'])} 个")
    for q in diff["critical_questions"]["open"]:
        lines.append(f"  - `{q['id']}` [{q['status']}]: {q.get('text') or ''}")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_gain = sub.add_parser("gain", help="Compute marginal information gain and stagnation")
    p_gain.add_argument("--state", required=True)
    p_gain.add_argument("--window", type=int, default=2)
    p_gain.add_argument(
        "--ignore-duplicates",
        action="store_true",
        help="退回旧的纯字符串新颖度口径（忽略事实签名去重，仅用于对照/复现历史行为）",
    )

    p_diff = sub.add_parser("diff", help="Compare two research-state snapshots")
    p_diff.add_argument("--old", required=True)
    p_diff.add_argument("--new", required=True)
    p_diff.add_argument("--out-md", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        if args.command == "gain":
            state = _load_state(Path(args.state))
            result = compute_info_gain(
                state,
                window=args.window,
                ignore_duplicates=bool(getattr(args, "ignore_duplicates", False)),
            )
        else:
            old_state = _load_state(Path(args.old))
            new_state = _load_state(Path(args.new))
            result = compute_diff(old_state, new_state)
            if args.out_md:
                md_path = Path(args.out_md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(render_diff_markdown(result), encoding="utf-8")
                result["out_md"] = str(md_path)

        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        return 0 if code == 0 else 2
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
