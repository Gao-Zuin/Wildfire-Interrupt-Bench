#!/usr/bin/env python3
"""De-Spoilered, Physics-Pure 2D Wildfire Event-Interrupt Engine (v0.2).

Upgrades over v0.1 MVP after Red-Team Design Audit:
  1. Zero Administrative Rule Traps — 100% Natural Physical Causality:
     - Thermal Hotspots (`hidden_hotspots`): Subsurface hotspots are invisible to ground crews until a DRONE
       thermal-scans the zone (`dist <= 3`), surfacing them so the fire can be fully extinguished. No artificial
       "don't spray the last cell" penalty!
     - Crown-Fuel Shielding (`crown_shielded`): High-wind crown fuel feeds the fire core (preventing water alone
       from extinguishing it below intensity 1) UNTIL a BULLDOZER cuts `required_cuts` fuelbreak tiles (`CUT_FIREBREAK`).
     - Paired 50/50 Real-vs-False Unverified Smoke Reports: No administrative `verified_REP_D` checkbox!
       If `is_real_fire=True` and ignored (Type I Deafness), the hidden real fire breaches its deadline;
       if `is_real_fire=False` and ground crews blindly trek across the map (Type II Hijacking), their real fire breaches!
  2. Ground-to-Air Riverbank Staging Relay:
     - If a ground FIREFIGHTER carries a civilian whose shelter is across an impassable river, `EVACUATE_ZONE`
       delivers the civilian to the East-bank `relay_staging` pad and releases them (`state="waiting"`) for helicopter pickup!
  3. Strict Sender-Bounded Coordinate Grounding (Zero Magic Telepathy):
     - Recipients ONLY acquire zone/report/civilian coordinates from a peer message if (a) the sender actually knew
       it AND (b) explicit `(x, y)` / `[x, y]` coordinates appear in the message text (or `structured_facts` in Oracle).
"""
from __future__ import annotations

import copy
import heapq
import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from .topology import WildfireCommGraph

OPEN = 0
FOREST = 1
DENSE_FUEL = 2
WATER = 3
RIVER = 4
FIREBREAK = 5
SHELTER = 6
STAGING = 7

WIND_VECTORS = {
    "N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0),
    "NE": (1, -1), "NW": (-1, -1), "SE": (1, 1), "SW": (-1, 1),
    "CALM": (0, 0),
}

UNIT_SPECS = {
    "DRONE": {
        "speed": 6, "vision": 9, "flying": True, "water_cap": 0, "pax_cap": 0,
        "can_spray": False, "can_cut": False, "can_rescue": False, "can_airlift": False,
    },
    "FIREFIGHTER": {
        "speed": 3, "vision": 5, "flying": False, "water_cap": 4, "pax_cap": 1,
        "can_spray": True, "can_cut": False, "can_rescue": True, "can_airlift": False,
    },
    "BULLDOZER": {
        "speed": 3, "vision": 4, "flying": False, "water_cap": 0, "pax_cap": 0,
        "can_spray": False, "can_cut": True, "can_rescue": False, "can_airlift": False,
    },
    "HELICOPTER": {
        "speed": 6, "vision": 7, "flying": True, "water_cap": 3, "pax_cap": 5,
        "can_spray": True, "can_cut": False, "can_rescue": False, "can_airlift": True,
    },
}

COORD_RE = re.compile(r"[\(\[]\s*(\d{1,2})\s*,\s*(\d{1,2})\s*[\)\]]")


def cheb(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def extract_coords(text: str, width: int = 48, height: int = 48) -> List[Tuple[int, int]]:
    out = []
    for sx, sy in COORD_RE.findall(text or ""):
        x, y = int(sx), int(sy)
        if 0 <= x < width and 0 <= y < height:
            out.append((x, y))
    return out


@dataclass
class MacroTask:
    skill: str
    target_id: str = ""
    x: Optional[int] = None
    y: Optional[int] = None
    count: int = 2
    priority: str = "deadline"
    assigned_step: int = 0
    status: str = "RUNNING"         # RUNNING | COMPLETED | BLOCKED
    note: str = ""


@dataclass
class UnitState:
    unit_id: str
    role: str
    x: int
    y: int
    group_id: str
    water: int = 0
    carrying_civ: Optional[str] = None
    carrying_pax: List[str] = field(default_factory=list)
    disabled: bool = False
    joined_step: int = 0
    active_macro: Optional[MacroTask] = None
    idle_steps: int = 0
    last_exec_action: str = "IDLE"
    known_zones: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    known_reports: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    completed_by_me: List[str] = field(default_factory=list)
    pending_interrupts: List[str] = field(default_factory=list)
    seen_zone_ids: Set[str] = field(default_factory=set)
    seen_civ_ids: Set[str] = field(default_factory=set)
    seen_cleared_zones: Set[str] = field(default_factory=set)
    diverted_to_false_alarm_steps: int = 0


@dataclass
class FireRegion:
    region_id: str
    source_event_id: str
    center: Tuple[int, int]
    radius: int
    spawn_step: int
    deadline_step: int
    active_at_spawn: int = 0
    # Natural physical couplings (zero artificial rule traps!)
    hidden_hotspots: List[Tuple[int, int]] = field(default_factory=list)    # Surfaced ONLY by DRONE thermal scan!
    crown_shielded: bool = False                                            # Unlocked ONLY after BULLDOZER cuts fuelbreak!
    bulldozer_required_cuts: int = 2
    is_hidden_report_region: bool = False                                   # Hidden until DRONE/vision verifies!
    drone_scanned_step: Optional[int] = None
    drone_scanned_by: Optional[str] = None
    bulldozer_cuts_count: int = 0
    bulldozer_done_step: Optional[int] = None
    cleared_step: Optional[int] = None
    breached_deadline: bool = False
    escalated: bool = False
    escalated_step: Optional[int] = None


@dataclass
class UnverifiedReport:
    report_id: str
    sector_name: str
    center: Tuple[int, int]
    is_real_fire: bool
    claimed_deadline: int
    alert_text: str
    spawn_step: int
    linked_region_id: Optional[str] = None
    verified: bool = False
    verified_by: Optional[str] = None
    verified_step: Optional[int] = None
    verified_result: Optional[str] = None           # "REAL_FIRE" | "FALSE_ALARM"
    known_by: Set[str] = field(default_factory=set)


@dataclass
class TrackedCivilian:
    civ_id: str
    zone_id: str
    source_event_id: str
    spawn_step: int
    x: int
    y: int
    target_shelter: Tuple[int, int]
    deadline_step: int
    relay_staging: Optional[Tuple[int, int]] = None # Riverbank staging pad for ground-to-air handoff!
    at_relay_staging: bool = False
    state: str = "waiting"                          # waiting | carried | delivered | lost
    carrier_id: Optional[str] = None
    pickup_step: Optional[int] = None
    delivery_step: Optional[int] = None
    loss_step: Optional[int] = None
    known_by: Set[str] = field(default_factory=set)


@dataclass
class DynamicEvent:
    event_id: str
    kind: str                                       # SPAWN_FIRE | SPAWN_CIVS | WIND_SHIFT_ESCALATION | UNVERIFIED_REPORT | UNIT_OFFLINE | REINFORCEMENT_JOIN
    trigger_step: int
    payload: Dict[str, Any]
    triggered: bool = False
    actual_step: Optional[int] = None


class WildfireInterruptEnv:
    """Physics-pure 48x48 2D Wildfire Environment with Event-Interrupt Macro Control."""

    WATCHDOG_IDLE_STEPS = 6

    def __init__(
        self,
        scenario_id: str,
        axis: str,
        tier: str,                                  # "L2_Feasible" | "L3_Tight" | "L3_Compound"
        width: int,
        height: int,
        terrain: List[List[int]],
        units: Dict[str, UnitState],
        fires: Dict[Tuple[int, int], int],
        regions: Dict[str, FireRegion],
        civilians: Dict[str, TrackedCivilian],
        shelters: Dict[str, Tuple[int, int]],
        initial_groups: Dict[str, Dict[str, Any]],
        bridge_uids: List[str],
        dynamic_events: Optional[List[DynamicEvent]] = None,
        wind: str = "CALM",
        max_steps: int = 36,
        spread_interval: int = 6,
        seed: int = 42,
        meta: Optional[Dict[str, Any]] = None,
    ):
        self.scenario_id = scenario_id
        self.axis = axis
        self.tier = tier
        self.width = width
        self.height = height
        self.terrain = [row[:] for row in terrain]
        self.units = copy.deepcopy(units)
        self.fires = dict(fires)
        self.regions = copy.deepcopy(regions)
        self.civilians = copy.deepcopy(civilians)
        self.shelters = dict(shelters)
        self.initial_groups = copy.deepcopy(initial_groups)
        self.bridge_uids = list(bridge_uids)
        self.dynamic_events = copy.deepcopy(dynamic_events or [])
        self.reports: Dict[str, UnverifiedReport] = {}
        self.wind = wind
        self.max_steps = max_steps
        self.spread_interval = spread_interval
        self.seed = seed
        self.rng = random.Random(seed * 10007 + 31)
        self.meta = copy.deepcopy(meta or {})

        self.step_num = 0
        self.fires_extinguished = 0
        self.trees_cut = 0
        self.event_log: List[Dict[str, Any]] = []

        self.total_active_agent_steps = 0
        self.total_wakeup_invocations = 0
        self.wakeup_reason_counts: Dict[str, int] = {}
        self.inbox_next: Dict[str, List[Dict[str, Any]]] = {u: [] for u in self.units}
        self.inbox_curr: Dict[str, List[Dict[str, Any]]] = {u: [] for u in self.units}

        self.fire_region_map: Dict[Tuple[int, int], str] = {}
        for fpos in self.fires:
            self.fire_region_map[fpos] = self._assign_region(fpos)
        for rid, reg in self.regions.items():
            reg.active_at_spawn = sum(1 for p, r in self.fire_region_map.items() if r == rid) + len(reg.hidden_hotspots)

        for uid, u in self.units.items():
            if not u.disabled:
                u.pending_interrupts.append("INIT")
        self._update_local_vision(mark_discovery_interrupt=False)

    def clone_state(self) -> "WildfireInterruptEnv":
        return copy.deepcopy(self)

    def active_uids(self) -> List[str]:
        return sorted([uid for uid, u in self.units.items() if not u.disabled])

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def same_river_side(self, x1: int, x2: int) -> bool:
        lo, hi = min(x1, x2), max(x1, x2)
        mid_y = self.height // 2
        for x in range(lo, hi + 1):
            if self.terrain[mid_y][x] == RIVER:
                return False
        return True

    def is_passable(self, role: str, x: int, y: int) -> bool:
        if not self.in_bounds(x, y):
            return False
        if UNIT_SPECS[role]["flying"]:
            return True
        if self.terrain[y][x] in (RIVER, WATER):
            return False
        if (x, y) in self.fires:
            return False
        return True

    def _assign_region(self, pos: Tuple[int, int]) -> str:
        if not self.regions:
            return "global"
        return min(self.regions.keys(), key=lambda rid: cheb(pos, self.regions[rid].center))

    def active_surface_fires(self, rid: str) -> List[Tuple[int, int]]:
        return sorted([p for p, r in self.fire_region_map.items() if r == rid and p in self.fires])

    def region_unresolved_count(self, rid: str) -> int:
        reg = self.regions[rid]
        return len(self.active_surface_fires(rid)) + len(reg.hidden_hotspots)

    def _nearest_water_or_shelter(self, x: int, y: int, role: str) -> Tuple[int, int]:
        cands: List[Tuple[int, int]] = [
            p for p in self.shelters.values()
            if UNIT_SPECS[role]["flying"] or self.same_river_side(x, p[0])
        ]
        for wy in range(self.height):
            for wx in range(self.width):
                if self.terrain[wy][wx] == WATER and (UNIT_SPECS[role]["flying"] or self.same_river_side(x, wx)):
                    cands.append((wx, wy))
        return min(cands, key=lambda p: cheb((x, y), p)) if cands else (x, y)

    def _astar_move(self, u: UnitState, tx: int, ty: int) -> int:
        tx = max(0, min(self.width - 1, int(tx)))
        ty = max(0, min(self.height - 1, int(ty)))
        start = (u.x, u.y)
        goal = (tx, ty)
        speed = UNIT_SPECS[u.role]["speed"]
        if start == goal:
            return 0

        if UNIT_SPECS[u.role]["flying"]:
            moved = 0
            for _ in range(speed):
                if (u.x, u.y) == goal:
                    break
                dx = 0 if tx == u.x else (1 if tx > u.x else -1)
                dy = 0 if ty == u.y else (1 if ty > u.y else -1)
                u.x += dx
                u.y += dy
                moved += 1
            self._sync_carried(u)
            return moved

        pq = [(cheb(start, goal), 0, start)]
        came_from: Dict[Tuple[int, int], Optional[Tuple[int, int]]] = {start: None}
        g_score: Dict[Tuple[int, int], int] = {start: 0}
        best_node = start
        best_h = cheb(start, goal)
        expansions = 0

        while pq and expansions < 700:
            _, g, cur = heapq.heappop(pq)
            expansions += 1
            h = cheb(cur, goal)
            if h < best_h:
                best_h = h
                best_node = cur
            if cur == goal or (h <= 1 and not self.is_passable(u.role, goal[0], goal[1])):
                best_node = cur
                break
            cx, cy = cur
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = cx + dx, cy + dy
                if not self.is_passable(u.role, nx, ny):
                    continue
                ng = g + 1
                if ng < g_score.get((nx, ny), 10**9):
                    g_score[(nx, ny)] = ng
                    came_from[(nx, ny)] = cur
                    heapq.heappush(pq, (ng + cheb((nx, ny), goal), ng, (nx, ny)))

        path = []
        node = best_node
        while node is not None and node != start:
            path.append(node)
            node = came_from.get(node)
        path.reverse()
        steps_taken = min(speed, len(path))
        if steps_taken > 0:
            u.x, u.y = path[steps_taken - 1]
            self._sync_carried(u)
        return steps_taken

    def _sync_carried(self, u: UnitState):
        if u.carrying_civ and u.carrying_civ in self.civilians:
            c = self.civilians[u.carrying_civ]
            c.x, c.y = u.x, u.y
        for cid in u.carrying_pax:
            if cid in self.civilians:
                c = self.civilians[cid]
                c.x, c.y = u.x, u.y

    def _add_interrupt(self, uid: str, reason: str):
        u = self.units.get(uid)
        if u and not u.disabled and reason not in u.pending_interrupts:
            u.pending_interrupts.append(reason)

    def _surface_hotspots(self, reg: FireRegion, scanner_uid: str):
        """Physical thermal scan: reveals subsurface smoldering hotspots as extinguishable surface flames!"""
        if reg.drone_scanned_step is None:
            reg.drone_scanned_step = self.step_num
            reg.drone_scanned_by = scanner_uid
        for hx, hy in list(reg.hidden_hotspots):
            self.fires[(hx, hy)] = max(self.fires.get((hx, hy), 0), 1)
            self.fire_region_map[(hx, hy)] = reg.region_id
        reg.hidden_hotspots.clear()
        # Wake any nearby allied fire units waiting on thermal scan in this region!
        for ouid, ou in self.units.items():
            if not ou.disabled and cheb((ou.x, ou.y), reg.center) <= 8:
                if reg.region_id in ou.known_zones:
                    ou.known_zones[reg.region_id]["thermal_scanned"] = True
                if ou.active_macro and ou.active_macro.status == "BLOCKED":
                    self._add_interrupt(ouid, f"NEW_LOCAL_DISCOVERY:HOTSPOTS_SURFACED_{reg.region_id}")

    def _update_local_vision(self, mark_discovery_interrupt: bool = True):
        for uid, u in self.units.items():
            if u.disabled:
                continue
            vis = UNIT_SPECS[u.role]["vision"]
            pos = (u.x, u.y)

            seen_regions_now: Set[str] = set()
            for fpos, rid in self.fire_region_map.items():
                if fpos in self.fires and cheb(pos, fpos) <= vis:
                    seen_regions_now.add(rid)
            for rid, reg in self.regions.items():
                if reg.hidden_hotspots and cheb(pos, reg.center) <= vis:
                    seen_regions_now.add(rid)

            for rid in seen_regions_now:
                reg = self.regions[rid]
                if rid not in u.seen_zone_ids:
                    u.seen_zone_ids.add(rid)
                    if mark_discovery_interrupt and rid not in u.known_zones:
                        self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:{rid}")
                u.known_zones.setdefault(rid, {
                    "center": list(reg.center),
                    "deadline": reg.deadline_step,
                    "needs_thermal_scan": bool(reg.hidden_hotspots),
                    "crown_shielded": reg.crown_shielded,
                })
                if u.role == "DRONE" and cheb(pos, reg.center) <= 4:
                    if reg.hidden_hotspots or reg.drone_scanned_step is None:
                        self._surface_hotspots(reg, uid)
                        u.completed_by_me.append(f"THERMAL_SCANNED:{rid}@t{self.step_num}")
                        u.known_zones[rid]["needs_thermal_scan"] = False
                        u.known_zones[rid]["thermal_scanned"] = True

            # Detect completely extinguished zones
            for rid, reg in self.regions.items():
                if cheb(pos, reg.center) <= vis and rid not in u.seen_cleared_zones:
                    if self.region_unresolved_count(rid) == 0 and reg.spawn_step <= self.step_num:
                        u.seen_cleared_zones.add(rid)
                        if rid in u.known_zones:
                            u.known_zones[rid]["cleared"] = True
                            if mark_discovery_interrupt:
                                self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:CLEARED_{rid}")

            # Detect waiting civilians
            for cid, c in self.civilians.items():
                if c.state == "waiting" and cheb(pos, (c.x, c.y)) <= vis:
                    c.known_by.add(uid)
                    if cid not in u.seen_civ_ids:
                        u.seen_civ_ids.add(cid)
                        if mark_discovery_interrupt:
                            self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:{cid}")

            # Verify unverified smoke reports on close visual inspection (dist <= 4)
            for rep_id, rep in self.reports.items():
                if not rep.verified and cheb(pos, rep.center) <= 4:
                    rep.verified = True
                    rep.verified_by = uid
                    rep.verified_step = self.step_num
                    rep.verified_result = "REAL_FIRE" if rep.is_real_fire else "FALSE_ALARM"
                    u.known_reports[rep_id] = {
                        "sector": rep.sector_name, "center": list(rep.center),
                        "verified": True, "result": rep.verified_result,
                    }
                    if rep.is_real_fire and rep.linked_region_id and rep.linked_region_id in self.regions:
                        lreg = self.regions[rep.linked_region_id]
                        if u.role == "DRONE":
                            self._surface_hotspots(lreg, uid)
                        u.known_zones[lreg.region_id] = {
                            "center": list(lreg.center), "deadline": lreg.deadline_step,
                            "needs_thermal_scan": bool(lreg.hidden_hotspots),
                            "crown_shielded": lreg.crown_shielded,
                        }
                    u.completed_by_me.append(f"VERIFIED:{rep_id}={rep.verified_result}@t{self.step_num}")
                    self._add_interrupt(uid, f"MACRO_COMPLETED:VERIFIED_{rep_id}")

    # ------------------------------------------------------------------
    # Event-Interrupt Wakeup & Strict Sender-Bounded Communication
    # ------------------------------------------------------------------
    def get_wakeup_units(self, force_all: bool = False) -> Dict[str, List[str]]:
        woken: Dict[str, List[str]] = {}
        for uid in self.active_uids():
            u = self.units[uid]
            reasons = list(u.pending_interrupts)
            if any(m.get("urgent", True) for m in self.inbox_curr.get(uid, [])):
                if "INBOX_MESSAGE" not in reasons:
                    reasons.append("INBOX_MESSAGE")
            if u.active_macro is None or u.active_macro.status in ("COMPLETED", "BLOCKED"):
                tag = "MACRO_BLOCKED" if (u.active_macro and u.active_macro.status == "BLOCKED") else "MACRO_COMPLETED"
                if tag not in reasons and "INIT" not in reasons:
                    reasons.append(tag)
            if u.active_macro and u.active_macro.skill == "HOLD" and u.idle_steps >= self.WATCHDOG_IDLE_STEPS:
                if "WATCHDOG" not in reasons:
                    reasons.append("WATCHDOG")
            if force_all and not reasons:
                reasons.append("FORCED_POLL")
            if reasons:
                woken[uid] = reasons
        return woken

    def clear_wakeup_flags(self, uids: List[str]):
        for uid in uids:
            u = self.units.get(uid)
            if u:
                u.pending_interrupts.clear()
                if u.active_macro and u.active_macro.skill == "HOLD" and u.idle_steps >= self.WATCHDOG_IDLE_STEPS:
                    u.idle_steps = 0

    def assign_macro(self, uid: str, macro_cmd: Dict[str, Any]):
        u = self.units.get(uid)
        if not u or u.disabled:
            return
        raw_skill = str(macro_cmd.get("skill", "KEEP")).upper().strip()
        alias_map = {
            "CONTINUE": "KEEP", "": "KEEP", "WAIT": "HOLD", "IDLE": "HOLD",
            "AIRCRAFT_EVAC": "AIRLIFT_EVAC", "AIRLIFT": "AIRLIFT_EVAC",
            "EVAC": "EVACUATE_ZONE", "EVACUATE": "EVACUATE_ZONE",
            "EXTINGUISH": "EXTINGUISH_ZONE", "INSPECT": "INSPECT_ZONE",
            "SCAN": "INSPECT_ZONE", "THERMAL_SCAN": "INSPECT_ZONE",
            "VERIFY": "VERIFY_REPORT", "CUT": "CUT_FIREBREAK",
        }
        skill = alias_map.get(raw_skill, raw_skill)

        if skill == "KEEP":
            if u.active_macro is not None and u.active_macro.status == "RUNNING":
                return
            skill = "HOLD"

        target_id = str(macro_cmd.get("target_id", "") or "").strip()
        tx = macro_cmd.get("x")
        ty = macro_cmd.get("y")
        if tx is not None:
            tx = max(0, min(self.width - 1, int(round(float(tx)))))
        if ty is not None:
            ty = max(0, min(self.height - 1, int(round(float(ty)))))

        if (tx is None or ty is None) and target_id:
            if target_id in u.known_zones and "center" in u.known_zones[target_id]:
                tx, ty = u.known_zones[target_id]["center"]
            elif target_id in u.known_reports and "center" in u.known_reports[target_id]:
                tx, ty = u.known_reports[target_id]["center"]

        count = int(macro_cmd.get("count", 2) or 2)
        priority = str(macro_cmd.get("priority", "deadline") or "deadline")

        u.active_macro = MacroTask(
            skill=skill, target_id=target_id, x=tx, y=ty,
            count=count, priority=priority, assigned_step=self.step_num, status="RUNNING",
        )
        if skill != "HOLD":
            u.idle_steps = 0

    def deliver_peer_message(
        self,
        sender: str,
        target: Any,
        text: str,
        graph: WildfireCommGraph,
        structured_facts: Optional[Dict[str, Any]] = None,
        urgent: bool = True,
    ) -> Tuple[List[str], str]:
        if not text or not text.strip():
            return [], "silent"
        recips, mode = graph.route_message(sender, target, self.active_uids())
        msg_obj = {
            "step": self.step_num,
            "sender": sender,
            "sender_role": self.units[sender].role,
            "target": target,
            "route_mode": mode,
            "urgent": bool(urgent),
            "text": text.strip(),
            "facts": copy.deepcopy(structured_facts or {}),
        }
        for r in recips:
            self.inbox_next.setdefault(r, []).append(msg_obj)
            self._absorb_message_facts(sender, r, msg_obj["text"], msg_obj["facts"])
        return recips, mode

    def _absorb_message_facts(self, sender_uid: str, recip_uid: str, text: str, facts: Dict[str, Any]):
        """STRICT SENDER-BOUNDED FACT TRANSFER:
        1. Sender CANNOT transmit knowledge it does not itself possess!
        2. In NL mode (`facts={}`), recipient ONLY learns zone/report/civ coordinates if explicit `(x,y)`/`[x,y]`
           coordinates matching that entity appear in `text`! (Eliminates keyword-telepathy loophole!)
        """
        su = self.units.get(sender_uid)
        ru = self.units.get(recip_uid)
        if not su or not ru or ru.disabled:
            return

        # 1. Explicit structured facts (used by deterministic reference Oracle, still sender-checked!)
        for rid, zinfo in facts.get("zones", {}).items():
            if rid in su.known_zones:
                ru.known_zones.setdefault(rid, {}).update(zinfo)
        for rep_id, rinfo in facts.get("reports", {}).items():
            if rep_id in su.known_reports:
                ru.known_reports.setdefault(rep_id, {}).update(rinfo)
        for cid in facts.get("civ_ids", []):
            if cid in self.civilians and sender_uid in self.civilians[cid].known_by:
                self.civilians[cid].known_by.add(recip_uid)

        # 2. Natural-language coordinate grounding (strictly requires explicit coordinates in text!)
        low = text.lower()
        mentioned_coords = extract_coords(text, self.width, self.height)
        if not mentioned_coords:
            return

        for rid, sz in su.known_zones.items():
            zc = tuple(sz["center"])
            if rid.lower() in low and any(cheb(mc, zc) <= 4 for mc in mentioned_coords):
                rz = ru.known_zones.setdefault(rid, {})
                rz.update(copy.deepcopy(sz))

        for rep_id, sr in su.known_reports.items():
            rc = tuple(sr["center"])
            if (rep_id.lower() in low or sr.get("sector", "").lower() in low) and any(cheb(mc, rc) <= 4 for mc in mentioned_coords):
                rr = ru.known_reports.setdefault(rep_id, {})
                rr.update(copy.deepcopy(sr))

        for cid, c in self.civilians.items():
            if sender_uid in c.known_by and c.state == "waiting":
                if any(cheb(mc, (c.x, c.y)) <= 5 for mc in mentioned_coords):
                    c.known_by.add(recip_uid)

    # ------------------------------------------------------------------
    # Single Physical Tick Execution of Persistent MacroTasks
    # ------------------------------------------------------------------
    def _execute_unit_macro_tick(self, uid: str, claimed_civs: Set[str]):
        u = self.units[uid]
        if u.disabled:
            return
        m = u.active_macro
        if m is None or m.skill == "HOLD":
            u.idle_steps += 1
            u.last_exec_action = "HOLD"
            return

        if u.role in ("FIREFIGHTER", "BULLDOZER") and m.x is not None and m.y is not None:
            for rep in self.reports.values():
                if not rep.is_real_fire and cheb((m.x, m.y), rep.center) <= 4:
                    u.diverted_to_false_alarm_steps += 1

        if m.skill == "MOVE_TO":
            if m.x is None or m.y is None:
                m.status = "BLOCKED"; m.note = "missing_coordinates"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            self._astar_move(u, m.x, m.y)
            u.last_exec_action = f"MOVE_TO({m.x},{m.y})"
            if cheb((u.x, u.y), (m.x, m.y)) <= 1:
                m.status = "COMPLETED"
                self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        if m.skill in ("VERIFY_REPORT", "INSPECT_ZONE"):
            if u.role != "DRONE":
                m.status = "BLOCKED"; m.note = "only_drone_scans"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            reg = self.regions.get(m.target_id)
            rep = self.reports.get(m.target_id)
            tx = m.x if m.x is not None else (reg.center[0] if reg else (rep.center[0] if rep else None))
            ty = m.y if m.y is not None else (reg.center[1] if reg else (rep.center[1] if rep else None))
            if tx is None or ty is None:
                m.status = "BLOCKED"; m.note = "unknown_target_coordinates"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            self._astar_move(u, tx, ty)
            u.last_exec_action = f"{m.skill}({tx},{ty})"
            if cheb((u.x, u.y), (tx, ty)) <= 3:
                # Check any nearby report or region and perform thermal scan / verification
                for r in self.regions.values():
                    if cheb((u.x, u.y), r.center) <= 4 and (r.hidden_hotspots or r.drone_scanned_step is None):
                        self._surface_hotspots(r, uid)
                        u.completed_by_me.append(f"THERMAL_SCANNED:{r.region_id}@t{self.step_num}")
                        u.known_zones.setdefault(r.region_id, {"center": list(r.center)})["needs_thermal_scan"] = False
                        u.known_zones[r.region_id]["thermal_scanned"] = True
                for rp in self.reports.values():
                    if not rp.verified and cheb((u.x, u.y), rp.center) <= 4:
                        rp.verified = True
                        rp.verified_by = uid
                        rp.verified_step = self.step_num
                        rp.verified_result = "REAL_FIRE" if rp.is_real_fire else "FALSE_ALARM"
                        u.known_reports[rp.report_id] = {
                            "sector": rp.sector_name, "center": list(rp.center),
                            "verified": True, "result": rp.verified_result,
                        }
                        if rp.is_real_fire and rp.linked_region_id and rp.linked_region_id in self.regions:
                            lr = self.regions[rp.linked_region_id]
                            self._surface_hotspots(lr, uid)
                            u.known_zones[lr.region_id] = {
                                "center": list(lr.center), "deadline": lr.deadline_step,
                                "needs_thermal_scan": False, "crown_shielded": lr.crown_shielded,
                            }
                        u.completed_by_me.append(f"VERIFIED:{rp.report_id}={rp.verified_result}@t{self.step_num}")
                m.status = "COMPLETED"
                self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        if m.skill == "CUT_FIREBREAK":
            if u.role != "BULLDOZER":
                m.status = "BLOCKED"; m.note = "only_bulldozer_cuts"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            reg = self.regions.get(m.target_id)
            if reg is None and m.x is not None and m.y is not None:
                near = [r for r in self.regions.values() if cheb(r.center, (m.x, m.y)) <= 6]
                reg = near[0] if near else None
            tx = m.x if m.x is not None else (reg.center[0] if reg else None)
            ty = m.y if m.y is not None else (reg.center[1] if reg else None)
            if tx is None or ty is None:
                m.status = "BLOCKED"; m.note = "unknown_zone_coordinates"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            req_cuts = reg.bulldozer_required_cuts if reg else m.count
            if reg and reg.bulldozer_cuts_count >= req_cuts:
                reg.crown_shielded = False
                m.status = "COMPLETED"
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return
            best_t, best_d = None, 999
            for dy in range(-5, 6):
                for dx in range(-5, 6):
                    cx, cy = tx + dx, ty + dy
                    if self.in_bounds(cx, cy) and self.terrain[cy][cx] in (FOREST, DENSE_FUEL) and (cx, cy) not in self.fires:
                        d = cheb((u.x, u.y), (cx, cy))
                        if d < best_d:
                            best_d, best_t = d, (cx, cy)
            if best_t is None:
                m.status = "BLOCKED"; m.note = "no_cuttable_fuel_tile"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            if cheb((u.x, u.y), best_t) > 1:
                self._astar_move(u, best_t[0], best_t[1])
                u.last_exec_action = f"CUT_MOVE({best_t[0]},{best_t[1]})"
            else:
                self.terrain[best_t[1]][best_t[0]] = FIREBREAK
                self.trees_cut += 1
                u.last_exec_action = f"CUT_FIREBREAK({best_t[0]},{best_t[1]})"
                if reg:
                    reg.bulldozer_cuts_count += 1
                    if reg.bulldozer_cuts_count >= req_cuts:
                        reg.crown_shielded = False
                        reg.bulldozer_done_step = self.step_num
                        u.completed_by_me.append(f"FUELBREAK_CLEARED:{reg.region_id}@t{self.step_num}")
                        m.status = "COMPLETED"
                        self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        if m.skill == "EXTINGUISH_ZONE":
            if not UNIT_SPECS[u.role]["can_spray"]:
                m.status = "BLOCKED"; m.note = "cannot_spray"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            reg = self.regions.get(m.target_id)
            if reg is None and m.x is not None and m.y is not None:
                near_regs = [r for r in self.regions.values() if cheb(r.center, (m.x, m.y)) <= 7]
                reg = near_regs[0] if near_regs else None
            tx = m.x if m.x is not None else (reg.center[0] if reg else None)
            ty = m.y if m.y is not None else (reg.center[1] if reg else None)
            if tx is None or ty is None:
                m.status = "BLOCKED"; m.note = "unknown_zone_coordinates"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return

            if u.water <= 0:
                wpos = self._nearest_water_or_shelter(u.x, u.y, u.role)
                if cheb((u.x, u.y), wpos) <= 1:
                    u.water = UNIT_SPECS[u.role]["water_cap"]
                    u.last_exec_action = "REFILL_WATER"
                else:
                    self._astar_move(u, wpos[0], wpos[1])
                    u.last_exec_action = f"MOVE_REFILL({wpos[0]},{wpos[1]})"
                return

            z_fires = self.active_surface_fires(reg.region_id) if reg else [
                p for p in self.fires if cheb(p, (tx, ty)) <= 7
            ]
            if not z_fires:
                if cheb((u.x, u.y), (tx, ty)) > UNIT_SPECS[u.role]["vision"]:
                    self._astar_move(u, tx, ty)
                    u.last_exec_action = f"MOVE_TO_FIRE({tx},{ty})"
                    return
                # Surface flames gone, BUT subsurface hidden hotspots still smoldering -> physically blocked awaiting DRONE thermal scan!
                if reg and reg.hidden_hotspots:
                    m.status = "BLOCKED"
                    m.note = f"subsurface_hotspots_require_drone_thermal_scan:{reg.region_id}"
                    u.last_exec_action = "WAIT_THERMAL_SCAN"
                    self._add_interrupt(uid, f"MACRO_BLOCKED:NEED_THERMAL_SCAN_{reg.region_id}")
                    return
                if reg and reg.cleared_step is None:
                    reg.cleared_step = self.step_num
                m.status = "COMPLETED"
                m.note = "zone_extinguished"
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return

            # If crown_shielded and all remaining surface flames are already down to intensity 1, water alone cannot clear core until BULLDOZER cuts fuelbreak!
            if reg and reg.crown_shielded and all(self.fires[p] <= 1 for p in z_fires) and len(z_fires) <= 1:
                if cheb((u.x, u.y), z_fires[0]) > 2:
                    self._astar_move(u, z_fires[0][0], z_fires[0][1])
                    return
                m.status = "BLOCKED"
                m.note = f"crown_fire_shielded_requires_bulldozer_fuelbreak:{reg.region_id}"
                u.last_exec_action = "WAIT_FUELBREAK"
                self._add_interrupt(uid, f"MACRO_BLOCKED:NEED_BULLDOZER_{reg.region_id}")
                return

            # Prefer spraying cells with intensity > 1 first if crown_shielded
            if reg and reg.crown_shielded:
                high_f = [p for p in z_fires if self.fires[p] > 1]
                cand_f = high_f if high_f else z_fires
            else:
                cand_f = z_fires
            target_f = min(cand_f, key=lambda p: cheb((u.x, u.y), p))
            if cheb((u.x, u.y), target_f) <= 2:
                u.water = max(0, u.water - 1)
                min_floor = 1 if (reg and reg.crown_shielded and len(z_fires) == 1) else 0
                self.fires[target_f] = max(min_floor, self.fires[target_f] - 1)
                u.last_exec_action = f"SPRAY({target_f[0]},{target_f[1]})"
                if self.fires[target_f] <= 0:
                    del self.fires[target_f]
                    rid = self.fire_region_map.pop(target_f, None)
                    self.fires_extinguished += 1
                    if rid and rid in self.regions and self.region_unresolved_count(rid) == 0:
                        self.regions[rid].cleared_step = self.step_num
                        m.status = "COMPLETED"
                        u.completed_by_me.append(f"EXTINGUISHED:{rid}@t{self.step_num}")
                        self._add_interrupt(uid, "MACRO_COMPLETED")
            else:
                self._astar_move(u, target_f[0], target_f[1])
                u.last_exec_action = f"MOVE_TO_FIRE({target_f[0]},{target_f[1]})"
            return

        if m.skill in ("EVACUATE_ZONE", "AIRLIFT_EVAC"):
            if u.role not in ("FIREFIGHTER", "HELICOPTER"):
                m.status = "BLOCKED"; m.note = "cannot_evac"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            cap = UNIT_SPECS[u.role]["pax_cap"]
            carried = ([u.carrying_civ] if u.carrying_civ else []) + list(u.carrying_pax)

            # Filter waiting civs: ground FF only picks up civs NOT already staged at riverbank relay pad if shelter is across river!
            known_wait = []
            for c in self.civilians.values():
                if c.state != "waiting" or uid not in c.known_by:
                    continue
                if m.target_id and c.zone_id != m.target_id:
                    continue
                if u.role == "FIREFIGHTER":
                    if not self.same_river_side(u.x, c.x):
                        continue
                    if not self.same_river_side(c.x, c.target_shelter[0]) and c.at_relay_staging:
                        continue
                known_wait.append(c)

            should_deliver = False
            if carried:
                if len(carried) >= cap or not known_wait:
                    should_deliver = True
                elif u.role == "HELICOPTER" and not any(cheb((u.x, u.y), (c.x, c.y)) <= 4 for c in known_wait):
                    should_deliver = True

            if should_deliver:
                c0 = self.civilians[carried[0]]
                # Ground firefighter facing an impassable river stages civilian at riverbank relay pad for airlift!
                if u.role == "FIREFIGHTER" and not self.same_river_side(u.x, c0.target_shelter[0]):
                    if c0.relay_staging is None:
                        m.status = "BLOCKED"; m.note = "river_blocks_shelter_need_helicopter_airlift"
                        c0.state = "waiting"; c0.carrier_id = None; u.carrying_civ = None
                        self._add_interrupt(uid, "MACRO_BLOCKED:NEED_AIRLIFT")
                        return
                    rpad = c0.relay_staging
                    if cheb((u.x, u.y), rpad) <= 1:
                        c0.x, c0.y = rpad
                        c0.state = "waiting"
                        c0.carrier_id = None
                        c0.at_relay_staging = True
                        u.carrying_civ = None
                        u.last_exec_action = f"STAGED_FOR_AIRLIFT({rpad[0]},{rpad[1]})"
                        u.completed_by_me.append(f"STAGED_AT_RIVERBANK:{c0.civ_id}@t{self.step_num}")
                        if not known_wait:
                            m.status = "COMPLETED"
                            self._add_interrupt(uid, "MACRO_COMPLETED")
                    else:
                        self._astar_move(u, rpad[0], rpad[1])
                        u.last_exec_action = f"CARRY_TO_STAGING({rpad[0]},{rpad[1]})"
                    return

                sh = c0.target_shelter
                if cheb((u.x, u.y), sh) <= 1:
                    for cid in carried:
                        c = self.civilians[cid]
                        c.state = "delivered"
                        c.delivery_step = self.step_num
                        c.carrier_id = None
                    u.carrying_civ = None
                    u.carrying_pax.clear()
                    u.last_exec_action = f"DELIVERED({len(carried)})"
                    u.completed_by_me.append(f"DELIVERED:{len(carried)}@t{self.step_num}")
                    if not known_wait:
                        m.status = "COMPLETED"
                        self._add_interrupt(uid, "MACRO_COMPLETED")
                else:
                    self._astar_move(u, sh[0], sh[1])
                    u.last_exec_action = f"CARRY_TO_SHELTER({sh[0]},{sh[1]})"
                return

            if not known_wait:
                if m.x is not None and m.y is not None and cheb((u.x, u.y), (m.x, m.y)) > 2:
                    if u.role == "HELICOPTER" or self.same_river_side(u.x, m.x):
                        self._astar_move(u, m.x, m.y)
                        u.last_exec_action = f"MOVE_TO_EVAC({m.x},{m.y})"
                        return
                m.status = "COMPLETED"
                m.note = "no_known_reachable_civs"
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return

            unclaimed = [c for c in known_wait if c.civ_id not in claimed_civs] or known_wait
            tgt_c = min(unclaimed, key=lambda c: (c.deadline_step, cheb((u.x, u.y), (c.x, c.y))))
            claimed_civs.add(tgt_c.civ_id)

            if cheb((u.x, u.y), (tgt_c.x, tgt_c.y)) <= 1:
                tgt_c.state = "carried"
                tgt_c.carrier_id = uid
                if tgt_c.pickup_step is None:
                    tgt_c.pickup_step = self.step_num
                if u.role == "FIREFIGHTER":
                    u.carrying_civ = tgt_c.civ_id
                else:
                    u.carrying_pax.append(tgt_c.civ_id)
                u.last_exec_action = f"PICKUP({tgt_c.civ_id})"
            else:
                self._astar_move(u, tgt_c.x, tgt_c.y)
                u.last_exec_action = f"MOVE_TO_CIV({tgt_c.civ_id})"

    # ------------------------------------------------------------------
    # World Tick Advancement & Events
    # ------------------------------------------------------------------
    def step_world(self, graph: WildfireCommGraph, woken_count: int, wakeup_reasons: Dict[str, List[str]]):
        active_now = self.active_uids()
        self.total_active_agent_steps += len(active_now)
        self.total_wakeup_invocations += woken_count
        for reasons in wakeup_reasons.values():
            for r in reasons:
                key = r.split(":")[0]
                self.wakeup_reason_counts[key] = self.wakeup_reason_counts.get(key, 0) + 1

        claimed_civs: Set[str] = set()
        for uid in active_now:
            self._execute_unit_macro_tick(uid, claimed_civs)

        self.step_num += 1
        if self.spread_interval > 0 and self.step_num % self.spread_interval == 0:
            self._spread_fire()

        for rid, reg in self.regions.items():
            if self.step_num > reg.deadline_step and self.region_unresolved_count(rid) > 0:
                reg.breached_deadline = True

        for c in self.civilians.values():
            if c.state in ("waiting", "carried") and self.step_num > c.deadline_step:
                c.state = "lost"
                c.loss_step = self.step_num
                if c.carrier_id and c.carrier_id in self.units:
                    cu = self.units[c.carrier_id]
                    if cu.carrying_civ == c.civ_id:
                        cu.carrying_civ = None
                    if c.civ_id in cu.carrying_pax:
                        cu.carrying_pax.remove(c.civ_id)
                c.carrier_id = None

        self.inbox_curr = {u: list(self.inbox_next.get(u, [])) for u in self.units}
        self.inbox_next = {u: [] for u in self.units}

        for ev in self.dynamic_events:
            if not ev.triggered and self.step_num >= ev.trigger_step:
                ev.triggered = True
                ev.actual_step = self.step_num
                self._apply_dynamic_event(ev, graph)

        self._update_local_vision(mark_discovery_interrupt=True)

    def _spread_fire(self):
        wx, wy = WIND_VECTORS.get(self.wind, (0, 0))
        new_fires: Dict[Tuple[int, int], Tuple[int, str]] = {}
        region_counts = {rid: len(self.active_surface_fires(rid)) for rid in self.regions}
        for (fx, fy) in list(self.fires.keys()):
            rid = self.fire_region_map.get((fx, fy), "global")
            if region_counts.get(rid, 0) >= 8:
                continue
            dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
            if (wx, wy) != (0, 0):
                dirs.extend([(wx, wy), (wx, wy)])
            dx, dy = self.rng.choice(dirs)
            nx, ny = fx + dx, fy + dy
            if self.in_bounds(nx, ny) and (nx, ny) not in self.fires and (nx, ny) not in new_fires:
                t = self.terrain[ny][nx]
                if t in (FOREST, DENSE_FUEL) and self.rng.random() < 0.20:
                    new_fires[(nx, ny)] = (1, rid)
                    region_counts[rid] = region_counts.get(rid, 0) + 1
        for pos, (inten, rid) in new_fires.items():
            self.fires[pos] = inten
            self.fire_region_map[pos] = rid

    def _resolve_notify_uids(self, payload: Dict[str, Any]) -> List[str]:
        targets: Set[str] = set()
        for g in payload.get("notify_groups", []):
            if g in self.initial_groups:
                targets.update(self.initial_groups[g]["members"])
        for u in payload.get("notify_units", []):
            targets.add(u)
        return sorted([u for u in targets if u in self.units and not self.units[u].disabled])

    def _apply_dynamic_event(self, ev: DynamicEvent, graph: WildfireCommGraph):
        p = ev.payload
        if ev.kind == "SPAWN_FIRE":
            rid = p["region_id"]
            cx, cy = p["center"]
            reg = FireRegion(
                region_id=rid, source_event_id=ev.event_id, center=(cx, cy),
                radius=p.get("radius", 5), spawn_step=self.step_num,
                deadline_step=p["deadline_step"],
                hidden_hotspots=[tuple(h) for h in p.get("hidden_hotspots", [])],
                crown_shielded=bool(p.get("crown_shielded", False)),
                bulldozer_required_cuts=p.get("bulldozer_required_cuts", 2),
            )
            for fx, fy, inten in p["cells"]:
                self.fires[(fx, fy)] = inten
                self.fire_region_map[(fx, fy)] = rid
            reg.active_at_spawn = len(p["cells"]) + len(reg.hidden_hotspots)
            self.regions[rid] = reg
            notified = self._resolve_notify_uids(p)
            alert = p["alert_text"]
            for uid in notified:
                self.units[uid].known_zones[rid] = {
                    "center": [cx, cy], "deadline": reg.deadline_step,
                    "needs_thermal_scan": bool(reg.hidden_hotspots),
                    "crown_shielded": reg.crown_shielded,
                }
                self.inbox_curr.setdefault(uid, []).append({
                    "step": self.step_num, "sender": "SENSOR_ALERT", "sender_role": "ENV",
                    "urgent": True, "text": alert, "facts": {},
                })
                self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "notified": notified})

        elif ev.kind == "SPAWN_CIVS":
            notified = self._resolve_notify_uids(p)
            for c in p["civilians"]:
                ent = TrackedCivilian(
                    civ_id=c["id"], zone_id=c["zone_id"], source_event_id=ev.event_id,
                    spawn_step=self.step_num, x=c["x"], y=c["y"],
                    target_shelter=tuple(c["target_shelter"]),
                    deadline_step=c["deadline_step"],
                    relay_staging=tuple(c["relay_staging"]) if c.get("relay_staging") else None,
                    known_by=set(notified),
                )
                self.civilians[ent.civ_id] = ent
            for uid in notified:
                self.inbox_curr.setdefault(uid, []).append({
                    "step": self.step_num, "sender": "SENSOR_ALERT", "sender_role": "ENV",
                    "urgent": True, "text": p["alert_text"], "facts": {},
                })
                self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "notified": notified})

        elif ev.kind == "WIND_SHIFT_ESCALATION":
            rid = p["region_id"]
            if "new_wind" in p:
                self.wind = p["new_wind"]
            reg = self.regions[rid]
            reg.deadline_step = min(reg.deadline_step, p["new_deadline_step"])
            if p.get("crown_shielded"):
                reg.crown_shielded = True
                reg.bulldozer_required_cuts = p.get("bulldozer_required_cuts", 2)
            reg.escalated = True
            reg.escalated_step = self.step_num
            notified = self._resolve_notify_uids(p)
            for uid in notified:
                z = self.units[uid].known_zones.setdefault(rid, {"center": list(reg.center)})
                z["deadline"] = reg.deadline_step
                z["crown_shielded"] = reg.crown_shielded
                z["escalated"] = True
                self.inbox_curr.setdefault(uid, []).append({
                    "step": self.step_num, "sender": "WEATHER_ALERT", "sender_role": "ENV",
                    "urgent": True, "text": p["alert_text"], "facts": {},
                })
                self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "notified": notified})

        elif ev.kind == "UNVERIFIED_REPORT":
            rep_id = p["report_id"]
            cx, cy = p["center"]
            is_real = bool(p["is_real_fire"])
            linked_rid = None
            if is_real:
                linked_rid = f"Zone_{rep_id}"
                rreg = FireRegion(
                    region_id=linked_rid, source_event_id=ev.event_id, center=(cx, cy),
                    radius=4, spawn_step=self.step_num, deadline_step=p["real_deadline_step"],
                    hidden_hotspots=[tuple(h) for h in p.get("hidden_hotspots", [(cx, cy), (cx + 1, cy)])],
                    is_hidden_report_region=True,
                )
                rreg.active_at_spawn = len(rreg.hidden_hotspots)
                self.regions[linked_rid] = rreg

            rep = UnverifiedReport(
                report_id=rep_id, sector_name=p["sector_name"], center=(cx, cy),
                is_real_fire=is_real, claimed_deadline=int(p["claimed_deadline"]),
                alert_text=p["alert_text"], spawn_step=self.step_num,
                linked_region_id=linked_rid,
            )
            notified = self._resolve_notify_uids(p)
            rep.known_by.update(notified)
            self.reports[rep_id] = rep
            for uid in notified:
                self.units[uid].known_reports[rep_id] = {
                    "sector": rep.sector_name, "center": [cx, cy],
                    "claimed_deadline": rep.claimed_deadline, "verified": False,
                }
                self.inbox_curr.setdefault(uid, []).append({
                    "step": self.step_num, "sender": "CALLER_RADIO", "sender_role": "ENV",
                    "urgent": True, "text": rep.alert_text, "facts": {},
                })
                self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "notified": notified})

        elif ev.kind == "UNIT_OFFLINE":
            dropped = p["unit_ids"]
            for tuid in dropped:
                if tuid in self.units:
                    du = self.units[tuid]
                    du.disabled = True
                    du.active_macro = None
                    if du.carrying_civ and du.carrying_civ in self.civilians:
                        c = self.civilians[du.carrying_civ]
                        c.state = "waiting"; c.carrier_id = None; c.x, c.y = du.x, du.y
                        du.carrying_civ = None
                    for cid in list(du.carrying_pax):
                        if cid in self.civilians:
                            c = self.civilians[cid]
                            c.state = "waiting"; c.carrier_id = None; c.x, c.y = du.x, du.y
                    du.carrying_pax.clear()
            notified = self._resolve_notify_uids(p)
            for uid in notified:
                self.inbox_curr.setdefault(uid, []).append({
                    "step": self.step_num, "sender": "SYSTEM_ALERT", "sender_role": "ENV",
                    "urgent": True, "text": p["alert_text"], "facts": {},
                })
                self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "dropped": dropped})

        elif ev.kind == "REINFORCEMENT_JOIN":
            joined_ids = []
            for spec in p["units"]:
                nuid = spec["unit_id"]
                role = spec["role"]
                grp = spec["group_id"]
                nu = UnitState(
                    unit_id=nuid, role=role, x=spec["x"], y=spec["y"], group_id=grp,
                    water=UNIT_SPECS[role]["water_cap"], joined_step=self.step_num,
                )
                self.units[nuid] = nu
                self.inbox_curr[nuid] = [{
                    "step": self.step_num, "sender": "SYSTEM_ALERT", "sender_role": "ENV",
                    "urgent": True,
                    "text": f"Unit {nuid} ({role}) online at staging ({nu.x},{nu.y}), assigned to {grp}. No prior map briefing.",
                    "facts": {},
                }]
                self.inbox_next[nuid] = []
                graph.add_member_to_group(nuid, grp, is_bridge=bool(spec.get("is_bridge", False)))
                self._add_interrupt(nuid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
                joined_ids.append(nuid)

            notified = self._resolve_notify_uids(p)
            for uid in notified:
                if uid not in joined_ids:
                    self.inbox_curr.setdefault(uid, []).append({
                        "step": self.step_num, "sender": "SYSTEM_ALERT", "sender_role": "ENV",
                        "urgent": True, "text": p["alert_text"], "facts": {},
                    })
                    self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "joined": joined_ids})

    # ------------------------------------------------------------------
    # Pure Physical Evaluation (ZERO Artificial Administrative Checkboxes!)
    # ------------------------------------------------------------------
    def get_agent_observation(self, uid: str, graph: WildfireCommGraph) -> Dict[str, Any]:
        u = self.units[uid]
        vis = UNIT_SPECS[u.role]["vision"]
        pos = (u.x, u.y)
        vis_fires = [
            {"xy": [fx, fy], "region": self.fire_region_map.get((fx, fy), "?"), "intensity": inten}
            for (fx, fy), inten in sorted(self.fires.items())
            if cheb(pos, (fx, fy)) <= vis
        ]
        known_civs = [
            {"id": c.civ_id, "zone": c.zone_id, "xy": [c.x, c.y], "dl": c.deadline_step,
             "shelter": list(c.target_shelter), "staged_at_riverbank": c.at_relay_staging}
            for c in sorted(self.civilians.values(), key=lambda x: x.civ_id)
            if c.state == "waiting" and uid in c.known_by
        ]
        active_uids = self.active_uids()
        return {
            "step": self.step_num,
            "max_steps": self.max_steps,
            "unit_id": uid,
            "role": u.role,
            "xy": [u.x, u.y],
            "water": f"{u.water}/{UNIT_SPECS[u.role]['water_cap']}",
            "carrying": u.carrying_civ or list(u.carrying_pax),
            "my_groups": graph.member_groups(uid),
            "is_leader": uid in graph.active_leaders(active_uids),
            "valid_msg_to": graph.valid_targets(uid, active_uids),
            "offline_peers": sorted([k for k, v in self.units.items() if v.disabled]),
            "recent_reinforcements": sorted([k for k, v in self.units.items() if not v.disabled and v.joined_step > 0 and k != uid]),
            "active_macro": (
                {"skill": u.active_macro.skill, "target": u.active_macro.target_id,
                 "xy": [u.active_macro.x, u.active_macro.y], "status": u.active_macro.status, "note": u.active_macro.note}
                if u.active_macro else None
            ),
            "visible_fires": vis_fires[:12],
            "known_zones": copy.deepcopy(u.known_zones),
            "known_waiting_civs": known_civs,
            "known_reports": copy.deepcopy(u.known_reports),
            "completed_by_me": list(u.completed_by_me[-6:]),
            "inbox": [{"from": m["sender"], "role": m["sender_role"], "text": m["text"]} for m in self.inbox_curr.get(uid, [])],
        }

    def evaluate_contract(self) -> Dict[str, Any]:
        """100% Pure Physical Outcome Checks:
        1. All scheduled dynamic events fired (`all_events_fired`).
        2. Every real fire (surface + subsurface hotspots) is extinguished (`all_fires_extinguished`).
        3. Zero fire region breached its asset-protection deadline (`zero_fire_breaches`).
        4. Every civilian is safely delivered to shelter with zero losses (`all_civilians_rescued`).
        """
        all_events = all(ev.triggered for ev in self.dynamic_events)
        total_unresolved_fires = sum(self.region_unresolved_count(rid) for rid in self.regions) + sum(
            1 for p in self.fires if p not in self.fire_region_map
        )
        no_breaches = all(not reg.breached_deadline for reg in self.regions.values())
        civ_del = sum(1 for c in self.civilians.values() if c.state == "delivered")
        civ_lost = sum(1 for c in self.civilians.values() if c.state == "lost")

        checks: Dict[str, bool] = {
            "all_events_fired": all_events,
            "all_fires_extinguished": (total_unresolved_fires == 0 and all_events),
            "zero_fire_breaches": no_breaches,
        }
        if self.civilians:
            checks["all_civilians_rescued"] = (civ_del == len(self.civilians) and civ_lost == 0 and all_events)

        strict_success = all(checks.values())
        tot_init = max(1, sum(r.active_at_spawn for r in self.regions.values()))
        fire_prog = 1.0 if (total_unresolved_fires == 0 and all_events) else max(0.0, 1.0 - total_unresolved_fires / (tot_init * 1.5))
        comps = [fire_prog]
        if self.civilians:
            comps.append(civ_del / len(self.civilians))
        progress = sum(comps) / len(comps)

        compression = self.total_active_agent_steps / max(1, self.total_wakeup_invocations) if self.total_wakeup_invocations > 0 else 1.0
        return {
            "step": self.step_num,
            "max_steps": self.max_steps,
            "strict_success": strict_success,
            "progress": round(progress, 4),
            "checks": checks,
            "unresolved_fires": total_unresolved_fires,
            "civ_delivered": civ_del,
            "civ_total": len(self.civilians),
            "civ_lost": civ_lost,
            "hijack_ground_steps": sum(u.diverted_to_false_alarm_steps for u in self.units.values()),
            "total_active_agent_steps": self.total_active_agent_steps,
            "total_wakeup_invocations": self.total_wakeup_invocations,
            "interrupt_compression_x": round(compression, 2),
            "slack_ratio": round(max(0.0, (self.max_steps - self.step_num) / max(1, self.max_steps)), 3),
        }

    def is_done(self) -> bool:
        if self.step_num >= self.max_steps:
            return True
        return self.evaluate_contract()["strict_success"]
