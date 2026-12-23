#!/usr/bin/env python3
"""Rescore all completed historical wildfire episodes with the refactored concise 2-axis + penalty rule.

Formula (0..100, ZERO unearned base floor):
  Score = max(0, 100 * (0.55 * S_life + 0.45 * S_fire) - P_false)
    - S_life (55%): on_time_delivered = 1.00, late_delivered = 0.20, undelivered = 0.00
    - S_fire (45%): priority-weighted (WUI 3.0x, Wild 1.0x) full-clear containment (uncleared = 0.00)
    - P_false (0..15 pts): zero-based false-alarm diversion penalty
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _parse_frac(s: str) -> tuple[int, int]:
    a, b = s.split("/")
    return int(a), int(b)


def rescore_dir(run_dir: Path, in_summary_name: str, out_summary_name: str, ver_by_sid: dict) -> None:
    rows = json.loads((run_dir / in_summary_name).read_text(encoding="utf-8"))
    out_rows = []
    by_arch = defaultdict(list)

    for r in rows:
        if r.get("status") != "OK":
            out_rows.append(r)
            continue
        sid = r["scenario_id"]
        arch = r["arch"]
        tr = dict(r["triage"])
        # Load episode json for exact civ_delivered / civ_total
        noise_tag = "realistic" if "realistic" in in_summary_name else "clean"
        ep_path = run_dir / f"v2_{noise_tag}__{arch}__{sid}__s42.json"
        ev = json.loads(ep_path.read_text(encoding="utf-8")).get("evaluation", {}) if ep_path.exists() else {}

        on_time_f = float(tr.get("lives_on_time_pct", 0.0)) / 100.0
        civ_tot = int(ev.get("civ_total", 0))
        civ_del = int(ev.get("civ_delivered", 0))
        deliv_f = (civ_del / civ_tot) if civ_tot > 0 else on_time_f
        late_f = max(0.0, deliv_f - on_time_f)
        s_life = min(1.0, on_time_f + 0.20 * late_f)

        wc, wt = _parse_frac(tr.get("wui_cleared", "0/1"))
        lc, lt = _parse_frac(tr.get("wilderness_cleared", "0/1"))
        tot_w = 3.0 * wt + 1.0 * lt
        clr_w = 3.0 * wc + 1.0 * lc
        # Strictly cleared full-clear containment (zero partial-suppression bloat!)
        s_fire = (clr_w / tot_w) if tot_w > 0 else 1.0
        # If any fire breached deadline (checks.zero_fire_breaches == False) while cleared, reflect mild lateness
        if ev.get("checks", {}).get("zero_fire_breaches") is False and s_fire > 0:
            # Conservative lateness adjustment consistent with old/new breach ratio
            old_wc = float(tr.get("wui_containment_pct", 100.0 * s_fire)) / 100.0
            s_fire = min(s_fire, max(0.40 * s_fire, old_wc))

        disc_f = float(tr.get("discipline_pct", 100.0)) / 100.0
        p_false = min(15.0, 15.0 * (1.0 - disc_f))
        new_score = max(0.0, 100.0 * (0.55 * s_life + 0.45 * s_fire) - p_false)

        nr = dict(r)
        nr["triage_legacy"] = dict(tr)
        nr["triage"] = {
            **tr,
            "triage_score": round(new_score, 2),
            "evac_life_safety_pct": round(100.0 * s_life, 1),
            "wui_containment_pct": round(100.0 * s_fire, 1),
            "false_alarm_penalty": round(p_false, 2),
        }
        if sid in ver_by_sid:
            nr["witness_triage"] = ver_by_sid[sid]["witness"]["triage_score"]
            nr["ifelse_triage"] = ver_by_sid[sid]["naive_ifelse_bot"]["triage_score"]
        out_rows.append(nr)
        by_arch[arch].append(nr)

    (run_dir / out_summary_name).write_text(json.dumps(out_rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== Rescored {run_dir.name}/{out_summary_name} ===")
    for a in ["Dynamic_Hypergraph", "Flat_Broadcast", "LangGraph_Supervisor"]:
        rs = by_arch[a]
        m_new = sum(x["triage"]["triage_score"] for x in rs) / len(rs)
        m_old = sum(x["triage_legacy"]["triage_score"] for x in rs) / len(rs)
        m_lv  = sum(x["triage"]["lives_on_time_pct"] for x in rs) / len(rs)
        m_fr  = sum(x["triage"]["wui_containment_pct"] for x in rs) / len(rs)
        print(f"  {a:22s}: OLD={m_old:5.1f} -> NEW={m_new:5.1f}  (OnTimeLife={m_lv:5.1f}%, PriorityFire={m_fr:5.1f}%)")


def main() -> None:
    ver = json.loads((ROOT / "real_world_grounding" / "ics209_v2_3layer_verification.json").read_text(encoding="utf-8"))
    ver_by_sid = {r["scenario_id"]: r for r in ver}
    rescore_dir(ROOT / "runs" / "v2_authentic_llm_nt_s42", "summary_v2_clean.json", "summary_v2_clean_rescored.json", ver_by_sid)
    rescore_dir(ROOT / "runs" / "v2_authentic_llm_nt_realistic_s42", "summary_v2_realistic.json", "summary_v2_realistic_rescored.json", ver_by_sid)


if __name__ == "__main__":
    main()
