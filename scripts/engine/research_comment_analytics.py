#!/usr/bin/env python3
"""Full-Corpus Quantitative Comment Analytics Pipeline for deep-research-loop 3.0.0.

Stdlib-only, UTF-8 safe on Windows. Accepts one or more comments.jsonl or JSON
receipt files, computes corpus & sampling bias metrics, temporal burst detection,
CJK+English keyword extraction & lightweight topic clustering, transparent
lexicon stance heuristics (with explicit caveat), coordination/bot anomaly
signals, deterministic stratified sampling, and pure-Python SVG visualization.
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
import html
import json
import math
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "drl-comment-analytics-v1"

EN_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "you", "your", "are", "was",
    "were", "have", "has", "had", "not", "but", "what", "all", "can", "her",
    "his", "she", "him", "its", "our", "out", "who", "get", "got", "from",
    "they", "them", "their", "there", "here", "when", "where", "which", "will",
    "would", "could", "should", "about", "into", "than", "then", "them", "been",
    "being", "also", "just", "only", "more", "most", "some", "such", "very",
    "too", "now", "how", "why", "did", "does", "done", "doing", "still", "even",
    "much", "many", "well", "back", "over", "after", "before", "because", "while",
    "through", "really", "actually", "going", "make", "made", "take", "took",
    "come", "came", "know", "knew", "think", "thought", "want", "wanted", "need",
    "look", "looked", "see", "saw", "seen", "say", "said", "says", "one", "two",
    "first", "last", "new", "old", "way", "day", "time", "year", "years", "people",
    "person", "thing", "things", "something", "anything", "nothing", "everything",
    "someone", "anyone", "everyone", "http", "https", "www", "com", "org", "net",
    "dont", "don't", "cant", "can't", "wont", "won't", "didnt", "didn't", "doesnt",
    "doesn't", "isnt", "isn't", "arent", "aren't", "wasnt", "wasn't", "ive", "i've",
    "youre", "you're", "theyre", "they're", "thats", "that's", "theres", "there's",
    "its", "it's", "hes", "he's", "shes", "she's", "lets", "let's", "bro", "lol",
    "lmao", "omg", "wtf", "idk", "imo", "imho", "tbh", "btw",
}

ZH_BOUNDARY_STOPS = set(
    "的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分对成会可主发年动同工也能下过子说产种面而方后多定行学法所民得经十三之进着等部度家电力里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件长求老头基资边流路级少图山统接知较将组见计别她手角期根论运农指几九区强放决西被干做必战先回则任取据处队南给色光门即保治北造百规热领七海口东导器压志世金增争济阶油思术极交受联什认六共权收证改清己美再采转更单风切打白教速花带安场身车例真务具万每目至达走积示议声报斗完类八离华名确才科张信马节话米整空元况今集温传土许步群广石记需段研界拉林律叫且究观越织装影算低持音众书布复容儿须际商非验连断深难近矿千周委素技备半办青省列习响约支般史感劳便团往酸历市克何除消构府称太准精值号率族维划选标写存候毛亲快效斯院查江型眼王按格养易置派层片始却专状育厂京识适属圆包火住调满县局照参红细引听该铁价严"
    "吗呢吧啊呀哦哈嗯哎哇嘛么呗啦嘞"
)

# Restrict boundary trimming to true grammatical/filler particles so domain nouns stay intact.
ZH_EDGE_STOPS = set(
    "的了是在有和就都不一个上也很到说要去你会着没看自己这那吗呢吧啊呀哦哈嗯哎哇嘛么呗啦嘞之与及等把被让给对从向为以而但却还又再才只更最太真挺蛮很非常比较我你他她它们谁啥怎哪"
)

ZH_STOP_PHRASES = {
    "的是", "一个", "什么", "这个", "那个", "真的", "就是", "不是", "没有", "可以",
    "但是", "因为", "所以", "如果", "还是", "已经", "觉得", "感觉", "知道", "看到",
    "时候", "其实", "应该", "怎么", "为什么", "这样", "那样", "自己", "他们", "我们",
    "你们", "大家", "现在", "今天", "昨天", "明天", "一下", "一点", "一些", "一样",
    "一直", "一起", "出来", "起来", "下去", "过来", "这里", "那里", "这么", "那么",
    "不会", "不能", "不要", "不想", "不知道", "有没有", "是不是", "哈哈哈", "哈哈",
    "呜呜", "呵呵", "确实", "不过", "虽然", "而且", "或者", "然后", "接着", "最后",
    "开始", "以后", "以前", "之后", "之前", "为了", "关于", "对于", "通过", "作为",
    "需要", "可能", "一定", "完全", "非常", "特别", "比较", "有点", "有些", "很多",
    "好多", "太好", "真好", "不错", "一般", "好像", "似乎", "应该", "必须", "只能",
    "只要", "只有", "不仅", "不但", "无论", "不管", "哪怕", "即使", "既然", "于是",
    "因此", "从而", "总之", "另外", "此外", "还有", "以及", "或者", "还是", "不如",
    "简直", "根本", "竟然", "居然", "果然", "突然", "忽然", "慢慢", "渐渐", "刚刚",
    "刚才", "马上", "立刻", "永远", "从来", "一直", "总是", "经常", "常常", "有时",
    "偶尔", "几乎", "大概", "大约", "左右", "上下", "前后", "里面", "外面", "上面",
    "下面", "旁边", "中间", "地方", "东西", "事情", "问题", "意思", "原因", "结果",
    "方面", "情况", "样子", "方式", "方法", "时间", "今天", "今年", "去年", "明年",
    "小时", "分钟", "评论", "视频", "大家", "别人", "人家", "个人", "每个", "所有",
    "全部", "部分", "其他", "其它", "别的", "各种", "各类", "这种", "那种", "哪种",
    "这么样", "怎么样", "为什么", "干什么", "有什么", "没什么", "是什么", "为什么",
    "一个人", "的时候", "就可以", "是不是", "有没有", "不知道", "我觉得", "我感觉",
    "说实话", "老实说", "讲真的", "实际上", "事实上", "基本上", "一般来说",
}

STANCE_SUPPORTIVE_EN = {
    "love", "loved", "loving", "great", "amazing", "awesome", "best", "agree",
    "agreed", "support", "supported", "supporting", "thank", "thanks", "brilliant",
    "masterpiece", "helpful", "favorite", "favourite", "legend", "legendary",
    "iconic", "appreciate", "appreciated", "recommend", "recommended", "fantastic",
    "wonderful", "perfect", "happy", "happier", "good", "excellent", "incredible",
    "goat", "respect", "blessed", "glad", "enjoy", "enjoyed", "classic", "genius",
}
STANCE_CRITICAL_EN = {
    "hate", "hated", "bad", "worst", "terrible", "awful", "trash", "garbage",
    "scam", "fake", "wrong", "disagree", "boring", "overrated", "stupid", "sucks",
    "suck", "disappointed", "disappointing", "broken", "useless", "annoying",
    "toxic", "lie", "lies", "lying", "fail", "failed", "failure", "horrible",
    "pathetic", "ridiculous", "cringe", "fraud", "corrupt", "disaster", "ruined",
}
STANCE_QUESTIONING_EN = {
    "why", "how", "seriously", "wondering", "proof", "source", "really", "wait",
    "confused", "doubt", "question", "verify", "verified",
}

STANCE_SUPPORTIVE_ZH = (
    "支持", "喜欢", "好看", "经典", "厉害", "优秀", "推荐", "感动", "希望", "伟大",
    "精彩", "感谢", "认可", "赞同", "好评", "值得", "治愈", "温暖", "震撼", "神作",
    "良心", "佩服", "牛逼", "太棒", "真棒", "好用", "满意", "惊喜", "赞",
)
STANCE_CRITICAL_ZH = (
    "讨厌", "垃圾", "难看", "失望", "糟糕", "差评", "反对", "批评", "虚假", "骗局",
    "恶心", "无聊", "敷衍", "翻车", "吐槽", "离谱", "抄袭", "割韭菜", "坑人", "太烂",
    "真烂", "恶心", "骗子", "智商税", "抵制", "滚", "无语", "崩溃", "退钱", "难用",
)
STANCE_QUESTIONING_ZH = (
    "为什么", "怎么", "难道", "真的吗", "求证", "证据", "疑问", "好奇", "请问",
    "为啥", "有没有证据", "真的假的", "靠谱吗", "确定吗",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return max(0, int(value))
    s = str(value).strip().replace(",", "")
    if not s:
        return default
    m = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*([kKmMwW万亿]?)$", s)
    if m:
        num = float(m.group(1))
        unit = m.group(2).lower()
        mult = {"": 1, "k": 1_000, "m": 1_000_000, "w": 10_000, "万": 10_000, "亿": 100_000_000}.get(unit, 1)
        return max(0, int(round(num * mult)))
    try:
        return max(0, int(float(s)))
    except ValueError:
        return default


def gini_coefficient(values: list[float | int]) -> float:
    n = len(values)
    if n == 0:
        return 0.0
    xs = sorted(max(0.0, float(v)) for v in values)
    total = sum(xs)
    if total <= 0.0:
        return 0.0
    weighted_sum = sum((2 * (i + 1) - n - 1) * x for i, x in enumerate(xs))
    return round(weighted_sum / (n * total), 6)


def percentile(sorted_vals: list[float | int], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    k = (len(sorted_vals) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_vals[int(k)])
    return float(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f))


def parse_timestamp(raw: Any, ref_time: datetime) -> datetime | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        ts = float(raw)
        if ts > 1e11:
            ts /= 1000.0
        if 946684800 <= ts <= 4102444800:  # 2000..2100
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        return None

    s = str(raw).strip()
    if not s:
        return None

    # Pure numeric string -> unix epoch
    if re.fullmatch(r"\d{9,13}(?:\.\d+)?", s):
        ts = float(s)
        if ts > 1e11:
            ts /= 1000.0
        if 946684800 <= ts <= 4102444800:
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        return None

    # Strip edited suffixes (EN / JA / ZH)
    cleaned = re.sub(
        r"\s*[\(（]\s*(?:edited|編集済み|已编辑|已編輯)\s*[\)）]\s*$",
        "",
        s,
        flags=re.IGNORECASE,
    ).strip()

    # ISO 8601
    iso_candidate = cleaned.replace("Z", "+00:00") if cleaned.endswith("Z") else cleaned
    try:
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    # Common absolute formats
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y/%m/%d",
        "%Y.%m.%d %H:%M:%S",
        "%Y.%m.%d",
    ):
        try:
            return datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    # Relative EN: "3 days ago", "2 hours ago", "1 month ago"
    m = re.search(
        r"(\d+)\s*(second|sec|minute|min|hour|hr|day|week|wk|month|mo|year|yr)s?\s*ago",
        cleaned,
        flags=re.IGNORECASE,
    )
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        return _subtract_relative(ref_time, n, unit)

    # Relative JA: "7 日前", "3 か月前", "7 年前", "2 時間前", "10 分前", "3 週間前"
    m = re.search(r"(\d+)\s*(秒|分|時間|日|週間|か月|ヶ月|カ月|月|年)前", cleaned)
    if m:
        n = int(m.group(1))
        unit_map = {
            "秒": "second",
            "分": "minute",
            "時間": "hour",
            "日": "day",
            "週間": "week",
            "か月": "month",
            "ヶ月": "month",
            "カ月": "month",
            "月": "month",
            "年": "year",
        }
        return _subtract_relative(ref_time, n, unit_map[m.group(2)])

    # Relative ZH: "3天前", "2小时前", "1个月前", "刚刚", "昨天", "前天"
    if "刚刚" in cleaned or "just now" in cleaned.lower():
        return ref_time
    if cleaned.startswith("昨天"):
        return ref_time - timedelta(days=1)
    if cleaned.startswith("前天"):
        return ref_time - timedelta(days=2)
    m = re.search(r"(\d+)\s*(秒|分钟|小时|天|日|周|星期|个月|月|年)前", cleaned)
    if m:
        n = int(m.group(1))
        unit_map = {
            "秒": "second",
            "分钟": "minute",
            "小时": "hour",
            "天": "day",
            "日": "day",
            "周": "week",
            "星期": "week",
            "个月": "month",
            "月": "month",
            "年": "year",
        }
        return _subtract_relative(ref_time, n, unit_map[m.group(2)])

    return None


def _subtract_relative(ref_time: datetime, n: int, unit: str) -> datetime:
    if unit in ("second", "sec"):
        return ref_time - timedelta(seconds=n)
    if unit in ("minute", "min"):
        return ref_time - timedelta(minutes=n)
    if unit in ("hour", "hr"):
        return ref_time - timedelta(hours=n)
    if unit == "day":
        return ref_time - timedelta(days=n)
    if unit in ("week", "wk"):
        return ref_time - timedelta(days=7 * n)
    if unit in ("month", "mo"):
        return ref_time - timedelta(days=30 * n)
    if unit in ("year", "yr"):
        return ref_time - timedelta(days=365 * n)
    return ref_time


def load_records(input_paths: list[Path]) -> tuple[list[dict[str, Any]], dict[str, str], int, datetime | None]:
    raw_records: list[dict[str, Any]] = []
    input_hashes: dict[str, str] = {}
    malformed_lines = 0
    detected_ref_time: datetime | None = None

    for path in input_paths:
        input_hashes[str(path)] = sha256_file(path)
        content = path.read_text(encoding="utf-8", errors="replace")
        stripped = content.lstrip()

        if path.suffix.lower() == ".json" or (stripped.startswith("{") and "\n" in content and not _looks_like_jsonl(content)):
            try:
                obj = json.loads(content)
            except json.JSONDecodeError:
                # Fall back to line-by-line JSONL
                obj = None
            if obj is not None:
                if isinstance(obj, list):
                    for item in obj:
                        if isinstance(item, dict):
                            raw_records.append(item)
                        else:
                            malformed_lines += 1
                    continue
                if isinstance(obj, dict):
                    if "retrieved_at" in obj:
                        rt = parse_timestamp(obj.get("retrieved_at"), datetime.now(timezone.utc))
                        if rt is not None:
                            detected_ref_time = rt
                    extracted = None
                    for key in ("comments", "items", "nodes"):
                        if isinstance(obj.get(key), list):
                            extracted = obj[key]
                            break
                    if extracted is not None:
                        default_platform = obj.get("platform")
                        default_mode = obj.get("access_mode")
                        for item in extracted:
                            if isinstance(item, dict):
                                rec = dict(item)
                                if default_platform and not rec.get("platform"):
                                    rec["platform"] = default_platform
                                if default_mode and not rec.get("access_mode"):
                                    rec["access_mode"] = default_mode
                                raw_records.append(rec)
                            else:
                                malformed_lines += 1
                        continue
                    # Single comment dict
                    if "text" in obj or "id" in obj:
                        raw_records.append(obj)
                        continue

        # JSONL parsing
        for line in content.splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                item = json.loads(s)
            except json.JSONDecodeError:
                malformed_lines += 1
                continue
            if isinstance(item, dict):
                raw_records.append(item)
            else:
                malformed_lines += 1

    return raw_records, input_hashes, malformed_lines, detected_ref_time


def _looks_like_jsonl(content: str) -> bool:
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    if len(lines) <= 1:
        return False
    return lines[0].startswith("{") and lines[0].endswith("}") and lines[1].startswith("{")


#: Record kinds that are page furniture, not reader comments. A Bilibili fetch returned a
#: navigation JSON dump tagged ``article`` -- empty author, no timestamp, a ``commonChannel``
#: list -- and analytics counted it as one more root comment, inflating roots to 8 and
#: author-uniqueness to 81.8% when the true sample was 10 (7 roots / 3 replies, 8 authors).
NON_COMMENT_KINDS = frozenset({"article", "metadata", "page", "navigation", "nav"})


def _is_non_comment_record(rec: dict[str, Any]) -> bool:
    """True when a record is page furniture rather than somebody's comment."""
    kind = str(rec.get("kind") or "").strip().lower()
    if kind not in NON_COMMENT_KINDS:
        return False
    # Only drop it when it also lacks the marks of a real comment.
    has_author = bool(str(rec.get("author") or rec.get("author_id") or "").strip())
    has_time = bool(str(rec.get("created_at") or rec.get("ctime") or "").strip())
    return not has_author or not has_time


def deduplicate_and_normalize(
    raw_records: list[dict[str, Any]], ref_time: datetime
) -> tuple[list[dict[str, Any]], int]:
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    duplicates = 0

    for rec in raw_records:
        if _is_non_comment_record(rec):
            continue
        platform = str(rec.get("platform") or "unknown").strip().lower() or "unknown"
        text = str(rec.get("text") if rec.get("text") is not None else rec.get("content") or "").strip()
        author = str(rec.get("author") or "").strip()
        author_id = str(rec.get("author_id") or "").strip()
        raw_id = rec.get("id")
        if raw_id is not None and str(raw_id).strip():
            cid = str(raw_id).strip()
        else:
            fallback = f"{platform}|{author_id or author}|{text}|{rec.get('created_at', '')}"
            cid = "anon_" + hashlib.sha256(fallback.encode("utf-8")).hexdigest()[:16]

        parent_id = rec.get("parent_id")
        parent_id = str(parent_id).strip() if parent_id is not None and str(parent_id).strip() else None
        root_id = rec.get("root_id")
        root_id = str(root_id).strip() if root_id is not None and str(root_id).strip() else cid
        raw_likes = rec.get("like_count")
        if raw_likes is None:
            for alt_k in ("likes", "like", "digg_count", "score", "upvotes"):
                if rec.get(alt_k) is not None:
                    raw_likes = rec.get(alt_k)
                    break
        like_count = safe_int(raw_likes, 0)
        reply_count = safe_int(rec.get("reply_count") if rec.get("reply_count") is not None else rec.get("rcount"), 0)
        created_raw = rec.get("created_at")
        parsed_dt = parse_timestamp(created_raw, ref_time)
        access_mode = str(rec.get("access_mode") or "unknown").strip() or "unknown"

        norm = {
            "id": cid,
            "parent_id": parent_id,
            "root_id": root_id,
            "platform": platform,
            "author": author,
            "author_id": author_id,
            "author_key": author_id or author or "anonymous",
            "text": text,
            "created_at": str(created_raw) if created_raw is not None else None,
            "parsed_dt": parsed_dt,
            "like_count": like_count,
            "reply_count": reply_count,
            "access_mode": access_mode,
            "source_url": rec.get("source_url"),
        }

        key = (platform, cid)
        if key in by_key:
            duplicates += 1
            if norm["like_count"] > by_key[key]["like_count"]:
                by_key[key] = norm
        else:
            by_key[key] = norm

    return list(by_key.values()), duplicates


def normalize_for_dedup(text: str) -> str:
    t = re.sub(r"https?://\S+", " ", text.lower())
    t = re.sub(r"[^\w\u4e00-\u9fff]+", "", t)
    return t


def extract_comment_terms(comments: list[dict[str, Any]]) -> tuple[list[set[str]], list[dict[str, Any]]]:
    """Zero-dependency CJK (2-4 char PMI+freq filtered) + English keyword extraction."""
    en_re = re.compile(r"[A-Za-z][A-Za-z0-9_'-]{2,}")
    zh_run_re = re.compile(r"[\u4e00-\u9fff]{2,}")

    en_doc_terms: list[set[str]] = []
    zh_char_counts: Counter[str] = Counter()
    zh_total_chars = 0
    zh_ngram_doc_sets: dict[str, set[int]] = defaultdict(set)
    zh_ngram_raw_counts: Counter[str] = Counter()

    for idx, c in enumerate(comments):
        text = c["text"]
        # English
        en_set: set[str] = set()
        for tok in en_re.findall(text):
            w = tok.strip("'-_").lower()
            if len(w) >= 3 and w not in EN_STOPWORDS and not w.isdigit():
                en_set.add(w)
        en_doc_terms.append(en_set)

        # Chinese runs
        for run in zh_run_re.findall(text):
            zh_char_counts.update(run)
            zh_total_chars += len(run)
            run_len = len(run)
            for n in (2, 3, 4):
                if run_len < n:
                    continue
                for i in range(run_len - n + 1):
                    gram = run[i : i + n]
                    if gram in ZH_STOP_PHRASES:
                        continue
                    if gram[0] in ZH_EDGE_STOPS or gram[-1] in ZH_EDGE_STOPS:
                        continue
                    if len(set(gram)) == 1:  # e.g. 哈哈哈哈
                        continue
                    zh_ngram_raw_counts[gram] += 1
                    zh_ngram_doc_sets[gram].add(idx)

    # Filter Chinese n-grams via frequency + PMI cohesion + super-gram subsumption
    min_df = 2 if len(comments) >= 10 else 1
    valid_zh_grams: dict[str, set[int]] = {}
    if zh_total_chars > 0:
        for gram, doc_set in zh_ngram_doc_sets.items():
            df = len(doc_set)
            if df < min_df:
                continue
            p_gram = zh_ngram_raw_counts[gram] / max(1, zh_total_chars)
            p_chars = 1.0
            for ch in gram:
                p_chars *= max(1, zh_char_counts[ch]) / zh_total_chars
            pmi = math.log2(p_gram / p_chars) if p_chars > 0 and p_gram > 0 else 0.0
            # Require positive cohesion; 3-4 char grams naturally have higher char-product PMI
            pmi_threshold = 1.0 if len(gram) == 2 else 2.5
            if pmi >= pmi_threshold or df >= max(4, int(len(comments) * 0.05)):
                valid_zh_grams[gram] = doc_set

        # Suppress shorter sub-grams that are mostly substrings of a retained longer gram
        longer_grams = sorted(valid_zh_grams.keys(), key=len, reverse=True)
        suppressed: set[str] = set()
        for g in longer_grams:
            if len(g) <= 2 or g in suppressed:
                continue
            g_count = zh_ngram_raw_counts[g]
            for sub_len in range(2, len(g)):
                for i in range(len(g) - sub_len + 1):
                    sub = g[i : i + sub_len]
                    if sub in valid_zh_grams and zh_ngram_raw_counts[sub] > 0:
                        if g_count / zh_ngram_raw_counts[sub] >= 0.75:
                            suppressed.add(sub)
        for s in suppressed:
            valid_zh_grams.pop(s, None)

    # Combine per-document terms
    doc_terms: list[set[str]] = [set(s) for s in en_doc_terms]
    for gram, doc_set in valid_zh_grams.items():
        for idx in doc_set:
            doc_terms[idx].add(gram)

    # Aggregate document frequency and like-weighted score
    term_df: Counter[str] = Counter()
    term_like_weighted: defaultdict[str, float] = defaultdict(float)
    term_like_sum: Counter[str] = Counter()

    for idx, terms in enumerate(doc_terms):
        likes = comments[idx]["like_count"]
        weight = 1.0 + math.log1p(likes)
        for t in terms:
            term_df[t] += 1
            term_like_weighted[t] += weight
            term_like_sum[t] += likes

    # Apply min_df to English terms as well
    candidates = [t for t, df in term_df.items() if df >= min_df]
    candidates.sort(key=lambda t: (term_df[t], term_like_weighted[t], t), reverse=True)

    top_keywords = [
        {
            "term": t,
            "doc_freq": term_df[t],
            "doc_share_pct": round(100.0 * term_df[t] / max(1, len(comments)), 2),
            "like_weighted_score": round(term_like_weighted[t], 2),
            "like_sum": term_like_sum[t],
        }
        for t in candidates[:20]
    ]
    return doc_terms, top_keywords


def build_topic_clusters(
    comments: list[dict[str, Any]],
    doc_terms: list[set[str]],
    top_keywords: list[dict[str, Any]],
    max_clusters: int = 6,
) -> list[dict[str, Any]]:
    if not comments or not top_keywords:
        return []

    term_to_docs: dict[str, set[int]] = defaultdict(set)
    for idx, terms in enumerate(doc_terms):
        for t in terms:
            term_to_docs[t].add(idx)

    # Select up to max_clusters diverse seed terms
    seeds: list[str] = []
    seed_sets: list[set[int]] = []
    for kw in top_keywords:
        term = kw["term"]
        docs = term_to_docs.get(term, set())
        if not docs:
            continue
        is_redundant = False
        for existing in seed_sets:
            inter = len(docs & existing)
            union = len(docs | existing)
            if union > 0 and (inter / union) >= 0.45:
                is_redundant = True
                break
        if not is_redundant:
            seeds.append(term)
            seed_sets.append(docs)
        if len(seeds) >= max_clusters:
            break

    if not seeds:
        return []

    # Assign each comment to best matching seed (prefer rarer/more specific seed on tie)
    seed_df = {s: len(term_to_docs[s]) for s in seeds}
    cluster_members: dict[str, list[int]] = defaultdict(list)
    for idx, terms in enumerate(doc_terms):
        matched = [s for s in seeds if s in terms]
        if matched:
            best_seed = min(matched, key=lambda s: (seed_df[s], seeds.index(s)))
            cluster_members[best_seed].append(idx)

    total_comments = len(comments)
    total_like_weight = sum(c["like_count"] + 1 for c in comments)

    clusters: list[dict[str, Any]] = []
    for cid, seed in enumerate(seeds, start=1):
        idxs = cluster_members.get(seed, [])
        if not idxs:
            continue
        member_comments = [comments[i] for i in idxs]
        member_comments_sorted = sorted(
            member_comments, key=lambda c: (c["like_count"], c["id"])
        )
        highest = member_comments_sorted[-1]
        med_idx = len(member_comments_sorted) // 2
        if len(member_comments_sorted) >= 2 and member_comments_sorted[med_idx]["id"] == highest["id"]:
            med_idx = max(0, med_idx - 1)
        median_c = member_comments_sorted[med_idx]

        co_terms: Counter[str] = Counter()
        for i in idxs:
            co_terms.update(doc_terms[i])
        top_cluster_terms = [t for t, _ in co_terms.most_common(6)]

        cluster_like_weight = sum(c["like_count"] + 1 for c in member_comments)
        clusters.append(
            {
                "cluster_id": f"C{cid}",
                "seed_term": seed,
                "label": " / ".join(top_cluster_terms[:3]),
                "comment_count": len(idxs),
                "share_pct": round(100.0 * len(idxs) / max(1, total_comments), 2),
                "like_weighted_share_pct": round(
                    100.0 * cluster_like_weight / max(1, total_like_weight), 2
                ),
                "top_terms": top_cluster_terms,
                "highest_like_quote": _quote_summary(highest),
                "median_like_quote": _quote_summary(median_c),
            }
        )

    clusters.sort(key=lambda x: x["comment_count"], reverse=True)
    return clusters


def _quote_summary(c: dict[str, Any]) -> dict[str, Any]:
    txt = re.sub(r"\s+", " ", c["text"]).strip()
    if len(txt) > 220:
        txt = txt[:217] + "..."
    return {
        "id": c["id"],
        "author": c["author"] or c["author_key"],
        "like_count": c["like_count"],
        "created_at": c["created_at"],
        "text": txt,
    }


def compute_stance_signals(comments: list[dict[str, Any]]) -> dict[str, Any]:
    en_word_re = re.compile(r"[A-Za-z']+")
    unweighted = Counter({k: 0 for k in ("supportive", "critical", "questioning", "neutral_or_mixed")})
    like_weighted = Counter({k: 0 for k in ("supportive", "critical", "questioning", "neutral_or_mixed")})
    raw_likes = Counter({k: 0 for k in ("supportive", "critical", "questioning", "neutral_or_mixed")})

    for c in comments:
        text = c["text"]
        words = {w.lower().strip("'") for w in en_word_re.findall(text)}

        sup_hits = len(words & STANCE_SUPPORTIVE_EN) + sum(1 for cue in STANCE_SUPPORTIVE_ZH if cue in text)
        crit_hits = len(words & STANCE_CRITICAL_EN) + sum(1 for cue in STANCE_CRITICAL_ZH if cue in text)
        q_hits = (
            len(words & STANCE_QUESTIONING_EN)
            + sum(1 for cue in STANCE_QUESTIONING_ZH if cue in text)
            + (1 if ("?" in text or "？" in text) else 0)
        )

        if sup_hits > 0 and crit_hits > 0:
            label = "neutral_or_mixed"
        elif sup_hits > 0:
            label = "supportive"
        elif crit_hits > 0:
            label = "critical"
        elif q_hits > 0:
            label = "questioning"
        else:
            label = "neutral_or_mixed"

        unweighted[label] += 1
        like_weighted[label] += c["like_count"] + 1
        raw_likes[label] += c["like_count"]

    total_n = max(1, len(comments))
    total_lw = max(1, sum(like_weighted.values()))
    return {
        "method": "lexicon_heuristic_not_ground_truth",
        "caveat": (
            "词典启发式信号仅用于粗粒度结构扫描（无法识别反讽、语境反转或隐喻），"
            "严禁直接作为最终立场结论；请结合 stratified-sample.jsonl 进行人工/LLM 质性编码复核。"
        ),
        "unweighted_counts": dict(unweighted),
        "unweighted_shares_pct": {k: round(100.0 * v / total_n, 2) for k, v in unweighted.items()},
        "like_weighted_counts": dict(like_weighted),
        "like_weighted_shares_pct": {k: round(100.0 * v / total_lw, 2) for k, v in like_weighted.items()},
        "raw_like_sums": dict(raw_likes),
    }


def compute_temporal_and_bursts(
    comments: list[dict[str, Any]], bucket_mode: str = "auto"
) -> dict[str, Any]:
    parsed = [(c, c["parsed_dt"]) for c in comments if c["parsed_dt"] is not None]
    unparsed_count = len(comments) - len(parsed)
    if not parsed:
        return {
            "bucket_granularity": bucket_mode if bucket_mode != "auto" else "day",
            "parsed_timestamps": 0,
            "unparsed_timestamps": unparsed_count,
            "time_span_hours": 0.0,
            "mean_per_bucket": 0.0,
            "stdev_per_bucket": 0.0,
            "buckets": [],
            "bursts": [],
        }

    dts = [dt for _, dt in parsed]
    min_dt, max_dt = min(dts), max(dts)
    span_hours = (max_dt - min_dt).total_seconds() / 3600.0

    if bucket_mode == "auto":
        granularity = "hour" if span_hours <= 72.0 else "day"
    else:
        granularity = bucket_mode

    fmt = "%Y-%m-%d %H:00" if granularity == "hour" else "%Y-%m-%d"
    bucket_counts: Counter[str] = Counter()
    bucket_likes: Counter[str] = Counter()
    for c, dt in parsed:
        bkey = dt.strftime(fmt)
        bucket_counts[bkey] += 1
        bucket_likes[bkey] += c["like_count"]

    sorted_keys = sorted(bucket_counts.keys())
    counts = [bucket_counts[k] for k in sorted_keys]
    mean_c = statistics.mean(counts) if counts else 0.0
    stdev_c = statistics.pstdev(counts) if len(counts) >= 2 else 0.0

    buckets: list[dict[str, Any]] = []
    bursts: list[dict[str, Any]] = []
    for k in sorted_keys:
        cnt = bucket_counts[k]
        z = (cnt - mean_c) / stdev_c if stdev_c > 0 else 0.0
        is_burst = bool(z >= 2.0 and cnt >= 5)
        entry = {
            "bucket": k,
            "count": cnt,
            "like_sum": bucket_likes[k],
            "z_score": round(z, 3),
            "is_burst": is_burst,
        }
        buckets.append(entry)
        if is_burst:
            bursts.append(entry)

    return {
        "bucket_granularity": granularity,
        "parsed_timestamps": len(parsed),
        "unparsed_timestamps": unparsed_count,
        "min_timestamp": min_dt.isoformat(),
        "max_timestamp": max_dt.isoformat(),
        "time_span_hours": round(span_hours, 2),
        "mean_per_bucket": round(mean_c, 3),
        "stdev_per_bucket": round(stdev_c, 3),
        "buckets": buckets,
        "bursts": bursts,
    }


def detect_anomalies(
    comments: list[dict[str, Any]], temporal: dict[str, Any]
) -> dict[str, Any]:
    norm_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    author_comments: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for c in comments:
        norm_txt = normalize_for_dedup(c["text"])
        if len(norm_txt) >= 4:
            norm_groups[norm_txt].append(c)
        author_comments[c["author_key"]].append(c)

    burst_buckets = {b["bucket"] for b in temporal.get("bursts", [])}
    granularity = temporal.get("bucket_granularity", "day")
    bfmt = "%Y-%m-%d %H:00" if granularity == "hour" else "%Y-%m-%d"

    near_dup_clusters: list[dict[str, Any]] = []
    bursty_dup_clusters: list[dict[str, Any]] = []

    for norm_txt, items in norm_groups.items():
        if len(items) < 3:
            continue
        unique_authors = len({x["author_key"] for x in items})
        dts = sorted(x["parsed_dt"] for x in items if x["parsed_dt"] is not None)
        span_s = (dts[-1] - dts[0]).total_seconds() if len(dts) >= 2 else None

        in_burst = sum(1 for dt in dts if dt.strftime(bfmt) in burst_buckets)
        is_bursty = bool(
            (span_s is not None and span_s <= 3600.0)
            or (len(dts) >= 3 and in_burst / len(dts) >= 0.5)
        )
        entry = {
            "normalized_text": norm_txt[:80],
            "sample_text": re.sub(r"\s+", " ", items[0]["text"]).strip()[:140],
            "count": len(items),
            "unique_authors": unique_authors,
            "time_span_seconds": round(span_s, 1) if span_s is not None else None,
            "is_bursty_concentration": is_bursty,
            "sample_ids": [x["id"] for x in items[:10]],
        }
        near_dup_clusters.append(entry)
        if is_bursty:
            bursty_dup_clusters.append(entry)

    near_dup_clusters.sort(key=lambda x: x["count"], reverse=True)

    repeat_authors: list[dict[str, Any]] = []
    for akey, items in author_comments.items():
        if akey == "anonymous" or len(items) < 5:
            continue
        unique_texts = len({normalize_for_dedup(x["text"]) for x in items})
        dup_ratio = round(1.0 - (unique_texts / len(items)), 3)
        repeat_authors.append(
            {
                "author_key": akey,
                "author": items[0]["author"] or akey,
                "comment_count": len(items),
                "unique_texts": unique_texts,
                "duplicate_ratio": dup_ratio,
            }
        )
    repeat_authors.sort(key=lambda x: x["comment_count"], reverse=True)

    if bursty_dup_clusters or len(near_dup_clusters) >= 5:
        level = "high"
    elif near_dup_clusters or len(repeat_authors) >= 3:
        level = "moderate"
    elif repeat_authors:
        level = "low"
    else:
        level = "none"

    return {
        "anomaly_level": level,
        "near_duplicate_cluster_count": len(near_dup_clusters),
        "bursty_duplicate_cluster_count": len(bursty_dup_clusters),
        "rapid_repeat_author_count": len(repeat_authors),
        "near_duplicate_clusters": near_dup_clusters[:20],
        "rapid_repeat_authors": repeat_authors[:20],
    }


def build_stratified_sample(
    comments: list[dict[str, Any]], sample_size: int, seed: int
) -> list[dict[str, Any]]:
    if not comments or sample_size <= 0:
        return []
    target = min(sample_size, len(comments))
    rng = random.Random(seed)

    by_likes = sorted(comments, key=lambda c: (c["like_count"], c["id"]), reverse=True)
    n = len(by_likes)

    top_cut = max(1, int(math.ceil(n * 0.15)))
    p25_idx = int(n * 0.25)
    p75_idx = max(p25_idx + 1, int(math.ceil(n * 0.75)))

    top_pool = by_likes[:top_cut]
    median_pool = by_likes[p25_idx:p75_idx] if n >= 4 else by_likes

    # Recent pool if timestamps available, else tail-like pool
    with_ts = [c for c in comments if c["parsed_dt"] is not None]
    if with_ts:
        recent_sorted = sorted(with_ts, key=lambda c: (c["parsed_dt"], c["id"]), reverse=True)
        tail_pool = recent_sorted[: max(1, int(math.ceil(len(recent_sorted) * 0.3)))]
    else:
        tail_pool = list(reversed(by_likes))[: max(1, int(math.ceil(n * 0.3)))]

    per_stratum = target // 3
    rem = target - per_stratum * 3
    quotas = [
        ("top_liked", top_pool, per_stratum + (1 if rem > 0 else 0)),
        ("median_liked", median_pool, per_stratum + (1 if rem > 1 else 0)),
        ("recent_or_tail", tail_pool, per_stratum),
    ]

    selected_ids: set[str] = set()
    sampled: list[dict[str, Any]] = []

    for stratum_name, pool, quota in quotas:
        avail = [c for c in pool if c["id"] not in selected_ids]
        if not avail or quota <= 0:
            continue
        k = min(quota, len(avail))
        chosen = rng.sample(avail, k)
        for c in chosen:
            selected_ids.add(c["id"])
            sampled.append(_export_sample_record(c, stratum_name, seed))

    # Top up from remaining corpus if any stratum was short
    if len(sampled) < target:
        remaining = [c for c in by_likes if c["id"] not in selected_ids]
        k = min(target - len(sampled), len(remaining))
        for c in rng.sample(remaining, k):
            selected_ids.add(c["id"])
            sampled.append(_export_sample_record(c, "backfill_random", seed))

    return sampled


def _export_sample_record(c: dict[str, Any], stratum: str, seed: int) -> dict[str, Any]:
    return {
        "id": c["id"],
        "parent_id": c["parent_id"],
        "root_id": c["root_id"],
        "platform": c["platform"],
        "author": c["author"],
        "author_id": c["author_id"],
        "text": c["text"],
        "created_at": c["created_at"],
        "like_count": c["like_count"],
        "reply_count": c["reply_count"],
        "access_mode": c["access_mode"],
        "_sample_stratum": stratum,
        "_sample_seed": seed,
    }


def render_timeline_svg(temporal: dict[str, Any], total_unique: int) -> str:
    width, height = 920, 360
    pad_l, pad_r, pad_t, pad_b = 64, 30, 58, 74
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    buckets = temporal.get("buckets", [])
    granularity = temporal.get("bucket_granularity", "day")
    burst_count = len(temporal.get("bursts", []))

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">',
        f'  <rect width="{width}" height="{height}" fill="#ffffff" rx="8"/>',
        f'  <text x="{pad_l}" y="26" font-size="16" font-weight="700" fill="#0f172a">Comment Volume Timeline ({html.escape(granularity)} buckets)</text>',
        f'  <text x="{pad_l}" y="44" font-size="12" fill="#475569">Unique comments: {total_unique} | Parsed timestamps: {temporal.get("parsed_timestamps", 0)} | Bursts (z &gt;= 2.0, n &gt;= 5): {burst_count}</text>',
    ]

    # Legend
    lines.extend([
        f'  <rect x="{width - 230}" y="16" width="12" height="12" fill="#3b82f6" rx="2"/>',
        f'  <text x="{width - 212}" y="26" font-size="11" fill="#334155">Normal</text>',
        f'  <rect x="{width - 145}" y="16" width="12" height="12" fill="#ef4444" rx="2"/>',
        f'  <text x="{width - 127}" y="26" font-size="11" fill="#334155">Burst (z&gt;=2)</text>',
    ])

    if not buckets:
        lines.append(
            f'  <text x="{width / 2:.1f}" y="{height / 2:.1f}" text-anchor="middle" font-size="14" fill="#64748b">No parseable timestamps available for timeline visualization.</text>'
        )
        lines.append("</svg>")
        return "\n".join(lines) + "\n"

    max_count = max(b["count"] for b in buckets) or 1
    # Y-axis gridlines (4 steps)
    for step in range(5):
        val = max_count * step / 4.0
        y = pad_t + plot_h - (plot_h * step / 4.0)
        lines.append(
            f'  <line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        lines.append(
            f'  <text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#64748b">{int(round(val))}</text>'
        )

    # Axes
    lines.append(
        f'  <line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>'
    )
    lines.append(
        f'  <line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{width - pad_r}" y2="{pad_t + plot_h}" stroke="#94a3b8" stroke-width="1.2"/>'
    )

    n = len(buckets)
    slot_w = plot_w / n
    bar_w = max(2.0, min(42.0, slot_w * 0.72))
    label_step = max(1, math.ceil(n / 10))

    for i, b in enumerate(buckets):
        cnt = b["count"]
        bh = (cnt / max_count) * plot_h
        x = pad_l + i * slot_w + (slot_w - bar_w) / 2.0
        y = pad_t + plot_h - bh
        color = "#ef4444" if b["is_burst"] else "#3b82f6"
        lines.append(
            f'  <rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{max(1.0, bh):.1f}" fill="{color}" rx="2">'
            f'<title>{html.escape(b["bucket"])}: {cnt} comments (z={b["z_score"]})</title></rect>'
        )
        if b["is_burst"]:
            lines.append(
                f'  <text x="{x + bar_w / 2:.1f}" y="{max(pad_t + 10, y - 4):.1f}" text-anchor="middle" font-size="10" font-weight="700" fill="#b91c1c">{cnt}</text>'
            )
        if i % label_step == 0 or i == n - 1:
            lbl = b["bucket"]
            if len(lbl) > 10:
                lbl = lbl[5:]  # MM-DD HH:00
            lx = x + bar_w / 2.0
            ly = pad_t + plot_h + 16
            lines.append(
                f'  <text x="{lx:.1f}" y="{ly:.1f}" text-anchor="end" font-size="10" fill="#475569" transform="rotate(-30 {lx:.1f} {ly:.1f})">{html.escape(lbl)}</text>'
            )

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def render_markdown_report(analytics: dict[str, Any]) -> str:
    c = analytics["corpus_metrics"]
    t = analytics["temporal_evolution"]
    st = analytics["stance_signals"]
    an = analytics["anomaly_signals"]
    clusters = analytics["topic_clusters"]
    kws = analytics["top_keywords"]

    lines = [
        "# 全量评论定量分析报告",
        "",
        f"- **生成时间**: `{analytics['generated_at']}`",
        f"- **唯一评论总数**: `{c['total_unique_comments']}`（原始记录 `{c['total_raw_records']}`，去重 `{c['duplicate_records_removed']}`，畸形行 `{c['malformed_lines']}`）",
        f"- **结构分布**: 主评论 `{c['roots']}` / 回复 `{c['replies']}`（回复占比 `{c['reply_ratio'] * 100:.1f}%`）",
        f"- **平台分布**: `{json.dumps(c['platforms'], ensure_ascii=False)}`",
        f"- **访问模式**: `{json.dumps(c['access_modes'], ensure_ascii=False)}`",
        "",
        "## 1. 语料与抽样偏差指标",
        "",
        "| 指标 | 数值 | 说明 |",
        "| --- | ---: | --- |",
        f"| 唯一作者数 | {c['unique_authors']} | 作者唯一度 `{c['author_uniqueness_ratio'] * 100:.1f}%` |",
        f"| 点赞基尼系数 (Gini) | {c['like_stats']['gini_likes']:.4f} | 越接近 1 表示头部高赞垄断越强 |",
        f"| 点赞均值 / 中位数 / P90 / 最大值 | {c['like_stats']['mean']:.1f} / {c['like_stats']['median']:.1f} / {c['like_stats']['p90']:.1f} / {c['like_stats']['max']} | 高赞与普通评论差异 |",
        f"| 作者发帖频次基尼系数 | {c['author_post_frequency']['gini_author_posts']:.4f} | 衡量少数活跃作者主导程度 |",
        f"| Top-10 作者发言占比 | {c['author_post_frequency']['top_10_author_share'] * 100:.2f}% | 前 10 活跃作者占全量比例 |",
        "",
        "## 2. 时间演化与突发检测",
        "",
        f"- **分桶粒度**: `{t['bucket_granularity']}` | 已解析时间 `{t['parsed_timestamps']}` / 未解析 `{t['unparsed_timestamps']}` | 时间跨度 `{t['time_span_hours']}` 小时",
        f"- **桶均值 / 标准差**: `{t['mean_per_bucket']}` / `{t['stdev_per_bucket']}` | **突发桶数 (z >= 2.0 且 n >= 5)**: `{len(t['bursts'])}`",
        "",
        "![评论时间演化图](timeline.svg)",
        "",
    ]

    if t["bursts"]:
        lines.extend([
            "| 突发时间桶 | 评论数 | 点赞总和 | Z-Score |",
            "| --- | ---: | ---: | ---: |",
        ])
        for b in t["bursts"]:
            lines.append(f"| `{b['bucket']}` | {b['count']} | {b['like_sum']} | {b['z_score']:.2f} |")
        lines.append("")

    lines.extend([
        "## 3. 高频主题词（Top 20）",
        "",
        "| 排名 | 关键词/短语 | 文档频次 | 覆盖率 | 点赞加权分 |",
        "| ---: | --- | ---: | ---: | ---: |",
    ])
    for idx, kw in enumerate(kws, start=1):
        lines.append(
            f"| {idx} | `{kw['term']}` | {kw['doc_freq']} | {kw['doc_share_pct']:.2f}% | {kw['like_weighted_score']:.1f} |"
        )
    lines.append("")

    lines.extend(["## 4. 轻量主题聚类（兼顾高赞与中位数代表引文）", ""])
    if not clusters:
        lines.append("_未检测到足够高频的主题聚类。_\n")
    else:
        for cl in clusters:
            hq = cl["highest_like_quote"]
            mq = cl["median_like_quote"]
            lines.extend([
                f"### {cl['cluster_id']}: {cl['label']}",
                f"- **评论数**: `{cl['comment_count']}`（占全量 `{cl['share_pct']:.2f}%`，点赞加权占比 `{cl['like_weighted_share_pct']:.2f}%`）",
                f"- **核心词**: `{', '.join(cl['top_terms'])}`",
                f"- **最高赞代表** (`likes={hq['like_count']}`, `{hq['author']}`): > {hq['text']}",
                f"- **中位数赞代表** (`likes={mq['like_count']}`, `{mq['author']}`): > {mq['text']}",
                "",
            ])

    lines.extend([
        "## 5. 词典立场信号（启发式参考）",
        "",
        f"> **方法论声明 (`{st['method']}`)**: {st['caveat']}",
        "",
        "| 立场类别 | 未加权条数 | 未加权占比 | 点赞加权占比 | 原始点赞总和 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for k in ("supportive", "critical", "questioning", "neutral_or_mixed"):
        lines.append(
            f"| `{k}` | {st['unweighted_counts'][k]} | {st['unweighted_shares_pct'][k]:.2f}% | "
            f"{st['like_weighted_shares_pct'][k]:.2f}% | {st['raw_like_sums'][k]} |"
        )
    lines.append("")

    lines.extend([
        "## 6. 协同 / 刷屏 / 水军异常信号",
        "",
        f"- **异常等级**: `{an['anomaly_level']}`",
        f"- **近似重复文案簇 (>=3 次)**: `{an['near_duplicate_cluster_count']}`（其中突发聚集 `{an['bursty_duplicate_cluster_count']}` 个）",
        f"- **高频重复发言作者 (>=5 条)**: `{an['rapid_repeat_author_count']}`",
        "",
    ])
    if an["near_duplicate_clusters"]:
        lines.extend([
            "| 重复次数 | 唯一作者数 | 突发聚集 | 样例文本 |",
            "| ---: | ---: | :---: | --- |",
        ])
        for dup in an["near_duplicate_clusters"][:10]:
            flag = "YES" if dup["is_bursty_concentration"] else "no"
            safe_txt = dup["sample_text"].replace("|", "\\|")
            lines.append(f"| {dup['count']} | {dup['unique_authors']} | {flag} | {safe_txt} |")
        lines.append("")

    lines.extend([
        "## 7. 无偏分层抽样（供质性编码使用）",
        "",
        f"- 已按确定性种子导出 `{analytics['stratified_sample']['exported_count']}` 条评论至 `stratified-sample.jsonl`（`seed={analytics['stratified_sample']['seed']}`），覆盖高赞层、中位数层与近期/尾部层，避免只看热评导致的樱桃采摘偏差。",
        "",
    ])
    return "\n".join(lines)


def run_analytics(
    input_paths: list[Path],
    output_dir: Path,
    sample_size: int = 30,
    seed: int = 42,
    bucket: str = "auto",
) -> dict[str, Any]:
    raw_records, input_hashes, malformed_lines, detected_ref_time = load_records(input_paths)
    ref_time = detected_ref_time or datetime.now(timezone.utc)
    comments, duplicates = deduplicate_and_normalize(raw_records, ref_time)

    total = len(comments)
    roots = sum(1 for c in comments if not c["parent_id"] or c["parent_id"] == c["id"])
    replies = total - roots
    platforms = dict(Counter(c["platform"] for c in comments))
    access_modes = dict(Counter(c["access_mode"] for c in comments))

    author_counts = Counter(c["author_key"] for c in comments)
    unique_authors = len(author_counts)
    top10_sum = sum(cnt for _, cnt in author_counts.most_common(10))

    likes_sorted = sorted(c["like_count"] for c in comments)
    like_stats = {
        "total_likes": sum(likes_sorted),
        "mean": round(statistics.mean(likes_sorted), 3) if likes_sorted else 0.0,
        "median": round(statistics.median(likes_sorted), 3) if likes_sorted else 0.0,
        "p90": round(percentile(likes_sorted, 0.9), 3) if likes_sorted else 0.0,
        "max": likes_sorted[-1] if likes_sorted else 0,
        "gini_likes": gini_coefficient(likes_sorted),
    }

    corpus_metrics = {
        "total_raw_records": len(raw_records),
        "malformed_lines": malformed_lines,
        "duplicate_records_removed": duplicates,
        "total_unique_comments": total,
        "roots": roots,
        "replies": replies,
        "reply_ratio": round(replies / total, 4) if total else 0.0,
        "platforms": platforms,
        "access_modes": access_modes,
        "unique_authors": unique_authors,
        "author_uniqueness_ratio": round(unique_authors / total, 4) if total else 0.0,
        "like_stats": like_stats,
        "author_post_frequency": {
            "gini_author_posts": gini_coefficient(list(author_counts.values())),
            "top_10_author_share": round(top10_sum / total, 4) if total else 0.0,
        },
    }

    temporal = compute_temporal_and_bursts(comments, bucket_mode=bucket)
    doc_terms, top_keywords = extract_comment_terms(comments)
    topic_clusters = build_topic_clusters(comments, doc_terms, top_keywords, max_clusters=6)
    stance_signals = compute_stance_signals(comments)
    anomaly_signals = detect_anomalies(comments, temporal)
    sampled = build_stratified_sample(comments, sample_size=sample_size, seed=seed)

    output_dir.mkdir(parents=True, exist_ok=True)
    analytics_path = output_dir / "analytics.json"
    report_path = output_dir / "analytics-report.md"
    sample_path = output_dir / "stratified-sample.jsonl"
    svg_path = output_dir / "timeline.svg"

    analytics = {
        "schema": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "reference_time": ref_time.isoformat(),
        "input_hashes": input_hashes,
        "corpus_metrics": corpus_metrics,
        "temporal_evolution": temporal,
        "top_keywords": top_keywords,
        "topic_clusters": topic_clusters,
        "stance_signals": stance_signals,
        "anomaly_signals": anomaly_signals,
        "stratified_sample": {
            "seed": seed,
            "requested_size": sample_size,
            "exported_count": len(sampled),
            "stratum_counts": dict(Counter(s["_sample_stratum"] for s in sampled)),
            "file": str(sample_path),
        },
    }

    analytics_path.write_text(json.dumps(analytics, ensure_ascii=False, indent=2), encoding="utf-8")
    svg_path.write_text(render_timeline_svg(temporal, total), encoding="utf-8")
    report_path.write_text(render_markdown_report(analytics), encoding="utf-8")
    with sample_path.open("w", encoding="utf-8") as f:
        for rec in sampled:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "output_dir": str(output_dir),
        "total_unique_comments": total,
        "roots": roots,
        "replies": replies,
        "gini_likes": like_stats["gini_likes"],
        "burst_count": len(temporal["bursts"]),
        "cluster_count": len(topic_clusters),
        "anomaly_level": anomaly_signals["anomaly_level"],
        "sample_size_exported": len(sampled),
        "files": {
            "analytics_json": str(analytics_path),
            "report_md": str(report_path),
            "stratified_sample_jsonl": str(sample_path),
            "timeline_svg": str(svg_path),
        },
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Full-Corpus Quantitative Comment Analytics Pipeline (deep-research-loop 3.0.0)"
    )
    parser.add_argument(
        "--input",
        action="append",
        required=True,
        help="Path to comments.jsonl or receipt.json (may be repeated)",
    )
    parser.add_argument("--output-dir", required=True, help="Directory to write analytics artifacts")
    parser.add_argument("--sample-size", type=int, default=30, help="Stratified sample size (default: 30)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42)")
    parser.add_argument(
        "--bucket",
        choices=("auto", "hour", "day"),
        default="auto",
        help="Temporal bucket granularity (default: auto)",
    )
    args = parser.parse_args(argv)

    input_paths = [Path(p) for p in args.input]
    for p in input_paths:
        if not p.exists():
            print(json.dumps({"ok": False, "error": f"Input file not found: {p}"}, ensure_ascii=False))
            return 2

    summary = run_analytics(
        input_paths=input_paths,
        output_dir=Path(args.output_dir),
        sample_size=args.sample_size,
        seed=args.seed,
        bucket=args.bucket,
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
