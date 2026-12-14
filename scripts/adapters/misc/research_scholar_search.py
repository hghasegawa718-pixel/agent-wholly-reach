"""Search scholarly sources anonymously: arXiv, Crossref, PubMed.

Measured 2026-11-29 with no key and no account:
    arxiv     200, real entries via Atom
    crossref  200, total-results 1,027,319 for "retrieval augmented generation"
    pubmed    200, 1,936 hits via esearch
    openalex      429 (rate limited without a key in this environment)
    semantic scholar 429 (same)

This gives the bundle a literature-retrieval capability it did not have: previously every
adapter took a URL, none took a topic.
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
import datetime
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

SCHEMA = "research-scholar-search-v1"
UA = "agent-wholly-reach/0.3 (research; contact: local)"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def get(url: str, timeout: int = 30) -> tuple[int | None, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/json, application/atom+xml, */*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(1_500_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(3000).decode("utf-8", "replace")
    except Exception as e:
        return None, type(e).__name__


def _arxiv_query_expr(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return 'all:""'
    if any(ch in q for ch in ('"', "(", ")", ":")) or any(op in q.split() for op in ("AND", "OR", "ANDNOT")):
        return q if ":" in q else "all:" + q
    tokens = [re.sub(r"[^A-Za-z0-9_.\-\u4e00-\u9fff]+", "", t) for t in q.split()]
    tokens = [t for t in tokens if t]
    if len(tokens) <= 1:
        return "all:" + (tokens[0] if tokens else q)
    return " AND ".join(f"all:{t}" for t in tokens[:8])


def arxiv(query: str, limit: int) -> list[dict[str, Any]]:
    expr = _arxiv_query_expr(query)
    url = ("https://export.arxiv.org/api/query?search_query="
           + urllib.parse.quote(expr, safe=":+") + f"&start=0&max_results={limit}")
    st, body = get(url)
    if st != 200:
        return []
    rows: list[dict[str, Any]] = []
    ns = {"a": "http://www.w3.org/2005/Atom"}
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return []
    for e in root.findall("a:entry", ns):
        title = (e.findtext("a:title", default="", namespaces=ns) or "").strip()
        link = ""
        for lk in e.findall("a:link", ns):
            if lk.get("rel") == "alternate":
                link = lk.get("href") or ""
        authors = [a.findtext("a:name", default="", namespaces=ns)
                   for a in e.findall("a:author", ns)]
        # Atom <summary> is the abstract — agents need it to decide what to read.
        abstract = re.sub(r"\s+", " ", e.findtext("a:summary", default="", namespaces=ns) or "").strip()
        rows.append({
            "id": (e.findtext("a:id", default="", namespaces=ns) or "").rsplit("/", 1)[-1],
            "kind": "paper",
            "source": "arxiv",
            "title": re.sub(r"\s+", " ", title)[:300],
            "text": abstract[:600] or re.sub(r"\s+", " ", title)[:300],
            "authors": [a for a in authors if a][:10],
            "published": (e.findtext("a:published", default="", namespaces=ns) or "")[:10],
            "url": link,
        })
    return rows


def crossref(query: str, limit: int) -> list[dict[str, Any]]:
    url = ("https://api.crossref.org/works?query=" + urllib.parse.quote(query)
           + f"&rows={limit}&select=DOI,title,author,issued,is-referenced-by-count,container-title")
    st, body = get(url)
    if st != 200:
        return []
    try:
        data = json.loads(body)
        msg = data.get("message")
        if not isinstance(msg, dict):
            return []
        items = msg.get("items") or []
    except ValueError:
        return []
    rows = []
    for it in items:
        title = (it.get("title") or [""])[0]
        issued = ((it.get("issued") or {}).get("date-parts") or [[""]])[0][0]
        abstract = re.sub(r"\s+", " ", str(it.get("abstract") or ""))[:600]
        rows.append({
            "id": it.get("DOI") or "",
            "kind": "paper",
            "source": "crossref",
            "title": title[:300],
            "text": abstract or title[:300],
            "authors": [f"{a.get('given','')} {a.get('family','')}".strip()
                        for a in (it.get("author") or [])][:10],
            "published": str(issued),
            "container": (it.get("container-title") or [""])[0],
            "citations": it.get("is-referenced-by-count"),
            "url": ("https://doi.org/" + it["DOI"]) if it.get("DOI") else "",
        })
    return rows


def pubmed(query: str, limit: int) -> list[dict[str, Any]]:
    es = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term="
          + urllib.parse.quote(query) + f"&retmax={limit}&retmode=json")
    st, body = get(es)
    if st != 200:
        return []
    try:
        ids = json.loads(body).get("esearchresult", {}).get("idlist", [])
    except ValueError:
        return []
    if not ids:
        return []
    # fetch summaries in one call
    su = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id="
          + ",".join(ids) + "&retmode=json")
    st2, body2 = get(su)
    rows = []
    meta: dict[str, Any] = {}
    if st2 == 200:
        try:
            meta = json.loads(body2).get("result", {})
        except ValueError:
            meta = {}
    for pid in ids:
        rec = meta.get(pid) if isinstance(meta, dict) else None
        title = (rec or {}).get("title", "") if isinstance(rec, dict) else ""
        rows.append({
            "id": pid,
            "kind": "paper",
            "source": "pubmed",
            "title": title[:300],
            "text": title[:300],
            "authors": [a.get("name", "") for a in ((rec or {}).get("authors") or [])][:10]
            if isinstance(rec, dict) else [],
            "published": str((rec or {}).get("pubdate", ""))[:20] if isinstance(rec, dict) else "",
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pid}/",
        })
    return rows




def europepmc(query: str, limit: int) -> list[dict[str, Any]]:
    url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query="
           + urllib.parse.quote(query) + f"&format=json&pageSize={limit}")
    st, body = get(url)
    if st != 200:
        return []
    try:
        res = (json.loads(body).get("resultList") or {}).get("result") or []
    except ValueError:
        return []
    rows = []
    for r in res:
        rows.append({
            "id": str(r.get("id") or ""),
            "kind": "paper",
            "source": "europepmc",
            "title": str(r.get("title") or "")[:300],
            "text": re.sub(r"\s+", " ", str(r.get("abstractText") or ""))[:600]
                    or str(r.get("title") or "")[:300],
            "authors": [a.strip() for a in str(r.get("authorString") or "").split(",") if a.strip()][:10],
            "published": str(r.get("pubYear") or ""),
            "citations": r.get("citedByCount"),
            "doi": r.get("doi") or "",
            "open_access": bool(r.get("isOpenAccess")),
            "url": (f"https://doi.org/{r['doi']}" if r.get("doi")
                    else f"https://europepmc.org/article/{r.get('source','')}/{r.get('id','')}"),
        })
    return rows


def doaj(query: str, limit: int) -> list[dict[str, Any]]:
    url = f"https://doaj.org/api/search/articles/{urllib.parse.quote(query)}?pageSize={limit}"
    st, body = get(url)
    if st != 200:
        return []
    try:
        res = json.loads(body).get("results") or []
    except ValueError:
        return []
    rows = []
    for r in res:
        bib = r.get("bibjson") or {}
        authors = [a.get("name") for a in (bib.get("author") or []) if a.get("name")]
        doi = ""
        for ident in (bib.get("identifier") or []):
            if ident.get("type") == "doi":
                doi = ident.get("id") or ""
                break
        rows.append({
            "id": doi or str(r.get("id") or ""),
            "kind": "paper",
            "source": "doaj",
            "title": str(bib.get("title") or "")[:300],
            "text": str(bib.get("title") or "")[:300],
            "authors": authors[:10],
            "published": str(bib.get("year") or ""),
            "journal": (bib.get("journal") or {}).get("title", ""),
            "url": (f"https://doi.org/{doi}" if doi
                    else f"https://doaj.org/article/{r.get('id','')}"),
        })
    return rows


def core(query: str, limit: int) -> list[dict[str, Any]]:
    url = f"https://api.core.ac.uk/v3/search/works?q={urllib.parse.quote(query)}&limit={limit}"
    st, body = get(url)
    if st != 200:
        return []
    try:
        res = json.loads(body).get("results") or []
    except ValueError:
        return []
    rows = []
    for r in res:
        authors = []
        for a in (r.get("authors") or []):
            name = a.get("name") if isinstance(a, dict) else str(a)
            if name:
                authors.append(name)
        rows.append({
            "id": str(r.get("id") or r.get("doi") or ""),
            "kind": "paper",
            "source": "core",
            "title": str(r.get("title") or "")[:300],
            "text": str(r.get("title") or "")[:300],
            "authors": authors[:10],
            "published": str(r.get("yearPublished") or ""),
            "citations": r.get("citationCount"),
            "doi": r.get("doi") or "",
            "download_url": r.get("downloadUrl") or "",
            "url": (f"https://doi.org/{r['doi']}" if r.get("doi")
                    else (r.get("downloadUrl") or "")),
        })
    return rows


def zenodo(query: str, limit: int) -> list[dict[str, Any]]:
    url = f"https://zenodo.org/api/records?q={urllib.parse.quote(query)}&size={limit}"
    st, body = get(url)
    if st != 200:
        return []
    try:
        hits = (json.loads(body).get("hits") or {}).get("hits") or []
    except ValueError:
        return []
    rows = []
    for r in hits:
        meta = r.get("metadata") or {}
        rows.append({
            "id": str(r.get("doi") or r.get("id") or ""),
            "kind": "paper",
            "source": "zenodo",
            "title": str(meta.get("title") or "")[:300],
            "text": str(meta.get("title") or "")[:300],
            "authors": [c.get("name") for c in (meta.get("creators") or []) if c.get("name")][:10],
            "published": str(meta.get("publication_date") or ""),
            "doi": r.get("doi") or "",
            "url": r.get("doi_url") or (f"https://zenodo.org/records/{r.get('id')}"),
        })
    return rows




def wikipedia_search(query: str, limit: int) -> list[dict[str, Any]]:
    lang = "zh" if any("\u4e00" <= ch <= "\u9fff" for ch in query) else "en"
    url = (f"https://{lang}.wikipedia.org/w/api.php?action=query&list=search&srsearch="
           + urllib.parse.quote(query) + f"&format=json&srlimit={limit}")
    st, body = get(url)
    if st != 200:
        return []
    try:
        hits = (json.loads(body).get("query") or {}).get("search") or []
    except ValueError:
        return []
    rows = []
    for h in hits:
        title = str(h.get("title") or "")
        snippet = re.sub(r"<[^>]+>", "", str(h.get("snippet") or ""))
        rows.append({
            "id": str(h.get("pageid") or title),
            "kind": "article",
            "source": "wikipedia",
            "title": title[:300],
            "text": (title + " — " + snippet)[:4000],
            "published": str(h.get("timestamp") or "")[:10],
            "url": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
        })
    return rows


def hn_search(query: str, limit: int) -> list[dict[str, Any]]:
    url = ("https://hn.algolia.com/api/v1/search?query="
           + urllib.parse.quote(query) + f"&hitsPerPage={limit}")
    st, body = get(url)
    if st != 200:
        return []
    try:
        hits = json.loads(body).get("hits") or []
    except ValueError:
        return []
    rows = []
    for h in hits:
        title = h.get("title") or h.get("story_title") or ""
        oid = str(h.get("objectID") or "")
        rows.append({
            "id": oid,
            "kind": "post",
            "source": "hackernews",
            "title": str(title)[:300],
            "text": str(title or h.get("comment_text") or "")[:4000],
            "author": h.get("author") or "",
            "published": str(h.get("created_at") or "")[:10],
            "points": h.get("points"),
            "url": h.get("url") or f"https://news.ycombinator.com/item?id={oid}",
        })
    return rows


def github_search(query: str, limit: int) -> list[dict[str, Any]]:
    url = ("https://api.github.com/search/repositories?q="
           + urllib.parse.quote(query) + f"&per_page={limit}")
    st, body = get(url)
    if st != 200:
        return []
    try:
        items = json.loads(body).get("items") or []
    except ValueError:
        return []
    rows = []
    for it in items:
        rows.append({
            "id": str(it.get("full_name") or it.get("id") or ""),
            "kind": "repo",
            "source": "github",
            "title": str(it.get("full_name") or "")[:300],
            "text": str(it.get("description") or it.get("full_name") or "")[:4000],
            "published": str(it.get("created_at") or "")[:10],
            "stars": it.get("stargazers_count"),
            "language": it.get("language") or "",
            "url": it.get("html_url") or "",
        })
    return rows


def openlibrary_search(query: str, limit: int) -> list[dict[str, Any]]:
    url = ("https://openlibrary.org/search.json?q="
           + urllib.parse.quote(query) + f"&limit={limit}")
    st, body = get(url)
    if st != 200:
        return []
    try:
        docs = json.loads(body).get("docs") or []
    except ValueError:
        return []
    rows = []
    for d in docs:
        key = str(d.get("key") or "")
        rows.append({
            "id": key,
            "kind": "book",
            "source": "openlibrary",
            "title": str(d.get("title") or "")[:300],
            "text": str(d.get("title") or "")[:4000],
            "authors": (d.get("author_name") or [])[:8],
            "published": str(d.get("first_publish_year") or ""),
            "url": ("https://openlibrary.org" + key) if key else "",
        })
    return rows


def stackexchange_search(query: str, limit: int) -> list[dict[str, Any]]:
    url = ("https://api.stackexchange.com/2.3/search/advanced?order=desc&sort=relevance&q="
           + urllib.parse.quote(query) + f"&site=stackoverflow&pagesize={limit}")
    st, body = get(url)
    if st != 200:
        return []
    try:
        items = json.loads(body).get("items") or []
    except ValueError:
        return []
    rows = []
    for it in items:
        qid = str(it.get("question_id") or "")
        rows.append({
            "id": qid,
            "kind": "qa",
            "source": "stackexchange",
            "title": str(it.get("title") or "")[:300],
            "text": str(it.get("title") or "")[:4000],
            "published": str(it.get("creation_date") or ""),
            "score": it.get("score"),
            "answered": it.get("is_answered"),
            "url": it.get("link") or f"https://stackoverflow.com/q/{qid}",
        })
    return rows

SOURCES = {
    "arxiv": arxiv,
    "crossref": crossref,
    "pubmed": pubmed,
    "europepmc": europepmc,
    "doaj": doaj,
    "core": core,
    "zenodo": zenodo,
    "wikipedia": wikipedia_search,
    "hackernews": hn_search,
    "hn": hn_search,
    "github": github_search,
    "openlibrary": openlibrary_search,
    "stackexchange": stackexchange_search,
    "stackoverflow": stackexchange_search,
}


def main(argv: list[str] | None = None) -> int:
    from concurrent.futures import ThreadPoolExecutor

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--sources", default="arxiv,crossref,pubmed,europepmc,doaj,core",
                    help="comma list; topic sources: wikipedia,hackernews/hn,github,openlibrary,stackexchange")
    ap.add_argument("--limit", type=int, default=5)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    raw_req = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    wanted = [s for s in raw_req if s in SOURCES]
    unknown = [s for s in raw_req if s not in SOURCES]
    rows: list[dict[str, Any]] = []
    tried: list[dict[str, Any]] = [{"source": u, "error": "UNKNOWN_SOURCE"} for u in unknown]
    if wanted:
        with ThreadPoolExecutor(max_workers=min(len(wanted), 6)) as pool:
            futs = [(name, pool.submit(SOURCES[name], args.query, args.limit)) for name in wanted]
            for name, fut in futs:
                try:
                    found = fut.result()
                except Exception as exc:
                    found = []
                    tried.append({"source": name, "error": type(exc).__name__})
                else:
                    tried.append({"source": name, "rows": len(found)})
                rows.extend(found)

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "query": args.query,
        "sources_requested": wanted,
        "sources_tried": tried,
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else "EMPTY",
        "authentication": "none: arxiv, crossref and pubmed all answer without a key",
        "cookies_read": False,
        "limitations": [
            "openalex and semantic scholar answer 429 in this environment without a key.",
            "Crossref returns metadata only, never full text.",
            "PubMed esearch caps at 10,000 ids per query.",
        ],
    }
    (out / "scholar-search-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "rows_returned", "sources_tried")},
                     ensure_ascii=False))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
