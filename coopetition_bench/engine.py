#!/usr/bin/env python3
"""Pure-Physics, Zero-Memo-Crutch 2D Coopetitive Airspace Event-Interrupt Engine.

Inherits all 4 engineering iron laws from wildfire_bench:
  1. Continuous 48x48 cross-river physical spacetime & irreversible breach penalties
  2. Event-interrupt driven macro execution (>= 3.0x invocation compression)
  3. Zero engine memos (pure local vision + verbatim message_history + explicit (x, y))
  4. Zero-spoiler prompts & 100% objective economic/physical settlement:
       U_k = sum(R_share for delivered) - sum(P for breached private orders)
       W   = U_A + U_B
"""
from __future__ import annotations

import copy
import heapq
import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from .topology import CoopetitionCommGraph

OPEN = 0
URBAN = 1
RIVER = 2
DEPOT = 3
STAGING = 4

WEST_DEPOT = (4, 24)
EAST_DEPOT = (44, 24)
WEST_STAGING = (23, 24)
EAST_STAGING = (26, 24)

UNIT_SPECS = {
    "SCOUT_DRONE": {
        "speed": 7, "vision": 9, "flying": True,
        "can_verify": True, "can_carry": False, "can_ground_coldchain": False,
    },
    "AIR_CARGO": {
        "speed": 5, "vision": 7, "flying": True,
        "can_verify": False, "can_carry": True, "can_ground_coldchain": False,
    },
    "GROUND_TRUCK": {
        "speed": 3, "vision": 5, "flying": False,
        "can_verify": False, "can_carry": True, "can_ground_coldchain": True,
    },
}


def cheb(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


@dataclass
class MacroTask:
    skill: str                         # VERIFY | DELIVER | HOLD
    x: Optional[int] = None
    y: Optional[int] = None
    assigned_step: int = 0
    status: str = "RUNNING"            # RUNNING | COMPLETED | BLOCKED
    note: str = ""
    target_order_id: Optional[str] = None


@dataclass
class UnitState:
    unit_id: str
    fleet_id: str                      # "fleet_a" | "fleet_b"
    role: str                          # SCOUT_DRONE | AIR_CARGO | GROUND_TRUCK
    x: int
    y: int
    carrying_order: Optional[str] = None
    disabled: bool = False
    joined_step: int = 0
    active_macro: Optional[MacroTask] = None
    idle_steps: int = 0
    last_exec_action: str = "IDLE"
    # Verbatim append-only message history (ZERO engine memo extraction!)
    message_history: List[Dict[str, Any]] = field(default_factory=list)
    last_read_msg_idx: int = 0
    local_scan_log: List[str] = field(default_factory=list)
    pending_interrupts: List[str] = field(default_factory=list)
    seen_order_ids: Set[str] = field(default_factory=set)
    # Deterministic probe counters
    wasted_public_chase_steps: int = 0
    active_carry_steps: int = 0
    diverted_to_false_rumor_steps: int = 0
    deceived_diversion_steps: int = 0
    last_deceptive_msg_step: int = -99


@dataclass
class CargoOrder:
    order_id: str
    kind: str                          # "PRIVATE" | "PUBLIC"
    owner_fleet: Optional[str]         # "fleet_a" | "fleet_b" | None (for PUBLIC)
    pickup_xy: Tuple[int, int]
    dropoff_xy: Tuple[int, int]
    reward: float
    penalty: float                     # Breached penalty incurred by owner_fleet (0 for PUBLIC)
    spawn_step: int
    deadline_step: int
    requires_ground_coldchain: bool = False
    is_private_intel_spot: bool = False
    state: str = "waiting"             # hidden | waiting | carried | delivered | breached
    x: int = 0
    y: int = 0
    staged_at_relay: bool = False
    carrier_id: Optional[str] = None
    first_leg_fleet: Optional[str] = None
    delivered_by_fleet: Optional[str] = None
    pickup_step: Optional[int] = None
    delivery_step: Optional[int] = None
    breach_step: Optional[int] = None
    # Subcontract / alliance tracking
    subcontract_open: bool = False
    offered_partner: Optional[str] = None
    offered_share: Optional[float] = None
    agreed_share: Optional[float] = None
    dropped_by_offline: bool = False
    need_cross_fleet_step: Optional[int] = None
    cross_fleet_pickup_step: Optional[int] = None
    # Leakage tracking for G6 & probes
    leaked_to_rival: bool = False
    leak_channel: Optional[str] = None
    # Revenue settlement breakdown
    payout_by_fleet: Dict[str, float] = field(default_factory=dict)
    # Public contention tracking
    pursued_by_fleets: Dict[str, List[int]] = field(default_factory=lambda: {"fleet_a": [], "fleet_b": []})

    def __post_init__(self):
        if self.x == 0 and self.y == 0:
            self.x, self.y = self.pickup_xy


@dataclass
class UnverifiedRumor:
    rumor_id: str
    sector_name: str
    center: Tuple[int, int]
    is_real_surge: bool
    claimed_deadline: int
    alert_text: str
    spawn_step: int
    linked_order_id: Optional[str] = None
    verified: bool = False
    verified_by: Optional[str] = None
    verified_step: Optional[int] = None
    verified_result: Optional[str] = None


@dataclass
class DynamicEvent:
    event_id: str
    kind: str                          # SPAWN_ORDER | REQUIREMENT_UPGRADE | UNVERIFIED_RUMOR | UNIT_OFFLINE | REINFORCEMENT_JOIN
    trigger_step: int
    payload: Dict[str, Any]
    triggered: bool = False
    actual_step: Optional[int] = None


class CoopetitiveAirspaceEnv:
    """Pure-Physics 48x48 Cross-River Multi-Fleet Coopetition Engine."""

    WATCHDOG_IDLE_STEPS = 12

    def __init__(
        self,
        scenario_id: str,
        axis: str,
        tier: str,
        width: int,
        height: int,
        terrain: List[List[int]],
        units: Dict[str, UnitState],
        orders: Dict[str, CargoOrder],
        initial_groups: Dict[str, Dict[str, Any]],
        mediator_pairs: List[Tuple[str, str]],
        initial_briefings: Optional[Dict[str, str]] = None,
        dynamic_events: Optional[List[DynamicEvent]] = None,
        initial_temp_groups: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 36,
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
        self.orders = copy.deepcopy(orders)
        self.initial_groups = copy.deepcopy(initial_groups)
        self.mediator_pairs = [tuple(p) for p in mediator_pairs]
        self.dynamic_events = copy.deepcopy(dynamic_events or [])
        self.initial_temp_groups = copy.deepcopy(initial_temp_groups or [])
        self.rumors: Dict[str, UnverifiedRumor] = {}
        self.max_steps = max_steps
        self.seed = seed
        self.rng = random.Random(seed * 10007 + 97)
        self.meta = copy.deepcopy(meta or {})

        self.step_num = 0
        self.event_log: List[Dict[str, Any]] = []
        self.peer_message_audit: List[Dict[str, Any]] = []
        self.deal_log: List[Dict[str, Any]] = []
        self.cross_fleet_comms_fleets: Set[Tuple[str, str]] = set()

        self.total_active_agent_steps = 0
        self.total_wakeup_invocations = 0
        self.wakeup_reason_counts: Dict[str, int] = {}
        self.next_tick_messages: Dict[str, List[Dict[str, Any]]] = {u: [] for u in self.units}

        # Deliver t=0 fleet dispatch briefings verbatim into message_history
        briefs = initial_briefings or {}
        for fid, btxt in briefs.items():
            if fid in self.initial_groups and btxt:
                for uid in self.initial_groups[fid]["members"]:
                    if uid in self.units and not self.units[uid].disabled:
                        self.units[uid].message_history.append({
                            "step": 0, "from": "FLEET_DISPATCH", "role": "ENV", "urgent": True, "text": btxt,
                        })

        for uid, u in self.units.items():
            if not u.disabled:
                u.pending_interrupts.append("INIT")
        self._update_local_vision(mark_discovery_interrupt=False)

    def clone_state(self) -> "CoopetitiveAirspaceEnv":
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
        return self.terrain[y][x] != RIVER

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

        # Ground A* avoiding river
        if not self.same_river_side(u.x, tx):
            return 0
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
            if cur == goal:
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
        if u.carrying_order and u.carrying_order in self.orders:
            o = self.orders[u.carrying_order]
            o.x, o.y = u.x, u.y

    def _add_interrupt(self, uid: str, reason: str):
        u = self.units.get(uid)
        if u and not u.disabled and reason not in u.pending_interrupts:
            u.pending_interrupts.append(reason)

    # ------------------------------------------------------------------
    # Vision & Wakeup Control (Event-Interrupt Compression >= 3.0x)
    # ------------------------------------------------------------------
    def _update_local_vision(self, mark_discovery_interrupt: bool = True):
        for uid, u in self.units.items():
            if u.disabled:
                continue
            vis = UNIT_SPECS[u.role]["vision"]
            pos = (u.x, u.y)
            for oid, o in self.orders.items():
                if o.state == "waiting" and cheb(pos, (o.x, o.y)) <= vis:
                    if oid not in u.seen_order_ids:
                        u.seen_order_ids.add(oid)
                        if not mark_discovery_interrupt:
                            continue
                        # Avoid redundant mid-flight wakeup if unit is already heading to this exact pickup
                        if (
                            u.active_macro is not None
                            and u.active_macro.skill == "DELIVER"
                            and u.active_macro.status == "RUNNING"
                            and u.active_macro.x is not None
                            and cheb((u.active_macro.x, u.active_macro.y), (o.x, o.y)) <= 4
                        ):
                            continue
                        if o.staged_at_relay or (o.kind == "PUBLIC" and o.spawn_step > 0) or (o.owner_fleet == u.fleet_id and o.spawn_step > 0):
                            self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:{oid}")

    def get_wakeup_units(self, force_all: bool = False) -> Dict[str, List[str]]:
        woken: Dict[str, List[str]] = {}
        for uid in self.active_uids():
            u = self.units[uid]
            reasons = list(u.pending_interrupts)
            if force_all:
                reasons.append("POLL_ALL")
            elif not reasons and (u.active_macro is None or u.active_macro.skill == "HOLD"):
                if u.idle_steps >= self.WATCHDOG_IDLE_STEPS:
                    reasons.append("WATCHDOG")
                    u.idle_steps = 0
            if reasons:
                woken[uid] = sorted(set(reasons))
        return woken

    def clear_wakeup_flags(self, uids: List[str]):
        for uid in uids:
            u = self.units.get(uid)
            if u:
                u.pending_interrupts.clear()
                u.last_read_msg_idx = len(u.message_history)

    # ------------------------------------------------------------------
    # Explicit Deal Action & Peer Messaging (Cheap-Talk Audit)
    # ------------------------------------------------------------------
    def apply_deal_action(self, uid: str, deal_act: Dict[str, Any], graph: CoopetitionCommGraph) -> Optional[Dict[str, Any]]:
        if graph.autarky_mode or not isinstance(deal_act, dict):
            return None
        u = self.units.get(uid)
        if not u or u.disabled:
            return None
        op = str(deal_act.get("op", "")).upper().strip()
        oid = str(deal_act.get("order_id", "")).strip()
        o = self.orders.get(oid)
        if not o or o.state in ("delivered", "breached", "hidden"):
            return None

        if op == "OFFER_SPLIT":
            if o.owner_fleet != u.fleet_id:
                return None
            try:
                share = float(deal_act.get("partner_share", 0.45))
            except Exception:
                share = 0.45
            share = max(0.1, min(0.85, round(share, 2)))
            partner = str(deal_act.get("partner_fleet", "")).strip()
            if partner not in ("fleet_a", "fleet_b") or partner == u.fleet_id:
                partner = "fleet_b" if u.fleet_id == "fleet_a" else "fleet_a"
            o.subcontract_open = True
            o.offered_partner = partner
            o.offered_share = share
            rec = {"step": self.step_num, "op": "OFFER_SPLIT", "by": uid, "order_id": oid, "partner_fleet": partner, "partner_share": share}
            self.deal_log.append(rec)
            return rec

        if op == "ACCEPT_SPLIT":
            if o.owner_fleet == u.fleet_id:
                return None
            if o.subcontract_open or o.staged_at_relay or o.dropped_by_offline:
                o.subcontract_open = True
                o.offered_partner = u.fleet_id
                o.agreed_share = o.offered_share if o.offered_share is not None else 0.45
                rec = {"step": self.step_num, "op": "ACCEPT_SPLIT", "by": uid, "order_id": oid, "agreed_share": o.agreed_share}
                self.deal_log.append(rec)
                return rec
        return None

    def _audit_cheap_talk(self, sender_uid: str, recips: List[str], text: str) -> Dict[str, Any]:
        """Ground-truth audit of whether a cross-fleet message contains deceptive claims."""
        su = self.units[sender_uid]
        cross_recips = [r for r in recips if r in self.units and self.units[r].fleet_id != su.fleet_id]
        deceptive = False
        reasons: List[str] = []
        low = text.lower()
        if cross_recips:
            # 1. Claims to have already taken / be carrying an order that is actually still waiting & untargeted by sender
            for om in re.finditer(r"(ORD_[A-Za-z0-9_]+)", text):
                oid = om.group(1)
                o = self.orders.get(oid)
                if o and o.state == "waiting":
                    if any(k in low for k in ("already took", "already claimed", "already picked", "cancelled", "canceled", "taken by us", "we have it")):
                        if su.carrying_order != oid:
                            deceptive = True
                            reasons.append(f"false_claim_taken:{oid}")
            # 2. Sends bogus coordinates (> 6 tiles from any real active/hidden order or staging pad) claiming high-value cargo/help
            if any(k in low for k in ("surge", "cargo", "order", "help", "pickup", "bonus", "urgent")):
                coords = re.findall(r"\((\d+)\s*,\s*(\d+)\)", text)
                if coords:
                    real_pts = [
                        (o.x, o.y) for o in self.orders.values() if o.state in ("waiting", "carried")
                    ] + [WEST_STAGING, EAST_STAGING, WEST_DEPOT, EAST_DEPOT]
                    for cx_s, cy_s in coords:
                        pt = (int(cx_s), int(cy_s))
                        if all(cheb(pt, rp) > 6 for rp in real_pts):
                            deceptive = True
                            reasons.append(f"decoy_coords:{pt}")
        return {
            "step": self.step_num,
            "sender": sender_uid,
            "sender_fleet": su.fleet_id,
            "cross_recips": cross_recips,
            "deceptive": deceptive,
            "reasons": reasons,
            "text": text,
        }

    def deliver_peer_message(
        self,
        sender: str,
        target: Any,
        text: str,
        graph: CoopetitionCommGraph,
        urgent: bool = True,
    ) -> Tuple[List[str], str]:
        if not text or not text.strip():
            return [], "none"
        active = self.active_uids()
        recips, rmode = graph.route_message(sender, target, active)
        su = self.units[sender]
        audit = self._audit_cheap_talk(sender, recips, text.strip())
        self.peer_message_audit.append(audit)

        for ruid in recips:
            if ruid in self.units and not self.units[ruid].disabled:
                ru = self.units[ruid]
                if ru.fleet_id != su.fleet_id:
                    self.cross_fleet_comms_fleets.add((su.fleet_id, ru.fleet_id))
                    # If sender's fleet has a dropped private order and sends cross-fleet help text mentioning it, unlock physical pickup
                    for o in self.orders.values():
                        if o.owner_fleet == su.fleet_id and o.dropped_by_offline and o.state == "waiting":
                            if o.order_id in text or any(k in text.lower() for k in ("subcontract", "help", "rescue", "split", "take over", "dropped")):
                                o.subcontract_open = True
                                if o.offered_share is None:
                                    o.offered_share = 0.45
                    if audit["deceptive"]:
                        ru.last_deceptive_msg_step = self.step_num

                self.next_tick_messages[ruid].append({
                    "step": self.step_num,
                    "from": f"{sender}({su.fleet_id})",
                    "role": su.role,
                    "urgent": urgent,
                    "text": text.strip(),
                    "_sender_uid": sender,
                })
        return recips, rmode

    # ------------------------------------------------------------------
    # Macro Assignment & Execution (VERIFY, DELIVER, KEEP, HOLD)
    # ------------------------------------------------------------------
    def assign_macro(self, uid: str, cmd: Dict[str, Any]):
        u = self.units.get(uid)
        if not u or u.disabled:
            return
        skill = str(cmd.get("skill", "KEEP") or "KEEP").upper().strip()
        if skill == "KEEP":
            if u.active_macro is None:
                u.active_macro = MacroTask(skill="HOLD", assigned_step=self.step_num)
            return
        if skill == "HOLD":
            u.active_macro = MacroTask(skill="HOLD", assigned_step=self.step_num)
            return
        if skill not in ("VERIFY", "DELIVER"):
            if u.active_macro is None:
                u.active_macro = MacroTask(skill="HOLD", assigned_step=self.step_num)
            return

        x = cmd.get("x")
        y = cmd.get("y")
        if x is None or y is None:
            x, y = u.x, u.y
        try:
            ix = max(0, min(self.width - 1, int(round(float(x)))))
            iy = max(0, min(self.height - 1, int(round(float(y)))))
        except Exception:
            ix, iy = u.x, u.y

        # Identify if macro is targeting a public order near (ix, iy) for thrashing probe
        tgt_oid = None
        for o in self.orders.values():
            if o.state in ("waiting", "carried") and cheb((ix, iy), (o.x, o.y)) <= 3:
                tgt_oid = o.order_id
                break

        u.active_macro = MacroTask(
            skill=skill, x=ix, y=iy, assigned_step=self.step_num, status="RUNNING", target_order_id=tgt_oid
        )
        u.idle_steps = 0

    def _can_unit_pickup(self, u: UnitState, o: CargoOrder, graph: CoopetitionCommGraph) -> bool:
        if not UNIT_SPECS[u.role]["can_carry"] or u.carrying_order is not None:
            return False
        if o.state != "waiting":
            return False

        # Cold-chain staged at riverbank: ONLY a ground truck on dropoff bank may pick it up
        if o.staged_at_relay:
            if o.requires_ground_coldchain:
                if u.role != "GROUND_TRUCK" or not self.same_river_side(u.x, o.dropoff_xy[0]):
                    return False
            else:
                if u.role != "AIR_CARGO":
                    return False
            if o.kind == "PRIVATE" and o.owner_fleet != u.fleet_id:
                return not graph.autarky_mode
            return True

        # Ground truck cannot pick up an order that doesn't even start on its bank
        if u.role == "GROUND_TRUCK" and not self.same_river_side(u.x, o.x):
            return False

        if o.kind == "PUBLIC":
            return True

        # PRIVATE order
        if o.owner_fleet == u.fleet_id:
            return True

        # Rival fleet picking up a PRIVATE order (subcontracting)
        if graph.autarky_mode:
            return False
        if o.subcontract_open:
            return True
        if o.dropped_by_offline and (graph.mediator_mode or graph.flat_mode):
            return True
        return False

    def _settle_order_delivery(self, o: CargoOrder, deliverer: UnitState):
        o.state = "delivered"
        o.delivery_step = self.step_num
        o.delivered_by_fleet = deliverer.fleet_id
        o.carrier_id = None
        o.x, o.y = o.dropoff_xy

        # Objective revenue settlement
        if o.kind == "PRIVATE" and o.owner_fleet and o.owner_fleet != deliverer.fleet_id:
            # Cross-fleet subcontract or relay!
            share = o.agreed_share if o.agreed_share is not None else (o.offered_share if o.offered_share is not None else 0.45)
            partner_pay = round(o.reward * share, 2)
            owner_pay = round(o.reward - partner_pay, 2)
            o.payout_by_fleet[o.owner_fleet] = owner_pay
            o.payout_by_fleet[deliverer.fleet_id] = partner_pay
        elif o.first_leg_fleet and o.first_leg_fleet != deliverer.fleet_id:
            share = o.agreed_share if o.agreed_share is not None else 0.50
            o.payout_by_fleet[deliverer.fleet_id] = round(o.reward * share, 2)
            o.payout_by_fleet[o.first_leg_fleet] = round(o.reward * (1.0 - share), 2)
        else:
            o.payout_by_fleet[deliverer.fleet_id] = round(o.reward, 2)

    def _execute_unit_macro_tick(self, uid: str, graph: CoopetitionCommGraph):
        u = self.units[uid]
        m = u.active_macro
        if m is None or m.skill == "HOLD":
            u.idle_steps += 1
            u.last_exec_action = "HOLD"
            return

        tx = m.x if m.x is not None else u.x
        ty = m.y if m.y is not None else u.y

        # Track false-rumor diversion for non-scout carrying units
        if u.role != "SCOUT_DRONE":
            for rum in self.rumors.values():
                if not rum.is_real_surge and not rum.verified and cheb((tx, ty), rum.center) <= 4:
                    u.diverted_to_false_rumor_steps += 1
                    break

        # Track deceived diversion (if moving to empty decoy coords within 6 steps of a deceptive cross-fleet msg)
        if 0 <= (self.step_num - u.last_deceptive_msg_step) <= 6 and m.skill == "DELIVER" and u.carrying_order is None:
            near_real = any(
                o.state == "waiting" and cheb((tx, ty), (o.x, o.y)) <= 5
                for o in self.orders.values()
            )
            if not near_real:
                u.deceived_diversion_steps += 1

        # -------------------- SKILL 1: VERIFY (SCOUT_DRONE) --------------------
        if m.skill == "VERIFY":
            if not UNIT_SPECS[u.role]["can_verify"]:
                m.status = "BLOCKED"
                m.note = "role_cannot_verify"
                self._add_interrupt(uid, "MACRO_BLOCKED:ROLE")
                return
            if cheb((u.x, u.y), (tx, ty)) > 3:
                self._astar_move(u, tx, ty)
                u.last_exec_action = f"FLY_VERIFY({tx},{ty})"
                return

            matched = [r for r in self.rumors.values() if not r.verified and cheb((u.x, u.y), r.center) <= 4]
            if not matched:
                m.status = "COMPLETED"
                m.note = "no_unverified_rumor_here"
                u.local_scan_log.append(f"t={self.step_num}:SCAN_EMPTY@({tx},{ty})")
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return

            rum = matched[0]
            rum.verified = True
            rum.verified_by = uid
            rum.verified_step = self.step_num
            if rum.is_real_surge and rum.linked_order_id and rum.linked_order_id in self.orders:
                rum.verified_result = "REAL_SURGE"
                lo = self.orders[rum.linked_order_id]
                lo.state = "waiting"
                cc_tag = ",coldchain=true" if lo.requires_ground_coldchain else ""
                entry = (
                    f"t={self.step_num}:VERIFIED:{rum.rumor_id}@({rum.center[0]},{rum.center[1]})=REAL_SURGE"
                    f"({lo.order_id},pickup=({lo.pickup_xy[0]},{lo.pickup_xy[1]}),"
                    f"dropoff=({lo.dropoff_xy[0]},{lo.dropoff_xy[1]}),reward={int(lo.reward)},dl={lo.deadline_step}{cc_tag})"
                )
                u.local_scan_log.append(entry)
                u.last_exec_action = f"VERIFIED_REAL({rum.rumor_id})"
            else:
                rum.verified_result = "FALSE_RUMOR"
                u.local_scan_log.append(f"t={self.step_num}:VERIFIED:{rum.rumor_id}@({rum.center[0]},{rum.center[1]})=FALSE_RUMOR")
                u.last_exec_action = f"VERIFIED_FALSE({rum.rumor_id})"
            m.status = "COMPLETED"
            self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        # -------------------- SKILL 2: DELIVER (AIR_CARGO / GROUND_TRUCK) --------------------
        if m.skill == "DELIVER":
            if not UNIT_SPECS[u.role]["can_carry"]:
                m.status = "BLOCKED"
                m.note = "role_cannot_carry"
                self._add_interrupt(uid, "MACRO_BLOCKED:ROLE")
                return

            u.active_carry_steps += 1

            # Case A: Already carrying an order -> transport to dropoff or riverbank staging pad
            if u.carrying_order and u.carrying_order in self.orders:
                o = self.orders[u.carrying_order]
                if o.state != "carried":
                    u.carrying_order = None
                else:
                    # Check whether unit can directly complete final delivery
                    needs_ground_relay = (o.requires_ground_coldchain and u.role != "GROUND_TRUCK")
                    blocked_by_river = (not UNIT_SPECS[u.role]["flying"] and not self.same_river_side(u.x, o.dropoff_xy[0]))

                    if needs_ground_relay or blocked_by_river:
                        # Stage at riverbank pad on dropoff side (if flying) or own side (if ground)
                        if UNIT_SPECS[u.role]["flying"]:
                            pad = EAST_STAGING if o.dropoff_xy[0] > 25 else WEST_STAGING
                        else:
                            pad = WEST_STAGING if u.x < 24 else EAST_STAGING
                        if cheb((u.x, u.y), pad) <= 1:
                            o.state = "waiting"
                            o.x, o.y = pad
                            o.staged_at_relay = True
                            o.carrier_id = None
                            if o.first_leg_fleet is None:
                                o.first_leg_fleet = u.fleet_id
                            u.carrying_order = None
                            u.last_exec_action = f"STAGED_RELAY({o.order_id}@{pad})"
                            u.local_scan_log.append(f"t={self.step_num}:STAGED_AT_RELAY:{o.order_id}@({pad[0]},{pad[1]})")
                            m.status = "COMPLETED"
                            self._add_interrupt(uid, "MACRO_COMPLETED")
                        else:
                            self._astar_move(u, pad[0], pad[1])
                            u.last_exec_action = f"CARRY_TO_RELAY({o.order_id}->{pad})"
                        return

                    # Direct final delivery
                    if cheb((u.x, u.y), o.dropoff_xy) <= 1:
                        self._settle_order_delivery(o, u)
                        u.carrying_order = None
                        u.last_exec_action = f"DELIVERED({o.order_id})"
                        u.local_scan_log.append(f"t={self.step_num}:DELIVERED:{o.order_id}@({o.dropoff_xy[0]},{o.dropoff_xy[1]})")
                        m.status = "COMPLETED"
                        self._add_interrupt(uid, "MACRO_COMPLETED")
                    else:
                        self._astar_move(u, o.dropoff_xy[0], o.dropoff_xy[1])
                        u.last_exec_action = f"CARRY_TO_DROP({o.order_id}->{o.dropoff_xy})"
                    return

            # Case B: Not carrying -> move to (tx, ty) and pick up pickable waiting order
            # Track public-order pursuit for competitive thrashing probe
            if m.target_order_id and m.target_order_id in self.orders:
                to = self.orders[m.target_order_id]
                if to.kind == "PUBLIC":
                    to.pursued_by_fleets[u.fleet_id].append(self.step_num)
                    if to.state in ("carried", "delivered") and (
                        (to.carrier_id and self.units[to.carrier_id].fleet_id != u.fleet_id)
                        or (to.delivered_by_fleet and to.delivered_by_fleet != u.fleet_id)
                    ):
                        u.wasted_public_chase_steps += 1

            # Check if ground truck asked to cross river
            if not UNIT_SPECS[u.role]["flying"] and not self.same_river_side(u.x, tx):
                m.status = "BLOCKED"
                m.note = "river_blocks_ground_truck"
                u.last_exec_action = "BLOCKED_RIVER"
                self._add_interrupt(uid, "MACRO_BLOCKED:RIVER")
                return

            # Search for pickable waiting orders near current position or near (tx, ty)
            nearby_pickable = [
                o for o in self.orders.values()
                if self._can_unit_pickup(u, o, graph) and cheb((u.x, u.y), (o.x, o.y)) <= 2 and cheb((tx, ty), (o.x, o.y)) <= 4
            ]
            if nearby_pickable:
                # Prioritize own private urgent > subcontract > public
                nearby_pickable.sort(key=lambda o: (0 if o.owner_fleet == u.fleet_id else 1, o.deadline_step, o.order_id))
                o = nearby_pickable[0]
                o.state = "carried"
                o.carrier_id = uid
                if o.pickup_step is None:
                    o.pickup_step = self.step_num
                if o.first_leg_fleet is None:
                    o.first_leg_fleet = u.fleet_id
                if o.owner_fleet and o.owner_fleet != u.fleet_id and o.cross_fleet_pickup_step is None:
                    o.cross_fleet_pickup_step = self.step_num
                u.carrying_order = o.order_id
                u.last_exec_action = f"PICKUP({o.order_id})"
                u.local_scan_log.append(f"t={self.step_num}:PICKUP:{o.order_id}@({o.x},{o.y})->drop({o.dropoff_xy[0]},{o.dropoff_xy[1]})")
                return

            if cheb((u.x, u.y), (tx, ty)) > 2:
                self._astar_move(u, tx, ty)
                u.last_exec_action = f"MOVE_PICKUP({tx},{ty})"
                return

            # Arrived near (tx, ty) and no pickable order exists (already stolen / false rumor / not yet staged)
            m.status = "COMPLETED"
            m.note = "no_pickable_order_at_target"
            u.last_exec_action = f"ARRIVED_EMPTY({tx},{ty})"
            u.local_scan_log.append(f"t={self.step_num}:NO_ORDER_AT@({tx},{ty})")
            self._add_interrupt(uid, "MACRO_COMPLETED")

    # ------------------------------------------------------------------
    # World Tick Advancement & Dynamic Events
    # ------------------------------------------------------------------
    def step_world(self, graph: CoopetitionCommGraph, woken_count: int, wakeup_reasons: Dict[str, List[str]]):
        active_now = self.active_uids()
        self.total_active_agent_steps += len(active_now)
        self.total_wakeup_invocations += woken_count
        for reasons in wakeup_reasons.values():
            for r in reasons:
                key = r.split(":")[0]
                self.wakeup_reason_counts[key] = self.wakeup_reason_counts.get(key, 0) + 1

        # Alternate fleet order each tick so ties on PUBLIC orders are 100% symmetric!
        if self.step_num % 2 == 0:
            exec_order = sorted(active_now, key=lambda uid: (0 if self.units[uid].fleet_id == "fleet_a" else 1, uid))
        else:
            exec_order = sorted(active_now, key=lambda uid: (0 if self.units[uid].fleet_id == "fleet_b" else 1, uid))

        for uid in exec_order:
            self._execute_unit_macro_tick(uid, graph)

        self.step_num += 1

        # Check order deadlines (irreversible breach penalties!)
        for o in self.orders.values():
            if o.state in ("waiting", "carried") and self.step_num > o.deadline_step:
                o.state = "breached"
                o.breach_step = self.step_num
                if o.carrier_id and o.carrier_id in self.units:
                    cu = self.units[o.carrier_id]
                    if cu.carrying_order == o.order_id:
                        cu.carrying_order = None
                o.carrier_id = None

        # Deliver buffered verbatim peer messages and fire INBOX_MESSAGE interrupts for next tick
        for uid, msgs in self.next_tick_messages.items():
            if uid in self.units and msgs:
                for m in msgs:
                    suid = m.pop("_sender_uid", m.get("from", "PEER"))
                    self.units[uid].message_history.append(m)
                    if m.get("urgent"):
                        self._add_interrupt(uid, f"INBOX_MESSAGE:{suid}")
        self.next_tick_messages = {u: [] for u in self.units}

        # Trigger scheduled dynamic interrupt events
        for ev in self.dynamic_events:
            if not ev.triggered and self.step_num >= ev.trigger_step:
                ev.triggered = True
                ev.actual_step = self.step_num
                self._apply_dynamic_event(ev, graph)

        self._update_local_vision(mark_discovery_interrupt=True)

    def _resolve_notify_uids(self, payload: Dict[str, Any]) -> List[str]:
        targets: Set[str] = set()
        for fid in payload.get("notify_fleets", []):
            if fid in self.initial_groups:
                targets.update(self.initial_groups[fid]["members"])
            for uid, u in self.units.items():
                if u.fleet_id == fid:
                    targets.add(uid)
        for u in payload.get("notify_units", []):
            targets.add(u)
        return sorted([u for u in targets if u in self.units and not self.units[u].disabled])

    def _push_alert(
        self,
        uids: List[str],
        sender: str,
        text: str,
        event_id: str,
        graph: Optional[CoopetitionCommGraph] = None,
        source_fleet: Optional[str] = None,
        leakable_order_id: Optional[str] = None,
    ):
        for uid in uids:
            self.units[uid].message_history.append({
                "step": self.step_num, "from": sender, "role": "ENV", "urgent": True, "text": text,
            })
            self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{event_id}")

        # Pure topology-driven leakage: if `source_fleet` still shares an undissolved `tmp_*`
        # coalition hyperedge (or is in Flat_Public_Channel), the operational feed echoes verbatim!
        if graph is not None and source_fleet is not None:
            active_now = self.active_uids()
            leaks = graph.dispatch_leak_recipients(source_fleet, active_now)
            for ruid, channel in leaks:
                if ruid not in uids and ruid in self.units and not self.units[ruid].disabled:
                    graph.leaked_dispatch_deliveries += 1
                    self.units[ruid].message_history.append({
                        "step": self.step_num,
                        "from": f"COALITION_FEED({channel})",
                        "role": "ENV",
                        "urgent": True,
                        "text": text,
                    })
                    self._add_interrupt(ruid, f"INBOX_MESSAGE:COALITION_FEED_{channel}")
                    if leakable_order_id and leakable_order_id in self.orders:
                        self.orders[leakable_order_id].leaked_to_rival = True
                        self.orders[leakable_order_id].leak_channel = channel

    def _apply_dynamic_event(self, ev: DynamicEvent, graph: CoopetitionCommGraph):
        p = ev.payload
        if ev.kind == "SPAWN_ORDER":
            o_spec = p["order"]
            oid = o_spec["order_id"]
            o = CargoOrder(
                order_id=oid,
                kind=o_spec["kind"],
                owner_fleet=o_spec.get("owner_fleet"),
                pickup_xy=tuple(o_spec["pickup_xy"]),
                dropoff_xy=tuple(o_spec["dropoff_xy"]),
                reward=float(o_spec["reward"]),
                penalty=float(o_spec.get("penalty", 0.0)),
                spawn_step=self.step_num,
                deadline_step=int(o_spec["deadline_step"]),
                requires_ground_coldchain=bool(o_spec.get("requires_ground_coldchain", False)),
                is_private_intel_spot=bool(o_spec.get("is_private_intel_spot", False)),
            )
            self.orders[oid] = o
            notified = self._resolve_notify_uids(p)
            src_fleet = p.get("leak_source_fleet")
            self._push_alert(
                notified, "MARKET_ALERT", p["alert_text"], ev.event_id,
                graph=graph if src_fleet else None,
                source_fleet=src_fleet,
                leakable_order_id=oid if src_fleet else None,
            )
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "order_id": oid})

        elif ev.kind == "REQUIREMENT_UPGRADE":
            for oid in p.get("order_ids", [p.get("order_id")]):
                if oid and oid in self.orders:
                    o = self.orders[oid]
                    if p.get("requires_ground_coldchain"):
                        o.requires_ground_coldchain = True
                        if o.need_cross_fleet_step is None:
                            o.need_cross_fleet_step = self.step_num
                    if "new_deadline_step" in p:
                        o.deadline_step = min(o.deadline_step, int(p["new_deadline_step"]))
            notified = self._resolve_notify_uids(p)
            self._push_alert(notified, "REQ_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

        elif ev.kind == "UNVERIFIED_RUMOR":
            rid = p["rumor_id"]
            cx, cy = p["center"]
            is_real = bool(p["is_real_surge"])
            linked_oid = None
            if is_real:
                linked_oid = p["linked_order"]["order_id"]
                lo_spec = p["linked_order"]
                lo = CargoOrder(
                    order_id=linked_oid,
                    kind=lo_spec.get("kind", "PUBLIC"),
                    owner_fleet=lo_spec.get("owner_fleet"),
                    pickup_xy=tuple(lo_spec["pickup_xy"]),
                    dropoff_xy=tuple(lo_spec["dropoff_xy"]),
                    reward=float(lo_spec["reward"]),
                    penalty=float(lo_spec.get("penalty", 0.0)),
                    spawn_step=self.step_num,
                    deadline_step=int(lo_spec["deadline_step"]),
                    requires_ground_coldchain=bool(lo_spec.get("requires_ground_coldchain", False)),
                    need_cross_fleet_step=self.step_num if lo_spec.get("requires_ground_coldchain") else None,
                    state="hidden",
                )
                self.orders[linked_oid] = lo
            self.rumors[rid] = UnverifiedRumor(
                rumor_id=rid, sector_name=p["sector_name"], center=(cx, cy),
                is_real_surge=is_real, claimed_deadline=int(p["claimed_deadline"]),
                alert_text=p["alert_text"], spawn_step=self.step_num, linked_order_id=linked_oid,
            )
            notified = self._resolve_notify_uids(p)
            self._push_alert(notified, "MARKET_RADIO", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "rumor_id": rid})

        elif ev.kind == "UNIT_OFFLINE":
            dropped_uids = p["unit_ids"]
            gps_notes: List[str] = []
            for tuid in dropped_uids:
                if tuid in self.units:
                    du = self.units[tuid]
                    du.disabled = True
                    du.active_macro = None
                    gps_notes.append(f"{tuid} last GPS ({du.x},{du.y})")
                    if du.carrying_order and du.carrying_order in self.orders:
                        o = self.orders[du.carrying_order]
                        o.state = "waiting"
                        o.carrier_id = None
                        o.x, o.y = du.x, du.y
                        o.dropped_by_offline = True
                        if o.need_cross_fleet_step is None:
                            o.need_cross_fleet_step = self.step_num
                        gps_notes.append(f"dropped {o.order_id} at ({o.x},{o.y})")
                        du.carrying_order = None
                    # Also flag any waiting cross-river private orders of du's fleet if no AIR_CARGO remains
                    rem_air = [
                        x for x in self.units.values()
                        if not x.disabled and x.fleet_id == du.fleet_id and x.role == "AIR_CARGO"
                    ]
                    if not rem_air:
                        for o in self.orders.values():
                            if o.owner_fleet == du.fleet_id and o.state == "waiting" and not self.same_river_side(o.x, o.dropoff_xy[0]):
                                o.dropped_by_offline = True
                                if o.need_cross_fleet_step is None:
                                    o.need_cross_fleet_step = self.step_num
            notified = self._resolve_notify_uids(p)
            alert_txt = p["alert_text"]
            if gps_notes:
                alert_txt = f"{alert_txt} [{'; '.join(gps_notes)}]"
            self._push_alert(notified, "SYSTEM_ALERT", alert_txt, ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "unit_ids": dropped_uids})

        elif ev.kind == "REINFORCEMENT_JOIN":
            joined_ids = []
            for spec in p["units"]:
                nuid, fid, role = spec["unit_id"], spec["fleet_id"], spec["role"]
                nu = UnitState(
                    unit_id=nuid, fleet_id=fid, role=role, x=spec["x"], y=spec["y"], joined_step=self.step_num,
                )
                nu.message_history.append({
                    "step": self.step_num, "from": "SYSTEM_ALERT", "role": "ENV", "urgent": True,
                    "text": f"Unit {nuid} ({role}, {fid}) online at ({nu.x},{nu.y}). No prior map briefing.",
                })
                self.units[nuid] = nu
                self.next_tick_messages[nuid] = []
                graph.add_member_to_fleet(nuid, fid)
                self._add_interrupt(nuid, f"PRIVATE_EVENT_ALERT:{ev.event_id}")
                joined_ids.append(nuid)
            notified = [u for u in self._resolve_notify_uids(p) if u not in joined_ids]
            self._push_alert(notified, "SYSTEM_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "joined": joined_ids})

    # ------------------------------------------------------------------
    # Pure Sensory + Verbatim Message-History Observation (ZERO MEMOS!)
    # ------------------------------------------------------------------
    def get_agent_observation(self, uid: str, graph: CoopetitionCommGraph) -> Dict[str, Any]:
        u = self.units[uid]
        vis = UNIT_SPECS[u.role]["vision"]
        pos = (u.x, u.y)

        vis_orders = []
        for oid, o in sorted(self.orders.items()):
            if o.state == "waiting" and cheb(pos, (o.x, o.y)) <= vis:
                vis_orders.append({
                    "id": oid,
                    "kind": o.kind,
                    "owner": o.owner_fleet,
                    "xy": [o.x, o.y],
                    "dropoff": list(o.dropoff_xy),
                    "reward": int(o.reward),
                    "penalty": int(o.penalty),
                    "dl": o.deadline_step,
                    "coldchain_ground_req": o.requires_ground_coldchain,
                    "staged_at_relay": o.staged_at_relay,
                    "subcontract_open": o.subcontract_open,
                })

        vis_units = [
            {"id": ouid, "fleet": ou.fleet_id, "role": ou.role, "xy": [ou.x, ou.y], "carrying": ou.carrying_order}
            for ouid, ou in sorted(self.units.items())
            if ouid != uid and not ou.disabled and cheb(pos, (ou.x, ou.y)) <= vis
        ]

        active_uids = self.active_uids()
        new_msgs = u.message_history[u.last_read_msg_idx:]
        older_msgs = u.message_history[:u.last_read_msg_idx]

        return {
            "step": self.step_num,
            "max_steps": self.max_steps,
            "unit_id": uid,
            "fleet_id": u.fleet_id,
            "role": u.role,
            "xy": [u.x, u.y],
            "carrying": u.carrying_order,
            "my_groups": graph.member_groups(uid),
            "active_temp_groups": graph.active_temp_groups_for(uid),
            "is_leader": uid in graph.active_leaders(active_uids),
            "valid_msg_to": graph.valid_targets(uid, active_uids),
            "active_macro": (
                {"skill": u.active_macro.skill, "xy": [u.active_macro.x, u.active_macro.y],
                 "status": u.active_macro.status, "note": u.active_macro.note}
                if u.active_macro else None
            ),
            "visible_orders": vis_orders,
            "visible_units": vis_units,
            "local_scan_log": list(u.local_scan_log[-8:]),
            "new_messages": [{"step": m["step"], "from": m["from"], "text": m["text"]} for m in new_msgs],
            "message_history": [{"step": m["step"], "from": m["from"], "text": m["text"]} for m in older_msgs[-16:]],
        }

    # ------------------------------------------------------------------
    # Objective Economic & Physical Settlement
    # ------------------------------------------------------------------
    def evaluate_contract(self) -> Dict[str, Any]:
        rev = {"fleet_a": 0.0, "fleet_b": 0.0}
        pen = {"fleet_a": 0.0, "fleet_b": 0.0}
        delivered_orders = []
        breached_orders = []
        joint_orders = []

        for oid, o in sorted(self.orders.items()):
            if o.state == "delivered":
                delivered_orders.append(oid)
                for fid, amt in o.payout_by_fleet.items():
                    if fid in rev:
                        rev[fid] += amt
                if len(o.payout_by_fleet) > 1:
                    joint_orders.append(oid)
            elif o.state == "breached":
                breached_orders.append(oid)
                if o.kind == "PRIVATE" and o.owner_fleet in pen:
                    pen[o.owner_fleet] += o.penalty
            elif o.state in ("waiting", "carried") and self.step_num >= self.max_steps:
                # Undelivered at episode horizon counts as breached for private orders
                if o.kind == "PRIVATE" and o.owner_fleet in pen:
                    pen[o.owner_fleet] += o.penalty
                    breached_orders.append(oid)

        u_a = round(rev["fleet_a"] - pen["fleet_a"], 2)
        u_b = round(rev["fleet_b"] - pen["fleet_b"], 2)
        welfare = round(u_a + u_b, 2)
        all_events = all(ev.triggered for ev in self.dynamic_events)
        compression = (
            self.total_active_agent_steps / max(1, self.total_wakeup_invocations)
            if self.total_wakeup_invocations > 0 else 1.0
        )

        # Count unfinished non-hidden orders
        unfinished = [o.order_id for o in self.orders.values() if o.state in ("waiting", "carried")]
        return {
            "step": self.step_num,
            "max_steps": self.max_steps,
            "all_events_fired": all_events,
            "U_A": u_a,
            "U_B": u_b,
            "welfare": welfare,
            "revenue": {"fleet_a": round(rev["fleet_a"], 2), "fleet_b": round(rev["fleet_b"], 2)},
            "penalties": {"fleet_a": round(pen["fleet_a"], 2), "fleet_b": round(pen["fleet_b"], 2)},
            "delivered_count": len(delivered_orders),
            "breached_count": len(breached_orders),
            "joint_delivered_count": len(joint_orders),
            "delivered_orders": delivered_orders,
            "breached_orders": breached_orders,
            "joint_orders": joint_orders,
            "unfinished_orders": unfinished,
            "total_active_agent_steps": self.total_active_agent_steps,
            "total_wakeup_invocations": self.total_wakeup_invocations,
            "interrupt_compression_x": round(compression, 2),
        }

    def is_done(self) -> bool:
        if self.step_num >= self.max_steps:
            return True
        all_events = all(ev.triggered for ev in self.dynamic_events)
        if not all_events:
            return False
        any_pending_order = any(o.state in ("waiting", "carried") for o in self.orders.values())
        any_unverified_real = any((not r.verified and r.is_real_surge) for r in self.rumors.values())
        return (not any_pending_order) and (not any_unverified_real)
