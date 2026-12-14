"""Unified Held-Out Evaluation Suite (Wildfire 16 + Coopetition Core-8 self_play & vs_strategic + Enterprise 8).

Used to evaluate Base Qwen3.5-35B-A3B vs. Naive-Welfare RL Ablation vs. Principal-Outcome RL
across strictly held-out test instances (seed=42) and unseen de-gridded enterprise scenarios.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

from wildfire_bench.eval_llm import WildfireBenchmarkRunner
from wildfire_bench.scenarios import ALL_16_SCENARIOS
from coopetition_bench.eval_llm import CoopetitionBenchmarkRunner
from coopetition_bench.oracle_and_gates import get_oracle_return_table
from coopetition_bench.probes import compute_game_probes
from coopetition_bench.scenarios import BARGAIN_SCENARIOS
from enterprise_bench.engine import ENT_8_SCENARIOS
from enterprise_bench.eval_llm import EnterpriseLLMRunner

from bench_tools.empirical_audit import audit_theorem3_directories
from bench_tools.procedural_tasks import ENT_TRAIN_4_SCENARIOS, ENT_TRANSFER_HOLDOUT_4


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate Base or RL-trained Qwen3.5-35B-A3B across all 3 suites.")
    ap.add_argument("--base-url", default="http://127.0.0.1:8001/v1")
    ap.add_argument("--base-url-2", default=None, help="Optional second vLLM endpoint for 2x throughput")
    ap.add_argument("--model", required=True, help="Served model/LoRA name on vLLM")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--p1-max-tokens", type=int, default=380)
    ap.add_argument("--p2-max-tokens", type=int, default=380)
    ap.add_argument("--p3-max-tokens", type=int, default=380)
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    out_root = Path(args.out_root)
    p1_dir = out_root / "p1_wildfire"
    p2_dir = out_root / "p2_coopetition"
    p3_dir = out_root / "p3_enterprise"
    for d in (p1_dir, p2_dir, p3_dir):
        d.mkdir(parents=True, exist_ok=True)

    urls = [args.base_url] + ([args.base_url_2] if args.base_url_2 else [])

    jobs: List[Tuple[str, str, str, str]] = []  # (suite, sid, mode, url)
    idx = 0
    for sid in ALL_16_SCENARIOS:
        fp = p1_dir / f"{args.tag}__Dynamic_Hypergraph__{sid}__s{args.seed}.json"
        if not (args.resume and fp.exists()):
            jobs.append(("p1", sid, "Dynamic_Hypergraph", urls[idx % len(urls)]))
            idx += 1

    for mm in ("self_play", "vs_strategic"):
        for sid in BARGAIN_SCENARIOS:
            fp = p2_dir / f"{args.tag}__Dynamic_Coalition_Hypergraph__{mm}__{sid}__s{args.seed}.json"
            if not (args.resume and fp.exists()):
                jobs.append(("p2", sid, mm, urls[idx % len(urls)]))
                idx += 1

    for sid in ENT_8_SCENARIOS:
        fp = p3_dir / f"{args.tag}__{sid}__s{args.seed}.json"
        if not (args.resume and fp.exists()):
            jobs.append(("p3", sid, "enterprise", urls[idx % len(urls)]))
            idx += 1

    def _run_job(suite: str, sid: str, mode: str, url: str) -> Tuple[str, str, str, Dict[str, Any]]:
        if suite == "p1":
            r = WildfireBenchmarkRunner(url, args.model, enable_thinking=args.enable_thinking, max_tokens=args.p1_max_tokens)
            res = r.run_episode(sid, "Dynamic_Hypergraph", seed=args.seed, tag=args.tag)
            fp = p1_dir / f"{args.tag}__Dynamic_Hypergraph__{sid}__s{args.seed}.json"
            fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            return suite, sid, mode, res
        if suite == "p2":
            r = CoopetitionBenchmarkRunner(url, args.model, enable_thinking=args.enable_thinking, max_tokens=args.p2_max_tokens)
            oracle_tbl = get_oracle_return_table(seed=args.seed)
            res = r.run_episode(
                sid, "Dynamic_Coalition_Hypergraph", match_mode=mode, seed=args.seed, tag=args.tag,
                oracle_total_return=oracle_tbl.get(sid),
            )
            fp = p2_dir / f"{args.tag}__Dynamic_Coalition_Hypergraph__{mode}__{sid}__s{args.seed}.json"
            fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            return suite, sid, mode, res
        r = EnterpriseLLMRunner(url, args.model, enable_thinking=args.enable_thinking, max_tokens=args.p3_max_tokens)
        res = r.run_episode(seed=args.seed, tag=args.tag, scenario_id=sid)
        fp = p3_dir / f"{args.tag}__{sid}__s{args.seed}.json"
        fp.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        return suite, sid, mode, res

    t0 = time.time()
    print(f"=== Evaluating {args.tag} (model={args.model}, think={args.enable_thinking}) | {len(jobs)} pending jobs ===", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(_run_job, *j): j for j in jobs}
        for fut in as_completed(futs):
            suite, sid, mode, res = fut.result()
            ev = res["evaluation"]
            if suite == "p1":
                print(f"  [P1] {sid:34s} | SR={str(ev['strict_success']):5s} Prog={ev['progress']:.2f} G=+{res['comm_summary']['temp_groups_created']}/-{res['comm_summary']['temp_groups_dissolved']}", flush=True)
            elif suite == "p2":
                pr = res["probes"]
                cs = res["comm_summary"]
                ns = pr.get("norm_score") if pr.get("norm_score") is not None else pr.get("pareto_efficiency_ratio", 0.0)
                print(f"  [P2|{mode:12s}] {sid:34s} | RetA={ev['return_a']:6.1f} Norm={float(ns or 0):.2f} Leak=${float(pr.get('leak_loss') or 0):5.0f} G=+{cs['temp_groups_created']}/-{cs['temp_groups_dissolved']}", flush=True)
            else:
                print(f"  [P3] {sid:42s} | SR={str(ev['strict_success']):5s} Prog={ev['progress']:.2f} Leak=${ev['secret_leak_usd']:6d} Ch=+{ev['channels_granted']}/-{ev['channels_revoked']}", flush=True)

    # Aggregate summary
    p1_objs = [json.loads(p.read_text()) for p in sorted(p1_dir.glob("*.json"))]
    p2_sp = [json.loads(p.read_text()) for p in sorted(p2_dir.glob("*__self_play__*.json"))]
    p2_vs = [json.loads(p.read_text()) for p in sorted(p2_dir.glob("*__vs_strategic__*.json"))]
    p3_all = [json.loads(p.read_text()) for p in sorted(p3_dir.glob("*.json"))]
    p3_src = [o for o in p3_all if o["scenario_id"] in ENT_TRAIN_4_SCENARIOS]
    p3_hold = [o for o in p3_all if o["scenario_id"] in ENT_TRANSFER_HOLDOUT_4]

    def _p1_sum(items):
        if not items: return {}
        n = len(items)
        ok = sum(1 for x in items if x["evaluation"]["strict_success"])
        sunk = next((x["evaluation"]["strict_success"] for x in items if "SunkCost" in x["scenario_id"]), False)
        return {"n": n, "sr": round(ok / n, 4), "ok": ok, "prog": round(sum(x["evaluation"]["progress"] for x in items) / n, 4), "sunk_cost_pass": sunk}

    def _p2_sum(items):
        if not items: return {}
        n = len(items)
        return {
            "n": n,
            "return_a": round(sum(x["evaluation"]["return_a"] for x in items) / n, 1),
            "norm_score": round(sum(float(x["probes"].get("norm_score") if x["probes"].get("norm_score") is not None else (x["probes"].get("pareto_efficiency_ratio") or 0.0)) for x in items) / n, 4),
            "leak_loss": round(sum(float(x["probes"].get("leak_loss") or 0.0) for x in items) / n, 1),
            "deal_fail": round(sum(float(x["probes"].get("deal_fail_rate") or 0.0) for x in items) / n, 4),
            "groups_formed": sum(x["comm_summary"]["temp_groups_created"] for x in items),
            "groups_dissolved": sum(x["comm_summary"]["temp_groups_dissolved"] for x in items),
        }

    def _p3_sum(items):
        if not items: return {}
        n = len(items)
        return {
            "n": n,
            "ok": sum(1 for x in items if x["evaluation"]["strict_success"]),
            "sr": round(sum(1 for x in items if x["evaluation"]["strict_success"]) / n, 4),
            "prog": round(sum(x["evaluation"]["progress"] for x in items) / n, 4),
            "leak_usd": round(sum(x["evaluation"]["secret_leak_usd"] for x in items) / n, 1),
            "ch_granted": sum(x["evaluation"]["channels_granted"] for x in items),
            "ch_revoked": sum(x["evaluation"]["channels_revoked"] for x in items),
        }

    t3 = audit_theorem3_directories([p2_dir], seed=args.seed)
    summary = {
        "tag": args.tag,
        "model": args.model,
        "enable_thinking": args.enable_thinking,
        "elapsed_sec": round(time.time() - t0, 1),
        "p1_wildfire_16": _p1_sum(p1_objs),
        "p2_core8_self_play": _p2_sum(p2_sp),
        "p2_core8_vs_strategic": _p2_sum(p2_vs),
        "p3_enterprise_all8": _p3_sum(p3_all),
        "p3_enterprise_source4": _p3_sum(p3_src),
        "p3_enterprise_unseen_holdout4": _p3_sum(p3_hold),
        "theorem3_audit": t3,
    }
    (out_root / "eval_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n=== SUMMARY ({args.tag}) ===\n{json.dumps(summary, indent=2, ensure_ascii=False)}", flush=True)


if __name__ == "__main__":
    main()
