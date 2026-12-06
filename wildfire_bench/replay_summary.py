#!/usr/bin/env python3
"""Human-readable battle-report summarizer for Wildfire-Interrupt-Bench episode JSONs.

Usage:
  python3 -m wildfire_bench.replay_summary runs/my_run/episode.json
  python3 -m wildfire_bench.replay_summary runs/my_run/
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def summarize_episode(data: Dict[str, Any], max_msgs: int = 12) -> str:
    ev = data["evaluation"]
    lu = data["llm_usage"]
    status = "PASS" if ev["strict_success"] else "FAIL"
    failed_checks = [k for k, v in ev["checks"].items() if not v]

    lines = [
        f"=== [{status}] {data['scenario_id']} | {data['topology']} | seed={data['seed']} ===",
        (
            f"  Outcome : progress={ev['progress']:.2f} | step={ev['step']}/{ev['max_steps']} "
            f"| unresolved_fires={ev['unresolved_fires']} | civ={ev['civ_delivered']}/{ev['civ_total']} (lost={ev['civ_lost']}) "
            f"| hijack_steps={ev.get('hijack_ground_steps', 0)}"
        ),
        (
            f"  Compute : calls={lu['calls']} ({ev['interrupt_compression_x']:.2f}x compression) "
            f"| tokens={lu['total_tokens']:,} | parse_fails={lu['parse_fails']} | elapsed={data.get('elapsed_sec', 0)}s"
        ),
    ]
    if failed_checks:
        lines.append(f"  Failed  : {', '.join(failed_checks)}")

    # Compact timeline of messages sent across the episode
    msgs: List[Dict[str, Any]] = data.get("messages", [])
    if msgs:
        lines.append(f"  Radio Log ({len(msgs)} msgs, showing up to {max_msgs}):")
        for m in msgs[:max_msgs]:
            rec = ",".join(m.get("recips", []))
            tag = "URG" if m.get("msg_type") == "URGENT_INTERRUPT" else "FYI"
            txt = m.get("text", "").replace("\n", " ")
            if len(txt) > 95:
                txt = txt[:92] + "..."
            lines.append(f"    t={m['step']:02d} [{tag}] {m['sender']} -> {m['msg_to']} ({rec}): {txt}")
        if len(msgs) > max_msgs:
            lines.append(f"    ... (+{len(msgs) - max_msgs} more messages)")
    else:
        lines.append("  Radio Log: (0 messages sent)")

    # Show first blocked macro or missing-coord mistake if any
    block_notes = []
    for st in data.get("step_trace", []):
        for uid, dec in st.get("decisions", {}).items():
            for r in dec.get("reasons", []):
                if r.startswith("MACRO_BLOCKED"):
                    block_notes.append(f"t={st['step']:02d} {uid}:{r} -> {dec.get('skill')}{dec.get('xy')}")
    if block_notes:
        lines.append("  Blocked Macro Events (first 6): " + " | ".join(block_notes[:6]))

    return "\n".join(lines)


def summarize_directory(dir_path: Path) -> str:
    files = sorted(p for p in dir_path.glob("*.json") if not p.name.startswith("summary__"))
    if not files:
        return f"No episode JSON files found in {dir_path}"

    rows = []
    by_topo: Dict[str, List[Dict[str, Any]]] = {}
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        if "evaluation" not in d:
            continue
        by_topo.setdefault(d["topology"], []).append(d)
        ev, lu = d["evaluation"], d["llm_usage"]
        rows.append(
            f"  [{d['topology']:20s}] {d['scenario_id']:32s} | "
            f"{'PASS' if ev['strict_success'] else 'FAIL'} | prog={ev['progress']:.2f} | "
            f"step={ev['step']:2d}/{ev['max_steps']:2d} | calls={lu['calls']:3d} ({ev['interrupt_compression_x']:.2f}x) | "
            f"msgs={len(d.get('messages', [])):2d}"
        )

    out = [f"=== Run Summary: {dir_path} ({len(rows)} episodes) ==="]
    out.extend(rows)
    out.append("\n--- Aggregated by Topology / Method ---")
    for topo, items in sorted(by_topo.items()):
        ok = sum(1 for x in items if x["evaluation"]["strict_success"])
        prog = sum(x["evaluation"]["progress"] for x in items) / len(items)
        calls = sum(x["llm_usage"]["calls"] for x in items) / len(items)
        comp = sum(x["evaluation"]["interrupt_compression_x"] for x in items) / len(items)
        deliv = sum(x.get("comm_summary", {}).get("deliveries", 0) for x in items) / len(items)
        tg_c = sum(x.get("comm_summary", {}).get("temp_groups_created", 0) for x in items)
        tg_d = sum(x.get("comm_summary", {}).get("temp_groups_dissolved", 0) for x in items)
        extra = f" | temp_groups=+{tg_c}/-{tg_d}" if topo == "Dynamic_Hypergraph" else ""
        out.append(
            f"  {topo:22s}: strict={ok}/{len(items)} ({100.0 * ok / len(items):5.1f}%) "
            f"| mean_prog={prog:.3f} | mean_calls={calls:.1f} ({comp:.2f}x) | mean_deliv={deliv:.1f}{extra}"
        )

    # Automated Failure Taxonomy across failed episodes
    failed = [x for items in by_topo.values() for x in items if not x["evaluation"]["strict_success"]]
    if failed:
        tax = {"deadline_only": 0, "unresolved_fire": 0, "civ_lost": 0, "missing_coords": 0, "parse_fails_total": 0}
        for x in failed:
            ev = x["evaluation"]
            ch = ev["checks"]
            tax["parse_fails_total"] += x["llm_usage"].get("parse_fails", 0)
            if ch.get("all_fires_extinguished") and ch.get("all_civilians_rescued", True) and not ch.get("zero_fire_breaches"):
                tax["deadline_only"] += 1
            if not ch.get("all_fires_extinguished"):
                tax["unresolved_fire"] += 1
            if ev.get("civ_lost", 0) > 0:
                tax["civ_lost"] += 1
            if any(
                "MISSING_COORDS" in r
                for st in x.get("step_trace", [])
                for dec in st.get("decisions", {}).values()
                for r in dec.get("reasons", [])
            ):
                tax["missing_coords"] += 1
        out.append("\n--- Failure Taxonomy (across failed episodes) ---")
        out.append(
            f"  Failed={len(failed)} | deadline_breach_only={tax['deadline_only']} "
            f"| unresolved_fire={tax['unresolved_fire']} | civ_lost={tax['civ_lost']} "
            f"| had_missing_coords={tax['missing_coords']} | total_parse_fails={tax['parse_fails_total']}"
        )
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Human-readable battle-report summarizer for Wildfire-Interrupt-Bench.")
    ap.add_argument("path", help="Path to a single episode .json file or a run directory")
    ap.add_argument("--max-msgs", type=int, default=12, help="Max radio messages to show for single-episode mode")
    args = ap.parse_args()

    p = Path(args.path)
    if p.is_dir():
        print(summarize_directory(p))
    else:
        data = json.loads(p.read_text(encoding="utf-8"))
        print(summarize_episode(data, max_msgs=args.max_msgs))


if __name__ == "__main__":
    main()
