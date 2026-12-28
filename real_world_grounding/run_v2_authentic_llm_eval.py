#!/usr/bin/env python3
"""Evaluate model architectures on V2 episodes, with configuration-safe resume and exact scores."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import wildfire_bench.scenarios as wf_scen
from wildfire_bench.eval_llm import WildfireBenchmarkRunner
from wildfire_bench.oracle_and_gates import run_oracle_episode
from wildfire_bench.run_records import RunBook, run_config
from baselines.llm_client import OpenAICompatClient
from baselines.langgraph_supervisor import run_p1_langgraph_supervisor
from baselines.shared_blackboard import run_p1_shared_blackboard
from real_world_grounding.offline_witness_solver import run_offline_omniscient_witness
from real_world_grounding.real_world_evaluator_v2 import (
    audit_physical_sanity, triage_inputs,
    compute_real_world_triage_score,
)


NATIVE_ARCHS = ("Dynamic_Hypergraph", "Flat_Broadcast", "Siloed_3Hop")


def _score_live_episode(
    sid: str, arch: str, base_url: str, model: str, seed: int, max_tokens: int,
    enable_thinking: bool,
) -> Dict[str, Any]:
    """Run one live LLM episode and compute exact Layer-2 Triage Score by capturing the final env state."""
    if arch in NATIVE_ARCHS:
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
        raise ValueError(f"{sid} has no historical scoring inputs")
    return res


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8003/v1")
    ap.add_argument("--model", default="qwen-fp8")
    ap.add_argument(
        "--scenarios",
        nargs="+",
        choices=wf_scen.REAL_V2_12_SCENARIOS,
        default=["WF_V2_Rice_Ridge_2017_MT_64x64"],
    )
    ap.add_argument("--archs", nargs="+", choices=(*NATIVE_ARCHS, "Shared_Blackboard", "LangGraph_Supervisor"), default=["Dynamic_Hypergraph", "LangGraph_Supervisor"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--noise-level", choices=["clean", "realistic"], default="clean")
    ap.add_argument("--out-dir", default="runs/v2_authentic_llm_s42")
    ap.add_argument("--no-cache", action="store_true", help="Re-execute the requested subset")
    args = ap.parse_args(argv)
    if args.max_tokens <= 0:
        ap.error("--max-tokens must be positive")
    old_noise = os.environ.get("BENCH_NOISE_LEVEL")
    os.environ["BENCH_NOISE_LEVEL"] = args.noise_level
    try:
        run_batch(args)
    finally:
        if old_noise is None:
            os.environ.pop("BENCH_NOISE_LEVEL", None)
        else:
            os.environ["BENCH_NOISE_LEVEL"] = old_noise


def run_batch(args):
    tasks = list(dict.fromkeys((s, a) for s in args.scenarios for a in args.archs))
    config = run_config(args, "v2", historical=True)
    out_dir = Path(args.out_dir)
    name = f"summary_v2_{args.noise_level}.json"
    book = RunBook(out_dir, config, tasks, prefix=f"v2_{args.noise_level}",
                   resume=not args.no_cache, summary_name=name)
    controls = {}
    failed = 0
    for sid, arch in tasks:
        if (sid, arch) in book.cached:
            print(f"[cached] {sid} {arch} | 0 new calls")
            continue
        book.start(sid, arch)
        try:
            if sid not in controls:
                env = wf_scen.make_scenario(sid, seed=args.seed)
                audit = audit_physical_sanity(env)
                if not audit["sanity_pass"]:
                    raise ValueError(f"Physical sanity failed for {sid}: {audit['issues']}")
                wenv = env.clone_state()
                witness = run_offline_omniscient_witness(wenv)
                run_oracle_episode(env, "Oracle_Bridge_1Hop")
                rule = compute_real_world_triage_score(env)
                controls[sid] = {
                    "reference_scores": {"map_size": audit["map_size"], "n_units": audit["n_units"],
                                         "witness_triage": witness["triage_score"],
                                         "ifelse_triage": rule["triage_score"]},
                    "reference_inputs": {"witness_triage": triage_inputs(wenv),
                                         "ifelse_triage": triage_inputs(env)},
                }
            result = _score_live_episode(sid, arch, args.base_url, args.model, args.seed,
                                         args.max_tokens, args.enable_thinking)
            result.update(controls[sid])
            book.complete(sid, arch, result)
        except Exception as exc:
            failed += 1
            book.fail(sid, arch, exc)
            print(f"[failed] {sid} {arch} | {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        usage = result["llm_usage"]
        print(f"[run] {sid} {arch} | score={result['real_world_triage']['triage_score']:.2f} "
              f"calls={usage['calls']} parse_errors={usage['parse_fails']} "
              f"context_overflows={usage['context_overflows']}", flush=True)
    print(f"Saved {len(book.rows)} rows to {out_dir / name}")
    if failed:
        raise SystemExit(f"{failed} episode(s) failed. See run_manifest.json.")


if __name__ == "__main__":
    main()
