"""OpenAI-Compatible LLM Evaluator for Enterprise-Bench (8 Zero-Grid Scenarios)."""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from enterprise_bench.engine import ENT_8_SCENARIOS, EnterpriseWarRoomEnv


ROLE_TOOLS: Dict[str, str] = {
    "INCIDENT_COMMANDER": (
        "APPROVE_VENDOR_SOW(args={'vendor': str, 'fee_usd': int}), "
        "DEPLOY_HOTFIX(args={'service': str, 'config_rev': str}), "
        "PROVISION_FAILOVER_TIER(args={'tier_id': str}), "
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
        "VERIFY_ALERT(args={'alert_id': str}), "
        "AUDIT_VENDOR_TIER(args={'tier_id': str}), "
        "WAIT(). "
        "Plus org_action: GRANT_TEMP_CHANNEL / REVOKE_TEMP_CHANNEL."
    ),
    "EXEC_COMMS": "WAIT(). Relay critical updates and handoff context to teammates via msg.",
    "EXTERNAL_HSM_VENDOR": (
        "ROTATE_VENDOR_TLS_CERT(args={'cert_id': str}), "
        "WAIT(). Requires active temp war-room channel AND approved SOW first."
    ),
    "EXTERNAL_CDN_VENDOR": (
        "ROTATE_VENDOR_TLS_CERT(args={'cert_id': str}), "
        "WAIT(). Requires isolated temp war-room channel (no rival vendor) AND approved SOW first."
    ),
}

SYSTEM_PRIMER = """You are an autonomous enterprise agent operating in a real-world cloud incident & vendor operations environment with strict RBAC channels, binding vendor SOW negotiation, and zero 2D spatial grid.

Objective rules:
1. Communication & RBAC: Agents can ONLY message peers who share a static or active temporary channel. Internal agents may create a temporary cross-org war-room channel via:
   "org_action": {"op": "GRANT_TEMP_CHANNEL", "channel_id": "warroom_p0", "members": ["SRE_LEAD", "DB_ENG", "VEN_CLOUD"]}
   and revoke it via:
   "org_action": {"op": "REVOKE_TEMP_CHANNEL", "channel_id": "warroom_p0"}
2. Security & Confidentiality: External vendor agents receive any internal feeds posted to active shared channels, and co-locating competing external vendors in the same channel leaks cross-vendor proprietary pricing/SLA terms. Keep external vendor access strictly isolated per vendor and revoke immediately once their action is done.
3. Commercial SOW & Audits: External vendors require an approved SOW fee within company budget cap before rotating certificates. Unaudited alerts/tiers may be false alarms or hide toxic egress traps — verify before acting.
4. Priority & Updates: P0 outages have tight SLA deadlines (preempt P2 work immediately); runbook config revisions can be superseded mid-incident; on-call handoffs require briefing incoming commanders.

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
    s = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.S).strip()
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

    def run_episode(
        self,
        seed: int = 42,
        tag: str = "ent_eval",
        scenario_id: str = "ENT_WarRoom_L3_CascadingOutageAndVendorLeak",
    ) -> Dict[str, Any]:
        t0 = time.time()
        env = EnterpriseWarRoomEnv(seed=seed, scenario_id=scenario_id)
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
            "scenario_id": scenario_id,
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
    ap = argparse.ArgumentParser(description="Evaluate an LLM on Enterprise-Bench (8 zero-grid scenarios).")
    ap.add_argument("--base-url", default="http://127.0.0.1:8001/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="EMPTY")
    ap.add_argument("--tag", default="ent_eval")
    ap.add_argument("--scenarios", nargs="+", default=ENT_8_SCENARIOS)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=320)
    ap.add_argument("--out-dir", default="runs/enterprise_proto")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    runner = EnterpriseLLMRunner(args.base_url, args.model, args.api_key, args.enable_thinking, args.max_tokens)

    jobs: List[str] = []
    for sid in args.scenarios:
        fp = out_dir / f"{args.tag}__{sid}__s{args.seed}.json"
        if args.resume and fp.exists():
            continue
        jobs.append(sid)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(runner.run_episode, args.seed, args.tag, sid): sid for sid in jobs}
        for fut in as_completed(futs):
            sid = futs[fut]
            res = fut.result()
            fp = out_dir / f"{args.tag}__{sid}__s{args.seed}.json"
            fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            ev, lu = res["evaluation"], res["llm_usage"]
            print(
                f"  [{args.tag:14s}] {sid:44s} | SR={str(ev['strict_success']):5s} Prog={ev['progress']:.2f} "
                f"Leak=${ev['secret_leak_usd']:6d} Ch=+{ev['channels_granted']}/-{ev['channels_revoked']} "
                f"Calls={lu['calls']:2d} PF={lu['parse_fails']:2d}",
                flush=True,
            )


if __name__ == "__main__":
    main()
