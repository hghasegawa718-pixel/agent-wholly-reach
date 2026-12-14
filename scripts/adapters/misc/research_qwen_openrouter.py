"""One complete Qwen article request through OpenRouter.

The model id is an actual Qwen model hosted by Alibaba on OpenRouter. Planning
is default; --send uses only the user's OPENROUTER_API_KEY. No key is bundled,
printed or written to output. No automatic retries or model substitution.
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
import hashlib
import json
import os
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SCHEMA = "research-qwen-openrouter-v1"
BASE = "https://openrouter.ai/api/v1/chat/completions"
KEY_ENV = "OPENROUTER_API_KEY"
DEFAULT_MODEL = "qwen/qwen3.7-flash"
ALLOWED_PREFIXES = ("qwen/",)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def validate_model(model: str) -> None:
    if not model.startswith(ALLOWED_PREFIXES):
        raise ValueError("model_must_be_qwen")


def post(url: str, payload: dict[str, Any], key: str, timeout: int) -> dict[str, Any]:
    raw_payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=raw_payload, method="POST", headers={
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "HTTP-Referer": "https://chat.qwen.ai/",
        "X-Title": "deep-research-loop-qwen-writer",
    })
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"http_status": response.status, "raw": raw[:4_000_000],
                    "sha256": sha256(raw[:4_000_000]), "error": None}
    except HTTPError as exc:
        raw = exc.read(8192)
        return {"http_status": exc.code, "raw": raw,
                "sha256": sha256(raw), "error": f"http_{exc.code}"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "raw": b"", "sha256": None,
                "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    prompt_bytes = Path(args.prompt).read_bytes()
    prompt = prompt_bytes.decode("utf-8")
    prompt_hash = sha256(prompt_bytes)
    try:
        validate_model(args.model)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2
    key = os.environ.get(KEY_ENV, "")
    payload = {
        "model": args.model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": args.max_tokens,
        "reasoning": {"enabled": args.reasoning},
        "temperature": args.temperature,
    }
    request_data = {
        "model": args.model, "max_tokens": args.max_tokens,
        "reasoning_enabled": args.reasoning, "temperature": args.temperature,
        "prompt_sha256": prompt_hash, "prompt_bytes": len(prompt_bytes),
    }
    plan: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "mode": "send" if args.send else "plan",
        "provider": "OpenRouter", "actual_model": args.model,
        "authentication": "user_provided_api_key", "credential_environment_variable": KEY_ENV,
        "credential_present": bool(key), "credential_in_package": False,
        "cookies_read": False, "automatic_retries": 0, "request": request_data,
        "response": None, "public_reply": None, "error": None,
        "limitations": [
            "Planning makes no network call and does not require a key.",
            "Only explicit --send uses the user's OpenRouter key; the key is never logged or saved.",
            "OpenRouter is a gateway; the served provider and billed cost are recorded from the response when available.",
            "A generated article still needs source, structure and Chinese-language review.",
        ],
    }
    (out / "qwen-openrouter-plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.send:
        if not key:
            plan["error"] = "api_key_missing"
        else:
            response = post(BASE, payload, key, args.timeout)
            (out / "qwen-openrouter-response.json").write_bytes(response["raw"])
            plan["response"] = {
                "http_status": response["http_status"], "error": response["error"],
                "bytes": len(response["raw"]), "sha256": response["sha256"],
                "file": "qwen-openrouter-response.json",
            }
            if response["error"]:
                plan["error"] = response["error"]
            else:
                try:
                    data = json.loads(response["raw"].decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    data = {}
                    plan["error"] = "invalid_json"
                choice = (data.get("choices") or [{}])[0]
                message = choice.get("message") or {}
                plan["served_model"] = data.get("model")
                plan["served_provider"] = data.get("provider")
                plan["usage"] = data.get("usage")
                plan["finish_reason"] = choice.get("finish_reason")
                content = message.get("content")
                if content:
                    plan["public_reply"] = {"text": content, "chars": len(content)}
                    (out / "qwen-public-reply.txt").write_text(content, encoding="utf-8")
                else:
                    plan["error"] = "empty_public_reply"
    plan["status"] = ("planned" if not args.send else
                      ("ok" if plan["public_reply"] and not plan["error"] else "failed"))
    (out / "qwen-openrouter-result.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": plan["status"], "model": args.model,
                      "mode": plan["mode"], "chars": (plan.get("public_reply") or {}).get("chars"),
                      "error": plan["error"]}, ensure_ascii=True))
    return 0 if plan["status"] in {"planned", "ok"} else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", required=True, help="Complete UTF-8 prompt file")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-tokens", type=int, default=24000)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--reasoning", action="store_true", help="Enable model reasoning")
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args(argv)
    if not 256 <= args.max_tokens <= 100000 or not 30 <= args.timeout <= 3600:
        parser.error("max_tokens 256-100000 and timeout 30-3600 required")
    if not 0 <= args.temperature <= 2:
        parser.error("temperature 0-2 required")
    if not Path(args.prompt).is_file():
        parser.error("prompt file not found")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
