#!/usr/bin/env python3
"""Cross-Task Source Reputation & Terminology Knowledge Base (SQLite).

Persists institutional source reputation, cross-lingual terminology mappings,
and primary database registries so research quality compounds across tasks.

Default DB: %USERPROFILE%\\.deep-research-loop\\source-memory.sqlite
Override via --db or environment variable DRL_SOURCE_MEMORY_DB.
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
import datetime as dt
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

VALID_TIERS = (
    "primary_official",
    "peer_reviewed",
    "independent_investigative",
    "mainstream_secondary",
    "aggregator_repost",
    "low_reliability",
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sources_reputation (
    domain_or_org TEXT PRIMARY KEY,
    tier TEXT NOT NULL CHECK (tier IN (
        'primary_official',
        'peer_reviewed',
        'independent_investigative',
        'mainstream_secondary',
        'aggregator_repost',
        'low_reliability'
    )),
    category TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    retraction_incidents INTEGER DEFAULT 0,
    verified_at TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS terminology (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    term_zh TEXT DEFAULT '',
    term_en TEXT DEFAULT '',
    term_local TEXT DEFAULT '',
    local_lang TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS primary_dbs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    access_mode TEXT DEFAULT 'public_api',
    notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sources_tier ON sources_reputation(tier);
CREATE INDEX IF NOT EXISTS idx_sources_cat ON sources_reputation(category);
CREATE INDEX IF NOT EXISTS idx_terms_domain ON terminology(domain);
CREATE INDEX IF NOT EXISTS idx_dbs_domain ON primary_dbs(domain);
"""


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_db_path(db_arg: str | None = None) -> Path:
    if db_arg:
        return Path(db_arg).expanduser()
    env_db = os.environ.get("DRL_SOURCE_MEMORY_DB")
    if env_db:
        return Path(env_db).expanduser()
    return Path.home() / ".deep-research-loop" / "source-memory.sqlite"


def open_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def cmd_init(db_path: Path) -> dict[str, Any]:
    with open_db(db_path) as conn:
        counts = {
            "sources_reputation": conn.execute("SELECT COUNT(*) FROM sources_reputation").fetchone()[0],
            "terminology": conn.execute("SELECT COUNT(*) FROM terminology").fetchone()[0],
            "primary_dbs": conn.execute("SELECT COUNT(*) FROM primary_dbs").fetchone()[0],
        }
    return {
        "ok": True,
        "command": "init",
        "db_path": str(db_path),
        "counts": counts,
    }


def cmd_upsert_source(
    db_path: Path,
    domain_or_org: str,
    tier: str,
    category: str = "",
    notes: str = "",
    retraction_incidents: int = 0,
    verified_at: str | None = None,
) -> dict[str, Any]:
    if tier not in VALID_TIERS:
        return {
            "ok": False,
            "command": "upsert-source",
            "error": f"Invalid tier '{tier}'. Must be one of: {', '.join(VALID_TIERS)}",
        }
    key = domain_or_org.strip().lower()
    now = utc_now_iso()
    ver = verified_at if verified_at is not None else now
    with open_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO sources_reputation (
                domain_or_org, tier, category, notes, retraction_incidents, verified_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(domain_or_org) DO UPDATE SET
                tier = excluded.tier,
                category = excluded.category,
                notes = excluded.notes,
                retraction_incidents = excluded.retraction_incidents,
                verified_at = excluded.verified_at,
                updated_at = excluded.updated_at
            """,
            (key, tier, category, notes, int(retraction_incidents), ver, now),
        )
        conn.commit()
        row = dict(conn.execute("SELECT * FROM sources_reputation WHERE domain_or_org = ?", (key,)).fetchone())
    return {
        "ok": True,
        "command": "upsert-source",
        "db_path": str(db_path),
        "record": row,
    }


def cmd_lookup(db_path: Path, query: str, tier: str | None = None, limit: int = 20) -> dict[str, Any]:
    like = f"%{query.strip()}%"
    with open_db(db_path) as conn:
        if tier:
            rows = conn.execute(
                """
                SELECT * FROM sources_reputation
                WHERE tier = ? AND (domain_or_org LIKE ? OR category LIKE ? OR notes LIKE ?)
                ORDER BY updated_at DESC LIMIT ?
                """,
                (tier, like, like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM sources_reputation
                WHERE domain_or_org LIKE ? OR category LIKE ? OR notes LIKE ?
                ORDER BY updated_at DESC LIMIT ?
                """,
                (like, like, like, limit),
            ).fetchall()
    results = [dict(r) for r in rows]
    return {
        "ok": True,
        "command": "lookup",
        "query": query,
        "count": len(results),
        "results": results,
    }


def cmd_add_term(
    db_path: Path,
    domain: str,
    term_zh: str = "",
    term_en: str = "",
    term_local: str = "",
    local_lang: str = "",
    notes: str = "",
) -> dict[str, Any]:
    now = utc_now_iso()
    with open_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO terminology (domain, term_zh, term_en, term_local, local_lang, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (domain.strip(), term_zh.strip(), term_en.strip(), term_local.strip(), local_lang.strip(), notes.strip(), now),
        )
        conn.commit()
        row = dict(conn.execute("SELECT * FROM terminology WHERE id = ?", (cur.lastrowid,)).fetchone())
    return {
        "ok": True,
        "command": "add-term",
        "db_path": str(db_path),
        "record": row,
    }


def cmd_search_terms(db_path: Path, query: str, domain: str | None = None, limit: int = 30) -> dict[str, Any]:
    like = f"%{query.strip()}%"
    with open_db(db_path) as conn:
        if domain:
            rows = conn.execute(
                """
                SELECT * FROM terminology
                WHERE domain LIKE ? AND (term_zh LIKE ? OR term_en LIKE ? OR term_local LIKE ? OR notes LIKE ?)
                ORDER BY updated_at DESC LIMIT ?
                """,
                (f"%{domain.strip()}%", like, like, like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM terminology
                WHERE domain LIKE ? OR term_zh LIKE ? OR term_en LIKE ? OR term_local LIKE ? OR notes LIKE ?
                ORDER BY updated_at DESC LIMIT ?
                """,
                (like, like, like, like, like, limit),
            ).fetchall()
    results = [dict(r) for r in rows]
    return {
        "ok": True,
        "command": "search-terms",
        "query": query,
        "count": len(results),
        "results": results,
    }


def cmd_add_db(
    db_path: Path,
    domain: str,
    name: str,
    url: str,
    access_mode: str = "public_api",
    notes: str = "",
) -> dict[str, Any]:
    now = utc_now_iso()
    with open_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO primary_dbs (domain, name, url, access_mode, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (domain.strip(), name.strip(), url.strip(), access_mode.strip(), notes.strip(), now),
        )
        conn.commit()
        row = dict(conn.execute("SELECT * FROM primary_dbs WHERE id = ?", (cur.lastrowid,)).fetchone())
    return {
        "ok": True,
        "command": "add-db",
        "db_path": str(db_path),
        "record": row,
    }


def _render_brief_markdown(domain: str, sources: list[dict[str, Any]], terms: list[dict[str, Any]], dbs: list[dict[str, Any]]) -> str:
    lines = [
        f"# Source Memory Briefing: `{domain}`",
        "",
        f"- **Generated (UTC)**: {utc_now_iso()}",
        f"- **Matched Sources**: {len(sources)} | **Terminology**: {len(terms)} | **Primary DBs**: {len(dbs)}",
        "",
    ]

    lines.append("## Primary Databases & Registries")
    lines.append("")
    if dbs:
        lines.append("| Name | Access Mode | URL | Notes |")
        lines.append("|---|---|---|---|")
        for d in dbs:
            notes = str(d.get("notes") or "").replace("|", "\\|")
            lines.append(f"| {d['name']} | `{d['access_mode']}` | {d['url']} | {notes} |")
    else:
        lines.append("_No registered primary databases for this domain yet._")
    lines.append("")

    lines.append("## Cross-Lingual Terminology Map")
    lines.append("")
    if terms:
        lines.append("| 中文 (ZH) | English (EN) | Local Term | Lang | Notes |")
        lines.append("|---|---|---|---|---|")
        for t in terms:
            notes = str(t.get("notes") or "").replace("|", "\\|")
            lines.append(f"| {t['term_zh']} | {t['term_en']} | {t['term_local']} | `{t['local_lang']}` | {notes} |")
    else:
        lines.append("_No terminology mappings recorded for this domain yet._")
    lines.append("")

    lines.append("## Source Reputation & Risk Flags")
    lines.append("")
    if sources:
        lines.append("| Domain / Org | Tier | Category | Retractions | Notes |")
        lines.append("|---|---|---|---:|---|")
        for s in sources:
            notes = str(s.get("notes") or "").replace("|", "\\|")
            lines.append(
                f"| `{s['domain_or_org']}` | `{s['tier']}` | {s['category']} | {s['retraction_incidents']} | {notes} |"
            )
    else:
        lines.append("_No source reputation entries matched this domain yet._")
    lines.append("")
    return "\n".join(lines)


def cmd_brief(
    db_path: Path,
    domain: str,
    fmt: str = "md",
    output_path: Path | None = None,
) -> dict[str, Any]:
    like = f"%{domain.strip()}%"
    with open_db(db_path) as conn:
        sources = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM sources_reputation
                WHERE category LIKE ? OR domain_or_org LIKE ? OR notes LIKE ? OR retraction_incidents > 0
                ORDER BY
                    CASE tier
                        WHEN 'primary_official' THEN 1
                        WHEN 'peer_reviewed' THEN 2
                        WHEN 'independent_investigative' THEN 3
                        WHEN 'mainstream_secondary' THEN 4
                        WHEN 'aggregator_repost' THEN 5
                        ELSE 6
                    END,
                    retraction_incidents DESC,
                    updated_at DESC
                LIMIT 50
                """,
                (like, like, like),
            ).fetchall()
        ]
        terms = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM terminology WHERE domain LIKE ? ORDER BY updated_at DESC LIMIT 50",
                (like,),
            ).fetchall()
        ]
        dbs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM primary_dbs WHERE domain LIKE ? ORDER BY updated_at DESC LIMIT 50",
                (like,),
            ).fetchall()
        ]

    markdown = _render_brief_markdown(domain, sources, terms, dbs)
    payload: dict[str, Any] = {
        "ok": True,
        "command": "brief",
        "domain": domain,
        "db_path": str(db_path),
        "counts": {
            "sources": len(sources),
            "terminology": len(terms),
            "primary_dbs": len(dbs),
        },
        "sources": sources,
        "terminology": terms,
        "primary_dbs": dbs,
        "markdown": markdown,
    }

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "json":
            output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            output_path.write_text(markdown, encoding="utf-8")
        payload["output_path"] = str(output_path)

    return payload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Cross-task source reputation & terminology knowledge base.")
    parser.add_argument("--db", default=None, help="Path to SQLite DB (overrides DRL_SOURCE_MEMORY_DB)")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_init = sub.add_parser("init", help="Initialize the SQLite knowledge base.")
    p_init.add_argument("--db", default=argparse.SUPPRESS, help="Path to SQLite DB")

    p_up = sub.add_parser("upsert-source", help="Insert or update a source reputation record.")
    p_up.add_argument("--domain-or-org", "--source", dest="domain_or_org", required=True, help="Domain or organization name")
    p_up.add_argument("--tier", required=True, choices=VALID_TIERS, help="Reliability tier")
    p_up.add_argument("--category", default="", help="Domain/category (e.g. finance, ai, policy)")
    p_up.add_argument("--notes", default="", help="Verification notes")
    p_up.add_argument("--retraction-incidents", type=int, default=0, help="Count of known retraction incidents")
    p_up.add_argument("--verified-at", default=None, help="ISO timestamp when verified")
    p_up.add_argument("--db", default=argparse.SUPPRESS, help="Path to SQLite DB")

    p_lu = sub.add_parser("lookup", help="Look up source reputation entries.")
    p_lu.add_argument("--query", required=True, help="Search substring for domain, category, or notes")
    p_lu.add_argument("--tier", default=None, choices=VALID_TIERS, help="Optional tier filter")
    p_lu.add_argument("--limit", type=int, default=20, help="Max results")
    p_lu.add_argument("--db", default=argparse.SUPPRESS, help="Path to SQLite DB")

    p_at = sub.add_parser("add-term", help="Add a cross-lingual terminology mapping.")
    p_at.add_argument("--domain", required=True, help="Research domain")
    p_at.add_argument("--term-zh", default="", help="Chinese term")
    p_at.add_argument("--term-en", default="", help="English term")
    p_at.add_argument("--term-local", default="", help="Local-language term (e.g. ja, de, fr)")
    p_at.add_argument("--local-lang", default="", help="ISO language code for term-local")
    p_at.add_argument("--notes", default="", help="Usage or search-query notes")
    p_at.add_argument("--db", default=argparse.SUPPRESS, help="Path to SQLite DB")

    p_st = sub.add_parser("search-terms", help="Search terminology mappings.")
    p_st.add_argument("--query", required=True, help="Substring query across ZH/EN/local/notes")
    p_st.add_argument("--domain", default=None, help="Optional domain filter")
    p_st.add_argument("--limit", type=int, default=30, help="Max results")
    p_st.add_argument("--db", default=argparse.SUPPRESS, help="Path to SQLite DB")

    p_db = sub.add_parser("add-db", help="Register a primary database or official portal.")
    p_db.add_argument("--domain", required=True, help="Research domain")
    p_db.add_argument("--name", required=True, help="Database/portal name")
    p_db.add_argument("--url", required=True, help="Official URL or API endpoint")
    p_db.add_argument("--access-mode", default="public_api", help="e.g. public_api, anonymous_web, registration")
    p_db.add_argument("--notes", default="", help="Access or rate-limit notes")
    p_db.add_argument("--db", default=argparse.SUPPRESS, help="Path to SQLite DB")

    p_br = sub.add_parser("brief", help="Export a domain briefing (Markdown/JSON) for a new research task.")
    p_br.add_argument("--domain", required=True, help="Research domain keyword")
    p_br.add_argument("--format", dest="fmt", choices=("md", "json"), default="md", help="Output file format")
    p_br.add_argument("--output", default=None, help="Optional file path to write briefing")
    p_br.add_argument("--db", default=argparse.SUPPRESS, help="Path to SQLite DB")

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    db_path = resolve_db_path(getattr(args, "db", None))

    if args.subcommand == "init":
        result = cmd_init(db_path)
    elif args.subcommand == "upsert-source":
        result = cmd_upsert_source(
            db_path=db_path,
            domain_or_org=args.domain_or_org,
            tier=args.tier,
            category=args.category,
            notes=args.notes,
            retraction_incidents=args.retraction_incidents,
            verified_at=args.verified_at,
        )
    elif args.subcommand == "lookup":
        result = cmd_lookup(db_path=db_path, query=args.query, tier=args.tier, limit=args.limit)
    elif args.subcommand == "add-term":
        result = cmd_add_term(
            db_path=db_path,
            domain=args.domain,
            term_zh=args.term_zh,
            term_en=args.term_en,
            term_local=args.term_local,
            local_lang=args.local_lang,
            notes=args.notes,
        )
    elif args.subcommand == "search-terms":
        result = cmd_search_terms(db_path=db_path, query=args.query, domain=args.domain, limit=args.limit)
    elif args.subcommand == "add-db":
        result = cmd_add_db(
            db_path=db_path,
            domain=args.domain,
            name=args.name,
            url=args.url,
            access_mode=args.access_mode,
            notes=args.notes,
        )
    elif args.subcommand == "brief":
        result = cmd_brief(
            db_path=db_path,
            domain=args.domain,
            fmt=args.fmt,
            output_path=Path(args.output) if args.output else None,
        )
    else:
        result = {"ok": False, "error": f"Unknown subcommand: {args.subcommand}"}

    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
