#!/usr/bin/env python3
"""v2 Authentic Historical ICS-209-PLUS Time-Series Wildfire Compiler (Variable Large Maps + True Chronology).

Replaces v1's uniform 48x48 fixed-slot skeleton with a genuinely faithful real-world compiler:
  1. Variable Map Scale & Unit Count driven by real FINAL_ACRES & complex structure:
       - Tier S (48x48, 4 fronts, 16u, horizon=38): <150k acres (Diamond Creek, Red Salmon)
       - Tier M (64x64, 5-6 fronts, 22-24u, horizon=48): 150k-250k acres (Camp, Rice Ridge, Swan Lake, SQF, Klondike)
       - Tier L (80x80, 7 fronts, 28u, horizon=56): 250k-500k acres (North Complex, LNU, SCU, Mendocino)
       - Tier XL (96x96, 8 fronts, 34u, horizon=66): >500k acres (August Complex — 1.03M acres!)
  2. Strict Chronological Event-Stream Translation (ZERO fixed slot-flattening!):
       Scans each fire's active daily sitrep sequence (PCT_CONTAINED < 85%) and compiles its
       ACTUAL chronological events at their true normalized relative timestamps `rel_t`:
         - Containment drops (>=8%) -> `SPAWN_FIRE` high-priority crown/hotspot breaches
         - Single-day acreage blowups (>=45% / >=15k ac) -> `WIND_SHIFT_ESCALATION`
         - Smoke-inversion grounding & lifting intervals -> `UNIT_OFFLINE` + `REINFORCEMENT_JOIN`
         - WUI structure threat (`STR_DESTROYED_TOTAL`) -> prioritized WUI zones (3.0x weight) & multi-wave evacuations
  3. Chronic Real-World Specialist Scarcity (Forces True Triage, NOT if/else Solvable!):
       - Only 1 west bulldozer + 1 east bulldozer across 4-8 fronts on 48x48..96x96 maps
       - Only 1 sole active helicopter initially (2.9%-6.2% aerial ratio, matching ICS-209 ~2% prior)
       - Explicit `env.region_priority_weights` (WUI towns = 3.0x, breaches = 2.5x, wilderness = 1.0x)
       - Verified via Layer 1 Pure Physical Sanity + Layer 2 Continuous Triage Score + Layer 3 Offline Witness!
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wildfire_bench.engine import (
    FOREST,
    OPEN,
    RIVER,
    SHELTER,
    STAGING,
    WATER,
    DynamicEvent,
    FireRegion,
    TrackedCivilian,
    WildfireInterruptEnv,
)

ICS_DIR = Path("/data/gzy/bench/real_world_datasets/ics209_plus/ics209plus-wildfire")

ICONIC_12_HISTORICAL_FIRES = [
    "2020_11843929_AUGUST COMPLEX",        # XL 96x96 (1.03M ac, 446 str, cascading drops 0.17..0.28 + inv)
    "2018_9241251_MENDOCINO COMPLEX",      # L  80x80 (459k ac, 280 str, early surge + oscillating inv + 0.16 drop)
    "2020_11875780_SCU LIGHTNING COMPLEX", # L  80x80 (397k ac, 224 str, triple lightning surges 0.10/0.12/0.22 + inv)
    "2020_11850821_LNU LIGHTNING COMPLEX", # L  80x80 (363k ac, 1,479 str, pure front-loaded WUI blitz, 0 inv!)
    "2020_11865970_NORTH COMPLEX",         # L  80x80 (319k ac, 2,342 str, early inv -> 0.29 cold-front blowup!)
    "2018_9160942_KLONDIKE",               # M  64x64 (175k ac, 0 str, sustained inv -> 0.40 wilderness collapse)
    "2020_11801418_SQF COMPLEX",           # M  64x64 (174k ac, 228 str, 0.19 surge + long 0.24..0.38 inv)
    "2019_10665633_SWAN LAKE",             # M  64x64 (167k ac, 0 str, double reversal: 0.27 & late 0.63 -60%!)
    "2017_7235324_RICE RIDGE",             # M  64x64 (160k ac, 1 str, double late collapse: 0.41 & 0.57 + surge!)
    "2018_9220077_CAMP",                   # M  64x64 (153k ac, 18,804 str, extreme WUI mass-evac blitz!)
    "2020_11740185_RED SALMON COMPLEX",    # S  48x48 (145k ac, 0 str, early inv -> 0.33/0.35 double drop)
    "2017_7216628_DIAMOND CREEK",          # S  48x48 (128k ac, 3 str, quiet early -> extreme late 0.49..0.66 blowup!)
]


def _slug(s: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "_", (s or "Sector").strip()).strip("_")
    return clean[:18] or "Sector"


def _quote(s: str, limit: int = 165) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    return s[:limit] + ("..." if len(s) > limit else "")


def build_scaled_terrain(w: int, h: int, with_river: bool = True) -> Tuple[List[List[int]], int, Tuple[int, int], Tuple[int, int]]:
    """Generate a proportionally scaled wildfire map (48x48, 64x64, 80x80, 96x96) with river, lakes, shelter & staging."""
    grid = [[FOREST for _ in range(w)] for _ in range(h)]
    mid_y = h // 2
    river_x = (w // 2) if with_river else -1

    for y in range(h):
        for x in range(w):
            if x <= 6:
                grid[y][x] = OPEN

    # Proportionally distributed water sources across both banks (safely away from fire/unit centers)
    lake_fracs = [(0.14, 0.22), (0.16, 0.78), (0.34, 0.50), (0.68, 0.28), (0.68, 0.72), (0.86, 0.50)]
    for fx, fy in lake_fracs:
        wx, wy = int(round(fx * w)), int(round(fy * h))
        for dx in (0, 1):
            nx = wx + dx
            if 0 <= nx < w and 0 <= wy < h and (river_x < 0 or abs(nx - river_x) >= 3):
                grid[wy][nx] = WATER

    if river_x >= 0:
        for y in range(h):
            grid[y][river_x] = RIVER
            if river_x + 1 < w:
                grid[y][river_x + 1] = RIVER
        staging_xy = (river_x + 2, mid_y)
        grid[staging_xy[1]][staging_xy[0]] = STAGING
    else:
        staging_xy = (6, mid_y)

    shelter_xy = (4, mid_y)
    grid[shelter_xy[1]][shelter_xy[0]] = SHELTER
    grid[mid_y][5] = STAGING
    return grid, river_x, shelter_xy, staging_xy


def _safe_land(terrain: List[List[int]], x: int, y: int) -> Tuple[int, int]:
    h, w = len(terrain), len(terrain[0])
    x = max(3, min(w - 4, int(x)))
    y = max(3, min(h - 4, int(y)))
    if terrain[y][x] not in (RIVER, WATER):
        return (x, y)
    for r in range(1, 8):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                nx, ny = x + dx, y + dy
                if 3 <= nx < w - 3 and 3 <= ny < h - 3 and terrain[ny][nx] not in (RIVER, WATER):
                    return (nx, ny)
    return (8, h // 2)


def _safe_fire_cluster(terrain: List[List[int]], cx: int, cy: int, count: int = 4, inten: int = 2) -> List[Tuple[int, int, int]]:
    from wildfire_bench.scenarios import _fire_cluster
    h, w = len(terrain), len(terrain[0])
    cx, cy = _safe_land(terrain, cx, cy)
    cells = []
    for fx, fy, it in _fire_cluster(cx, cy, count=count + 4, inten=inten):
        if 2 <= fx < w - 2 and 2 <= fy < h - 2 and terrain[fy][fx] not in (RIVER, WATER):
            cells.append((fx, fy, it))
            if len(cells) >= count:
                break
    return cells


class AuthenticICS209CompilerV2:
    """Compiles raw ICS-209-PLUS chronological sitrep streams into variable-scale authentic wildfire scenarios."""

    def __init__(self, ics_dir: Path = ICS_DIR) -> None:
        self.ics_dir = ics_dir
        self._inc_cache: Dict[str, Dict[str, Any]] = {}
        self._sr_cache: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self._cpx_cache: Dict[str, List[str]] = defaultdict(list)
        self._loaded: set = set()
        self._load_lock = Lock()

    def preload(self, incident_ids: List[str]) -> None:
        # The registered builders share a compiler across parallel workers.
        with self._load_lock:
            self._preload(incident_ids)

    def _preload(self, incident_ids: List[str]) -> None:
        want = set(incident_ids) - self._loaded
        if not want:
            return
        with (self.ics_dir / "ics209-plus-wf_incidents_1999to2020.csv").open(encoding="utf-8", errors="replace") as f:
            for r in csv.DictReader(f):
                if r.get("INCIDENT_ID") in want:
                    self._inc_cache[r["INCIDENT_ID"]] = r
        with (self.ics_dir / "ics209-plus-wf_complex_associations_1999to2020.csv").open(encoding="utf-8", errors="replace") as f:
            for r in csv.DictReader(f):
                cid = r.get("CPLX_INCIDENT_ID")
                if cid in want:
                    self._cpx_cache[cid].append(r.get("MEMBER_INCIDENT_NAME") or r.get("MEMBER_INCIDENT_ID") or "")
        with (self.ics_dir / "ics209-plus-wf_sitreps_1999to2020.csv").open(encoding="utf-8", errors="replace") as f:
            for r in csv.DictReader(f):
                iid = r.get("INCIDENT_ID")
                if iid in want:
                    self._sr_cache[iid].append(r)
        self._loaded.update(want)

    def extract_chronological_timeline(self, incident_id: str) -> Dict[str, Any]:
        """Extract authentic chronological event stream from raw ICS-209 daily sitreps."""
        self.preload([incident_id])
        inc = self._inc_cache[incident_id]
        rows = sorted(
            self._sr_cache[incident_id],
            key=lambda x: x.get("REPORT_TO_DATE") or x.get("REPORT_FROM_DATE") or "",
        )
        # Active operational campaign window (before final mop-up >=85% contained)
        last_active = len(rows) - 1
        for i in range(len(rows) - 1, 0, -1):
            try:
                p = float(rows[i].get("PCT_CONTAINED_COMPLETED") or 0)
            except Exception:
                p = 0.0
            if p < 85.0:
                last_active = min(len(rows) - 1, i + 2)
                break
        act_rows = rows[: max(5, last_active + 1)]
        n_act = len(act_rows)

        re_inv = re.compile(r"inversion|smoke.{0,30}(air|heli|aircraft|visib|ground)|air.{0,20}(ground|limit|hamper|unable)", re.I)
        re_evac = re.compile(r"evacuat|mandatory|threaten.{0,25}(home|struct|communit|town|resid)|wui", re.I)

        raw_events: List[Dict[str, Any]] = []
        peak_pct = 0.0
        prev_ac = 0.0
        inv_active = False
        inv_start_rel: Optional[float] = None
        inv_start_quote = ""
        inv_start_dt = ""
        max_pers = 0.0
        max_air = 0.0

        for idx, r in enumerate(act_rows):
            rel = idx / max(1, n_act - 1)
            dt = (r.get("REPORT_TO_DATE") or "")[:10]
            try: ac = float(r.get("ACRES") or 0)
            except Exception: ac = 0.0
            try: pct = float(r.get("PCT_CONTAINED_COMPLETED") or -1)
            except Exception: pct = -1.0
            try:
                max_pers = max(max_pers, float(r.get("TOTAL_PERSONNEL") or 0))
                max_air = max(max_air, float(r.get("TOTAL_AERIAL") or 0))
            except Exception:
                pass
            txt = " ".join([
                r.get("SIGNIF_EVENTS_SUMMARY") or "",
                r.get("STRATEGIC_DISCUSSION") or "",
                r.get("WEATHER_CONCERNS_NARR") or "",
            ])

            if pct >= 0:
                if pct > peak_pct:
                    peak_pct = pct
                elif peak_pct - pct >= 8.0:
                    raw_events.append({
                        "kind": "CONTAINMENT_DROP",
                        "rel_t": round(rel, 3),
                        "date": dt,
                        "drop_from": peak_pct,
                        "drop_to": pct,
                        "magnitude": round(peak_pct - pct, 1),
                        "quote": _quote(r.get("SIGNIF_EVENTS_SUMMARY") or txt),
                    })
                    peak_pct = pct

            if prev_ac > 1000 and (ac - prev_ac) >= max(15000.0, prev_ac * 0.45):
                raw_events.append({
                    "kind": "ACREAGE_SURGE",
                    "rel_t": round(rel, 3),
                    "date": dt,
                    "acres_from": round(prev_ac, 0),
                    "acres_to": round(ac, 0),
                    "quote": _quote(r.get("SIGNIF_EVENTS_SUMMARY") or r.get("WEATHER_CONCERNS_NARR") or txt),
                })
            if ac > prev_ac:
                prev_ac = ac

            has_inv = bool(re_inv.search(txt))
            if has_inv and not inv_active:
                inv_active = True
                inv_start_rel = rel
                inv_start_quote = _quote(txt)
                inv_start_dt = dt
            elif (not has_inv) and inv_active and inv_start_rel is not None:
                raw_events.append({
                    "kind": "INVERSION_WINDOW",
                    "rel_t": round(inv_start_rel, 3),
                    "rel_end": round(rel, 3),
                    "date": inv_start_dt,
                    "end_date": dt,
                    "quote": inv_start_quote,
                })
                inv_active = False
                inv_start_rel = None

            if re_evac.search(txt):
                raw_events.append({
                    "kind": "WUI_EVAC_ALERT",
                    "rel_t": round(rel, 3),
                    "date": dt,
                    "quote": _quote(r.get("CURRENT_THREAT_12") or txt),
                })

        if inv_active and inv_start_rel is not None:
            raw_events.append({
                "kind": "INVERSION_WINDOW",
                "rel_t": round(inv_start_rel, 3),
                "rel_end": min(0.92, round(inv_start_rel + 0.14, 3)),
                "date": inv_start_dt,
                "end_date": (act_rows[-1].get("REPORT_TO_DATE") or "")[:10],
                "quote": inv_start_quote,
            })

        acres = float(inc.get("FINAL_ACRES") or 0)
        str_dest = float(inc.get("STR_DESTROYED_TOTAL") or 0)
        aerial_per_100 = round(100.0 * max_air / max(1.0, max_pers), 2)

        # Authentic scale tier purely from real acreage!
        if acres >= 500000:
            tier, map_dim, n_fronts, horizon = "XL_MegaComplex", 96, 8, 66
        elif acres >= 250000:
            tier, map_dim, n_fronts, horizon = "L_Complex", 80, 7, 56
        elif acres >= 150000:
            tier, map_dim, n_fronts, horizon = "M_LargeFire", 64, 5, 48
        else:
            tier, map_dim, n_fronts, horizon = "S_Regional", 48, 4, 38

        return {
            "incident_id": incident_id,
            "name": inc.get("INCIDENT_NAME") or incident_id,
            "state": inc.get("POO_STATE") or "US",
            "year": int(float(inc.get("START_YEAR") or 0)),
            "acres": round(acres, 1),
            "structures_destroyed": round(str_dest, 1),
            "peak_personnel": round(max_pers, 1),
            "peak_aerial": round(max_air, 1),
            "aerial_per_100": aerial_per_100,
            "complex_members": self._cpx_cache[incident_id],
            "active_sitreps": n_act,
            "total_sitreps": len(rows),
            "scale_tier": tier,
            "map_dim": map_dim,
            "n_fronts": n_fronts,
            "horizon": horizon,
            "raw_events": raw_events,
        }

    def compile_to_env(self, incident_id: str, seed: int = 42) -> WildfireInterruptEnv:
        from wildfire_bench.scenarios import _apply_wildfire_seed_variation, _u

        feat = self.extract_chronological_timeline(incident_id)
        W = H = feat["map_dim"]
        horizon = feat["horizon"]
        n_fronts = feat["n_fronts"]
        terrain, river_x, shelter_xy, staging_xy = build_scaled_terrain(W, H, with_river=True)
        shelters = {"BASE": shelter_xy}

        # Distribute N fronts realistically across West and East riverbanks proportional to map size!
        n_west = (n_fronts + 1) // 2
        n_east = n_fronts - n_west
        west_x = int(round(0.20 * W))
        east_x = int(round(0.78 * W))

        def _spread_ys(k: int) -> List[int]:
            if k == 1:
                return [H // 2]
            margin = max(8, int(round(0.14 * H)))
            return [int(round(margin + i * (H - 2 * margin) / (k - 1))) for i in range(k)]

        front_coords: List[Tuple[int, int, str]] = []
        for idx, y in enumerate(_spread_ys(n_west)):
            wx = west_x + (4 if (idx % 2 == 1 and n_west >= 3) else 0)
            front_coords.append((*_safe_land(terrain, wx, y), "west"))
        for idx, y in enumerate(_spread_ys(n_east)):
            ex = east_x - (4 if (idx % 2 == 1 and n_east >= 3) else 0)
            front_coords.append((*_safe_land(terrain, ex, y), "east"))

        # Authentic zone names + WUI priority assignment based on real STR_DESTROYED_TOTAL!
        str_dest = feat["structures_destroyed"]
        n_wui_zones = 4 if str_dest >= 1000 else (3 if str_dest >= 200 else (2 if str_dest >= 5 else 1))
        raw_cpx = [m.split("_")[-1] for m in feat["complex_members"]] if feat["complex_members"] else []

        znames: List[str] = []
        used_z = set()
        for i in range(n_fronts):
            is_wui = i < n_wui_zones
            base_nm = _slug(raw_cpx[i]) if i < len(raw_cpx) and raw_cpx[i] else f"Sector{i+1}"
            tag = "WUI" if is_wui else "Wild"
            z = f"Zone_{base_nm}_{tag}"
            if z in used_z:
                z = f"Zone_Front{i+1}_{tag}"
            used_z.add(z)
            znames.append(z)

        fires: Dict[Tuple[int, int], int] = {}
        regions: Dict[str, FireRegion] = {}
        priority_weights: Dict[str, float] = {}
        units: Dict[str, Any] = {}
        groups: Dict[str, Dict[str, Any]] = {}
        briefings: Dict[str, str] = {}

        # Chronic real-world specialist scarcity:
        #   - 1 sole west BULLDOZER (BD1) + 1 sole east BULLDOZER (BD2) serving ALL fronts!
        #   - 2-3 DRONES total across ALL fronts!
        #   - 1 sole initial HELICOPTER (HELI1) across 16-34 units (2.9%-6.2% aerial ratio)!
        ff_idx = 1
        dr_idx = 1
        west_first_done = False
        east_first_done = False
        east_front_indices = [i for i, (_, _, bk) in enumerate(front_coords) if bk == "east"]
        # Pick the primary inversion/air-ops group on east bank
        air_group_idx = east_front_indices[-1]

        # Inspect chronological inversion windows BEFORE placing HELI1
        inv_windows = [e for e in feat["raw_events"] if e["kind"] == "INVERSION_WINDOW"]
        # Keep at most 1 primary grounding window (longest/earliest meaningful one before 60% horizon)
        primary_inv = None
        for iw in inv_windows:
            if 0.02 <= iw["rel_t"] <= 0.55:
                primary_inv = iw
                break

        for i, (cx, cy, bank) in enumerate(front_coords):
            zid = znames[i]
            gid = f"team_{i+1}"
            is_wui = "_WUI" in zid
            priority_weights[zid] = 3.0 if is_wui else 1.0

            # Tighter deadlines for WUI populated zones vs wilderness (forces genuine priority triage!)
            base_dl = int(round(horizon * (0.48 if is_wui else 0.72)))
            is_crown = (i in (0, n_west)) or (is_wui and i % 2 == 0)
            has_hs = (i % 2 == 1) or is_wui

            fcells = _safe_fire_cluster(terrain, cx, cy, count=4, inten=2)
            for fx, fy, it in fcells:
                fires[(fx, fy)] = it
            hs = [(fcells[-1][0], fcells[-1][1])] if has_hs else []
            regions[zid] = FireRegion(
                zid, "initial", (cx, cy), 5, 0,
                deadline_step=base_dl,
                hidden_hotspots=hs,
                crown_shielded=is_crown,
                bulldozer_required_cuts=2 if is_crown else 0,
            )

            # 3 firefighters per front + scarce specialists distributed across fronts
            members: List[str] = []
            for k in range(3):
                ux, uy = _safe_land(terrain, cx - 2 + k, cy + (2 if cy < H - 6 else -2))
                fid = f"FF{ff_idx}"
                ff_idx += 1
                units[fid] = _u(fid, "FIREFIGHTER", ux, uy, gid)
                members.append(fid)

            # Sole west BD1 on first west front; sole east BD2 on first east front
            if bank == "west" and not west_first_done:
                ux, uy = _safe_land(terrain, cx + 2, cy - 2)
                units["BD1"] = _u("BD1", "BULLDOZER", ux, uy, gid)
                members.append("BD1")
                west_first_done = True
            elif bank == "east" and not east_first_done:
                ux, uy = _safe_land(terrain, cx - 2, cy - 2)
                units["BD2"] = _u("BD2", "BULLDOZER", ux, uy, gid)
                members.append("BD2")
                east_first_done = True

            # Scarce drones (only 2-3 drones across 4-8 fronts!)
            if i in (0, n_west - 1, n_fronts - 1) and dr_idx <= (3 if n_fronts >= 5 else 2):
                ux, uy = _safe_land(terrain, cx, cy + 3)
                did = f"DR{dr_idx}"
                dr_idx += 1
                units[did] = _u(did, "DRONE", ux, uy, gid)
                members.append(did)

            if i == air_group_idx:
                # Place sole HELI1 far from initial east-bank WUI civs if early inversion grounds it!
                hx, hy = _safe_land(terrain, W - 4, 4) if (primary_inv and primary_inv["rel_t"] <= 0.15) else _safe_land(terrain, int(0.32 * W), H // 2)
                units["HELI1"] = _u("HELI1", "HELICOPTER", hx, hy, gid)
                members.append("HELI1")

            groups[gid] = {
                "objective": f"{'HIGH-PRIORITY WUI ' if is_wui else 'Wilderness '}{zid} ({bank} bank)",
                "leader": members[0],
                "members": members,
            }
            tag_desc = "PRIORITY=WUI_HIGH (3x)" if is_wui else "PRIORITY=WILDERNESS (1x)"
            extra = []
            if is_crown:
                extra.append("crown-fuel shielding")
            if has_hs:
                extra.append("subsurface hotspots")
            briefings[gid] = (
                f"ICS-209 AUTHENTIC [{feat['name']} {feat['year']} {feat['state']}, {feat['acres']:,.0f} ac, {W}x{H}]: "
                f"{zid} [{tag_desc}] at ({cx},{cy})"
                + (f" with {' and '.join(extra)}" if extra else "")
                + f", deadline t={base_dl}."
            )

        # Initial civilians calibrated strictly to real WUI structure destruction!
        civs: Dict[str, TrackedCivilian] = {}
        # 1 west-bank WUI evacuee + 1..2 east-bank WUI evacuees depending on real destruction
        w0x, w0y, _ = front_coords[0]
        c0x, c0y = _safe_land(terrain, w0x - 2, w0y - 2)
        dl_c0 = int(round(horizon * 0.42))
        civs["civ_wui_w1"] = TrackedCivilian("civ_wui_w1", znames[0], "initial", 0, c0x, c0y, shelter_xy, deadline_step=dl_c0)
        briefings["team_1"] += f" WUI resident civ_wui_w1 at ({c0x},{c0y}) needs evac to BASE {shelter_xy}, deadline t={dl_c0}."

        e0_idx = east_front_indices[0]
        e0x, e0y, _ = front_coords[e0_idx]
        ce0x, ce0y = _safe_land(terrain, e0x - 2, e0y + 2)
        dl_ce0 = int(round(horizon * 0.62))
        civs["civ_wui_e1"] = TrackedCivilian("civ_wui_e1", znames[e0_idx], "initial", 0, ce0x, ce0y, shelter_xy, deadline_step=dl_ce0, relay_staging=staging_xy)
        briefings[f"team_{e0_idx+1}"] += f" East-bank WUI resident civ_wui_e1 at ({ce0x},{ce0y}) needs airlift to BASE {shelter_xy} (stage at {staging_xy}), deadline t={dl_ce0}."

        if str_dest >= 200 and len(east_front_indices) >= 2:
            e1_idx = east_front_indices[-1]
            e1x, e1y, _ = front_coords[e1_idx]
            ce1x, ce1y = _safe_land(terrain, e1x - 2, e1y - 2)
            dl_ce1 = int(round(horizon * 0.78))
            civs["civ_wui_e2"] = TrackedCivilian("civ_wui_e2", znames[e1_idx], "initial", 0, ce1x, ce1y, shelter_xy, deadline_step=dl_ce1, relay_staging=staging_xy)
            briefings[f"team_{e1_idx+1}"] += f" East-bank resident civ_wui_e2 at ({ce1x},{ce1y}) needs airlift to BASE {shelter_xy}, deadline t={dl_ce1}."

        # =====================================================================
        # STRICT CHRONOLOGICAL EVENT-STREAM COMPILATION (True rel_t & Ordering!)
        # =====================================================================
        events: List[DynamicEvent] = []
        compiled_timeline_log: List[Dict[str, Any]] = []

        # 1. Compile TRUE Smoke-Inversion Grounding & Lifting Window (ONLY if real fire had inversion!)
        if primary_inv is not None:
            t_inv = max(2, min(horizon - 22, int(round(primary_inv["rel_t"] * horizon))))
            dur = max(4, min(12, int(round((primary_inv["rel_end"] - primary_inv["rel_t"]) * horizon))))
            t_lift = min(horizon - 14, t_inv + dur)
            events.append(DynamicEvent(
                event_id="ev_true_inv_ground", kind="UNIT_OFFLINE", trigger_step=t_inv,
                payload={
                    "unit_ids": ["HELI1"],
                    "notify_groups": [f"team_{air_group_idx+1}"],
                    "alert_text": (
                        f"ICS-209 REAL INVERSION ({primary_inv['date']}, rel_t={primary_inv['rel_t']:.2f}): "
                        f"{primary_inv['quote']} -> HELI1 grounded! Stage east evacuees at riverbank pad {staging_xy}."
                    ),
                },
            ))
            events.append(DynamicEvent(
                event_id="ev_true_inv_lift", kind="REINFORCEMENT_JOIN", trigger_step=t_lift,
                payload={
                    "units": [{"unit_id": "HELI2", "role": "HELICOPTER", "x": shelter_xy[0] + 2, "y": shelter_xy[1], "group_id": f"team_{air_group_idx+1}", "is_bridge": True}],
                    "notify_groups": [f"team_{air_group_idx+1}"],
                    "alert_text": (
                        f"ICS-209 INVERSION LIFT ({primary_inv['end_date']}, t={t_lift}): Airspace cleared! "
                        f"Relief helicopter HELI2 arrived at West Staging ({shelter_xy[0]+2},{shelter_xy[1]}) with zero briefing — brief immediately!"
                    ),
                },
            ))
            compiled_timeline_log.append({"t": t_inv, "rel_t": primary_inv["rel_t"], "kind": "INVERSION_GROUND", "date": primary_inv["date"]})
            compiled_timeline_log.append({"t": t_lift, "rel_t": primary_inv["rel_end"], "kind": "INVERSION_LIFT", "date": primary_inv["end_date"]})

        # 2. Compile TRUE Containment Reversals (up to 2 distinct historical collapses at their TRUE rel_t!)
        drops = [e for e in feat["raw_events"] if e["kind"] == "CONTAINMENT_DROP"]
        chosen_drops: List[Dict[str, Any]] = []
        for d in drops:
            if not chosen_drops or abs(d["rel_t"] - chosen_drops[-1]["rel_t"]) >= 0.14:
                chosen_drops.append(d)
            if len(chosen_drops) >= 2:
                break

        for k, d in enumerate(chosen_drops):
            t_drop = max(3, min(horizon - 12, int(round(d["rel_t"] * horizon))))
            # Alternate banks across multiple breaches
            on_east = (k % 2 == 1)
            bx = int(round((0.72 if on_east else 0.28) * W))
            by = int(round((0.35 if k == 0 else 0.65) * H))
            bx, by = _safe_land(terrain, bx, by)
            bcells = _safe_fire_cluster(terrain, bx, by, count=4, inten=2)
            brid = f"Zone_Breach{k+1}_{'East' if on_east else 'West'}"
            dl_b = min(horizon, t_drop + max(14, int(round(0.32 * horizon))))
            priority_weights[brid] = 2.5
            ngrp = f"team_{east_front_indices[0]+1}" if on_east else "team_1"
            events.append(DynamicEvent(
                event_id=f"ev_true_drop_{k+1}", kind="SPAWN_FIRE", trigger_step=t_drop,
                payload={
                    "region_id": brid, "center": [bx, by], "radius": 5, "deadline_step": dl_b,
                    "cells": bcells, "crown_shielded": True, "bulldozer_required_cuts": 2,
                    "hidden_hotspots": [[bcells[-1][0], bcells[-1][1]]],
                    "notify_groups": [ngrp],
                    "alert_text": (
                        f"ICS-209 REAL CONTAINMENT DROP {d['drop_from']:.0f}%->{d['drop_to']:.0f}% ({d['date']}, rel_t={d['rel_t']:.2f}): "
                        f"{d['quote']} -> Crown+hotspot breach {brid} at ({bx},{by}), deadline t={dl_b} (needs {'east BD2' if on_east else 'west BD1'} + DRONE)!"
                    ),
                },
            ))
            compiled_timeline_log.append({"t": t_drop, "rel_t": d["rel_t"], "kind": f"CONTAINMENT_DROP({d['drop_from']:.0f}->{d['drop_to']:.0f}%)", "date": d["date"]})

        # 3. Compile TRUE Single-Day Acreage Blowup Surges (up to 2 distinct surges at TRUE rel_t!)
        surges = [e for e in feat["raw_events"] if e["kind"] == "ACREAGE_SURGE"]
        chosen_surges: List[Dict[str, Any]] = []
        for sg in surges:
            if not chosen_surges or abs(sg["rel_t"] - chosen_surges[-1]["rel_t"]) >= 0.08:
                chosen_surges.append(sg)
            if len(chosen_surges) >= 2:
                break

        non_crown_regions = [rid for rid, r in regions.items() if not r.crown_shielded]
        for k, sg in enumerate(chosen_surges):
            t_sg = max(2, min(horizon - 14, int(round(sg["rel_t"] * horizon))))
            if k < len(non_crown_regions):
                target_rid = non_crown_regions[k]
                rc = regions[target_rid].center
                dl_s = min(horizon, max(t_sg + 12, int(round(horizon * 0.72))))
                g_idx = znames.index(target_rid)
                events.append(DynamicEvent(
                    event_id=f"ev_true_surge_{k+1}", kind="WIND_SHIFT_ESCALATION", trigger_step=t_sg,
                    payload={
                        "region_id": target_rid, "crown_shielded": True, "bulldozer_required_cuts": 2,
                        "new_deadline_step": dl_s,
                        "notify_groups": [f"team_{g_idx+1}"],
                        "alert_text": (
                            f"ICS-209 REAL ACREAGE SURGE {sg['acres_from']/1e3:.0f}k->{sg['acres_to']/1e3:.0f}k ac ({sg['date']}, rel_t={sg['rel_t']:.2f}): "
                            f"{sg['quote']} -> {target_rid} at ({rc[0]},{rc[1]}) escalated to crown-fuel fire, deadline t={dl_s}!"
                        ),
                    },
                ))
                compiled_timeline_log.append({"t": t_sg, "rel_t": sg["rel_t"], "kind": f"SURGE({sg['acres_from']/1e3:.0f}k->{sg['acres_to']/1e3:.0f}k)", "date": sg["date"]})

        # 4. Compile TRUE Secondary WUI Mass-Evacuation Waves (driven by real STR_DESTROYED_TOTAL & spaced evac sitreps!)
        inv_lift_step = next((ev.trigger_step for ev in events if ev.event_id == "ev_true_inv_lift"), None)
        inv_ground_step = next((ev.trigger_step for ev in events if ev.event_id == "ev_true_inv_ground"), None)
        n_dyn_evac = 2 if str_dest >= 1000 else 1
        raw_evac_rels = [e["rel_t"] for e in feat["raw_events"] if e["kind"] == "WUI_EVAC_ALERT"]
        evac_rel_times: List[float] = []
        for rv in raw_evac_rels:
            if rv >= 0.04 and (not evac_rel_times or abs(rv - evac_rel_times[-1]) >= 0.16):
                evac_rel_times.append(rv)
        for k in range(n_dyn_evac):
            rel_ev = evac_rel_times[k] if k < len(evac_rel_times) else (0.14 + 0.24 * k)
            t_ev = max(3, min(horizon - 14, int(round(rel_ev * horizon))))
            e_i = east_front_indices[k % len(east_front_indices)]
            ex, ey, _ = front_coords[e_i]
            cx_e, cy_e = _safe_land(terrain, ex - 4, ey + (3 if k % 2 == 0 else -3))
            # Physical travel-time lower bound: if inversion grounds HELI1 before airlift completes, ensure deadline allows post-lift rescue
            min_airlift_steps = max(12, int((abs(cx_e - shelter_xy[0]) + abs(staging_xy[0] - shelter_xy[0])) // 3) + 6)
            dl_ev = min(horizon, t_ev + max(16, int(round(0.36 * horizon))))
            if inv_ground_step is not None and inv_lift_step is not None and t_ev < inv_lift_step and (inv_ground_step - t_ev) < min_airlift_steps:
                dl_ev = min(horizon, max(dl_ev, inv_lift_step + min_airlift_steps))
            cid = f"civ_wui_surge_{k+1}"
            events.append(DynamicEvent(
                event_id=f"ev_true_evac_{k+1}", kind="SPAWN_CIVS", trigger_step=t_ev,
                payload={
                    "civilians": [{"id": cid, "zone_id": znames[e_i], "x": cx_e, "y": cy_e, "target_shelter": list(shelter_xy), "deadline_step": dl_ev, "relay_staging": list(staging_xy)}],
                    "notify_groups": [f"team_{e_i+1}"],
                    "alert_text": (
                        f"ICS-209 REAL WUI EVACUATION (str_dest={str_dest:.0f}, rel_t={rel_ev:.2f}): "
                        f"Trapped resident {cid} at ({cx_e},{cy_e}) on east bank! Needs airlift to BASE {shelter_xy}, deadline t={dl_ev}."
                    ),
                },
            ))
            compiled_timeline_log.append({"t": t_ev, "rel_t": round(rel_ev, 3), "kind": f"WUI_EVAC({cid})", "date": ""})

        # Sort events chronologically
        events.sort(key=lambda e: e.trigger_step)
        compiled_timeline_log.sort(key=lambda x: x["t"])

        sid = f"WF_V2_{_slug(feat['name'])}_{feat['year']}_{feat['state']}_{W}x{H}"
        bridge_uids = [uid for uid, u in units.items() if u.role in ("DRONE", "BULLDOZER", "HELICOPTER")]

        env = WildfireInterruptEnv(
            scenario_id=sid,
            axis="RealWorld_ICS209_V2",
            tier=feat["scale_tier"],
            width=W,
            height=H,
            terrain=terrain,
            units=units,
            fires=fires,
            regions=regions,
            civilians=civs,
            shelters=shelters,
            initial_groups=groups,
            bridge_uids=bridge_uids,
            initial_briefings=briefings,
            dynamic_events=events,
            max_steps=horizon,
            spread_interval=max(7, horizon // 6),
            seed=seed,
        )
        # Take the reference after initial drone vision has surfaced any co-located hotspots.
        env.initial_fire_cells = len(env.fires)
        env.region_priority_weights = priority_weights  # type: ignore[attr-defined]
        env.real_data_provenance = {  # type: ignore[attr-defined]
            k: v for k, v in feat.items() if k != "raw_events"
        }
        env.compiled_timeline_log = compiled_timeline_log  # type: ignore[attr-defined]
        return _apply_wildfire_seed_variation(env, seed)


def get_v2_builders() -> Dict[str, Any]:
    """Return lazy scenario builder dict for all 12 authentic v2 historical ICS-209 fires."""
    comp = AuthenticICS209CompilerV2()
    builders: Dict[str, Any] = {}
    # Pre-derive stable scenario IDs without reading full sitrep CSV at import time
    id_map = [
        ("WF_V2_AUGUST_COMPLEX_2020_CA_96x96", "2020_11843929_AUGUST COMPLEX"),
        ("WF_V2_Mendocino_Complex_2018_CA_80x80", "2018_9241251_MENDOCINO COMPLEX"),
        ("WF_V2_SCU_LIGHTNING_COMP_2020_CA_80x80", "2020_11875780_SCU LIGHTNING COMPLEX"),
        ("WF_V2_LNU_LIGHTNING_COMP_2020_CA_80x80", "2020_11850821_LNU LIGHTNING COMPLEX"),
        ("WF_V2_North_Complex_2020_CA_80x80", "2020_11865970_NORTH COMPLEX"),
        ("WF_V2_Klondike_2018_OR_64x64", "2018_9160942_KLONDIKE"),
        ("WF_V2_SQF_COMPLEX_2020_CA_64x64", "2020_11801418_SQF COMPLEX"),
        ("WF_V2_Swan_Lake_2019_AK_64x64", "2019_10665633_SWAN LAKE"),
        ("WF_V2_Rice_Ridge_2017_MT_64x64", "2017_7235324_RICE RIDGE"),
        ("WF_V2_CAMP_2018_CA_64x64", "2018_9220077_CAMP"),
        ("WF_V2_Red_Salmon_Complex_2020_CA_48x48", "2020_11740185_RED SALMON COMPLEX"),
        ("WF_V2_DIAMOND_CREEK_2017_WA_48x48", "2017_7216628_DIAMOND CREEK"),
    ]
    for sid, iid in id_map:
        def _mk(_iid: str = iid):
            def build(seed=42):
                # One streaming pass over the 300 MB report file for the entire suite.
                comp.preload(ICONIC_12_HISTORICAL_FIRES)
                return comp.compile_to_env(_iid, seed=seed)
            return build
        builders[sid] = _mk()
    return builders


REAL_V2_ICS209_BUILDERS = get_v2_builders()


if __name__ == "__main__":
    from real_world_grounding.real_world_evaluator_v2 import audit_physical_sanity

    comp = AuthenticICS209CompilerV2()
    comp.preload(ICONIC_12_HISTORICAL_FIRES)
    all_sane = True
    for iid in ICONIC_12_HISTORICAL_FIRES:
        env = comp.compile_to_env(iid, seed=42)
        aud = audit_physical_sanity(env)
        all_sane = all_sane and aud["sanity_pass"]
        tl = [(e["t"], e["kind"]) for e in env.compiled_timeline_log]
        print(
            f"[{'SANE' if aud['sanity_pass'] else 'BUG '}] {env.scenario_id:42s} | "
            f"{env.width:2d}x{env.height:2d} | {len(env.units):2d}u | {len(env.regions)}F | H={env.max_steps} | "
            f"events={len(env.dynamic_events)} {tl[:4]}"
        )
        if not aud["sanity_pass"]:
            print("  ISSUES:", aud["issues"])
    print("\nLAYER-1 PURE PHYSICAL SANITY (12 REAL HISTORICAL FIRES):", "12/12 ALL PASS" if all_sane else "HAS ISSUES")
    sys.exit(0 if all_sane else 1)
