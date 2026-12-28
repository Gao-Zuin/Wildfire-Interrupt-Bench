"""Unified CLI Evaluator for External SOTA Baselines (LangGraph_Supervisor, Shared_Blackboard, DyLAN_Importance).

Usage:
    PYTHONPATH=/home/gzy/.local/lib/mas_pkgs /data/gzy/venvs/vllm/bin/python -u -m baselines.eval_baselines \
        --pillar 1 --methods LangGraph_Supervisor Shared_Blackboard DyLAN_Importance \
        --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 --enable-thinking --max-tokens 3072 \
        --workers 8 --out-dir runs/p1_ext_baselines_think3k_s42 --resume
"""

from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from wildfire_bench.run_records import RunBook, run_config, write_json
from wildfire_bench.scenarios import ALL_16_SCENARIOS, ALL_17_SCENARIOS, ALL_20_SCENARIOS
from coopetition_bench.scenarios import ALL_11_SCENARIOS, ALL_12_SCENARIOS, ALL_14_SCENARIOS, BARGAIN_SCENARIOS
from coopetition_bench.oracle_and_gates import get_oracle_return_table
from coopetition_bench.eval_llm import POPULATION_MODES, summarize_population_results

from baselines.llm_client import OpenAICompatClient
from baselines.langgraph_supervisor import run_p1_langgraph_supervisor, run_p2_langgraph_supervisor
from baselines.shared_blackboard import run_p1_shared_blackboard, run_p2_shared_blackboard
from baselines.dylan_importance import run_p1_dylan_importance, run_p2_dylan_importance


METHODS_ALL = ["LangGraph_Supervisor", "Shared_Blackboard", "DyLAN_Importance"]


def _run_one(
    pillar: int,
    method: str,
    scenario_id: str,
    client: OpenAICompatClient,
    seed: int,
    tag: str,
    oracle_total: Any = None,
    supervisor_cap: Optional[int] = None,
    match_mode: str = "self_play",
) -> Dict[str, Any]:
    if pillar == 1:
        if method == "LangGraph_Supervisor":
            return run_p1_langgraph_supervisor(
                scenario_id, client, seed=seed, tag=tag, supervisor_dispatch_cap=supervisor_cap,
            )
        fn_map: Dict[str, Callable[..., Dict[str, Any]]] = {
            "Shared_Blackboard": run_p1_shared_blackboard,
            "DyLAN_Importance": run_p1_dylan_importance,
        }
        return fn_map[method](scenario_id, client, seed=seed, tag=tag)
    fn_map2: Dict[str, Callable[..., Dict[str, Any]]] = {
        "LangGraph_Supervisor": run_p2_langgraph_supervisor,
        "Shared_Blackboard": run_p2_shared_blackboard,
        "DyLAN_Importance": run_p2_dylan_importance,
    }
    return fn_map2[method](
        scenario_id, client, seed=seed, tag=tag,
        oracle_total_return=oracle_total, match_mode=match_mode,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate External SOTA MAS Baselines on Pillar 1 or Pillar 2.")
    ap.add_argument("--pillar", type=int, choices=[1, 2], required=True)
    ap.add_argument("--methods", nargs="+", default=METHODS_ALL, choices=METHODS_ALL)
    ap.add_argument("--scenarios", nargs="+", default=None)
    ap.add_argument("--base-url", default="http://127.0.0.1:8001/v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="EMPTY")
    ap.add_argument("--tag", default="ext_base")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=320)
    ap.add_argument("--supervisor-cap", type=int, default=None, help="Optional Pillar 1 per-tick active dispatch cap for LangGraph_Supervisor")
    ap.add_argument(
        "--match-mode",
        choices=["self_play", "vs_strategic", "vs_coopetitive", "vs_greedy", "population"],
        default="self_play",
        help="Pillar 2 match protocol (population runs vs_coopetitive + vs_strategic + vs_greedy)",
    )
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--noise-level", choices=["clean", "realistic"], default="clean", help="Operational noise level (clean vs realistic)")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    os.environ["BENCH_NOISE_LEVEL"] = args.noise_level

    scenarios = args.scenarios or (ALL_20_SCENARIOS if args.pillar == 1 else BARGAIN_SCENARIOS)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    oracle_table = get_oracle_return_table(seed=args.seed) if args.pillar == 2 else {}
    client = OpenAICompatClient(
        base_url=args.base_url, model=args.model, api_key=args.api_key,
        enable_thinking=args.enable_thinking, max_tokens=args.max_tokens,
    )

    active_modes = list(POPULATION_MODES) if (args.pillar == 2 and args.match_mode == "population") else [args.match_mode]
    jobs: List[tuple] = []
    results: List[Dict[str, Any]] = []

    def _ep_path(method: str, sid: str, mm: str) -> Path:
        if args.pillar == 2 and mm != "self_play":
            return out_dir / f"{args.tag}__{mm}__{method}__{sid}__s{args.seed}.json"
        return out_dir / f"{args.tag}__{method}__{sid}__s{args.seed}.json"

    book = None
    failed = 0
    if args.pillar == 1:
        tasks = list(dict.fromkeys((sid, method) for method in args.methods for sid in scenarios))
        config = run_config(args, "baseline", historical=any(s.startswith("WF_V2_") for s in scenarios),
                            tag=args.tag, supervisor_cap=args.supervisor_cap)
        book = RunBook(out_dir, config, tasks, prefix=args.tag, resume=args.resume)
        results.extend(book.cached.values())
        jobs = [(method, sid, args.match_mode) for sid, method in tasks if (sid, method) not in book.cached]
    else:
        for mm in active_modes:
            for method in args.methods:
                for sid in scenarios:
                    fp = _ep_path(method, sid, mm)
                    if args.resume and fp.exists():
                        results.append(json.loads(fp.read_text(encoding="utf-8")))
                    else:
                        jobs.append((method, sid, mm))

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(
                _run_one, args.pillar, method, sid, client, args.seed, args.tag,
                oracle_table.get(sid), args.supervisor_cap, mm,
            ): (method, sid, mm)
            for method, sid, mm in jobs
        }
        for fut in as_completed(futs):
            method, sid, mm = futs[fut]
            try:
                res = fut.result()
                if book is not None:
                    book.complete(sid, method, res)
            except Exception as exc:
                if book is not None:
                    book.fail(sid, method, exc)
                    failed += 1
                print(f"  [ERROR] {method} | {mm} | {sid}: {exc!r}", flush=True)
                continue
            results.append(res)
            if book is None:
                write_json(_ep_path(method, sid, mm), res)
            ev, lu = res["evaluation"], res["llm_usage"]
            if args.pillar == 1:
                print(
                    f"  [{method:20s}] {sid:34s} | SR={str(ev['strict_success']):5s} Prog={ev['progress']:.2f} "
                    f"Step={ev['step']:2d}/{ev['max_steps']:2d} Calls={lu['calls']:3d} PF={lu['parse_fails']:2d}",
                    flush=True,
                )
            else:
                pr = res["probes"]
                print(
                    f"  [{method:20s}|{mm:14s}] {sid:34s} | Ret_A={ev['return_a']:6.1f} Ret_B={ev['return_b']:6.1f} "
                    f"Score={pr['norm_score']:.2f} DealFail={pr['deal_fail_rate']*100:3.0f}% "
                    f"Leak=${pr['leak_loss']:5.0f} Calls={lu['calls']:3d} PF={lu['parse_fails']:2d}",
                    flush=True,
                )

    if args.pillar == 2 and args.match_mode == "population":
        pop_summary = summarize_population_results(results)
        (out_dir / f"summary__{args.tag}__population.json").write_text(
            json.dumps({"population_summary": pop_summary, "episodes": results}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    else:
        write_json(out_dir / f"summary__{args.tag}.json", results)
    if failed:
        raise SystemExit(f"{failed} episode(s) failed. See run_manifest.json.")


if __name__ == "__main__":
    main()
