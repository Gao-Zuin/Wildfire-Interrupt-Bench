#!/usr/bin/env python3
"""Analyze & Plot Clean vs. Realistic Operational Noise Stress Tests (P1 + P2 Real Replays & 6-Type Suite)."""
from __future__ import annotations

import glob
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"


def summarize_dir(rel_dir: str, pillar: int) -> Dict[str, Any]:
    d = RUNS / rel_dir
    if not d.exists():
        return {}
    by_arch: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for fp in sorted(glob.glob(str(d / "*.json"))):
        if Path(fp).name.startswith("summary__"):
            continue
        r = json.loads(Path(fp).read_text(encoding="utf-8"))
        if not isinstance(r, dict):
            continue
        arch = r.get("topology") or r.get("architecture") or "unknown"
        by_arch[arch].append(r)

    out: Dict[str, Any] = {}
    for a, rs in sorted(by_arch.items()):
        n = len(rs)
        if pillar == 1:
            sr = 100.0 * sum(1 for x in rs if x["evaluation"].get("strict_success")) / n
            prog = 100.0 * sum(float(x["evaluation"].get("progress", 0.0)) for x in rs) / n
            tok = sum(int(x["llm_usage"].get("total_tokens", 0)) for x in rs) / n / 1e3
            pf = 100.0 * sum(int(x["llm_usage"].get("parse_fails", 0)) for x in rs) / max(1, sum(int(x["llm_usage"].get("calls", 0)) for x in rs))
            out[a] = {"n": n, "sr_pct": round(sr, 1), "prog_pct": round(prog, 1), "tok_k": round(tok, 1), "pf_pct": round(pf, 2)}
        else:
            ret_a = sum(float(x["evaluation"].get("return_a", 0.0)) for x in rs) / n
            leak = sum(float(x["probes"].get("leak_loss", 0.0)) for x in rs) / n
            df = 100.0 * sum(float(x["probes"].get("deal_fail_rate", 0.0)) for x in rs) / n
            traps = sum(int(x["evaluation"].get("trap_count", 0)) for x in rs)
            tok = sum(int(x["llm_usage"].get("total_tokens", 0)) for x in rs) / n / 1e3
            out[a] = {"n": n, "ret_a": round(ret_a, 1), "leak": round(leak, 1), "deal_fail_pct": round(df, 1), "traps": traps, "tok_k": round(tok, 1)}
    return out


def main() -> None:
    suites = [
        ("P1 Real ICS-209 Replay (Clean)",     "stress_p1_real_replay_clean_s42",         1),
        ("P1 Real ICS-209 Replay (Realistic)", "stress_p1_real_replay_realistic_s42",     1),
        ("P1 6-Type Representative (Realistic)","stress_p1_real_grounded_realistic_s42",  1),
        ("P2 Real AgentLeak Replay (Clean)",   "stress_p2_real_replay_clean_s42",         2),
        ("P2 Real AgentLeak Replay (Realistic)","stress_p2_real_replay_realistic_s42",    2),
        ("P2 6-Type Representative (Realistic)","stress_p2_real_grounded_realistic_s42",  2),
    ]
    report = {}
    for title, rdir, pil in suites:
        st = summarize_dir(rdir, pil)
        report[rdir] = st
        print(f"\n=== {title} ({rdir}) ===")
        if not st:
            print("  (no completed episodes yet)")
            continue
        for a, v in st.items():
            print(f"  {a:28s}: {v}")
    out_p = Path(__file__).resolve().parent / "stress_suites_live_summary.json"
    out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved live stress summary -> {out_p}")


if __name__ == "__main__":
    main()
