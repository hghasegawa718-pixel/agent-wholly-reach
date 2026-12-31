#!/usr/bin/env python3
"""RFC-0010: project host transcripts into drl-host-events-v1 (not an attestation).

Versioned host journals / raw sessions, Claude Code hooks, Codex rollout and generic JSONL
share the same decoder as the RFC-0003 transcript validators. Input order matters.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "drl-host-events-v1"
SCHEMAS = ("auto", "journal", "claude", "codex", "generic")
_ALIASES = {"drl-host-journal-v1": "journal", "host-journal": "journal", "claude-code": "claude",
            "claude-hooks": "claude", "claude-code-hooks": "claude", "codex-rollout": "codex",
            "rollout": "codex", "generic-cli": "generic", "generic-jsonl": "generic", "jsonl": "generic"}
_HOOKS = {"PreToolUse", "PostToolUse", "PostToolUseFailure", "SubagentStart", "SubagentStop", "Stop"}
_RESULTS = {"tool_result", "tool/result", "function_call_output", "custom_tool_call_output", "PostToolUseFailure"}
_REQUESTS = {"PreToolUse", "tool_use", "function_call", "custom_tool_call"}
_CALLS = {"tool/call", "tool_call", "tool_use", "function_call", "custom_tool_call",
          "web_search_call", "PreToolUse", "PostToolUse"}
_STARTS = {"subagent/descriptor", "SubagentStart", "reviewer_spawned"}
_ENDS = {"turn/end", "turn_end", "task_complete", "turn_completed", "SubagentStop", "Stop", "reviewer_turn_ended"}
_SEMANTIC = {"prompt_published", "reviewer_prompt_consumed", "reviewer_file_written", "present_requested"}
_TOOL_NAMES = {"write": "write", "write_file": "write", "create_file": "write", "edit": "edit",
               "edit_file": "edit", "read": "read", "read_file": "read", "open_file": "read",
               "present": "present", "delivery": "present"}
_PROMPT = re.compile(r"red-?team-prompt-r(\d+)(?:\.(?:json|md|txt))?", re.I)
_AUDIT = re.compile(r"red-team-audit-r(\d+)\.json", re.I)


def schema_name(name: str) -> str:
    key = name.lower().replace("_", "-")
    key = _ALIASES.get(key, key)
    if key not in SCHEMAS:
        raise ValueError(f"Unknown transcript schema: {name}")
    return key


def read_records(stream):
    """Read JSONL, or one pretty-printed hook object / JSON array."""
    for line in stream:
        line = line.lstrip("\ufeff").strip()
        if not line:
            continue
        if line in ("{", "["):
            line += stream.read()
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, list):
            yield from (r for r in item if isinstance(r, dict))
        elif isinstance(item, dict):
            yield item


def load_generic(path: Path | None):
    if path is None or str(path) == "-":
        return list(read_records(sys.stdin))
    with Path(path).open(encoding="utf-8-sig") as stream:
        return list(read_records(stream))


def _dict(value):
    return value if isinstance(value, dict) else {}


def _first(objects, *keys):
    return next((obj[k] for obj in objects for k in keys if obj.get(k) not in (None, "")), None)


def _arguments(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {"raw": value}
    if value is None:
        return {}
    return value if isinstance(value, dict) else {"raw": value}


def _failed(data):
    """Inspect structured failure markers, not arbitrary prose in tool output."""
    if isinstance(data, str):
        if re.search(r"(?im)^\s*(?:\[exit code:|exit code:|process exited with code)\s*-?[1-9]\d*\b", data):
            return True
        if not data.lstrip().startswith("{"):
            return False
        try:
            data = json.loads(data)
        except ValueError:
            return False
    if not isinstance(data, dict):
        return False
    code = _first((data, _dict(data.get("metadata"))), "exit_code", "exitCode", "returncode")
    return (data.get("success") is False or data.get("ok") is False or data.get("is_error") is True
            or data.get("isError") is True or bool(data.get("error")) or code not in (None, 0, "0")
            or str(data.get("status")).casefold() in {"failed", "failure", "error", "denied", "cancelled",
                                                      "canceled", "timeout", "timed_out", "aborted"})


def _phase(kind, fields):
    if kind == "PostToolUseFailure" or any(_failed(obj) for obj in fields):
        return "failed"
    for key in ("tool_response", "result", "output", "response"):
        if any(_failed(obj.get(key)) for obj in fields):
            return "failed"
    state = str(_first(fields, "phase", "status") or "").casefold()
    if kind == "PreToolUse" or state in {"pre", "start", "started", "before", "pending", "in_progress", "running", "requested"}:
        return "request"
    if state and state not in {"post", "after", "end", "done", "complete", "completed", "success", "succeeded", "ok"}:
        return "unknown"
    # A completed Codex function_call means the model finished emitting arguments,
    # not that the external command returned successfully.
    if kind in _REQUESTS and _first(fields, "success", "ok") is not True:
        return "request"
    # Legacy journal tool/call records are standalone observations, not Claude pre-hooks.
    return "complete"


def _records(rows, schema):
    """Unwrap host-specific containers. Only Codex rollouts inherit session_meta."""
    session = cwd = None
    for row in rows:
        if not isinstance(row, dict):
            continue
        event = _dict(row.get("event"))
        outer = event or row
        kind = row.get("hook_event_name") or row.get("event_type") or outer.get("type") or row.get("type")
        if not kind and isinstance(row.get("event"), str):
            kind = row["event"]
        if not isinstance(kind, str):
            continue
        payload = _dict(outer.get("payload"))
        if kind in ("session_meta", "turn_context", "response_item", "event_msg"):
            if schema not in ("auto", "codex"):
                continue
            if kind == "session_meta":
                session, cwd = payload.get("id"), payload.get("cwd")
                continue
            if kind == "turn_context":
                cwd = payload.get("cwd", cwd)
                continue
            kind = payload.get("type") or payload.get("event_type")
            if not isinstance(kind, str):
                continue
            if kind == "patch_apply_end" and payload.get("success") is True and not _failed(payload):
                for path, change in _dict(payload.get("changes")).items():
                    if _dict(change).get("type") in ("add", "update"):
                        yield row, {"name": "edit", "args": {"path": path}}, "tool_call", session, cwd
                continue
            yield row, payload, kind, session, cwd
        elif kind in ("assistant", "user") and schema in ("auto", "claude"):
            content = _dict(row.get("message")).get("content")
            if isinstance(content, list):
                for block in content:
                    expected = "tool_use" if kind == "assistant" else "tool_result"
                    if _dict(block).get("type") == expected:
                        yield row, block, expected, None, None
        elif kind in _HOOKS:
            # Codex command hooks also use hook_event_name, tool_input and tool_response.
            # Keep --schema codex strict for rollout data and Claude-only hook fixtures.
            if schema in ('auto', 'claude') or (schema == 'codex' and row.get('turn_id')):
                yield row, _dict(outer.get("data")) or outer, kind, None, None
        elif event or row.get("schema") == "drl-host-journal-v1" or "/" in kind:
            if schema in ("auto", "journal", "generic"):
                yield row, _dict(outer.get("data")) or outer, kind, None, None
        elif (schema in ("auto", "generic") or (schema == "claude" and kind in ("tool_use", "tool_result"))
              or (schema == "codex" and kind in _REQUESTS | _RESULTS | {"web_search_call"})):
            yield row, _dict(row.get("data")) or payload or row, kind, None, None


def iter_transcript(rows, schema="auto"):
    """Normalize calls, retaining the host tool name, source time and hook phase."""
    pending = {}
    for row, data, kind, session, cwd in _records(rows, schema_name(schema)):
        if kind not in _CALLS | _STARTS | _ENDS | _SEMANTIC | _RESULTS:
            continue
        fields = (data, _dict(row.get("event")), row)
        sid = _first(fields, "reviewer_session_id", "subagent_session_id", "agent_id", "agentId",
                     "session_id", "sessionId", "thread_id") or session
        ts = _first((row, *fields), "host_time", "time", "timestamp", "ts", "created_at", "time_ms", "timestamp_ms")
        sid = sid if isinstance(sid, (str, int)) and not isinstance(sid, bool) else None
        call_id = _first(fields, "tool_use_id", "call_id", "toolCallId", "tool_call_id")
        if kind == "tool_use":
            call_id = call_id or data.get("id")
        key = (sid, call_id) if isinstance(call_id, str) and call_id else None
        phase = _phase(kind, fields)
        previous = pending.pop(key, None) if key and (kind in _RESULTS or kind == "PostToolUse") else None
        if phase in ("failed", "unknown"):
            continue
        if previous:
            previous_task = previous["task_dir"]
            current_task = _first(fields, "task_dir", "taskDir")
            if previous_task and current_task and previous_task != current_task:
                continue
        if kind in _RESULTS:
            # Codex/Claude responses have no arguments; never match on a bare tool name.
            if previous and phase == "complete":
                yield {**previous, "phase": "complete", "time": ts if ts is not None else previous["time"],
                       "task_dir": current_task or previous_task}
            continue
        args = _arguments(_first(fields, "tool_input", "arguments", "input", "args"))
        name = _first(fields, "tool_name", "toolName", "name", "tool")
        if previous:
            if name and name != previous["name"]:
                continue
            name = name or previous["name"]
            args = args or previous["args"]
        if kind == "web_search_call":
            name, args = kind, _dict(data.get("action"))
        if kind in _CALLS and (not isinstance(name, str) or not name):
            continue
        record = {"kind": kind, "name": name if kind in _CALLS else None, "args": args,
               "sid": sid, "time": ts, "phase": phase, "call_id": call_id,
               "label": _first(fields, "label", "agent_type", "reviewer_id"), "round": _first(fields, "round"),
               "task_dir": _first((*fields, args), "task_dir", "taskDir"),
               "cwd": _first((args, *fields), "cwd", "workdir") or cwd,
               "path": _first((args, *fields), "file_path", "filePath", "path"),
               "files": _first((args, *fields), "files", "paths"),
               "delivery_sha256": _first(fields, "delivery_sha256")}
        if previous:
            for field in ("task_dir", "cwd", "round", "label"):
                if record[field] is None:
                    record[field] = previous[field]
        if phase == "request" and key:
            pending[key] = record.copy()
        yield record


def _path(value, base=None):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        path = Path(value.replace("\\", "/"))
        return ((base / path) if base else path).resolve()
    except (OSError, ValueError, RuntimeError):
        return None


def _in_task(record, task):
    """True/False for explicit evidence, None for unscoped descriptor/end records.

    Never match free text or the basename of the case. A session match cannot
    override an explicit out-of-task path, including files in a mixed delivery.
    """
    cwd = _path(record["cwd"])
    declared = _path(record["task_dir"], cwd)
    if record["task_dir"] is not None and declared != task:
        return False
    base = cwd or declared
    if record["path"] is not None:
        path = _path(record["path"], base)
        if not path or not path.is_relative_to(task):
            return False
    if record["files"] is not None:
        if not isinstance(record["files"], list):
            return False
        kept = []
        for file in record["files"]:
            raw = _first((file,), "path", "file_path", "filePath") if isinstance(file, dict) else file
            path = _path(raw, base)
            if path and path.is_relative_to(task):
                kept.append(file)
        record["files"] = kept
        return bool(kept)
    if record["path"] is not None or declared:
        return True
    if record["cwd"] is not None:
        return bool(cwd and cwd.is_relative_to(task))
    return None


def _project_one(record, labels):
    kind, sid = record["kind"], record["sid"]
    label = record["label"] or labels.get(sid)
    if record["phase"] != "complete" and kind not in _CALLS:
        return None
    if kind in _STARTS:
        if sid:
            labels[sid] = label
        match = re.search(r"R(\d+)", str(label or ""), re.I)
        return {"event": "reviewer_spawned", "label": label,
                "round": record["round"] or (match.group().upper() if match else None)}
    if kind in _ENDS:
        if kind != "turn/end" or sid in labels:
            return {"event": "reviewer_turn_ended", "label": label}
        return None
    path, files = record["path"], record["files"]
    tool = _TOOL_NAMES.get((record["name"] or "").casefold())
    if tool == "present" or kind == "present_requested":
        return {"event": "present_requested", "files": files or ([{"path": path}] if path else [])}
    if kind in _SEMANTIC:
        return {"event": kind, "path": path, "round": record["round"], "delivery_sha256": record["delivery_sha256"]}
    if not isinstance(path, str):
        return None
    filename = path.replace("\\", "/").rsplit("/", 1)[-1]
    prompt, audit = _PROMPT.fullmatch(filename), _AUDIT.fullmatch(filename)
    if prompt and tool in ("write", "edit", "read"):
        event = "reviewer_prompt_consumed" if tool == "read" else "prompt_published"
        match = prompt
    elif audit and tool in ("write", "edit"):
        event, match = "reviewer_file_written", audit
    else:
        return None
    # A pre-hook is a request, never evidence of consumption or a completed write.
    if record["phase"] == "request":
        event = "file_read_requested" if tool == "read" else "file_write_requested"
    detail = {"event": event, "round": "R" + match[1], "path": path}
    if event == "reviewer_file_written":
        detail["delivery_sha256"] = record["delivery_sha256"]
    return detail


def project(generic_path: Path | None = None, task_dir: Path | None = None,
            out_path: Path | None = None, schema: str = "auto") -> dict:
    task = Path(task_dir).resolve() if task_dir is not None else None
    records = list(iter_transcript(load_generic(generic_path), schema))
    if task:
        scoped = [(_in_task(r, task), r) for r in records]
        sessions = {r["sid"] for keep, r in scoped if keep and r["sid"] and r["phase"] == "complete"}
        # A reused session spanning cases cannot lend unscoped lifecycle markers to either case.
        sessions.difference_update(r["sid"] for keep, r in scoped if keep is False)
        records = [r for keep, r in scoped if keep or (
            keep is None and r["kind"] in _STARTS | _ENDS and r["sid"] in sessions)]
    events, labels, presented = [], {}, set()
    active_round = {}
    for r in records:
        if r["files"] and not isinstance(r["files"], list):
            continue
        detail = _project_one(r, labels)
        if not detail:
            continue
        if detail["event"] == "present_requested" and r["call_id"]:
            key = (r["sid"], str(r["call_id"]))
            if key in presented:
                continue
            presented.add(key)
        if r['sid']:
            if detail['event'] == 'reviewer_spawned':
                active_round.pop(r['sid'], None)
            if detail['event'] in ('reviewer_spawned', 'reviewer_prompt_consumed', 'reviewer_file_written') and detail.get('round'):
                active_round[r['sid']] = detail['round']
            if detail['event'] == 'reviewer_turn_ended':
                rd = active_round.pop(r['sid'], None)
                if r['round'] or rd:
                    detail['round'] = r['round'] or rd
        events.append({"schema": SCHEMA, "source": "host-journal-projection", "seq": len(events) + 1,
                       "reviewer_session_id": r["sid"], "time": r["time"], **detail})
    if events and (out_path or task):
        dest = Path(out_path) if out_path else task / "receipts" / "host-journal.jsonl"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_file():
            with dest.open(encoding='utf-8-sig') as existing:
                count = sum(1 for line in existing if line.strip())
            for item in events:
                item['seq'] += count
        with dest.open("a", encoding="utf-8") as stream:
            for event in events:
                stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    return {"schema": SCHEMA, "ok": bool(events), "events": events, "count": len(events)}


def main(argv=None) -> int:
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--generic", "--input", type=Path, help="Journal file (default: stdin)")
    ap.add_argument("--schema", "--transcript-schema", type=schema_name, choices=SCHEMAS, default="auto")
    ap.add_argument("--task-dir", type=Path)
    ap.add_argument("--out", type=Path)
    ns = ap.parse_args(argv)
    result = project(ns.generic, ns.task_dir, ns.out, ns.schema)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
