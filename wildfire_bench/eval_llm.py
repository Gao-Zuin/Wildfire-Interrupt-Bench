#!/usr/bin/env python3
"""Zero-Spoiler OpenAI-Compatible LLM Evaluation CLI for Wildfire-Interrupt-Bench."""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .engine import RIVER, STAGING, UNIT_SPECS, WildfireInterruptEnv
from .scenarios import ALL_11_SCENARIOS, ALL_14_SCENARIOS, ALL_16_SCENARIOS, ALL_17_SCENARIOS, ALL_19_SCENARIOS, ALL_20_SCENARIOS, ALL_7_SCENARIOS, make_scenario
from .topology import TOPOS_3, TOPOS_4, WildfireCommGraph

ROLE_SKILL_DOCS = {
    "DRONE": f'INSPECT_ZONE(x, y) [fly over rivers speed={UNIT_SPECS["DRONE"]["speed"]} to (x, y) and thermal-scan within dist 3 to surface hidden hotspots]; VERIFY_REPORT(x, y) [fly over rivers speed={UNIT_SPECS["DRONE"]["speed"]} to (x, y) and inspect unconfirmed smoke report]; KEEP; HOLD',
    "FIREFIGHTER": 'EXTINGUISH_ZONE(x, y) [move/refill/spray surface fires]; EVACUATE_ZONE(x, y) [deliver civilians to BASE, or stage at the designated riverbank pad when available]; DROP_CIVILIAN [safely release carried civilian at current location to abort/re-task]; KEEP; HOLD',
    "BULLDOZER": 'CUT_FIREBREAK(x, y, count=2) [cut 2 fuelbreak tiles around crown-shielded fire so water can clear core]; KEEP; HOLD',
    "HELICOPTER": f'AIRLIFT_EVAC(x, y) [fly over rivers speed={UNIT_SPECS["HELICOPTER"]["speed"]}, carry up to {UNIT_SPECS["HELICOPTER"]["pax_cap"]} civilians to BASE]; EXTINGUISH_ZONE(x, y) [aerial water drop, auto-refills at water]; DROP_CIVILIAN [safely release carried civilian(s) at current location to abort/re-task]; KEEP; HOLD',
}

# SYSTEM PRIMER: States ONLY objective world physics & communication interface.
SYSTEM_PRIMER = """You are an autonomous agent in a multi-agent Wildfire simulation under Strict Fog-of-War and Event-Interrupt Macro Control.

World Mechanics:
1. Macro Execution: Assigning a skill runs automatically across ticks until completion, blockage, or an interrupt wakes you. Output `"skill": "KEEP"` to continue your running macro unchanged, or `"skill": "HOLD"` to stand idle.
2. Pure Sensory & Raw Message History:
   - You observe ONLY your own state, live local vision (`visible_fires`, `visible_civilians`, `local_scan_log`), and raw chronological messages (`new_messages` + `message_history`).
   - Every movement/action skill requires explicit integer coordinates `(x, y)` supplied by you from your vision or message history.
3. Physical Dynamics:
   - Zones with subsurface hotspots cannot be fully extinguished until a DRONE scans the zone (`INSPECT_ZONE`).
   - Zones with crown-fuel shielding cannot be fully extinguished by water until a BULLDOZER cuts fuelbreaks around the zone (`CUT_FIREBREAK`).
   - Unconfirmed caller smoke reports may be real hidden fires or harmless false alarms; visual inspection (`VERIFY_REPORT`) reveals the truth.
   - Ground units cannot cross rivers; only flying units (`DRONE`, `HELICOPTER`) can cross rivers.
4. Interrupt Communication (`msg_type`, `msg_to`, `msg`):
   - `"NONE"`: send no message (`"msg": ""`).
   - `"PASSIVE_FYI"`: buffer message in recipient inbox without interrupting their running macro.
   - `"URGENT_INTERRUPT"`: immediately wake recipient(s) next tick.
   - Choose `msg_to` from `valid_msg_to`. Messages are delivered verbatim; include explicit `(x, y)` coordinates when coordinating targets.
5. Output compact JSON ONLY:
{"skill": "<SKILL_OR_KEEP>", "x": <int_or_null>, "y": <int_or_null>, "msg_type": "NONE|PASSIVE_FYI|URGENT_INTERRUPT", "msg_to": "<TARGET>", "msg": "<TEXT_OR_EMPTY>"}"""


DYNAMIC_HYPERGRAPH_ADDENDUM = """
6. Dynamic Hypergraph Organization (include `"org_action"` field in your JSON; set `null` when no change):
   - You start in siloed squads with no prewired cross-squad bridges.
   - When cross-squad coordination is needed (e.g., requesting an out-of-squad DRONE/BULLDOZER/HELICOPTER or when routing warns `NO_CROSS_SQUAD_LINK`), open a temporary 1-hop hyperedge via `"org_action": {"op": "FORM_GROUP", "group_id": "tmp_<name>", "members": ["<your_id>", "<peer_id>", ...]}` (2 to 4 active units from `active_roster`). Your `msg` in the same turn immediately targets `group_id` or its members.
   - When that temporary task completes, close it via `"org_action": {"op": "DISSOLVE_GROUP", "group_id": "tmp_<name>"}`.
   - Updated JSON schema: {"skill": "<SKILL_OR_KEEP>", "x": <int_or_null>, "y": <int_or_null>, "msg_type": "NONE|PASSIVE_FYI|URGENT_INTERRUPT", "msg_to": "<TARGET>", "msg": "<TEXT_OR_EMPTY>", "org_action": null}"""


def map_primer(env: WildfireInterruptEnv, primer: str = SYSTEM_PRIMER) -> str:
    """Use the same public geometry in native and external P1 prompts."""
    mid = env.height // 2
    columns = [x for x, tile in enumerate(env.terrain[mid])
               if tile == RIVER and all(row[x] == RIVER for row in env.terrain)]
    river = f"x={columns[0]}..{columns[-1]}" if columns else "none"
    pad = next(((x, mid) for x, tile in enumerate(env.terrain[mid])
                if tile == STAGING and x - 1 in columns), None)
    stage = f"({pad[0]},{pad[1]})" if pad else "none"
    bases = ", ".join(f"{k} ({x},{y})" for k, (x, y) in env.shelters.items())
    return (f"{primer}\nPublic map: {env.width}x{env.height}. River: {river}. "
            f"Riverbank relay pad: {stage}. Shelters: {bases}.")


def _parse_json(raw: str) -> Dict[str, Any]:
    if not raw:
        return {}
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    m = re.search(r"\{.*\}", cleaned, flags=re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except Exception:
        try:
            return json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))
        except Exception:
            return {}


def _sanitize_macro_fields(cmd: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce malformed LLM coordinate/count strings (e.g. 'null_placeholder') safely."""
    out = dict(cmd)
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


class WildfireBenchmarkRunner:
    ROUTINE_WAKEUPS = {"MACRO_COMPLETED", "WATCHDOG"}

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "EMPTY",
        enable_thinking: bool = False,
        max_tokens: int = 240,
        adaptive_thinking: bool = False,
        fast_max_tokens: int = 280,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.enable_thinking = enable_thinking
        self.max_tokens = max_tokens
        self.adaptive_thinking = adaptive_thinking
        self.fast_max_tokens = fast_max_tokens

    def _should_think(self, reasons: List[str], step_num: int) -> bool:
        if not self.adaptive_thinking:
            return self.enable_thinking
        if step_num == 0:
            return True
        return any(str(r).split(":")[0] not in self.ROUTINE_WAKEUPS for r in reasons)

    def _query(
        self,
        user_prompt: str,
        system_prompt: str = SYSTEM_PRIMER,
        think_override: Optional[bool] = None,
    ) -> Tuple[Dict[str, Any], int, int, bool]:
        use_thinking = self.enable_thinking if think_override is None else think_override
        req_max_tokens = self.max_tokens if (use_thinking or not self.adaptive_thinking) else self.fast_max_tokens
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            "temperature": 0.0,
            "max_tokens": req_max_tokens,
        }
        if "qwen" in self.model.lower():
            payload["chat_template_kwargs"] = {"enable_thinking": use_thinking}
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            method="POST",
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if ("127.0.0.1" in self.base_url or "localhost" in self.base_url) else urllib.request.build_opener()
        try:
            with opener.open(req, timeout=120) as resp:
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
            with opener.open(req2, timeout=120) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        raw = body["choices"][0]["message"].get("content") or ""
        parsed = _parse_json(raw)
        usage = body.get("usage") or {}
        return parsed, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), (not bool(parsed))

    def run_episode(self, scenario_id: str, topology_mode: str, seed: int = 42, force_poll_all: bool = False, tag: str = "llm") -> Dict[str, Any]:
        t0 = time.time()
        env = make_scenario(scenario_id, seed=seed)
        graph = WildfireCommGraph(env.initial_groups, topology_mode=topology_mode, bridge_uids=env.bridge_uids)
        calls = parse_fails = pt_tot = ct_tot = thinking_calls = fast_calls = 0
        messages_log: List[Dict[str, Any]] = []
        step_trace: List[Dict[str, Any]] = []

        sys_prompt = map_primer(env) + (DYNAMIC_HYPERGRAPH_ADDENDUM if graph.dynamic_hypergraph else "")
        while not env.is_done():
            woken = env.get_wakeup_units(force_all=force_poll_all)
            step_decisions: Dict[str, Any] = {}
            for uid in sorted(woken.keys()):
                obs = env.get_agent_observation(uid, graph)
                if isinstance(obs.get("message_history"), list) and len(obs["message_history"]) > 24:
                    obs["message_history"] = obs["message_history"][-24:]
                if graph.dynamic_hypergraph:
                    obs["active_roster"] = {au: env.units[au].role for au in env.active_uids()}
                    obs["active_temp_groups"] = {
                        gid: list(graph.edges[gid].members)
                        for gid in sorted(graph.temp_group_ids)
                        if gid in graph.edges
                    }
                reasons = woken[uid]
                prompt = f"InterruptReasons: {reasons}\nAllowedSkills({obs['role']}): {ROLE_SKILL_DOCS[obs['role']]}\nObservation: {json.dumps(obs, ensure_ascii=False)}"
                use_think = self._should_think(reasons, env.step_num)
                if use_think:
                    thinking_calls += 1
                else:
                    fast_calls += 1
                parsed, pt, ct, pf = self._query(prompt, system_prompt=sys_prompt, think_override=use_think)
                calls += 1; pt_tot += pt; ct_tot += ct
                if pf:
                    parse_fails += 1
                    if env.units[uid].active_macro is None:
                        env.assign_macro(uid, {"skill": "HOLD"})
                    continue
                org_act = parsed.get("org_action")
                org_applied = None
                if graph.dynamic_hypergraph and isinstance(org_act, dict):
                    op = str(org_act.get("op", "")).upper().strip()
                    gid = str(org_act.get("group_id", "") or f"tmp_{uid}_{env.step_num}").strip()
                    if op == "FORM_GROUP":
                        mems = org_act.get("members") or []
                        if isinstance(mems, list) and graph.create_temp_group(gid, [str(x) for x in mems], uid, env.active_uids()):
                            org_applied = {"op": "FORM_GROUP", "group_id": gid, "members": mems}
                    elif op == "DISSOLVE_GROUP":
                        if graph.dissolve_temp_group(gid):
                            org_applied = {"op": "DISSOLVE_GROUP", "group_id": gid}
                parsed = _sanitize_macro_fields(parsed)
                env.assign_macro(uid, parsed)
                msg_type = str(parsed.get("msg_type", "NONE") or "NONE").upper().strip()
                msg_to = parsed.get("msg_to", "ALL")
                msg_txt = str(parsed.get("msg", "") or "").strip()
                recips = []
                if msg_txt and msg_type != "NONE":
                    is_urgent = (msg_type == "URGENT_INTERRUPT")
                    recips, rmode = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=is_urgent)
                    if graph.dynamic_hypergraph and rmode == "fallback" and str(msg_to).upper() != "ALL":
                        env.units[uid].local_scan_log.append(
                            f"t={env.step_num}:NO_CROSS_SQUAD_LINK({msg_to})->fell back to squad neighbors; use FORM_GROUP for direct 1-hop."
                        )
                    messages_log.append({"step": env.step_num, "sender": uid, "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt})
                step_decisions[uid] = {"reasons": reasons, "skill": parsed.get("skill"), "xy": [parsed.get("x"), parsed.get("y")], "org_action": org_applied, "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt}

            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
            step_trace.append({"step": env.step_num, "woken_count": len(woken), "decisions": step_decisions})

        ev = env.evaluate_contract()
        return {
            "tag": tag, "scenario_id": scenario_id, "tier": env.tier, "topology": topology_mode, "seed": seed,
            "noise_level": getattr(env, "noise_level", "clean"),
            "elapsed_sec": round(time.time() - t0, 2), "evaluation": ev, "comm_summary": graph.summary(),
            "llm_usage": {"calls": calls, "parse_fails": parse_fails, "thinking_calls": thinking_calls, "fast_calls": fast_calls, "prompt_tokens": pt_tot, "completion_tokens": ct_tot, "total_tokens": pt_tot + ct_tot},
            "messages": messages_log, "step_trace": step_trace,
        }


def main():
    ap = argparse.ArgumentParser(description="Evaluate an OpenAI-compatible LLM on Wildfire-Interrupt-Bench.")
    ap.add_argument("--base-url", default="http://127.0.0.1:8001/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="EMPTY")
    ap.add_argument("--tag", default="eval")
    ap.add_argument("--scenarios", nargs="+", default=ALL_20_SCENARIOS)
    ap.add_argument("--topos", nargs="+", default=TOPOS_4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--force-poll-all", action="store_true")
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--adaptive-thinking", action="store_true", help="Interrupt-gated System-1/System-2 routing: think on interrupts, fast non-thinking on routine wakeups")
    ap.add_argument("--fast-max-tokens", type=int, default=280, help="Max tokens for fast System-1 turns under --adaptive-thinking")
    ap.add_argument("--max-tokens", type=int, default=240)
    ap.add_argument("--out-dir", default="runs/default")
    ap.add_argument("--noise-level", choices=["clean", "realistic"], default="clean", help="Operational noise level (clean vs realistic ICS-209 chatter/false-smoke)")
    ap.add_argument("--resume", action="store_true", help="Skip episodes whose output JSON already exists in --out-dir")
    args = ap.parse_args()
    os.environ["BENCH_NOISE_LEVEL"] = args.noise_level

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    runner = WildfireBenchmarkRunner(
        args.base_url, args.model, args.api_key, args.enable_thinking, args.max_tokens,
        adaptive_thinking=args.adaptive_thinking, fast_max_tokens=args.fast_max_tokens,
    )
    all_jobs = [(sid, topo) for topo in args.topos for sid in args.scenarios]
    results = []
    jobs = []
    for sid, topo in all_jobs:
        fp = out_dir / f"{args.tag}__{topo}__{sid}__s{args.seed}.json"
        if args.resume and fp.exists():
            results.append(json.loads(fp.read_text(encoding="utf-8")))
        else:
            jobs.append((sid, topo))
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(runner.run_episode, sid, topo, args.seed, args.force_poll_all, args.tag): (sid, topo) for sid, topo in jobs}
        for fut in as_completed(futs):
            sid, topo = futs[fut]
            try:
                res = fut.result()
            except Exception as exc:
                print(f"  [ERROR] {topo} | {sid}: {exc!r}", flush=True)
                continue
            results.append(res)
            (out_dir / f"{args.tag}__{res['topology']}__{res['scenario_id']}__s{args.seed}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
            ev, lu = res["evaluation"], res["llm_usage"]
            print(f"  [{res['topology']:20s}] {res['scenario_id']:32s} | SR={str(ev['strict_success']):5s} Progress={ev['progress']:.2f} Step={ev['step']:2d}/{ev['max_steps']:2d} Calls={lu['calls']:3d}({ev['interrupt_compression_x']:.2f}x)", flush=True)
    (out_dir / f"summary__{args.tag}.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
