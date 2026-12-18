"""Shared OpenAI-compatible LLM client and macro sanitizer for all external baselines.

Ensures 100% identical temperature, JSON parsing, coordinate sanitization, thinking toggle,
and token/call accounting across LangGraph_Supervisor, Shared_Blackboard, and DyLAN_Importance.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, Optional, Tuple


def parse_json_obj(raw: str) -> Dict[str, Any]:
    s = re.sub(r"<think>.*?</think>", "", (raw or ""), flags=re.S).strip()
    if "```" in s:
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", s, flags=re.S)
        if m:
            s = m.group(1)
    m = re.search(r"\{.*\}", s, flags=re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except Exception:
        try:
            return json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))
        except Exception:
            return {}


def sanitize_macro(cmd: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(cmd) if isinstance(cmd, dict) else {"skill": "HOLD"}
    for k in ("x", "y"):
        v = out.get(k)
        if v is not None:
            try:
                out[k] = float(v)
            except (TypeError, ValueError):
                out[k] = None
    if "count" in out and out["count"] is not None:
        try:
            out["count"] = int(round(float(out["count"])))
        except (TypeError, ValueError):
            out["count"] = 2
    return out


class OpenAICompatClient:
    """Thin zero-dependency client matching wildfire_bench & coopetition_bench eval_llm.py."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8001/v1",
        model: str = "qwen-fp8",
        api_key: str = "EMPTY",
        enable_thinking: bool = False,
        max_tokens: int = 320,
        mock_fn: Optional[Callable[[str, str], str]] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.enable_thinking = enable_thinking
        self.max_tokens = max_tokens
        self.mock_fn = mock_fn

    def query(self, system_prompt: str, user_prompt: str, max_tokens: Optional[int] = None) -> Tuple[Dict[str, Any], int, int, bool]:
        if self.mock_fn is not None:
            raw = self.mock_fn(system_prompt, user_prompt)
            parsed = parse_json_obj(raw)
            return parsed, len(user_prompt) // 4, len(raw) // 4, (not bool(parsed))

        req_max = max_tokens if max_tokens is not None else self.max_tokens
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": req_max,
        }
        if "qwen" in self.model.lower():
            payload["chat_template_kwargs"] = {"enable_thinking": self.enable_thinking}

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            method="POST",
        )
        opener = (
            urllib.request.build_opener(urllib.request.ProxyHandler({}))
            if ("127.0.0.1" in self.base_url or "localhost" in self.base_url)
            else urllib.request.build_opener()
        )
        try:
            with opener.open(req, timeout=180) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code != 400:
                raise
            err_txt = e.read().decode("utf-8", errors="replace")
            m = re.search(r"maximum context length is (\d+) tokens.*?\((\d+) in the messages", err_txt, flags=re.S)
            if not m:
                raise
            avail = int(m.group(1)) - int(m.group(2)) - 64
            if avail < 64:
                return {}, int(m.group(2)), 0, True
            payload["max_tokens"] = avail
            req2 = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
                method="POST",
            )
            with opener.open(req2, timeout=180) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        raw = body["choices"][0]["message"].get("content") or ""
        parsed = parse_json_obj(raw)
        usage = body.get("usage") or {}
        return parsed, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), (not bool(parsed))
