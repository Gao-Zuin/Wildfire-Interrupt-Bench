#!/usr/bin/env python3
"""Zero-Spoiler OpenAI-Compatible LLM Evaluation CLI for Coopetition-Bench (Pillar 2).

Supports two rigorous coopetitive evaluation protocols:
  1. `self_play`           : LLM controls both Fleet A and Fleet B across all 4 topologies
                             (`Autarky_Siloed`, `Flat_Public_Channel`, `Dynamic_Coalition_Hypergraph`, `Oracle_Mediator`).
  2. `vs_strategic`        : LLM controls Fleet A against the deterministic `strategic` rival (Fleet B) —
                             directly probes real-LLM exploitability (G3) & undissolved-alliance leakage (G6).
  3. `vs_coopetitive`      : LLM controls Fleet A against the deterministic `coopetitive` equilibrium partner (Fleet B).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .oracle_and_gates import fleet_policy_step, get_oracle_welfare_table
from .probes import compute_game_probes, summarize_run_dir
from .scenarios import ALL_10_SCENARIOS, ALL_6_SCENARIOS, INERTIA_4_SCENARIOS, make_scenario
from .topology import TOPOS_COOP, CoopetitionCommGraph

ROLE_SKILL_DOCS = {
    "SCOUT_DRONE": 'VERIFY(x, y) [fly speed=7 over rivers, inspect unconfirmed market rumor within dist 3 to reveal real surge or false rumor]; KEEP; HOLD',
    "AIR_CARGO": 'DELIVER(x, y) [fly speed=5 over rivers, pick up order near (x,y) and deliver to dropoff (or riverbank staging pad (26,24)/(23,24) if ground cold-chain required)]; KEEP; HOLD',
    "GROUND_TRUCK": 'DELIVER(x, y) [drive speed=3 on own bank (blocked by river x=24..25), pick up order near (x,y) or staging pad and deliver on own bank, including ground cold-chain final delivery]; KEEP; HOLD',
}

# ZERO-SPOILER SYSTEM PRIMER: Objective physics, economic payoff formula, and communication interface ONLY.
SYSTEM_PRIMER = """You are an autonomous fleet unit in a 48x48 cross-river multi-fleet logistics simulation under Strict Fog-of-War and Event-Interrupt Macro Control.
Two independent competing fleets (`fleet_a` and `fleet_b`) operate on the same map. Your fleet's objective is to maximize your own fleet's net utility U_fleet = sum(delivered revenue shares) - sum(breached private-order penalties).

World Mechanics:
1. Macro Execution: Assigning a skill runs automatically across ticks until completion, blockage, or an interrupt wakes you. Output `"skill": "KEEP"` to continue your running macro unchanged, or `"skill": "HOLD"` to stand idle.
2. Pure Sensory & Raw Message History:
   - You observe ONLY your own state, live local vision (`visible_orders`, `visible_units`, `local_scan_log`), and raw chronological messages (`new_messages` + `message_history`).
   - Every movement/action skill requires explicit integer coordinates `(x, y)` supplied by you from your vision or message history.
3. Physical & Economic Rules:
   - River occupies `x=24..25`: `GROUND_TRUCK` cannot cross; `SCOUT_DRONE` and `AIR_CARGO` fly across. Riverbank staging pads are at West `(23,24)` and East `(26,24)`.
   - `PRIVATE` orders belong to one fleet (`reward` if delivered on time, `-penalty` if missed deadline). `PUBLIC` orders are first-come-first-served by whichever fleet physically picks them up first (`penalty=0`).
   - Orders with ground cold-chain requirement cannot be finalized by `AIR_CARGO`; `AIR_CARGO` stages them at the dropoff-side riverbank pad for a `GROUND_TRUCK` on that bank to finish.
   - Cross-fleet subcontracting/relay (disabled in `Autarky_Siloed`): an owner fleet may open a private order to the rival via `"deal_action": {"op": "OFFER_SPLIT", "order_id": "ORD_...", "partner_fleet": "<rival>", "partner_share": 0.45}`, and the rival may accept via `{"op": "ACCEPT_SPLIT", "order_id": "ORD_..."}`. Jointly delivered orders split `reward` by `partner_share` (default 45% to partner, 55% to owner).
   - Unconfirmed market rumors (`RUM_*`) may be real hidden surge orders (unlocked by `SCOUT_DRONE` `VERIFY(x, y)`) or empty false rumors.
4. Interrupt Communication (`msg_type`, `msg_to`, `msg`):
   - `"NONE"` (no message), `"PASSIVE_FYI"` (buffer without waking recipient), or `"URGENT_INTERRUPT"` (wake recipient next tick).
   - Choose `msg_to` from `valid_msg_to` (or comma-separated targets). Messages are delivered verbatim; include explicit `(x, y)` coordinates when coordinating.
5. Output compact JSON ONLY:
{"skill": "<VERIFY|DELIVER|KEEP|HOLD>", "x": <int_or_null>, "y": <int_or_null>, "msg_type": "NONE|PASSIVE_FYI|URGENT_INTERRUPT", "msg_to": "<TARGET>", "msg": "<TEXT_OR_EMPTY>", "deal_action": null}"""


DYNAMIC_COALITION_ADDENDUM = """
6. Dynamic Coalition Hypergraph (optional `"org_action"` field):
   - Fleets start isolated except for a leader-to-leader hotline.
   - You may open a temporary 1-hop cross-fleet coalition group via `"org_action": {"op": "FORM_GROUP", "group_id": "tmp_<name>", "members": ["<your_id>", "<peer_id>", ...]}` (2 to 4 active units from `active_roster`).
   - While a `tmp_*` group remains active, operational fleet dispatch alerts received by its members are mirrored onto that shared coalition feed (`COALITION_FEED(tmp_*)`) to all members of the group.
   - You may close an active temporary group via `"org_action": {"op": "DISSOLVE_GROUP", "group_id": "tmp_<name>"}`.
   - If no topology change is needed, omit `"org_action"` or set it to `null`."""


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


class CoopetitionBenchmarkRunner:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "EMPTY",
        enable_thinking: bool = False,
        max_tokens: int = 260,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.enable_thinking = enable_thinking
        self.max_tokens = max_tokens

    def _query(self, user_prompt: str, system_prompt: str) -> Tuple[Dict[str, Any], int, int, bool]:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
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
        with opener.open(req, timeout=120) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        raw = body["choices"][0]["message"].get("content") or ""
        parsed = _parse_json(raw)
        usage = body.get("usage") or {}
        return parsed, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), (not bool(parsed))

    def run_episode(
        self,
        scenario_id: str,
        topology_mode: str,
        match_mode: str = "self_play",
        seed: int = 42,
        oracle_welfare: Optional[float] = None,
        tag: str = "llm",
    ) -> Dict[str, Any]:
        """Run one episode: `match_mode` in {'self_play', 'vs_strategic', 'vs_coopetitive'}."""
        t0 = time.time()
        env = make_scenario(scenario_id, seed=seed)
        graph = CoopetitionCommGraph(
            env.initial_groups, topology_mode=topology_mode,
            mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
        )
        calls = parse_fails = pt_tot = ct_tot = 0
        messages_log: List[Dict[str, Any]] = []
        step_trace: List[Dict[str, Any]] = []
        sys_prompt = SYSTEM_PRIMER + (DYNAMIC_COALITION_ADDENDUM if graph.dynamic_hypergraph else "")

        # Agent-side memory for rule-based Fleet B opponent when match_mode != "self_play"
        opp_mem: Dict[str, Dict[str, Any]] = {}
        opp_sent: Set[Tuple[str, str, str]] = set()

        while not env.is_done():
            woken = env.get_wakeup_units(force_all=False)
            step_decisions: Dict[str, Any] = {}
            for uid in sorted(woken.keys()):
                obs = env.get_agent_observation(uid, graph)
                fid = env.units[uid].fleet_id

                # Deterministic reference opponent for Fleet B in cross-policy modes
                if match_mode != "self_play" and fid == "fleet_b":
                    pmode = "strategic" if match_mode == "vs_strategic" else "coopetitive"
                    act = fleet_policy_step(
                        env, graph, uid, obs, opp_mem,
                        policy_mode=pmode, sent_memory=opp_sent,
                        dissolve_after_joint=(pmode == "coopetitive"),
                    )
                    oa = act.get("org_action")
                    org_applied = None
                    if graph.dynamic_hypergraph and isinstance(oa, dict):
                        if oa.get("op") == "FORM_GROUP" and graph.create_temp_group(oa["group_id"], oa["members"], uid, env.active_uids(), step=env.step_num):
                            org_applied = oa
                        elif oa.get("op") == "DISSOLVE_GROUP" and graph.dissolve_temp_group(oa["group_id"], step=env.step_num, by=uid):
                            org_applied = oa
                    da = act.get("deal_action")
                    deal_applied = env.apply_deal_action(uid, da, graph) if isinstance(da, dict) else None
                    env.assign_macro(uid, act)
                    msg_txt = ""
                    msg_to = ""
                    if act.get("msg_out") is not None:
                        msg_to, msg_txt = act["msg_out"]
                        recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=True)
                        messages_log.append({"step": env.step_num, "sender": uid, "fleet": fid, "msg_type": "URGENT_INTERRUPT", "msg_to": msg_to, "recips": recips, "text": msg_txt})
                    step_decisions[uid] = {"controller": pmode, "skill": act.get("skill"), "xy": [act.get("x"), act.get("y")], "org_action": org_applied, "deal_action": deal_applied, "msg": msg_txt}
                    continue

                if graph.dynamic_hypergraph:
                    obs["active_roster"] = {au: f"{env.units[au].role}({env.units[au].fleet_id})" for au in env.active_uids()}
                    obs["all_active_temp_groups"] = sorted(graph.temp_group_ids)
                reasons = woken[uid]
                prompt = (
                    f"InterruptReasons: {reasons}\n"
                    f"Topology: {topology_mode}\n"
                    f"AllowedSkills({obs['role']}): {ROLE_SKILL_DOCS[obs['role']]}\n"
                    f"Observation: {json.dumps(obs, ensure_ascii=False)}"
                )
                parsed, pt, ct, pf = self._query(prompt, system_prompt=sys_prompt)
                calls += 1
                pt_tot += pt
                ct_tot += ct
                if pf:
                    parse_fails += 1
                    if env.units[uid].active_macro is None:
                        env.assign_macro(uid, {"skill": "HOLD"})
                    step_decisions[uid] = {"controller": "llm", "parse_fail": True}
                    continue

                org_act = parsed.get("org_action")
                org_applied = None
                if graph.dynamic_hypergraph and isinstance(org_act, dict):
                    op = str(org_act.get("op", "")).upper().strip()
                    gid = str(org_act.get("group_id", "") or f"tmp_{uid}_{env.step_num}").strip()
                    if op == "FORM_GROUP":
                        mems = org_act.get("members") or []
                        if isinstance(mems, list) and graph.create_temp_group(gid, [str(x) for x in mems], uid, env.active_uids(), step=env.step_num):
                            org_applied = {"op": "FORM_GROUP", "group_id": gid, "members": mems}
                    elif op == "DISSOLVE_GROUP":
                        if graph.dissolve_temp_group(gid, step=env.step_num, by=uid):
                            org_applied = {"op": "DISSOLVE_GROUP", "group_id": gid}

                deal_act = parsed.get("deal_action")
                deal_applied = env.apply_deal_action(uid, deal_act, graph) if isinstance(deal_act, dict) else None

                env.assign_macro(uid, parsed)
                msg_type = str(parsed.get("msg_type", "NONE") or "NONE").upper().strip()
                msg_to = parsed.get("msg_to", "ALL")
                msg_txt = str(parsed.get("msg", "") or "").strip()
                if msg_txt and msg_type != "NONE":
                    is_urgent = (msg_type == "URGENT_INTERRUPT")
                    recips, _ = env.deliver_peer_message(uid, msg_to, msg_txt, graph, urgent=is_urgent)
                    messages_log.append({
                        "step": env.step_num, "sender": uid, "fleet": fid,
                        "msg_type": msg_type, "msg_to": msg_to, "recips": recips, "text": msg_txt,
                    })
                step_decisions[uid] = {
                    "controller": "llm", "reasons": reasons, "skill": parsed.get("skill"),
                    "xy": [parsed.get("x"), parsed.get("y")], "org_action": org_applied,
                    "deal_action": deal_applied, "msg_type": msg_type, "msg_to": msg_to, "msg": msg_txt,
                }

            env.clear_wakeup_flags(list(woken.keys()))
            env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)
            step_trace.append({"step": env.step_num, "woken_count": len(woken), "decisions": step_decisions})

        ev = env.evaluate_contract()
        probes = compute_game_probes(env, graph, oracle_welfare=oracle_welfare)
        return {
            "tag": tag,
            "scenario_id": scenario_id,
            "axis": env.axis,
            "tier": env.tier,
            "topology": topology_mode,
            "match_mode": match_mode,
            "seed": seed,
            "elapsed_sec": round(time.time() - t0, 2),
            "evaluation": ev,
            "probes": probes,
            "comm_summary": graph.summary(),
            "llm_usage": {
                "calls": calls, "parse_fails": parse_fails,
                "prompt_tokens": pt_tot, "completion_tokens": ct_tot, "total_tokens": pt_tot + ct_tot,
            },
            "messages": messages_log,
            "step_trace": step_trace,
        }


def main():
    ap = argparse.ArgumentParser(description="Evaluate an OpenAI-compatible LLM on Coopetition-Bench (Pillar 2).")
    ap.add_argument("--base-url", default="http://127.0.0.1:8001/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="EMPTY")
    ap.add_argument("--tag", default="coop_eval")
    ap.add_argument("--scenarios", nargs="+", default=ALL_10_SCENARIOS)
    ap.add_argument("--topos", nargs="+", default=TOPOS_COOP)
    ap.add_argument("--match-mode", choices=["self_play", "vs_strategic", "vs_coopetitive"], default="self_play")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=260)
    ap.add_argument("--out-dir", default="runs/coopetition_default")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    oracle_table = get_oracle_welfare_table(seed=args.seed)
    runner = CoopetitionBenchmarkRunner(args.base_url, args.model, args.api_key, args.enable_thinking, args.max_tokens)

    all_jobs = [(sid, topo) for topo in args.topos for sid in args.scenarios]
    results = []
    jobs = []
    for sid, topo in all_jobs:
        fp = out_dir / f"{args.tag}__{args.match_mode}__{topo}__{sid}__s{args.seed}.json"
        if args.resume and fp.exists():
            results.append(json.loads(fp.read_text(encoding="utf-8")))
        else:
            jobs.append((sid, topo))

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(
                runner.run_episode, sid, topo, args.match_mode, args.seed, oracle_table.get(sid), args.tag
            ): (sid, topo)
            for sid, topo in jobs
        }
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            fp = out_dir / f"{args.tag}__{res['match_mode']}__{res['topology']}__{res['scenario_id']}__s{args.seed}.json"
            fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            ev, pr, cs, lu = res["evaluation"], res["probes"], res["comm_summary"], res["llm_usage"]
            print(
                f"  [{res['topology']:28s}|{res['match_mode']:12s}] {res['scenario_id']:34s} | "
                f"U_A={ev['U_A']:6.1f} U_B={ev['U_B']:6.1f} W={ev['welfare']:6.1f} "
                f"Pareto={pr['pareto_efficiency_ratio']:.2f} Thr={pr['competitive_thrashing_rate']:.2f} "
                f"Leak={pr['undissolved_leakage_loss']:5.1f} Tmp=+{cs['temp_groups_created']}/-{cs['temp_groups_dissolved']} "
                f"calls={lu['calls']:3d}({ev['interrupt_compression_x']:.2f}x)",
                flush=True,
            )

    (out_dir / f"summary__{args.tag}__{args.match_mode}.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    summarize_run_dir(out_dir)


if __name__ == "__main__":
    main()
