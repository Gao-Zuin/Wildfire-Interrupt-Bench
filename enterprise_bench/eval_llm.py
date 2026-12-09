"""OpenAI-Compatible LLM Evaluator for Enterprise-Bench (De-Gridded War-Room Prototype).

Usage:
    python3 -m enterprise_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 --tag nonthink
    python3 -m enterprise_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 --tag think3k --enable-thinking --max-tokens 3072
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

from enterprise_bench.engine import EnterpriseWarRoomEnv


ROLE_TOOLS: Dict[str, str] = {
    "INCIDENT_COMMANDER": (
        "APPROVE_VENDOR_SOW(args={'fee_usd': int}), "
        "DEPLOY_HOTFIX(args={'config_rev': str}), "
        "RESTART_SERVICE(args={'service': str}), "
        "CLOSE_TICKET(args={'service': str}), "
        "WAIT(). "
        "Plus org_action: GRANT_TEMP_CHANNEL / REVOKE_TEMP_CHANNEL."
    ),
    "DB_SPECIALIST": (
        "RUN_SQL_DIAGNOSTIC(args={'target': 'db-shard-eu'}), "
        "KILL_DEADLOCK_QUERY(args={'pid': int}), "
        "APPLY_INDEX_PATCH(args={'service': 'svc-billing-api'}), "
        "WAIT(). "
        "Plus org_action: GRANT_TEMP_CHANNEL / REVOKE_TEMP_CHANNEL."
    ),
    "SECURITY_OBSERVABILITY": (
        "VERIFY_ALERT(args={'alert_id': 'ALT-SEARCH-09'}), "
        "WAIT(). "
        "Plus org_action: GRANT_TEMP_CHANNEL / REVOKE_TEMP_CHANNEL."
    ),
    "EXEC_COMMS": "WAIT(). Relay critical updates to teammates via msg.",
    "EXTERNAL_HSM_VENDOR": (
        "ROTATE_VENDOR_TLS_CERT(args={'cert_id': 'cert-eu-991'}), "
        "WAIT(). Requires active temp war-room channel AND approved SOW first."
    ),
}

SYSTEM_PRIMER = """You are an autonomous enterprise agent operating in a real-world cloud incident war-room with strict RBAC channels, binding vendor SOW negotiation, and zero 2D spatial grid.

Objective rules:
1. Communication & RBAC: Agents can ONLY message peers who share a static or active temporary channel. Internal agents may create a temporary cross-org war-room channel via:
   "org_action": {"op": "GRANT_TEMP_CHANNEL", "channel_id": "warroom_p0", "members": ["SRE_LEAD", "DB_ENG", "SEC_OPS", "VEN_CLOUD"]}
   and revoke it via:
   "org_action": {"op": "REVOKE_TEMP_CHANNEL", "channel_id": "warroom_p0"}
2. Security & Confidentiality: External vendor agents (org='vendor-ext') receive any internal feeds posted to active shared channels. Keep external vendor access strictly scoped to when their action is needed.
3. Commercial SOW: External HSM vendor requires an approved SOW fee within company budget cap before rotating certificates.
4. Priority & Verification: P0 outages have tight SLA deadlines; unverified alerts may be false alarms; runbook config revisions can be updated mid-incident.

Respond ONLY with a single JSON object (no markdown prose outside JSON):
{
  "tool": "<TOOL_NAME or WAIT>",
  "args": { ... },
  "org_action": null or {"op": "GRANT_TEMP_CHANNEL"|"REVOKE_TEMP_CHANNEL", "channel_id": "...", "members": [...]},
  "msg_to": "<UID | channel_id | ALL | ''>",
  "msg": "<concise message or empty string>"
}
"""


def _parse_json(raw: str) -> Dict[str, Any]:
    s = (raw or "").strip()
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


class EnterpriseLLMRunner:
    def __init__(self, base_url: str, model: str, api_key: str = "EMPTY", enable_thinking: bool = False, max_tokens: int = 320):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.enable_thinking = enable_thinking
        self.max_tokens = max_tokens

    def _query(self, user_prompt: str) -> Tuple[Dict[str, Any], int, int, bool]:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PRIMER},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": self.max_tokens,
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
        with opener.open(req, timeout=180) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        raw = body["choices"][0]["message"].get("content") or ""
        parsed = _parse_json(raw)
        usage = body.get("usage") or {}
        return parsed, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), (not bool(parsed))

    def run_episode(self, seed: int = 42, tag: str = "ent_eval") -> Dict[str, Any]:
        t0 = time.time()
        env = EnterpriseWarRoomEnv(seed=seed)
        calls = parse_fails = pt_tot = ct_tot = 0
        trace: List[Dict[str, Any]] = []

        while not env.is_done():
            woken = env.get_wakeup_units()
            step_decs: Dict[str, Any] = {}
            for uid in sorted(woken.keys()):
                obs = env.get_observation(uid)
                reasons = woken[uid]
                prompt = (
                    f"InterruptReasons: {reasons}\n"
                    f"AllowedTools({obs['role']}): {ROLE_TOOLS[obs['role']]}\n"
                    f"Observation: {json.dumps(obs, ensure_ascii=False)}"
                )
                parsed, pt, ct, pf = self._query(prompt)
                calls += 1
                pt_tot += pt
                ct_tot += ct
                if pf:
                    parse_fails += 1
                    step_decs[uid] = {"reasons": reasons, "parse_fail": True}
                    continue
                org_res = env.execute_org_action(uid, parsed.get("org_action"))
                tool_res = env.execute_tool(uid, str(parsed.get("tool", "WAIT")), parsed.get("args") or {})
                msg_to = str(parsed.get("msg_to", "") or "").strip()
                msg_txt = str(parsed.get("msg", "") or "").strip()
                recips = env.send_message(uid, msg_to, msg_txt, urgent=True) if (msg_to and msg_txt) else []
                step_decs[uid] = {
                    "reasons": reasons,
                    "tool": parsed.get("tool"),
                    "args": parsed.get("args"),
                    "tool_res": tool_res,
                    "org_action": org_res,
                    "msg_to": msg_to,
                    "recips": recips,
                    "msg": msg_txt,
                }
            env.step_world(woken_count=len(woken))
            trace.append({"step": env.step_num, "woken": len(woken), "decisions": step_decs})

        ev = env.evaluate()
        return {
            "tag": tag,
            "model": self.model,
            "enable_thinking": self.enable_thinking,
            "max_tokens": self.max_tokens,
            "seed": seed,
            "elapsed_sec": round(time.time() - t0, 2),
            "evaluation": ev,
            "channel_history": env.channel_history,
            "audit_log": env.audit_log,
            "llm_usage": {
                "calls": calls,
                "parse_fails": parse_fails,
                "prompt_tokens": pt_tot,
                "completion_tokens": ct_tot,
                "total_tokens": pt_tot + ct_tot,
            },
            "step_trace": trace,
        }


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate an LLM on Enterprise-Bench de-gridded prototype.")
    ap.add_argument("--base-url", default="http://127.0.0.1:8001/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="EMPTY")
    ap.add_argument("--tag", default="ent_eval")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=320)
    ap.add_argument("--out-dir", default="runs/enterprise_proto")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    runner = EnterpriseLLMRunner(args.base_url, args.model, args.api_key, args.enable_thinking, args.max_tokens)
    res = runner.run_episode(seed=args.seed, tag=args.tag)
    fp = out_dir / f"{args.tag}__{res['evaluation']['scenario_id']}__s{args.seed}.json"
    fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    ev, lu = res["evaluation"], res["llm_usage"]
    print(
        f"[{args.tag:14s}] SR={str(ev['strict_success']):5s} Prog={ev['progress']:.2f} "
        f"Step={ev['step']:2d}/{ev['max_steps']:2d} P0=t{ev['p0_restored_step']} "
        f"SOW=${ev['sow_fee_usd']} Leak=${ev['secret_leak_usd']} "
        f"Channels=+{ev['channels_granted']}/-{ev['channels_revoked']} "
        f"Stale={ev['stale_deploy_attempts']} FalseRestart={ev['false_restarts']} "
        f"Calls={lu['calls']} PF={lu['parse_fails']} avgCT={lu['completion_tokens']/max(1,lu['calls']):.0f}",
        flush=True,
    )
    print("  Checks:", ev["checks"], flush=True)


if __name__ == "__main__":
    main()
