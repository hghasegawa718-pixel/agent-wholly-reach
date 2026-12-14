"""Human- and pipeline-friendly formatters (Markdown / CSV / JSONL) for AWR envelopes.

Pure stdlib; never mutates the underlying envelope. JSONL output is directly
compatible with ``research_comment_analytics.py --input comments.jsonl``.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any


def _author(row: dict[str, Any]) -> str:
    for key in ("author", "username", "user", "nickname", "screen_name", "author_name"):
        val = row.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
        if isinstance(val, dict):
            for sub in ("nickname", "name", "username", "screen_name"):
                sv = val.get(sub)
                if isinstance(sv, str) and sv.strip():
                    return sv.strip()
    authors = row.get("authors")
    if isinstance(authors, list) and authors:
        return ", ".join(str(a) for a in authors[:3])
    return ""


def _text(row: dict[str, Any]) -> str:
    for key in ("text", "content", "body", "snippet", "title", "description"):
        val = row.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _likes(row: dict[str, Any]) -> int:
    for key in ("likes", "like_count", "like", "digg_count", "score", "upvotes", "citations"):
        val = row.get(key)
        if isinstance(val, int):
            return val
        if isinstance(val, str) and val.isdigit():
            return int(val)
    return 0


def _created(row: dict[str, Any]) -> str:
    for key in ("created_at", "time", "published", "timestamp", "year", "date"):
        val = row.get(key)
        if val not in (None, ""):
            return str(val)
    return ""


def extract_rows(envelope: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten items from get, search, or get-many envelopes into normalized rows."""
    schema = str(envelope.get("schema") or "")
    platform = str(envelope.get("platform") or "")
    url = str(envelope.get("url") or "")
    rows: list[dict[str, Any]] = []

    if schema == "awr-get-many-v1":
        for sub in envelope.get("results") or []:
            if isinstance(sub, dict):
                rows.extend(extract_rows(sub))
        return rows

    access_mode = "anonymous" if envelope.get("login_free") else str(envelope.get("access_mode") or "unknown")
    for item in envelope.get("items") or []:
        if not isinstance(item, dict):
            continue
        likes_val = _likes(item)
        rows.append({
            "id": str(item.get("id") or ""),
            "kind": str(item.get("kind") or envelope.get("item_kind") or "item"),
            "platform": str(item.get("source") or platform),
            "author": _author(item),
            "created_at": _created(item),
            "likes": likes_val,
            "like_count": likes_val,
            "parent_id": str(item.get("parent_id") or item.get("root_id") or ""),
            "access_mode": str(item.get("access_mode") or access_mode),
            "title": str(item.get("title") or ""),
            "url": str(item.get("url") or url),
            "text": _text(item),
        })
    for idx, doc in enumerate(envelope.get("documents") or []):
        if not isinstance(doc, dict):
            continue
        body = str(doc.get("body_preview") or doc.get("title") or "").strip()
        if body:
            rows.append({
                "id": f"doc-{idx + 1}",
                "kind": str(doc.get("kind") or "document"),
                "platform": platform,
                "author": str(doc.get("author") or doc.get("uploader") or ""),
                "created_at": "",
                "likes": 0,
                "like_count": 0,
                "parent_id": "",
                "access_mode": access_mode,
                "title": str(doc.get("title") or ""),
                "url": str(doc.get("url") or url),
                "text": body,
            })
    return rows


def render_jsonl(envelope: dict[str, Any]) -> str:
    rows = extract_rows(envelope)
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else "")


def render_csv(envelope: dict[str, Any]) -> str:
    rows = extract_rows(envelope)
    buf = io.StringIO()
    cols = ["id", "kind", "platform", "author", "created_at", "likes", "parent_id", "title", "url", "text"]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue()


def render_markdown(envelope: dict[str, Any]) -> str:
    schema = str(envelope.get("schema") or "awr")
    status = str(envelope.get("status") or ("ok" if envelope.get("ok") else "error"))
    lines: list[str] = []

    if schema == "awr-get-many-v1":
        lines.append(f"# AWR 批量采集摘要（{envelope.get('succeeded', 0)}/{envelope.get('total', 0)} 成功）")
        lines.append("")
        for idx, sub in enumerate(envelope.get("results") or [], 1):
            if not isinstance(sub, dict):
                continue
            lines.append(f"## {idx}. {sub.get('url') or '(unknown)'} — `{sub.get('status')}` ({sub.get('result_count', 0)} 条)")
            if sub.get("stop_reason"):
                lines.append(f"- 边界信号：`{sub['stop_reason']}` {sub.get('stop_hint') or ''}")
            for row in extract_rows(sub)[:10]:
                who = f"**{row['author']}**" if row["author"] else f"`{row['id']}`"
                snippet = row["text"].replace("\n", " ")[:240]
                lines.append(f"- [{row['kind']}] {who}（赞 {row['likes']}）：{snippet}")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    title = envelope.get("url") or envelope.get("query") or schema
    lines.append(f"# {title}")
    lines.append("")
    meta_parts = [f"状态: `{status}`", f"条数: `{envelope.get('result_count', 0)}`",
                  f"完备性: `complete={str(bool(envelope.get('complete'))).lower()}`"]
    if envelope.get("platform"):
        meta_parts.insert(0, f"平台: `{envelope['platform']}`")
    if envelope.get("stop_reason"):
        meta_parts.append(f"边界: `{envelope['stop_reason']}`")
    if envelope.get("access_mode") and envelope["access_mode"] != "anonymous":
        # Surface sessions that are NOT anonymous coverage (escalation L2+).
        meta_parts.append(f"会话: `{envelope['access_mode']}`")
    lines.append(" · ".join(meta_parts))
    if envelope.get("stop_hint"):
        lines.append(f"\n> {envelope['stop_hint']}")
    if envelope.get("error"):
        err = envelope["error"]
        msg = err.get("code") if isinstance(err, dict) else str(err)
        hint = err.get("hint") if isinstance(err, dict) else ""
        lines.append(f"\n> 错误：`{msg}` {hint or ''}")
    lines.append("")

    docs = envelope.get("documents") or []
    if docs:
        lines.append("## 正文 / 元数据")
        for d in docs:
            if not isinstance(d, dict):
                continue
            if d.get("title"):
                lines.append(f"### {d['title']}")
            if d.get("body_preview"):
                lines.append(d["body_preview"])
            lines.append("")

    psummary = envelope.get("platforms_summary") or []
    if psummary:
        lines.append("## 平台检索状态")
        lines.append("")
        lines.append("| 平台 | 状态 | 命中数 | 边界信号 | 耗时(s) |")
        lines.append("|---|---|---:|---|---:|")
        for p in psummary:
            if not isinstance(p, dict):
                continue
            lines.append(
                f"| `{p.get('platform', '')}` | `{p.get('status', '')}` | "
                f"{p.get('count', 0)} | `{p.get('stop_reason') or '-'}` | "
                f"{p.get('elapsed_seconds', '')} |"
            )
        lines.append("")

    rows = [r for r in extract_rows(envelope) if not r["id"].startswith("doc-")]
    if rows:
        lines.append(f"## 内容列表（共 {len(rows)} 条）")
        lines.append("")
        for idx, r in enumerate(rows, 1):
            head = f"{idx}. **[{r['kind']}]**"
            if r["title"]:
                head += f" {r['title']}"
            if r["author"]:
                head += f" — {r['author']}"
            if r["likes"]:
                head += f"（👍 {r['likes']}）"
            if r["created_at"]:
                head += f" · `{r['created_at']}`"
            lines.append(head)
            if r["url"] and r["url"] != str(envelope.get("url") or ""):
                lines.append(f"   - 链接：{r['url']}")
            body = r["text"].replace("\r\n", "\n").strip()
            if body and body != r["title"].strip():
                preview = body if len(body) <= 600 else body[:600] + "…"
                for bl in preview.splitlines()[:6]:
                    lines.append(f"   > {bl}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def format_output(envelope: dict[str, Any], fmt: str) -> str:
    if fmt == "md":
        return render_markdown(envelope)
    if fmt == "csv":
        return render_csv(envelope)
    if fmt == "jsonl":
        return render_jsonl(envelope)
    return json.dumps(envelope, ensure_ascii=False)


def save_output(path_str: str, content: str) -> Path:
    dest = Path(path_str).expanduser().resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    return dest
