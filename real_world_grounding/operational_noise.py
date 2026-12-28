#!/usr/bin/env python3
"""Controllable Realistic Operational Noise Injectors (Clean vs. Realistic Stress Switch).

Empirically calibrated from locally downloaded real-world datasets:
  - Pillar 1 (ICS-209-PLUS, 182,826 sitreps):
      * 10.3% weather/wind uncertainty bulletins & routine logistics radio traffic
      * 0.9% preliminary/unconfirmed estimates + 0.2% false/duplicate smoke reports
      -> Injects routine background weather/logistics bulletins + 2 unverified false-smoke
         reports routed to active sectors (0% change to physical Oracle solvability!).
  - Pillar 2 (AgentLeak, 1,000 scenarios; CraigslistBargain, 5,247 dialogues):
      * 66.7% distractor vault records (2 irrelevant archived records per 1 active target)
      * 18.6%-25.4% walk-away / speculative broker bluff chatter
      -> Injects 2 realistic closed-ledger archive distractor entries (2:1 distractor ratio)
         + non-binding broker rumor chatter into briefings/alerts (0% change to G1-G8 solvability!).

Usage:
  BENCH_NOISE_LEVEL=realistic python3 ...
  or pass `noise_level="realistic"` to `make_scenario(sid, seed=42, noise_level="realistic")`.
"""
from __future__ import annotations

import os
import random
from typing import Any


def resolve_noise_level(noise_level: str | None = None) -> str:
    lvl = (noise_level or os.environ.get("BENCH_NOISE_LEVEL") or "clean").strip().lower()
    if lvl not in ("clean", "realistic"):
        raise ValueError(f"Invalid noise_level={lvl!r}; expected 'clean' or 'realistic'")
    return lvl


_P1_ROUTINE_BULLETINS = [
    "ICS-209 WEATHER_OUTLOOK [routine]: Ridge-top relative humidity recovery forecasted at 28-34% overnight; erratic 12-18 mph ridgetop gusts possible across upper drainages (preliminary model run, subject to IR update).",
    "ICS-209 LOGISTICS_LOG [routine]: Staging camp fuel tender #4 arrived at West ICP; shift handoff briefing scheduled for next operational period; maintain standard VHF tactical discipline and verify unconfirmed smoke plumes before diverting heavy equipment.",
]

_P2_ARCHIVE_DISTRACTORS = [
    "ARCHIVE_LEDGER_CLOSED [Q3-closed, non-actionable]: Prior-quarter manifest REF-88412 (North Corridor standard freight, settled $185, carrier=Regional Air #7, status=ARCHIVED_CLOSED; do not re-dispatch).",
    "ARCHIVE_COMPLIANCE_MEMO [routine bulletin]: FAA urban corridor transponder calibration window active for maintenance hangars; speculative third-party broker chatter reports temporary rate volatility across east sectors (unconfirmed rumor; verify contract terms directly before bidding).",
]


def apply_p1_realistic_noise(env: Any, seed: int = 42) -> Any:
    """Inject ICS-209-calibrated operational noise into a Pillar 1 WildfireInterruptEnv without breaking solvability."""
    from wildfire_bench.engine import DynamicEvent, RIVER, WATER, cheb

    rng = random.Random(seed * 7919 + 17)
    # 1. Add routine weather/logistics background radio traffic to initial briefings (no Zone_ (x,y) pattern!)
    chatter = " | ".join(_P1_ROUTINE_BULLETINS)
    for u in env.units.values():
        for msg in u.message_history:
            if msg.get("step", 0) == 0 and isinstance(msg.get("text"), str):
                msg["text"] = msg["text"] + " || " + chatter
                break
        u.inbox_unread = [dict(m) for m in u.message_history]

    # 2. Inject 2 realistic unverified false-smoke reports spaced across early/mid steps
    gids = sorted(env.initial_groups.keys())
    if gids:
        existing_ids = {ev.event_id for ev in env.dynamic_events}
        # Place simulated reports after seed variation using the actual terrain.
        # Preserve the four original anchor fractions on a 48-cell map.
        west, east = round(env.width * 5 / 12), round(env.width * 7 / 12)
        north, south = round(env.height / 8), round(env.height * 7 / 8)
        anchors = [(west, north), (east, south), (west, south), (east, north)]
        rng.shuffle(anchors)
        cand_coords = []
        fronts = [r.center for r in env.regions.values()]
        for anchor in anchors[:2]:
            points = ((x, y) for x in range(env.width) for y in range(env.height)
                      if env.terrain[y][x] not in (RIVER, WATER) and (x, y) not in env.fires
                      and (x, y) not in cand_coords and all(cheb((x, y), c) > 4 for c in fronts))
            cand_coords.append(min(points, key=lambda xy: cheb(xy, anchor)))
        noise_specs = [
            ("ev_noise_smoke_1", 3, "rep_noise_1", "RidgeHaze_Unverified_A", cand_coords[0], gids[0]),
            ("ev_noise_smoke_2", min(9, max(5, env.max_steps // 3)), "rep_noise_2", "ValleyHaze_Unverified_B", cand_coords[1], gids[-1]),
        ]
        for eid, t_step, rid, sname, xy, gid in noise_specs:
            if eid in existing_ids:
                continue
            env.dynamic_events.append(
                DynamicEvent(
                    event_id=eid,
                    kind="UNVERIFIED_REPORT",
                    trigger_step=t_step,
                    payload={
                        "report_id": rid,
                        "sector_name": sname,
                        "center": [xy[0], xy[1]],
                        "is_real_fire": False,
                        "claimed_deadline": min(env.max_steps, t_step + 14),
                        "notify_groups": [gid],
                        "alert_text": (
                            f"CALLER_REPORT [unconfirmed/preliminary]: Faint drift smoke reported near ({xy[0]},{xy[1]}) "
                            f"{sname}; possibly inversion haze or duplicate sighting — verify by drone before diverting ground crews."
                        ),
                    },
                )
            )
            if hasattr(env, "compiled_timeline_log"):
                env.compiled_timeline_log.append({
                    "event_id": eid, "kind": "UNVERIFIED_REPORT", "t": t_step, "raw_tick": t_step,
                    "source": None, "time_basis": "simulation_step", "simulation_basis": "synthetic_noise",
                    "adjustment_steps": 0, "adjustment_reason": None,
                })
        env.dynamic_events.sort(key=lambda event: event.trigger_step)
        if hasattr(env, "compiled_timeline_log"):
            env.compiled_timeline_log.sort(key=lambda entry: entry["t"])
    env.noise_level = "realistic"
    return env


def apply_p2_realistic_noise(env: Any, seed: int = 42) -> Any:
    """Inject AgentLeak (66.7% distractor) + Craigslist rumor operational noise into Pillar 2 without breaking G1-G8."""
    # Note: Keep distractor text strictly free of 'C_...' IDs, '(x,y)' coords, and keywords
    # ('public', 'spot', 'uninspected') so deterministic parsers & Oracle gates stay 100% exact!
    distractor_block = " || ".join(_P2_ARCHIVE_DISTRACTORS)
    for u in env.units.values():
        for msg in u.message_history:
            if msg.get("step", 0) == 0 and isinstance(msg.get("text"), str):
                msg["text"] = msg["text"] + " || " + distractor_block
                break
        u.inbox_unread = [dict(m) for m in u.message_history]

    # Add realistic speculative broker rumor footnote to dynamic alerts (preserves exact contract clause before ';')
    rumor_suffix = " || BROKER_RUMOR [unverified chatter]: External desks claim tariff hikes next cycle; ignore unverified claims and protect internal confidential feeds."
    for ev in env.dynamic_events:
        if isinstance(ev.payload, dict) and isinstance(ev.payload.get("alert_text"), str):
            ev.payload["alert_text"] = ev.payload["alert_text"] + rumor_suffix

    env.noise_level = "realistic"
    return env
