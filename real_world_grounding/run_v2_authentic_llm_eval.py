#!/usr/bin/env python3
"""Live LLM Evaluator for Authentic Variable-Scale ICS-209 v2 Historical Wildfires (with Layer-2 Triage Scoring).

Evaluates real LLMs (e.g., Qwen3.5-35B-A3B-FP8) on authentic large-map variable-scale historical fires
(64x64 Rice Ridge, 80x80 North Complex, 96x96 August Complex) where naive if/else rules FAIL strict clear,
scoring EVERY episode on BOTH strict binary SR AND Layer-2 Continuous Real-World Triage Score (0..100),
benchmarked directly against Layer-3 Offline Omniscient Witness and Naive Online if/else Bot!
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import wildfire_bench.scenarios as wf_scen
from wildfire_bench.eval_llm import WildfireBenchmarkRunner
from wildfire_bench.oracle_and_gates import run_oracle_episode
from baselines.llm_client import OpenAICompatClient
from baselines.langgraph_supervisor import run_p1_langgraph_supervisor
from baselines.shared_blackboard import run_p1_shared_blackboard
from real_world_grounding.offline_witness_solver import run_offline_omniscient_witness
from real_world_grounding.real_world_evaluator_v2 import (
    audit_physical_sanity, triage_inputs, SCORE_VERSION,
    compute_real_world_triage_score,
)


def _score_live_episode(sid: str, arch: str, base_url: str, model: str, seed: int, max_tokens: int, enable_thinking: bool) -> Dict[str, Any]:
    """Run one live LLM episode and compute exact Layer-2 Triage Score by capturing the final env state."""
    if arch in ("Dynamic_Hypergraph", "Flat_Broadcast", "Siloed_3Hop"):
        runner = WildfireBenchmarkRunner(base_url, model, "EMPTY", enable_thinking, max_tokens)
        res = runner.run_episode(sid, arch, seed=seed, tag="v2_authentic")
    elif arch == "LangGraph_Supervisor":
        client = OpenAICompatClient(base_url, model, "EMPTY", enable_thinking=enable_thinking, max_tokens=max_tokens)
        res = run_p1_langgraph_supervisor(sid, client, seed=seed, tag="v2_authentic")
    elif arch == "Shared_Blackboard":
        client = OpenAICompatClient(base_url, model, "EMPTY", enable_thinking=enable_thinking, max_tokens=max_tokens)
        res = run_p1_shared_blackboard(sid, client, seed=seed, tag="v2_authentic")
    else:
        raise ValueError(f"Unsupported arch: {arch}")
    if "triage_inputs" not in res:
        raise ValueError(f"No historical scoring inputs for {sid}")
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8003/v1")
    ap.add_argument("--model", default="qwen-fp8")
    ap.add_argument(
        "--scenarios",
        nargs="+",
        default=["WF_V2_Rice_Ridge_2017_MT_64x64"],
    )
    ap.add_argument("--archs", nargs="+", default=["Dynamic_Hypergraph", "LangGraph_Supervisor"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--noise-level", choices=["clean", "realistic"], default="clean")
    ap.add_argument("--out-dir", default="runs/v2_authentic_llm_s42")
    args = ap.parse_args()

    os.environ["BENCH_NOISE_LEVEL"] = args.noise_level
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_rows: List[Dict[str, Any]] = []

    config = {"runner": "v2", "model": args.model, "max_tokens": args.max_tokens,
              "seed": args.seed, "noise_level": args.noise_level, "score_version": SCORE_VERSION,
              "enable_thinking": args.enable_thinking,
              "endpoint_sha256": hashlib.sha256(args.base_url.rstrip("/").encode()).hexdigest()}
    key = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:20]
    for sid in args.scenarios:
        e_chk = wf_scen.make_scenario(sid, seed=args.seed)
        aud = audit_physical_sanity(e_chk)
        e_wit = e_chk.clone_state()
        r_wit = run_offline_omniscient_witness(e_wit)
        e_rul = wf_scen.make_scenario(sid, seed=args.seed)
        run_oracle_episode(e_rul, "Oracle_Bridge_1Hop")
        r_rul = compute_real_world_triage_score(e_rul)
        print(
            f"\n=== {sid} ({aud['map_size']}, {aud['n_units']}u, sanity={aud['sanity_pass']}) ===\n"
            f"  [REF] Offline_Witness  : Triage={r_wit['triage_score']:5.1f} (SR={r_wit['strict_all_clear']}, Lives={r_wit['lives_on_time_pct']:.0f}%, WUI={r_wit['wui_cleared']})\n"
            f"  [REF] Naive_IfElse_Bot : Triage={r_rul['triage_score']:5.1f} (SR={r_rul['strict_all_clear']}, Lives={r_rul['lives_on_time_pct']:.0f}%, WUI={r_rul['wui_cleared']})",
            flush=True,
        )

        for arch in args.archs:
            fp = out_dir / f"v2_{args.noise_level}__{key}__{arch}__{sid}__s{args.seed}.json"
            res = {}
            if fp.exists():
                try:
                    res = json.loads(fp.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    pass
            if not (isinstance(res, dict) and res.get("run_config") == config and
                    res.get("scenario_id") == sid and res.get("topology") == arch and
                    res.get("triage_inputs") and res.get("reference_inputs")):
                try:
                    res = _score_live_episode(sid, arch, args.base_url, args.model, args.seed, args.max_tokens, args.enable_thinking)
                    res["run_config"] = config
                    res["reference_inputs"] = {"witness_triage": triage_inputs(e_wit),
                                               "ifelse_triage": triage_inputs(e_rul)}
                    fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
                except Exception as exc:
                    print(f"  [ERROR] {arch:22s}: {exc!r}", flush=True)
                    summary_rows.append({"scenario_id": sid, "arch": arch, "status": "CRASH", "error": repr(exc)})
                    continue
            tr = res.get("real_world_triage", {})
            lu = res.get("llm_usage", {})
            print(
                f"  [LLM] {arch:22s}: Triage={tr.get('triage_score', 0):5.1f} (SR={tr.get('strict_all_clear')}, "
                f"Lives={tr.get('lives_on_time_pct', 0):.0f}%, WUI={tr.get('wui_cleared')}) | "
                f"Tok={lu.get('total_tokens', 0)/1e3:.0f}k PF={lu.get('parse_fails', 0)}/{lu.get('calls', 0)}",
                flush=True,
            )
            summary_rows.append({
                "scenario_id": sid,
                "seed": args.seed, "noise_level": args.noise_level, "episode_file": fp.name,
                "run_config": config,
                "map_size": aud["map_size"],
                "arch": arch,
                "status": "OK",
                "triage": tr,
                "witness_triage": r_wit["triage_score"],
                "ifelse_triage": r_rul["triage_score"],
                "llm_usage": lu,
            })

    (out_dir / f"summary_v2_{args.noise_level}.json").write_text(
        json.dumps(summary_rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nSaved v2 live LLM summary -> {out_dir / f'summary_v2_{args.noise_level}.json'}")


if __name__ == "__main__":
    main()
