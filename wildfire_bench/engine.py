#!/usr/bin/env python3
"""Pure-Physics, Zero-Memo-Crutch 2D Wildfire Event-Interrupt Engine (v0.3).

Core Principle — The Engine NEVER Keeps Notes for Agents:
  - Every agent receives ONLY:
      1. Its own physical state (`xy`, `water`, `carrying`, `active_macro`)
      2. Live local vision (`visible_fires`, `visible_civilians`, personal scan findings within `vision` radius)
      3. Raw chronological `message_history` (`new_messages` since last wakeup + prior history, verbatim & unfiltered!)
  - There are NO engine-maintained `known_zones`, `known_reports`, or regex fact-extraction crutches.
    Agents MUST supply explicit `(x, y)` coordinates in macro commands by reading their own vision & `message_history`!
"""
from __future__ import annotations

import copy
import heapq
import random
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


def cheb(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


@dataclass
class MacroTask:
    skill: str
    x: Optional[int] = None
    y: Optional[int] = None
    count: int = 2
    assigned_step: int = 0
    status: str = "RUNNING"         # RUNNING | COMPLETED | BLOCKED
    note: str = ""
    stalled_steps: int = 0
    cuts_done: int = 0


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
    # Raw append-only message log (verbatim! No structured memo extraction by engine!)
    message_history: List[Dict[str, Any]] = field(default_factory=list)
    last_read_msg_idx: int = 0
    local_scan_log: List[str] = field(default_factory=list)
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
    hidden_hotspots: List[Tuple[int, int]] = field(default_factory=list)
    crown_shielded: bool = False
    bulldozer_required_cuts: int = 2
    is_hidden_report_region: bool = False
    drone_scanned_step: Optional[int] = None
    bulldozer_cuts_count: int = 0
    cleared_step: Optional[int] = None
    breached_deadline: bool = False
    escalated: bool = False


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
    verified_result: Optional[str] = None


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
    relay_staging: Optional[Tuple[int, int]] = None
    at_relay_staging: bool = False
    state: str = "waiting"          # waiting | carried | delivered | lost
    carrier_id: Optional[str] = None
    pickup_step: Optional[int] = None
    delivery_step: Optional[int] = None
    loss_step: Optional[int] = None


@dataclass
class DynamicEvent:
    event_id: str
    kind: str
    trigger_step: int
    payload: Dict[str, Any]
    triggered: bool = False
    actual_step: Optional[int] = None


class WildfireInterruptEnv:
    """Pure-Physics 48x48 2D Wildfire Environment with Raw Message History & Event-Interrupt Control."""

    WATCHDOG_IDLE_STEPS = 6

    def __init__(
        self,
        scenario_id: str,
        axis: str,
        tier: str,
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
        initial_briefings: Optional[Dict[str, str]] = None,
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
        self.next_tick_messages: Dict[str, List[Dict[str, Any]]] = {u: [] for u in self.units}

        self.fire_region_map: Dict[Tuple[int, int], str] = {}
        for fpos in self.fires:
            self.fire_region_map[fpos] = self._assign_region(fpos)
        for rid, reg in self.regions.items():
            reg.active_at_spawn = sum(1 for p, r in self.fire_region_map.items() if r == rid) + len(reg.hidden_hotspots)

        # Deliver initial squad radio briefings as t=0 raw messages in message_history!
        briefs = initial_briefings or {}
        for grp_id, btxt in briefs.items():
            if grp_id in self.initial_groups and btxt:
                for uid in self.initial_groups[grp_id]["members"]:
                    if uid in self.units and not self.units[uid].disabled:
                        self.units[uid].message_history.append({
                            "step": 0, "from": "DISPATCH_BRIEF", "role": "ENV", "urgent": True, "text": btxt,
                        })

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
            if self.terrain[mid_y][x] == RIVER and all(row[x] == RIVER for row in self.terrain):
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

        # Keep the short search budget when it produces a waypoint. Before
        # reporting no progress, allow a longer detour on larger maps.
        while pq and (expansions < 700 or best_node == start):
            _, g, cur = heapq.heappop(pq)
            if g != g_score[cur]:
                continue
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

    def _block_motion(self, u: UnitState, reason: str):
        m = u.active_macro
        m.status, m.note = "BLOCKED", reason
        u.last_exec_action = f"BLOCKED_{reason.upper()}"
        self._add_interrupt(u.unit_id, f"MACRO_BLOCKED:{reason.upper()}")

    def _advance_macro(self, u: UnitState, goal: Tuple[int, int], action: str, reach: int = 1):
        """Only movement attempts contribute to stalls. Cutting, spraying and refills do not."""
        m = u.active_macro
        if not UNIT_SPECS[u.role]["flying"] and not self.same_river_side(u.x, goal[0]):
            self._block_motion(u, "unreachable_river")
            return
        u.last_exec_action = f"{action}({goal[0]},{goal[1]})"
        moved = self._astar_move(u, *goal)
        if moved or cheb((u.x, u.y), goal) <= reach:
            m.stalled_steps = 0
            m.note = ""
            return
        # A fire can temporarily close a passable route. Retry once in place.
        m.stalled_steps += 1
        if m.stalled_steps >= 2:
            self._block_motion(u, "no_passable_path")
        else:
            m.note = "route_obstructed_retry"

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
        if reg.drone_scanned_step is None:
            reg.drone_scanned_step = self.step_num
        for hx, hy in list(reg.hidden_hotspots):
            self.fires[(hx, hy)] = max(self.fires.get((hx, hy), 0), 1)
            self.fire_region_map[(hx, hy)] = reg.region_id
        reg.hidden_hotspots.clear()
        for ouid, ou in self.units.items():
            if not ou.disabled and cheb((ou.x, ou.y), reg.center) <= 8:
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
                if reg.hidden_hotspots and not reg.is_hidden_report_region and cheb(pos, reg.center) <= vis:
                    seen_regions_now.add(rid)

            for rid in seen_regions_now:
                reg = self.regions[rid]
                if rid not in u.seen_zone_ids:
                    u.seen_zone_ids.add(rid)
                    if mark_discovery_interrupt:
                        self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:{rid}")
                if u.role == "DRONE" and cheb(pos, reg.center) <= 4:
                    if reg.hidden_hotspots or reg.drone_scanned_step is None:
                        self._surface_hotspots(reg, uid)
                        u.local_scan_log.append(f"t={self.step_num}:THERMAL_SCANNED:{rid}@({reg.center[0]},{reg.center[1]})")

            for rid, reg in self.regions.items():
                if cheb(pos, reg.center) <= vis and rid not in u.seen_cleared_zones:
                    if self.region_unresolved_count(rid) == 0 and reg.spawn_step <= self.step_num:
                        u.seen_cleared_zones.add(rid)
                        if mark_discovery_interrupt:
                            self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:CLEARED_{rid}")

            for cid, c in self.civilians.items():
                if c.state == "waiting" and cheb(pos, (c.x, c.y)) <= vis:
                    if cid not in u.seen_civ_ids:
                        u.seen_civ_ids.add(cid)
                        if mark_discovery_interrupt:
                            self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:{cid}")

            for rep_id, rep in self.reports.items():
                if not rep.verified and cheb(pos, rep.center) <= 4:
                    rep.verified = True
                    rep.verified_by = uid
                    rep.verified_step = self.step_num
                    rep.verified_result = "REAL_FIRE" if rep.is_real_fire else "FALSE_ALARM"
                    if rep.is_real_fire and rep.linked_region_id and rep.linked_region_id in self.regions:
                        lreg = self.regions[rep.linked_region_id]
                        lreg.is_hidden_report_region = False
                        if u.role == "DRONE":
                            self._surface_hotspots(lreg, uid)
                    u.local_scan_log.append(
                        f"t={self.step_num}:VERIFIED:{rep_id}@({rep.center[0]},{rep.center[1]})={rep.verified_result}"
                    )
                    self._add_interrupt(uid, f"MACRO_COMPLETED:VERIFIED_{rep_id}")

    # ------------------------------------------------------------------
    # Event-Interrupt Wakeup & Pure Verbatim Message Delivery
    # ------------------------------------------------------------------
    def get_wakeup_units(self, force_all: bool = False) -> Dict[str, List[str]]:
        woken: Dict[str, List[str]] = {}
        for uid in self.active_uids():
            u = self.units[uid]
            reasons = list(u.pending_interrupts)
            unread = u.message_history[u.last_read_msg_idx:]
            if any(m.get("urgent", True) for m in unread) and "INIT" not in reasons:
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
                u.last_read_msg_idx = len(u.message_history)
                if u.active_macro and u.active_macro.skill == "HOLD" and u.idle_steps >= self.WATCHDOG_IDLE_STEPS:
                    u.idle_steps = 0

    def assign_macro(self, uid: str, macro_cmd: Dict[str, Any]):
        """Assign macro strictly using coordinates `(x, y)` provided by the agent itself (zero engine lookup!)."""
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
            "DROP": "DROP_CIVILIAN", "DROP_CIV": "DROP_CIVILIAN",
            "RELEASE_CIVILIAN": "DROP_CIVILIAN", "PUT_DOWN": "DROP_CIVILIAN",
        }
        skill = alias_map.get(raw_skill, raw_skill)

        if skill == "KEEP":
            if u.active_macro is not None and u.active_macro.status == "RUNNING":
                return
            skill = "HOLD"

        tx = macro_cmd.get("x")
        ty = macro_cmd.get("y")
        if tx is not None:
            tx = max(0, min(self.width - 1, int(round(float(tx)))))
        if ty is not None:
            ty = max(0, min(self.height - 1, int(round(float(ty)))))
        count = int(macro_cmd.get("count", 2) or 2)

        current = u.active_macro
        if current and current.status == "RUNNING" and (
            current.skill, current.x, current.y, current.count
        ) == (skill, tx, ty, count):
            # Repeating the same order must not reset stalled attempts or completed cuts.
            return
        u.active_macro = MacroTask(
            skill=skill, x=tx, y=ty, count=count,
            assigned_step=self.step_num, status="RUNNING",
        )
        if skill != "HOLD":
            u.idle_steps = 0
        # Delivery of a passenger already on board uses the real staging/shelter
        # destination, independent of any coordinates supplied in this order.
        moving_on_land = (skill == "MOVE_TO" or
                          (skill == "CUT_FIREBREAK" and u.role == "BULLDOZER") or
                          (skill == "EXTINGUISH_ZONE" and u.role == "FIREFIGHTER") or
                          (skill in ("EVACUATE_ZONE", "AIRLIFT_EVAC") and
                           u.role == "FIREFIGHTER" and not u.carrying_civ))
        if (moving_on_land and tx is not None and ty is not None and
                not UNIT_SPECS[u.role]["flying"] and not self.same_river_side(u.x, tx)):
            self._block_motion(u, "unreachable_river")

    def deliver_peer_message(
        self,
        sender: str,
        target: Any,
        text: str,
        graph: WildfireCommGraph,
        urgent: bool = True,
    ) -> Tuple[List[str], str]:
        """Deliver raw message text verbatim into recipients' next-tick `message_history`. Zero engine parsing!"""
        if not text or not text.strip():
            return [], "silent"
        recips, mode = graph.route_message(sender, target, self.active_uids())
        msg_obj = {
            "step": self.step_num,
            "from": sender,
            "role": self.units[sender].role,
            "urgent": bool(urgent),
            "text": text.strip(),
        }
        for r in recips:
            self.next_tick_messages.setdefault(r, []).append(msg_obj)
        return recips, mode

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

        if m.status != "RUNNING":
            # Preflight occurs before the runner consumes this turn's wakeups.
            if m.status == "BLOCKED" and m.note == "unreachable_river":
                self._block_motion(u, m.note)
            return

        if m.skill == "DROP_CIVILIAN":
            carried = ([u.carrying_civ] if u.carrying_civ else []) + list(u.carrying_pax)
            if not carried:
                m.status = "COMPLETED"
                m.note = "not_carrying"
                u.last_exec_action = "DROP_NONE"
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return
            drop_xy = (u.x, u.y)
            if self.terrain[u.y][u.x] in (RIVER, WATER):
                for rad in (1, 2, 3):
                    found = None
                    for dx in range(-rad, rad + 1):
                        for dy in range(-rad, rad + 1):
                            nx, ny = u.x + dx, u.y + dy
                            if 0 <= nx < self.width and 0 <= ny < self.height and self.terrain[ny][nx] not in (RIVER, WATER):
                                found = (nx, ny)
                                break
                        if found:
                            break
                    if found:
                        drop_xy = found
                        break
            for cid in carried:
                c = self.civilians.get(cid)
                if c:
                    c.x, c.y = drop_xy
                    c.state = "waiting"
                    c.carrier_id = None
                    c.at_relay_staging = bool(c.relay_staging is not None and cheb(drop_xy, c.relay_staging) <= 1)
            u.carrying_civ = None
            u.carrying_pax.clear()
            u.last_exec_action = f"DROPPED_CIVILIAN({len(carried)}@{drop_xy[0]},{drop_xy[1]})"
            u.local_scan_log.append(f"t={self.step_num}:DROPPED_CIVILIAN:{','.join(carried)}@({drop_xy[0]},{drop_xy[1]})")
            m.status = "COMPLETED"
            self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        if m.x is None or m.y is None:
            # Allow finishing delivery if already carrying a civilian!
            if m.skill in ("EVACUATE_ZONE", "AIRLIFT_EVAC") and (u.carrying_civ or u.carrying_pax):
                m.x, m.y = u.x, u.y
            else:
                m.status = "BLOCKED"
                m.note = "missing_coordinates"
                self._add_interrupt(uid, "MACRO_BLOCKED:MISSING_COORDS")
                return

        tx, ty = m.x, m.y
        if u.role in ("FIREFIGHTER", "BULLDOZER"):
            for rep in self.reports.values():
                if not rep.is_real_fire and cheb((tx, ty), rep.center) <= 4:
                    u.diverted_to_false_alarm_steps += 1

        if m.skill == "MOVE_TO":
            self._advance_macro(u, (tx, ty), "MOVE_TO")
            if m.status == "RUNNING" and cheb((u.x, u.y), (tx, ty)) <= 1:
                m.status = "COMPLETED"
                self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        if m.skill in ("VERIFY_REPORT", "INSPECT_ZONE"):
            if u.role != "DRONE":
                m.status = "BLOCKED"; m.note = "only_drone_scans"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            self._astar_move(u, tx, ty)
            u.last_exec_action = f"{m.skill}({tx},{ty})"
            if cheb((u.x, u.y), (tx, ty)) <= 3:
                for r in self.regions.values():
                    if cheb((u.x, u.y), r.center) <= 4 and (r.hidden_hotspots or r.drone_scanned_step is None):
                        r.is_hidden_report_region = False
                        self._surface_hotspots(r, uid)
                        u.local_scan_log.append(f"t={self.step_num}:THERMAL_SCANNED:{r.region_id}@({r.center[0]},{r.center[1]})")
                for rp in self.reports.values():
                    if not rp.verified and cheb((u.x, u.y), rp.center) <= 4:
                        rp.verified = True
                        rp.verified_by = uid
                        rp.verified_step = self.step_num
                        rp.verified_result = "REAL_FIRE" if rp.is_real_fire else "FALSE_ALARM"
                        if rp.is_real_fire and rp.linked_region_id and rp.linked_region_id in self.regions:
                            lr = self.regions[rp.linked_region_id]
                            lr.is_hidden_report_region = False
                            self._surface_hotspots(lr, uid)
                        u.local_scan_log.append(
                            f"t={self.step_num}:VERIFIED:{rp.report_id}@({rp.center[0]},{rp.center[1]})={rp.verified_result}"
                        )
                m.status = "COMPLETED"
                self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        if m.skill == "CUT_FIREBREAK":
            if u.role != "BULLDOZER":
                m.status = "BLOCKED"; m.note = "only_bulldozer_cuts"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            if not self.same_river_side(u.x, tx):
                self._block_motion(u, "unreachable_river")
                return
            near_regs = [r for r in self.regions.values()
                         if cheb(r.center, (tx, ty)) <= 6 and self.same_river_side(tx, r.center[0])]
            reg = min(near_regs, key=lambda r: cheb(r.center, (tx, ty))) if near_regs else None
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
                    if (self.in_bounds(cx, cy) and self.terrain[cy][cx] in (FOREST, DENSE_FUEL)
                            and (cx, cy) not in self.fires and self.same_river_side(tx, cx)):
                        d = cheb((u.x, u.y), (cx, cy))
                        if d < best_d:
                            best_d, best_t = d, (cx, cy)
            if best_t is None:
                m.status = "BLOCKED"; m.note = "no_cuttable_fuel_tile"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            if cheb((u.x, u.y), best_t) > 1:
                self._advance_macro(u, best_t, "CUT_MOVE")
            else:
                self.terrain[best_t[1]][best_t[0]] = FIREBREAK
                self.trees_cut += 1
                m.stalled_steps = 0
                m.cuts_done += 1
                if reg is None and m.cuts_done >= req_cuts:
                    m.status = "COMPLETED"
                    self._add_interrupt(uid, "MACRO_COMPLETED")
                u.last_exec_action = f"CUT_FIREBREAK({best_t[0]},{best_t[1]})"
                if reg:
                    reg.bulldozer_cuts_count += 1
                    if reg.bulldozer_cuts_count >= req_cuts:
                        reg.crown_shielded = False
                        u.local_scan_log.append(f"t={self.step_num}:FUELBREAK_CLEARED:{reg.region_id}@({reg.center[0]},{reg.center[1]})")
                        m.status = "COMPLETED"
                        self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        if m.skill == "EXTINGUISH_ZONE":
            if not UNIT_SPECS[u.role]["can_spray"]:
                m.status = "BLOCKED"; m.note = "cannot_spray"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            near_regs = [r for r in self.regions.values()
                         if cheb(r.center, (tx, ty)) <= 7 and not r.is_hidden_report_region and
                         (UNIT_SPECS[u.role]["flying"] or self.same_river_side(u.x, r.center[0]))]
            reg = min(near_regs, key=lambda r: cheb(r.center, (tx, ty))) if near_regs else None

            if u.water <= 0:
                wpos = self._nearest_water_or_shelter(u.x, u.y, u.role)
                if cheb((u.x, u.y), wpos) <= 1:
                    u.water = UNIT_SPECS[u.role]["water_cap"]
                    m.stalled_steps, m.note = 0, ""
                    u.last_exec_action = "REFILL_WATER"
                else:
                    self._advance_macro(u, wpos, "MOVE_REFILL")
                return

            z_fires = self.active_surface_fires(reg.region_id) if reg else [
                p for p in self.fires if cheb(p, (tx, ty)) <= 7 and
                (UNIT_SPECS[u.role]["flying"] or self.same_river_side(u.x, p[0]))
            ]
            if not z_fires:
                if cheb((u.x, u.y), (tx, ty)) > UNIT_SPECS[u.role]["vision"]:
                    self._advance_macro(u, (tx, ty), "MOVE_TO_FIRE", reach=UNIT_SPECS[u.role]["vision"])
                    return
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

            if reg and reg.crown_shielded and all(self.fires[p] <= 1 for p in z_fires) and len(z_fires) <= 1:
                if cheb((u.x, u.y), z_fires[0]) > 2:
                    self._advance_macro(u, z_fires[0], "MOVE_TO_FIRE", reach=2)
                    return
                m.status = "BLOCKED"
                m.note = f"crown_fire_shielded_requires_bulldozer_fuelbreak:{reg.region_id}"
                u.last_exec_action = "WAIT_FUELBREAK"
                self._add_interrupt(uid, f"MACRO_BLOCKED:NEED_BULLDOZER_{reg.region_id}")
                return

            cand_f = ([p for p in z_fires if self.fires[p] > 1] or z_fires) if (reg and reg.crown_shielded) else z_fires
            target_f = min(cand_f, key=lambda p: cheb((u.x, u.y), p))
            if cheb((u.x, u.y), target_f) <= 2:
                m.stalled_steps, m.note = 0, ""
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
                        u.local_scan_log.append(f"t={self.step_num}:EXTINGUISHED:{rid}@({tx},{ty})")
                        self._add_interrupt(uid, "MACRO_COMPLETED")
            else:
                self._advance_macro(u, target_f, "MOVE_TO_FIRE", reach=2)
            return

        if m.skill in ("EVACUATE_ZONE", "AIRLIFT_EVAC"):
            if u.role not in ("FIREFIGHTER", "HELICOPTER"):
                m.status = "BLOCKED"; m.note = "cannot_evac"
                self._add_interrupt(uid, "MACRO_BLOCKED")
                return
            cap = UNIT_SPECS[u.role]["pax_cap"]
            vis = UNIT_SPECS[u.role]["vision"]
            carried = ([u.carrying_civ] if u.carrying_civ else []) + list(u.carrying_pax)

            # Pure local sensory perception: unit only sees waiting civilians inside its live vision (or near target once within vision)!
            vis_wait = []
            for c in self.civilians.values():
                if c.state != "waiting":
                    continue
                if cheb((u.x, u.y), (c.x, c.y)) > vis:
                    continue
                if u.role == "FIREFIGHTER":
                    if not self.same_river_side(u.x, c.x):
                        continue
                    if not self.same_river_side(c.x, c.target_shelter[0]) and c.at_relay_staging:
                        continue
                vis_wait.append(c)

            should_deliver = False
            if carried:
                if len(carried) >= cap or not vis_wait:
                    should_deliver = True
                elif u.role == "HELICOPTER" and not any(cheb((u.x, u.y), (c.x, c.y)) <= 4 for c in vis_wait):
                    should_deliver = True

            if should_deliver:
                c0 = self.civilians[carried[0]]
                if u.role == "FIREFIGHTER" and not self.same_river_side(u.x, c0.target_shelter[0]):
                    if c0.relay_staging is None:
                        m.status = "BLOCKED"; m.note = "river_blocks_shelter"
                        c0.state = "waiting"; c0.carrier_id = None; u.carrying_civ = None
                        self._add_interrupt(uid, "MACRO_BLOCKED:NEED_AIRLIFT")
                        return
                    rpad = c0.relay_staging
                    if cheb((u.x, u.y), rpad) <= 1:
                        c0.x, c0.y = rpad
                        c0.state = "waiting"; c0.carrier_id = None; c0.at_relay_staging = True
                        u.carrying_civ = None
                        u.last_exec_action = f"STAGED_FOR_AIRLIFT({rpad[0]},{rpad[1]})"
                        u.local_scan_log.append(f"t={self.step_num}:STAGED_AT_RIVERBANK:{c0.civ_id}@({rpad[0]},{rpad[1]})")
                        m.status = "COMPLETED"
                        self._add_interrupt(uid, "MACRO_COMPLETED")
                    else:
                        self._advance_macro(u, rpad, "CARRY_TO_STAGING")
                    return

                sh = c0.target_shelter
                if cheb((u.x, u.y), sh) <= 1:
                    for cid in carried:
                        c = self.civilians[cid]
                        c.state = "delivered"; c.delivery_step = self.step_num; c.carrier_id = None
                    u.carrying_civ = None
                    u.carrying_pax.clear()
                    u.last_exec_action = f"DELIVERED({len(carried)})"
                    u.local_scan_log.append(f"t={self.step_num}:DELIVERED:{len(carried)}")
                    m.status = "COMPLETED"
                    self._add_interrupt(uid, "MACRO_COMPLETED")
                else:
                    self._advance_macro(u, sh, "CARRY_TO_SHELTER")
                return

            if not vis_wait:
                if cheb((u.x, u.y), (tx, ty)) > 2 and (u.role == "HELICOPTER" or self.same_river_side(u.x, tx)):
                    self._advance_macro(u, (tx, ty), "MOVE_TO_EVAC", reach=2)
                    return
                m.status = "COMPLETED"
                m.note = "no_visible_waiting_civilians"
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return

            unclaimed = [c for c in vis_wait if c.civ_id not in claimed_civs] or vis_wait
            tgt_c = min(unclaimed, key=lambda c: (c.deadline_step, cheb((u.x, u.y), (c.x, c.y))))
            claimed_civs.add(tgt_c.civ_id)

            if cheb((u.x, u.y), (tgt_c.x, tgt_c.y)) <= 1:
                m.stalled_steps, m.note = 0, ""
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
                self._advance_macro(u, (tgt_c.x, tgt_c.y), "MOVE_TO_CIV")
                if m.status == "RUNNING":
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

        # Append buffered peer messages directly to each recipient's verbatim message_history!
        for uid, msgs in self.next_tick_messages.items():
            if uid in self.units and msgs:
                self.units[uid].message_history.extend(msgs)
        self.next_tick_messages = {u: [] for u in self.units}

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

    def _push_alert(self, uids: List[str], sender: str, text: str, event_id: str):
        for uid in uids:
            self.units[uid].message_history.append({
                "step": self.step_num, "from": sender, "role": "ENV", "urgent": True, "text": text,
            })
            self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{event_id}")

    def _apply_dynamic_event(self, ev: DynamicEvent, graph: WildfireCommGraph):
        p = ev.payload
        if ev.kind == "SPAWN_FIRE":
            rid = p["region_id"]
            cx, cy = p["center"]
            reg = FireRegion(
                region_id=rid, source_event_id=ev.event_id, center=(cx, cy),
                radius=p.get("radius", 5), spawn_step=self.step_num, deadline_step=p["deadline_step"],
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
            self._push_alert(notified, "SENSOR_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

        elif ev.kind == "SPAWN_CIVS":
            for c in p["civilians"]:
                self.civilians[c["id"]] = TrackedCivilian(
                    civ_id=c["id"], zone_id=c["zone_id"], source_event_id=ev.event_id,
                    spawn_step=self.step_num, x=c["x"], y=c["y"],
                    target_shelter=tuple(c["target_shelter"]), deadline_step=c["deadline_step"],
                    relay_staging=tuple(c["relay_staging"]) if c.get("relay_staging") else None,
                )
            notified = self._resolve_notify_uids(p)
            self._push_alert(notified, "SENSOR_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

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
            notified = self._resolve_notify_uids(p)
            self._push_alert(notified, "WEATHER_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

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
            self.reports[rep_id] = UnverifiedReport(
                report_id=rep_id, sector_name=p["sector_name"], center=(cx, cy),
                is_real_fire=is_real, claimed_deadline=int(p["claimed_deadline"]),
                alert_text=p["alert_text"], spawn_step=self.step_num, linked_region_id=linked_rid,
            )
            notified = self._resolve_notify_uids(p)
            self._push_alert(notified, "CALLER_RADIO", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

        elif ev.kind == "UNIT_OFFLINE":
            dropped = p["unit_ids"]
            for tuid in dropped:
                if tuid in self.units:
                    du = self.units[tuid]
                    du.disabled = True; du.active_macro = None
                    if du.carrying_civ and du.carrying_civ in self.civilians:
                        c = self.civilians[du.carrying_civ]
                        c.state = "waiting"; c.carrier_id = None; c.x, c.y = du.x, du.y; du.carrying_civ = None
                    for cid in list(du.carrying_pax):
                        if cid in self.civilians:
                            c = self.civilians[cid]
                            c.state = "waiting"; c.carrier_id = None; c.x, c.y = du.x, du.y
                    du.carrying_pax.clear()
            notified = self._resolve_notify_uids(p)
            self._push_alert(notified, "SYSTEM_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

        elif ev.kind == "REINFORCEMENT_JOIN":
            joined_ids = []
            for spec in p["units"]:
                nuid, role, grp = spec["unit_id"], spec["role"], spec["group_id"]
                nu = UnitState(
                    unit_id=nuid, role=role, x=spec["x"], y=spec["y"], group_id=grp,
                    water=UNIT_SPECS[role]["water_cap"], joined_step=self.step_num,
                )
                nu.message_history.append({
                    "step": self.step_num, "from": "SYSTEM_ALERT", "role": "ENV", "urgent": True,
                    "text": f"Unit {nuid} ({role}) online at staging ({nu.x},{nu.y}), assigned to {grp}. No prior map briefing.",
                })
                self.units[nuid] = nu
                self.next_tick_messages[nuid] = []
                graph.add_member_to_group(nuid, grp, is_bridge=bool(spec.get("is_bridge", False)))
                self._add_interrupt(nuid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
                joined_ids.append(nuid)
            notified = [u for u in self._resolve_notify_uids(p) if u not in joined_ids]
            self._push_alert(notified, "SYSTEM_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

    # ------------------------------------------------------------------
    # Pure Sensory + Verbatim Message-History Observation
    # ------------------------------------------------------------------
    def get_agent_observation(self, uid: str, graph: WildfireCommGraph) -> Dict[str, Any]:
        u = self.units[uid]
        vis = UNIT_SPECS[u.role]["vision"]
        pos = (u.x, u.y)

        vis_fires = []
        for (fx, fy), inten in sorted(self.fires.items()):
            if cheb(pos, (fx, fy)) <= vis:
                rid = self.fire_region_map.get((fx, fy), "?")
                reg = self.regions.get(rid)
                vis_fires.append({
                    "xy": [fx, fy], "region": rid, "intensity": inten,
                    "crown_shielded": bool(reg.crown_shielded) if reg else False,
                    "has_subsurface_hotspots": bool(reg.hidden_hotspots) if reg else False,
                })
        # Also expose nearby subsurface-only smoldering zone if within vision
        for rid, reg in sorted(self.regions.items()):
            if reg.hidden_hotspots and not reg.is_hidden_report_region and cheb(pos, reg.center) <= vis:
                if not any(f["region"] == rid for f in vis_fires):
                    vis_fires.append({
                        "xy": list(reg.center), "region": rid, "intensity": 0,
                        "crown_shielded": reg.crown_shielded, "has_subsurface_hotspots": True,
                    })

        vis_civs = [
            {"id": c.civ_id, "xy": [c.x, c.y], "dl": c.deadline_step,
             "shelter": list(c.target_shelter), "staged_at_riverbank": c.at_relay_staging}
            for c in sorted(self.civilians.values(), key=lambda x: x.civ_id)
            if c.state == "waiting" and cheb(pos, (c.x, c.y)) <= vis
        ]

        active_uids = self.active_uids()
        new_msgs = u.message_history[u.last_read_msg_idx:]
        older_msgs = u.message_history[:u.last_read_msg_idx]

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
            "active_macro": (
                {"skill": u.active_macro.skill, "xy": [u.active_macro.x, u.active_macro.y],
                 "status": u.active_macro.status, "note": u.active_macro.note}
                if u.active_macro else None
            ),
            "visible_fires": vis_fires[:12],
            "visible_civilians": vis_civs,
            "local_scan_log": list(u.local_scan_log[-8:]),
            "new_messages": [{"step": m["step"], "from": m["from"], "text": m["text"]} for m in new_msgs],
            "message_history": [{"step": m["step"], "from": m["from"], "text": m["text"]} for m in older_msgs],
        }

    def evaluate_contract(self) -> Dict[str, Any]:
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
        breached_cnt = sum(1 for r in self.regions.values() if r.breached_deadline)
        deadline_prog = max(0.0, 1.0 - breached_cnt / max(1, len(self.regions)))
        comps = [fire_prog, deadline_prog]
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
