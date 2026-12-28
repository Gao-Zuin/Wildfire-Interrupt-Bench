"""Execution-only telemetry. No other unit's private state enters prompts."""
from __future__ import annotations

import json
import math
import re
import urllib.error
import urllib.request


class Reply(dict):
    """Metadata separate from model-supplied JSON keys, preserving the four-value query API."""

    def __init__(self, obj=None, *, finish_reason=None, overflow=False, attempts=1):
        super().__init__(obj if isinstance(obj, dict) else {})
        self.finish_reason = finish_reason
        self.overflow = overflow
        self.attempts = attempts


def query_json(base_url, api_key, payload, parse, timeout):
    """Retry one explicit context limit if there is room for a shorter answer."""
    local = "127.0.0.1" in base_url or "localhost" in base_url
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if local else urllib.request.build_opener()
    for attempt in (1, 2):
        request = urllib.request.Request(
            f"{base_url}/chat/completions", data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        try:
            with opener.open(request, timeout=timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code != 400:
                raise
            detail = exc.read().decode("utf-8", errors="replace")
            match = re.search(r"maximum context length is (\d+) tokens.*?\((\d+) in the messages",
                              detail, flags=re.S | re.I)
            if not match and not re.search(
                r"context_length_exceeded|maximum context length|context window exceeded", detail, re.I
            ):
                raise
            available = int(match[1]) - int(match[2]) - 64 if match else 0
            if attempt == 1 and 64 <= available < payload["max_tokens"]:
                payload = {**payload, "max_tokens": available}
                continue
            # Rejected prompts are not reported as billed tokens or JSON parse failures.
            return Reply(overflow=True, attempts=attempt), 0, 0, True
        choice = (body.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content")
        parsed = parse(content) if isinstance(content, str) else {}
        reply = Reply(parsed, finish_reason=choice.get("finish_reason"), attempts=attempt)
        usage = body.get("usage") or {}
        return reply, int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0), not bool(reply)


def sanitize_fields(cmd):
    out = dict(cmd) if isinstance(cmd, dict) else {"skill": "HOLD"}
    for key in ("x", "y", "count"):
        if out.get(key) is None:
            continue
        try:
            value = float(out[key])
            if not math.isfinite(value):
                raise ValueError("non-finite command argument")
            out[key] = int(round(value)) if key == "count" else value
        except (ValueError, TypeError, OverflowError):
            out[key] = 2 if key == "count" else None
    return out


def valid_order(obj):
    return isinstance(obj, dict) and isinstance(obj.get("skill"), str) and bool(obj["skill"].strip())


def call_record(uid, reply, prompt_tokens, completion_tokens, failed):
    overflow = bool(getattr(reply, "overflow", False))
    return {
        "unit_id": uid,
        "outcome": "context_overflow" if overflow else "parse_error" if failed else "ok",
        "finish_reason": getattr(reply, "finish_reason", None),
        "attempts": getattr(reply, "attempts", 1),
        "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
    }


def fallback_decision(env, uid, reasons, outcome):
    active = env.units[uid].active_macro
    continuing = active and active.status == "RUNNING" and active.skill != "HOLD"
    skill = "KEEP" if continuing else "HOLD"
    env.assign_macro(uid, {"skill": skill})
    return {"reasons": reasons, "skill": skill, "fallback": True,
            "parse_fail": outcome == "parse_error", "outcome": outcome}


def trace_step(env, graph, woken, decisions, calls, *, selected_count=None):
    """Record the decision clock separately from end-of-tick world time."""
    if set(decisions) != set(woken):
        raise ValueError("A woken unit is missing a decision or fallback")
    before = env.step_num
    starts = {uid: [env.units[uid].x, env.units[uid].y] for uid in env.active_uids()}
    env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
    positions = {}
    for uid in sorted(set(starts) | set(env.active_uids())):
        unit = env.units[uid]
        positions[uid] = {
            "start": starts.get(uid), "end": [unit.x, unit.y],
            "action": unit.last_exec_action if uid in starts else "JOIN",
            "status": unit.active_macro.status if unit.active_macro else None,
            "note": unit.active_macro.note if unit.active_macro else "",
        }
    for uid, dc in decisions.items():
        dc.setdefault("outcome", "deferred" if dc.get("deferred") else "ok")
        dc.setdefault("parse_fail", False)
        dc.setdefault("fallback", False)
        dc["source_xy"], dc["actual_xy"] = starts[uid], positions[uid]["end"]
    return {"decision_step": before, "step": env.step_num,
            "woken_count": len(woken), "decisions": decisions, "calls": calls, "positions": positions,
            **({"selected_count": selected_count} if selected_count is not None else {})}


def trace_usage(trace):
    calls = [call for step in trace for call in step["calls"]]
    overflow = sum(c["outcome"] == "context_overflow" for c in calls)
    retried = sum(c["attempts"] - 1 for c in calls)
    failures = sum(c["outcome"] == "parse_error" for c in calls)
    return {"context_overflows": overflow, "context_retries": retried,
            "request_attempts": len(calls) + retried, "parse_fails": failures,
            "parse_fail_rate": failures / (len(calls) - overflow) if len(calls) > overflow else None,
            "context_overflow_rate": overflow / len(calls) if calls else None}
