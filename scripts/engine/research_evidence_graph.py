"""Generate a zero-dependency interactive HTML Evidence Graph & Audit Dashboard (DRL 3.0).

Combines ``research-state.json`` with optional 3.0 artifacts:
- ``--ach``: output of ``research_ach.py`` (competing hypotheses & diagnostic matrix)
- ``--audit``: output of ``research_grounding_audit.py`` (sentence-level grounding audit)
- ``--analytics``: output of ``research_comment_analytics.py`` (quantitative comment metrics)
- ``--calc``: output of ``research_calc_sandbox.py`` (reproducible calculation & sensitivity)
- ``--svg``: one or more local SVG chart paths (e.g. ``timeline.svg``, ``tornado.svg``) to embed inline

Stdlib only; outputs a single self-contained HTML file and one JSON summary line on stdout.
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
import sys
from pathlib import Path


def _load_json(path: Path | None) -> dict | None:
    if not path or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _safe_json_for_script(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def build_html(state: dict, ach: dict | None = None, audit: dict | None = None,
               analytics: dict | None = None, calc: dict | None = None,
               svgs: list[tuple[str, str]] | None = None) -> str:
    task = state.get("task") or {}
    question = str(task.get("question") or "Deep Research Evidence Graph")
    as_of = str(task.get("as_of") or "unspecified")
    phase = str(task.get("phase") or "researching")
    sources = state.get("sources") or []
    claims = state.get("claims") or []
    questions = state.get("questions") or []
    actions = state.get("actions") or []

    origin_fams = sorted({str(s.get("origin_family")) for s in sources if s.get("origin_family")})
    meas_fams = sorted({str(s.get("measurement_family")) for s in sources if s.get("measurement_family")})

    payload = {
        "task": {"question": question, "as_of": as_of, "phase": phase},
        "summary": {
            "questions": len(questions),
            "claims": len(claims),
            "sources": len(sources),
            "actions": len(actions),
            "origin_families": len(origin_fams),
            "measurement_families": len(meas_fams),
            "supported": sum(1 for c in claims if c.get("decision") == "supported"),
            "disputed": sum(1 for c in claims if c.get("decision") == "disputed"),
            "insufficient": sum(1 for c in claims if c.get("decision") == "insufficient"),
        },
        "questions": questions,
        "claims": claims,
        "sources": sources,
        "ach": ach,
        "audit": audit,
        "analytics": analytics,
        "calc": calc,
    }

    svg_blocks = []
    for title, svg_text in (svgs or []):
        if "<svg" in svg_text:
            svg_blocks.append(
                f'<div class="svg-card"><div class="svg-title">{html.escape(title)}</div>'
                f'<div class="svg-body">{svg_text}</div></div>'
            )
    svg_html = "\n".join(svg_blocks)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Evidence Graph — {html.escape(question[:80])}</title>
<style>
:root {{
  --bg:#0f1419; --card:#171f27; --card2:#1d2731; --border:#2b3847;
  --text:#e6edf3; --muted:#8b9bb0; --accent:#58a6ff;
  --ok:#3fb950; --warn:#d29922; --bad:#f85149; --purple:#bc8cff;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
       background:var(--bg); color:var(--text); line-height:1.5; }}
header {{ padding:20px 28px; border-bottom:1px solid var(--border); background:var(--card); }}
header h1 {{ margin:0 0 6px; font-size:20px; font-weight:600; }}
.meta {{ color:var(--muted); font-size:13px; display:flex; gap:16px; flex-wrap:wrap; }}
.kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:12px; padding:18px 28px 0; }}
.kpi {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:12px 14px; }}
.kpi .val {{ font-size:22px; font-weight:700; color:var(--accent); }}
.kpi .lbl {{ font-size:12px; color:var(--muted); }}
.controls {{ padding:14px 28px; display:flex; gap:10px; flex-wrap:wrap; align-items:center; }}
input,select {{ background:var(--card); color:var(--text); border:1px solid var(--border); border-radius:8px; padding:7px 11px; font-size:13px; }}
.tabs {{ display:flex; gap:8px; padding:0 28px; border-bottom:1px solid var(--border); }}
.tab {{ padding:10px 16px; cursor:pointer; color:var(--muted); border-bottom:2px solid transparent; font-size:14px; }}
.tab.active {{ color:var(--text); border-bottom-color:var(--accent); font-weight:600; }}
main {{ padding:20px 28px 48px; }}
.panel {{ display:none; }}
.panel.active {{ display:block; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(360px,1fr)); gap:14px; }}
.card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px 16px; }}
.card h3 {{ margin:0 0 8px; font-size:15px; display:flex; justify-content:space-between; gap:8px; align-items:center; }}
.badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; }}
.b-supported,.b-ok {{ background:rgba(63,185,80,.18); color:var(--ok); }}
.b-disputed,.b-bad {{ background:rgba(248,81,73,.18); color:var(--bad); }}
.b-insufficient,.b-warn {{ background:rgba(210,153,34,.18); color:var(--warn); }}
.b-info {{ background:rgba(88,166,255,.18); color:var(--accent); }}
.b-purple {{ background:rgba(188,140,255,.18); color:var(--purple); }}
.edge {{ margin-top:8px; padding:8px 10px; border-radius:8px; background:var(--card2); border-left:3px solid var(--border); font-size:13px; }}
.edge.supports {{ border-left-color:var(--ok); }}
.edge.contradicts {{ border-left-color:var(--bad); }}
.edge.context {{ border-left-color:var(--accent); }}
.small {{ font-size:12px; color:var(--muted); }}
table {{ width:100%; border-collapse:collapse; font-size:13px; background:var(--card); border-radius:10px; overflow:hidden; }}
th,td {{ padding:9px 11px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top; }}
th {{ background:var(--card2); color:var(--muted); font-weight:600; }}
.svg-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(420px,1fr)); gap:16px; margin-top:16px; }}
.svg-card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px; overflow-x:auto; }}
.svg-title {{ font-size:14px; font-weight:600; margin-bottom:10px; }}
a {{ color:var(--accent); text-decoration:none; }}
a:hover {{ text-decoration:underline; }}
</style>
</head>
<body>
<header>
  <h1>{html.escape(question)}</h1>
  <div class="meta">
    <span>Schema: DRL 3.0 Evidence Graph</span>
    <span>As-of: {html.escape(as_of)}</span>
    <span>Phase: {html.escape(phase)}</span>
  </div>
</header>
<div class="kpis" id="kpis"></div>
<div class="controls">
  <input id="qFilter" type="search" placeholder="搜索主张 / 来源 / 原文摘录..." style="min-width:260px"/>
  <select id="decFilter">
    <option value="">全部裁决</option>
    <option value="supported">supported</option>
    <option value="disputed">disputed</option>
    <option value="insufficient">insufficient</option>
  </select>
</div>
<div class="tabs">
  <div class="tab active" data-tab="claims">主张与证据链</div>
  <div class="tab" data-tab="sources">来源台账</div>
  <div class="tab" data-tab="ach">竞争假说 (ACH)</div>
  <div class="tab" data-tab="audit">逐句溯源审计</div>
  <div class="tab" data-tab="quant">定量与图表</div>
</div>
<main>
  <section class="panel active" id="panel-claims"><div class="grid" id="claimsGrid"></div></section>
  <section class="panel" id="panel-sources"><div id="sourcesWrap"></div></section>
  <section class="panel" id="panel-ach"><div id="achWrap"></div></section>
  <section class="panel" id="panel-audit"><div id="auditWrap"></div></section>
  <section class="panel" id="panel-quant"><div id="quantWrap"></div><div class="svg-grid">{svg_html}</div></section>
</main>
<script>
const DATA = {_safe_json_for_script(payload)};
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
const srcMap = Object.fromEntries((DATA.sources || []).map(s => [s.id, s]));

function renderKpis() {{
  const s = DATA.summary;
  const items = [
    ["核心问题", s.questions], ["主张总数", s.claims],
    ["支持 / 分歧 / 不足", `${{s.supported}} / ${{s.disputed}} / ${{s.insufficient}}`],
    ["来源总数", s.sources], ["独立传播家族", s.origin_families], ["独立测量家族", s.measurement_families],
  ];
  if (DATA.audit && DATA.audit.summary) {{
    items.push(["未引用高风险句", DATA.audit.summary.uncited_high_risk ?? 0]);
  }}
  if (DATA.analytics && DATA.analytics.corpus) {{
    items.push(["定量评论样本", DATA.analytics.corpus.unique_comments ?? 0]);
  }}
  document.getElementById("kpis").innerHTML = items.map(([l,v]) =>
    `<div class="kpi"><div class="val">${{esc(v)}}</div><div class="lbl">${{esc(l)}}</div></div>`).join("");
}}

function renderClaims() {{
  const q = document.getElementById("qFilter").value.trim().toLowerCase();
  const dec = document.getElementById("decFilter").value;
  const rows = (DATA.claims || []).filter(c => {{
    if (dec && c.decision !== dec) return false;
    if (!q) return true;
    return JSON.stringify(c).toLowerCase().includes(q);
  }});
  const html = rows.map(c => {{
    const edges = (c.evidence || []).map(e => {{
      const s = srcMap[e.source_id] || {{}};
      const rel = e.relation || "context";
      return `<div class="edge ${{esc(rel)}}">
        <div><strong>[${{esc(e.source_id)}}]</strong> ${{esc(rel)}} ${{e.reviewed ? '<span class="badge b-ok">reviewed</span>' : '<span class="badge b-warn">unreviewed</span>'}}
        ${{e.locator ? `<span class="small"> · ${{esc(e.locator)}}</span>` : ""}}</div>
        <div>${{esc(e.note || s.title || "")}}</div>
      </div>`;
    }}).join("");
    const conf = c.confidence_band ? `<span class="badge b-purple">${{esc(c.confidence_band)}}</span>` : "";
    const fals = c.falsification_trigger ? `<div class="small" style="margin-top:8px"><strong>证伪触发器：</strong>${{esc(c.falsification_trigger)}}</div>` : "";
    const res = c.resolution ? `<div class="small" style="margin-top:6px"><strong>裁决说明：</strong>${{esc(c.resolution)}}</div>` : "";
    return `<div class="card">
      <h3><span>${{esc(c.id)}} · ${{esc(c.kind || "fact")}}</span>
          <span>${{conf}} <span class="badge b-${{esc(c.decision || "insufficient")}}">${{esc(c.decision || "insufficient")}}</span></span></h3>
      <div>${{esc(c.text)}}</div>
      ${{edges || '<div class="small" style="margin-top:6px">暂无绑定证据边</div>'}}
      ${{res}}${{fals}}
    </div>`;
  }}).join("");
  document.getElementById("claimsGrid").innerHTML = html || '<div class="small">无匹配主张</div>';
}}

function renderSources() {{
  const q = document.getElementById("qFilter").value.trim().toLowerCase();
  const rows = (DATA.sources || []).filter(s => !q || JSON.stringify(s).toLowerCase().includes(q));
  document.getElementById("sourcesWrap").innerHTML = `<table><thead><tr>
    <th>ID</th><th>标题 / URL</th><th>访问状态</th><th>传播家族</th><th>测量家族</th><th>访问层</th>
  </tr></thead><tbody>${{rows.map(s => `<tr>
    <td><strong>${{esc(s.id)}}</strong></td>
    <td>${{esc(s.title || "")}}<div class="small">${{s.url && s.url.startsWith("http") ? `<a href="${{esc(s.url)}}" target="_blank" rel="noreferrer">${{esc(s.url)}}</a>` : esc(s.url || "")}}</div></td>
    <td><span class="badge b-info">${{esc(s.access || "")}}</span> <span class="small">${{esc(s.content || "")}}</span></td>
    <td>${{esc(s.origin_family || "-")}}</td>
    <td>${{esc(s.measurement_family || "-")}}</td>
    <td>${{esc(s.access_mode || "anonymous")}}</td>
  </tr>`).join("")}}</tbody></table>`;
}}

function renderAch() {{
  const el = document.getElementById("achWrap");
  if (!DATA.ach) {{ el.innerHTML = '<div class="small">未传入 ACH 文件（--ach ach.json）。</div>'; return; }}
  const hyps = DATA.ach.ranking || DATA.ach.hypotheses || [];
  el.innerHTML = `<table><thead><tr><th>假说</th><th>内容</th><th>矛盾分（越低越优）</th><th>置信度</th><th>证伪触发器</th></tr></thead>
    <tbody>${{hyps.map(h => `<tr>
      <td><strong>${{esc(h.id)}}</strong></td><td>${{esc(h.text)}}</td>
      <td>${{esc(h.inconsistency_score ?? "-")}}</td>
      <td>${{esc(h.confidence_band || "-")}}</td>
      <td>${{esc(h.falsification || h.falsification_trigger || "-")}}</td>
    </tr>`).join("")}}</tbody></table>`;
}}

function renderAudit() {{
  const el = document.getElementById("auditWrap");
  if (!DATA.audit) {{ el.innerHTML = '<div class="small">未传入逐句溯源审计文件（--audit audit.json）。</div>'; return; }}
  const a = DATA.audit;
  const uncited = (a.uncited_high_risk || []).map(x => `<li>第 ${{esc(x.index)}} 句：${{esc(x.text)}} <span class="small">(${{esc((x.reasons||[]).join(", "))}})</span></li>`).join("");
  const drift = (a.numeric_drift_candidates || []).map(x => `<li>第 ${{esc(x.index)}} 句 [${{esc((x.citations||[]).join(","))}}]：${{esc(x.text)}} <span class="badge b-warn">未在摘录中见数字: ${{esc((x.unmatched_numbers||[]).join(", "))}}</span></li>`).join("");
  el.innerHTML = `<div class="card"><h3>逐句溯源审计摘要</h3>
    <p class="small">高风险句: ${{esc(a.summary?.high_risk_sentences ?? 0)}} · 未引用高风险句: ${{esc(a.summary?.uncited_high_risk ?? 0)}} · 潜在数字漂移: ${{esc(a.summary?.numeric_drift_candidates ?? 0)}} · 口径冲突: ${{esc(a.summary?.caliber_mismatches ?? 0)}}</p>
    <h4>未引用高风险句</h4><ul>${{uncited || '<li class="small">无</li>'}}</ul>
    <h4>需红队盲审的潜在数字漂移</h4><ul>${{drift || '<li class="small">无</li>'}}</ul>
  </div>`;
}}

function renderQuant() {{
  const el = document.getElementById("quantWrap");
  let out = "";
  if (DATA.analytics && DATA.analytics.corpus) {{
    const c = DATA.analytics.corpus;
    out += `<div class="card" style="margin-bottom:14px"><h3>社媒评论定量摘要</h3>
      <p class="small">唯一评论: ${{esc(c.unique_comments)}} · 根评/回复: ${{esc(c.roots)}}/${{esc(c.replies)}} · 唯一作者: ${{esc(c.unique_authors)}} · 点赞基尼系数: ${{esc(c.like_gini)}}</p></div>`;
  }}
  if (DATA.calc && DATA.calc.scenarios) {{
    out += `<div class="card"><h3>可复现计算沙盒：${{esc(DATA.calc.name || "")}}</h3>
      <pre class="small" style="white-space:pre-wrap">${{esc(JSON.stringify(DATA.calc.scenarios, null, 2))}}</pre></div>`;
  }}
  el.innerHTML = out || '<div class="small">未传入定量分析或计算沙盒文件（--analytics / --calc / --svg）。</div>';
}}

document.querySelectorAll(".tab").forEach(t => t.addEventListener("click", () => {{
  document.querySelectorAll(".tab,.panel").forEach(x => x.classList.remove("active"));
  t.classList.add("active");
  document.getElementById("panel-" + t.dataset.tab).classList.add("active");
}}));
document.getElementById("qFilter").addEventListener("input", () => {{ renderClaims(); renderSources(); }});
document.getElementById("decFilter").addEventListener("change", renderClaims);

renderKpis(); renderClaims(); renderSources(); renderAch(); renderAudit(); renderQuant();
</script>
</body>
</html>
"""


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--state", type=Path, required=True)
    ap.add_argument("--ach", type=Path)
    ap.add_argument("--audit", type=Path)
    ap.add_argument("--analytics", type=Path)
    ap.add_argument("--calc", type=Path)
    ap.add_argument("--svg", type=Path, action="append", default=[])
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)

    state = _load_json(args.state)
    if not state:
        print(json.dumps({"ok": False, "error": "STATE_NOT_FOUND", "path": str(args.state)}, ensure_ascii=False))
        return 2
    svgs = []
    for p in args.svg:
        if p.is_file():
            svgs.append((p.name, p.read_text(encoding="utf-8", errors="replace")))
    doc = build_html(
        state=state,
        ach=_load_json(args.ach),
        audit=_load_json(args.audit),
        analytics=_load_json(args.analytics),
        calc=_load_json(args.calc),
        svgs=svgs,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    raw = doc.encode("utf-8")
    args.out.write_bytes(raw)
    print(json.dumps({
        "ok": True,
        "out": str(args.out),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "claims": len(state.get("claims") or []),
        "sources": len(state.get("sources") or []),
        "embedded_svgs": len(svgs),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
