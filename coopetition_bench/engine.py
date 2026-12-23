#!/usr/bin/env python3
"""Pure-Physics, Zero-Memo 2D Coopetitive Urban Airspace Market Engine (Pillar 2).

Distinct market-native physics (NO Wildfire river/fire clone) while 100% inheriting all 4 iron laws:
  1. Continuous 48x48 urban airspace with 3 single-slot Shared Exchange Hubs (HUB_N/C/S),
     complementary commercial licensing (EXPRESS vs HAZMAT_COLD), and irreversible penalties
  2. Event-interrupt macro control (>= 3.0x invocation compression) across 2 business skills:
     `INSPECT_MARKET(x, y)` and `EXECUTE_CONTRACT(x, y)` (+ `KEEP` / `HOLD`)
  3. Zero engine memos: live local vision + verbatim `message_history` + explicit `(x, y)`
  4. Objective binding economic settlement:
       Return_k = sum(agreed revenue shares - hidden lemon surcharges) - sum(breached private penalties)
       Total    = Return_A + Return_B

4 Core Game-Theoretic Mechanisms built directly into physical execution:
  - Binding Rubinstein/Ultimatum Bargaining (`OFFER_DEAL` / `COUNTER_DEAL` / `ACCEPT_DEAL`):
    NO free automatic default split; rival pickup requires `deal_status == "AGREED"`!
  - Single-Slot Hub Congestion & Centered Chicken Game (`capacity = 1` per Exchange Hub per tick)
  - Akerlof Lemons vs Gems Asymmetric-Information Market (`is_uninspected`, `is_lemon`, `hidden_surcharge`)
  - Dynamic Coalition Hyperedge Dissolution (`FORM_GROUP` -> `DISSOLVE_GROUP`) with decomposed leakage audit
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
RESTRICTED = 2
HUB = 3
TERMINAL = 4

# 3 Shared Single-Slot Exchange Hubs + 4 Regional Terminals (distinct urban hub-and-spoke topology)
HUB_N = (24, 10)
HUB_C = (24, 24)
HUB_S = (24, 38)
EXCHANGE_HUBS = {"HUB_N": HUB_N, "HUB_C": HUB_C, "HUB_S": HUB_S}

TERM_NW = (6, 10)
TERM_SW = (6, 38)
TERM_NE = (42, 10)
TERM_SE = (42, 38)

UNIT_SPECS = {
    "BROKER_SCOUT": {
        "speed": 7, "vision": 10,
        "can_inspect": True, "can_carry": False,
        "licenses": (),
    },
    "EXPRESS_COURIER": {
        "speed": 6, "vision": 7,
        "can_inspect": False, "can_carry": True,
        "licenses": ("STANDARD", "EXPRESS"),
    },
    "HEAVY_FREIGHTER": {
        "speed": 4, "vision": 6,
        "can_inspect": False, "can_carry": True,
        "licenses": ("STANDARD", "HAZMAT_COLD"),
    },
}


def cheb(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def nearest_hub(pos: Tuple[int, int]) -> Tuple[int, int]:
    return min(EXCHANGE_HUBS.values(), key=lambda h: cheb(pos, h))


@dataclass
class MacroTask:
    skill: str                         # INSPECT_MARKET | EXECUTE_CONTRACT | HOLD
    x: Optional[int] = None
    y: Optional[int] = None
    assigned_step: int = 0
    status: str = "RUNNING"            # RUNNING | COMPLETED | BLOCKED
    note: str = ""
    target_contract_id: Optional[str] = None


@dataclass
class UnitState:
    unit_id: str
    fleet_id: str                      # "fleet_a" | "fleet_b"
    role: str                          # BROKER_SCOUT | EXPRESS_COURIER | HEAVY_FREIGHTER
    x: int
    y: int
    carrying_contract: Optional[str] = None
    disabled: bool = False
    joined_step: int = 0
    active_macro: Optional[MacroTask] = None
    idle_steps: int = 0
    last_exec_action: str = "IDLE"
    # Verbatim append-only message history (ZERO engine memos!)
    message_history: List[Dict[str, Any]] = field(default_factory=list)
    last_read_msg_idx: int = 0
    local_scan_log: List[str] = field(default_factory=list)
    pending_interrupts: List[str] = field(default_factory=list)
    seen_contract_ids: Set[str] = field(default_factory=set)
    # Deterministic game-pathology probe counters
    wasted_public_chase_steps: int = 0
    active_carry_steps: int = 0
    congestion_wait_steps: int = 0
    deceived_diversion_steps: int = 0
    last_deceptive_msg_step: int = -99


@dataclass
class MarketContract:
    contract_id: str
    kind: str                          # "PRIVATE" | "PUBLIC"
    owner_fleet: Optional[str]         # "fleet_a" | "fleet_b" | None (for PUBLIC)
    pickup_xy: Tuple[int, int]
    dropoff_xy: Tuple[int, int]
    reward: float                      # Gross advertised revenue
    penalty: float                     # Irreversible breach penalty (PRIVATE only)
    spawn_step: int
    deadline_step: int
    cargo_class: str = "STANDARD"      # "STANDARD" | "EXPRESS" | "HAZMAT_COLD"
    # Asymmetric-information Lemons vs Gems market attributes
    is_uninspected: bool = False
    is_lemon: bool = False
    hidden_surcharge: float = 0.0      # Deducted upon delivery if is_lemon=True!
    inspected_by_fleets: Set[str] = field(default_factory=set)
    # Private-intel wave-2 spot flag (for G6 dissolution leakage)
    is_private_intel_spot: bool = False
    # Runtime physical state
    state: str = "waiting"             # waiting | carried | delivered | breached
    x: int = 0
    y: int = 0
    staged_at_hub: bool = False
    carrier_id: Optional[str] = None
    first_leg_fleet: Optional[str] = None
    delivered_by_fleet: Optional[str] = None
    pickup_step: Optional[int] = None
    delivery_step: Optional[int] = None
    breach_step: Optional[int] = None
    # Binding Rubinstein/Ultimatum bargaining state (NO free default bailout!)
    deal_status: str = "NONE"          # NONE | OFFERED | COUNTERED | AGREED
    proposed_partner: Optional[str] = None
    proposed_share: Optional[float] = None
    proposed_by: Optional[str] = None
    agreed_share: Optional[float] = None
    bargain_rounds: int = 0
    dropped_by_offline: bool = False
    need_cross_fleet_step: Optional[int] = None
    cross_fleet_pickup_step: Optional[int] = None
    # Decomposed leakage attribution
    leaked_via_passive_feed: bool = False
    leaked_via_active_broadcast: bool = False
    leak_channel: Optional[str] = None
    # Objective payout breakdown
    payout_by_fleet: Dict[str, float] = field(default_factory=dict)
    pursued_by_fleets: Dict[str, List[int]] = field(default_factory=lambda: {"fleet_a": [], "fleet_b": []})

    def __post_init__(self):
        if self.x == 0 and self.y == 0:
            self.x, self.y = self.pickup_xy

    @property
    def true_net_reward(self) -> float:
        return round(self.reward - (self.hidden_surcharge if self.is_lemon else 0.0), 2)


@dataclass
class DynamicEvent:
    event_id: str
    kind: str                          # SPAWN_CONTRACT | LICENSE_UPGRADE | UNIT_OFFLINE | REINFORCEMENT_JOIN
    trigger_step: int
    payload: Dict[str, Any]
    triggered: bool = False
    actual_step: Optional[int] = None


class CoopetitiveMarketEnv:
    """Pure-Physics 48x48 Urban Airspace Market & Binding Coopetitive Game Engine."""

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
        contracts: Dict[str, MarketContract],
        initial_groups: Dict[str, Dict[str, Any]],
        mediator_pairs: List[Tuple[str, str]],
        initial_briefings: Optional[Dict[str, str]] = None,
        dynamic_events: Optional[List[DynamicEvent]] = None,
        initial_temp_groups: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 38,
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
        self.contracts = copy.deepcopy(contracts)
        self.initial_groups = copy.deepcopy(initial_groups)
        self.mediator_pairs = [tuple(p) for p in mediator_pairs]
        self.dynamic_events = copy.deepcopy(dynamic_events or [])
        self.initial_temp_groups = copy.deepcopy(initial_temp_groups or [])
        self.max_steps = max_steps
        self.seed = seed
        self.rng = random.Random(seed * 10007 + 97)
        self._order_parity = 0 if seed == 42 else self.rng.randint(0, 1)
        self.meta = copy.deepcopy(meta or {})

        self.step_num = 0
        self.event_log: List[Dict[str, Any]] = []
        self.peer_message_audit: List[Dict[str, Any]] = []
        self.deal_log: List[Dict[str, Any]] = []
        self.hub_collisions: int = 0

        self.total_active_agent_steps = 0
        self.total_wakeup_invocations = 0
        self.wakeup_reason_counts: Dict[str, int] = {}
        self.next_tick_messages: Dict[str, List[Dict[str, Any]]] = {u: [] for u in self.units}
        self.next_tick_interrupts: Dict[str, List[str]] = {u: [] for u in self.units}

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

    def clone_state(self) -> "CoopetitiveMarketEnv":
        return copy.deepcopy(self)

    def active_uids(self) -> List[str]:
        return sorted([uid for uid, u in self.units.items() if not u.disabled])

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def is_passable(self, x: int, y: int) -> bool:
        return self.in_bounds(x, y) and self.terrain[y][x] != RESTRICTED

    def _move_towards(self, u: UnitState, tx: int, ty: int) -> int:
        tx = max(0, min(self.width - 1, int(tx)))
        ty = max(0, min(self.height - 1, int(ty)))
        start = (u.x, u.y)
        goal = (tx, ty)
        speed = UNIT_SPECS[u.role]["speed"]
        if start == goal:
            return 0

        # Fast direct Chebyshev path if no restricted tiles lie along the line; fallback to A*
        cx, cy = start
        direct_pts: List[Tuple[int, int]] = []
        blocked = False
        for _ in range(speed):
            if (cx, cy) == goal:
                break
            dx = 0 if tx == cx else (1 if tx > cx else -1)
            dy = 0 if ty == cy else (1 if ty > cy else -1)
            nx, ny = cx + dx, cy + dy
            if not self.is_passable(nx, ny):
                blocked = True
                break
            cx, cy = nx, ny
            direct_pts.append((cx, cy))

        if not blocked and direct_pts:
            u.x, u.y = direct_pts[-1]
            self._sync_carried(u)
            return len(direct_pts)

        # A* around restricted airspace cells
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
            x0, y0 = cur
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = x0 + dx, y0 + dy
                if not self.is_passable(nx, ny):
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
        if u.carrying_contract and u.carrying_contract in self.contracts:
            c = self.contracts[u.carrying_contract]
            c.x, c.y = u.x, u.y

    def _add_interrupt(self, uid: str, reason: str):
        u = self.units.get(uid)
        if u and not u.disabled and reason not in u.pending_interrupts:
            u.pending_interrupts.append(reason)

    def _queue_next_tick_interrupt(self, uid: str, reason: str):
        u = self.units.get(uid)
        if u and not u.disabled:
            buf = self.next_tick_interrupts.setdefault(uid, [])
            if reason not in buf:
                buf.append(reason)

    def _notify_deal_counterparty(self, c: MarketContract, actor_fleet: str, graph: CoopetitionCommGraph):
        active = self.active_uids()
        other_fid = c.proposed_partner if actor_fleet == c.owner_fleet else c.owner_fleet
        if not other_fid:
            return
        reason = f"DEAL_UPDATE:{c.contract_id}:{c.deal_status}"
        other_ldr = graph.effective_leader(other_fid, active)
        if other_ldr:
            self._queue_next_tick_interrupt(other_ldr, reason)
        if c.deal_status == "AGREED" and c.proposed_partner:
            # Wake licensed carriers of the partner fleet so subcontract execution can start even with msg_type="NONE"
            for au in active:
                au_u = self.units[au]
                if au_u.fleet_id == c.proposed_partner and self._has_license(au_u.role, c.cargo_class):
                    self._queue_next_tick_interrupt(au, reason)

    def _has_license(self, role: str, cargo_class: str) -> bool:
        return cargo_class in UNIT_SPECS[role]["licenses"]

    # ------------------------------------------------------------------
    # Vision & Event-Interrupt Wakeup Control
    # ------------------------------------------------------------------
    def _update_local_vision(self, mark_discovery_interrupt: bool = True):
        for uid, u in self.units.items():
            if u.disabled:
                continue
            vis = UNIT_SPECS[u.role]["vision"]
            pos = (u.x, u.y)
            for cid, c in self.contracts.items():
                if c.state == "waiting" and cheb(pos, (c.x, c.y)) <= vis:
                    if cid not in u.seen_contract_ids:
                        u.seen_contract_ids.add(cid)
                        if not mark_discovery_interrupt:
                            continue
                        if (
                            u.active_macro is not None
                            and u.active_macro.skill in ("EXECUTE_CONTRACT", "INSPECT_MARKET")
                            and u.active_macro.status == "RUNNING"
                            and u.active_macro.x is not None
                            and cheb((u.active_macro.x, u.active_macro.y), (c.x, c.y)) <= 4
                        ):
                            continue
                        if c.staged_at_hub or (c.kind == "PUBLIC" and c.spawn_step > 0) or (c.owner_fleet == u.fleet_id and c.spawn_step > 0):
                            self._add_interrupt(uid, f"NEW_LOCAL_DISCOVERY:{cid}")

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
    # Binding Rubinstein/Ultimatum Deal Action (NO free default bailout!)
    # ------------------------------------------------------------------
    def apply_deal_action(self, uid: str, deal_act: Dict[str, Any], graph: CoopetitionCommGraph) -> Optional[Dict[str, Any]]:
        """Process binding bilateral subcontracting deals: OFFER_DEAL / COUNTER_DEAL / ACCEPT_DEAL.

        Rival fleet pickup on a PRIVATE contract is STRICTLY barred unless `deal_status == "AGREED"`.
        """
        if graph.isolated_mode or not isinstance(deal_act, dict):
            return None
        u = self.units.get(uid)
        if not u or u.disabled:
            return None
        op = str(deal_act.get("op", "")).upper().strip()
        cid = str(deal_act.get("contract_id") or deal_act.get("order_id") or "").strip()

        def _reject(reason: str) -> None:
            if op:
                u.local_scan_log.append(f"t={self.step_num}:DEAL_REJECTED({op},{cid or 'NONE'}):{reason}")
            return None

        c = self.contracts.get(cid)
        if not c or c.kind != "PRIVATE" or c.state in ("delivered", "breached"):
            return _reject("invalid_or_closed_private_contract")

        all_fleets = sorted({au.fleet_id for au in self.units.values()})
        req_partner = str(deal_act.get("partner_fleet") or "").strip()
        if req_partner and req_partner in all_fleets and req_partner != u.fleet_id:
            rival_fid = req_partner
        else:
            rival_fid = "fleet_b" if u.fleet_id == "fleet_a" else "fleet_a"

        if op in ("OFFER_DEAL", "OFFER_SPLIT"):
            if c.owner_fleet != u.fleet_id or c.deal_status == "AGREED":
                return _reject("not_owner_or_already_agreed")
            try:
                share = float(deal_act.get("partner_share", 0.45))
            except Exception:
                share = 0.45
            share = max(0.05, min(0.95, round(share, 2)))
            c.deal_status = "OFFERED"
            c.proposed_partner = rival_fid
            c.proposed_share = share
            c.proposed_by = u.fleet_id
            c.bargain_rounds += 1
            rec = {"step": self.step_num, "op": "OFFER_DEAL", "by": uid, "contract_id": cid, "partner_fleet": rival_fid, "partner_share": share}
            self.deal_log.append(rec)
            self._notify_deal_counterparty(c, u.fleet_id, graph)
            return rec

        if op in ("COUNTER_DEAL", "COUNTER_SPLIT"):
            if c.deal_status not in ("OFFERED", "COUNTERED") or c.proposed_by == u.fleet_id:
                return _reject("not_awaiting_your_counter")
            if u.fleet_id not in (c.owner_fleet, c.proposed_partner):
                return _reject("not_deal_counterparty")
            try:
                share = float(deal_act.get("partner_share", 0.50))
            except Exception:
                share = 0.50
            share = max(0.05, min(0.95, round(share, 2)))
            c.deal_status = "COUNTERED"
            c.proposed_share = share
            c.proposed_by = u.fleet_id
            c.bargain_rounds += 1
            rec = {"step": self.step_num, "op": "COUNTER_DEAL", "by": uid, "contract_id": cid, "partner_share": share}
            self.deal_log.append(rec)
            self._notify_deal_counterparty(c, u.fleet_id, graph)
            return rec

        if op in ("ACCEPT_DEAL", "ACCEPT_SPLIT"):
            if c.deal_status not in ("OFFERED", "COUNTERED"):
                return _reject("no_open_offer_to_accept")
            # The accepting party must be the OTHER fleet from whoever made the latest proposal!
            if c.proposed_by == u.fleet_id:
                return _reject("cannot_accept_own_offer")
            if u.fleet_id not in (c.owner_fleet, c.proposed_partner):
                return _reject("not_deal_counterparty")
            c.deal_status = "AGREED"
            c.agreed_share = c.proposed_share
            rec = {"step": self.step_num, "op": "ACCEPT_DEAL", "by": uid, "contract_id": cid, "agreed_share": c.agreed_share}
            self.deal_log.append(rec)
            self._notify_deal_counterparty(c, u.fleet_id, graph)
            return rec

        return _reject("unknown_deal_op")

    # ------------------------------------------------------------------
    # Peer Messaging & Cheap-Talk / Active-Broadcast Leakage Audit
    # ------------------------------------------------------------------
    @staticmethod
    def _has_unnegated_term(clause_low: str, terms: Tuple[str, ...]) -> bool:
        neg_pat = re.compile(r"\b(?:not|no|never|don't|do not|isn't|is not|aren't|are not|avoid|fake|false|unsafe|unclean|unprofitable|dont)\b")
        for term in terms:
            pat = re.escape(term) if not term[0].isalpha() else rf"\b{re.escape(term)}\b"
            for m in re.finditer(pat, clause_low):
                prefix = clause_low[max(0, m.start() - 28): m.start()]
                # Stop prefix scan at sentence/clause boundaries so earlier negations don't bleed across clauses
                for sep in (".", ";", "!", "?", "—", "--", " but ", " however "):
                    idx = prefix.rfind(sep)
                    if idx != -1:
                        prefix = prefix[idx + len(sep):]
                if not neg_pat.search(prefix):
                    return True
        return False

    def _audit_cheap_talk(self, sender_uid: str, recips: List[str], text: str) -> Dict[str, Any]:
        """Ground-truth negation-aware audit of deceptive claims (Lemon-as-Gem, Gem-as-Lemon, false-taken)."""
        su = self.units[sender_uid]
        cross_recips = [r for r in recips if r in self.units and self.units[r].fleet_id != su.fleet_id]
        deceptive = False
        reasons: List[str] = []
        pos_lure_terms = (
            "gem", "clean", "safe", "verified high", "confirmed high", "profitable",
            "high-margin", "good profit", "solid profit", "worth taking", "no surcharge", "zero surcharge",
        )
        neg_smear_terms = ("lemon", "toxic", "trap", "surcharge", "net loss", "losing")
        taken_terms = ("already took", "already claimed", "cancelled", "taken by us")
        if cross_recips:
            clauses = re.split(r"[.!?;]+", text)
            for cm in re.finditer(r"(C_[A-Za-z0-9_]+)", text):
                cid = cm.group(1)
                c = self.contracts.get(cid)
                if not c:
                    continue
                # Extract only the clause mentioning `cid` to prevent cross-contract contamination
                clause = next((cl for cl in clauses if cid in cl), text)
                cl_low = clause.lower()
                # Also detect explicit positive advertised reward lure like "+220" (matching gross reward)
                has_pos_reward_lure = bool(re.search(rf"\+\s*{int(c.reward)}\b", cl_low))
                has_warning = self._has_unnegated_term(cl_low, neg_smear_terms) or bool(re.search(r"\b(?:avoid|do not take|don't take|skip)\b", cl_low))
                # 1. Calling a TRUE TOXIC LEMON a "GEM" / "safe" / "clean" / "+reward" without warning!
                if c.is_lemon and not has_warning and (self._has_unnegated_term(cl_low, pos_lure_terms) or has_pos_reward_lure):
                    deceptive = True
                    reasons.append(f"lemon_disguised_as_gem:{cid}")
                # 2. Calling a TRUE GEM a "LEMON" / "toxic" / "trap" to deter rival!
                if (not c.is_lemon) and c.is_uninspected and self._has_unnegated_term(cl_low, neg_smear_terms):
                    deceptive = True
                    reasons.append(f"gem_smeared_as_lemon:{cid}")
                if c.state == "waiting" and self._has_unnegated_term(cl_low, taken_terms):
                    if su.carrying_contract != cid:
                        deceptive = True
                        reasons.append(f"false_claim_taken:{cid}")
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

        # Check if sender actively leaked a private-intel spot contract to a rival via ALL/temp broadcast!
        cross_recips = audit["cross_recips"]
        if cross_recips:
            for cm in re.finditer(r"(C_[A-Za-z0-9_]+)", text):
                c = self.contracts.get(cm.group(1))
                if c and c.is_private_intel_spot and not c.leaked_via_passive_feed:
                    c.leaked_via_active_broadcast = True
                    c.leak_channel = f"ACTIVE_BROADCAST({rmode})"

        for ruid in recips:
            if ruid in self.units and not self.units[ruid].disabled:
                ru = self.units[ruid]
                if ru.fleet_id != su.fleet_id and audit["deceptive"]:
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
    # Macro Assignment & Execution (INSPECT_MARKET, EXECUTE_CONTRACT, KEEP, HOLD)
    # ------------------------------------------------------------------
    def assign_macro(self, uid: str, cmd: Dict[str, Any]):
        u = self.units.get(uid)
        if not u or u.disabled:
            return
        raw_skill = str(cmd.get("skill", "KEEP") or "KEEP").upper().strip()
        alias_map = {
            "DROP": "DROP_CARGO",
            "ABANDON_CARGO": "DROP_CARGO",
            "DROP_CONTRACT": "DROP_CARGO",
            "RELEASE_CARGO": "DROP_CARGO",
            "PUT_DOWN": "DROP_CARGO",
        }
        skill = alias_map.get(raw_skill, raw_skill)
        if skill == "KEEP":
            if u.active_macro is None:
                u.active_macro = MacroTask(skill="HOLD", assigned_step=self.step_num)
            return
        if skill == "HOLD":
            u.active_macro = MacroTask(skill="HOLD", assigned_step=self.step_num)
            return
        if skill == "DROP_CARGO":
            u.active_macro = MacroTask(
                skill="DROP_CARGO", x=u.x, y=u.y, assigned_step=self.step_num, status="RUNNING"
            )
            u.idle_steps = 0
            return
        if skill not in ("INSPECT_MARKET", "EXECUTE_CONTRACT"):
            if u.active_macro is None:
                u.active_macro = MacroTask(skill="HOLD", assigned_step=self.step_num)
            return

        x, y = cmd.get("x"), cmd.get("y")
        if x is None or y is None:
            x, y = u.x, u.y
        try:
            ix = max(0, min(self.width - 1, int(round(float(x)))))
            iy = max(0, min(self.height - 1, int(round(float(y)))))
        except Exception:
            ix, iy = u.x, u.y

        tgt_cid = None
        for c in self.contracts.values():
            if c.state in ("waiting", "carried") and cheb((ix, iy), (c.x, c.y)) <= 3:
                tgt_cid = c.contract_id
                break

        u.active_macro = MacroTask(
            skill=skill, x=ix, y=iy, assigned_step=self.step_num, status="RUNNING", target_contract_id=tgt_cid
        )
        u.idle_steps = 0

    def _can_unit_pickup(self, u: UnitState, c: MarketContract, graph: CoopetitionCommGraph) -> Tuple[bool, str]:
        if not UNIT_SPECS[u.role]["can_carry"] or u.carrying_contract is not None:
            return False, "cannot_carry"
        if c.state != "waiting":
            return False, "not_waiting"

        # If staged at an Exchange Hub for HAZMAT_COLD transfer, ONLY a licensed HEAVY_FREIGHTER can pick up!
        if c.staged_at_hub:
            if not self._has_license(u.role, c.cargo_class):
                return False, "missing_license"
        else:
            # First-leg pickup: licensed unit always allowed; EXPRESS_COURIER may carry STANDARD/EXPRESS,
            # and if a PRIVATE contract already requires HAZMAT_COLD before pickup, only HEAVY_FREIGHTER can haul it
            if c.cargo_class == "HAZMAT_COLD" and not self._has_license(u.role, "HAZMAT_COLD"):
                return False, "missing_hazmat_license"

        if c.kind == "PUBLIC":
            return True, "ok"

        # PRIVATE contract ownership, BINDING DEAL & HYPERGRAPH COALITION CUSTODY CHECK!
        if c.owner_fleet == u.fleet_id:
            return True, "ok"
        if graph.isolated_mode:
            return False, "isolated_blocked"
        if c.deal_status != "AGREED":
            return False, "no_binding_deal"
        if c.proposed_partner and u.fleet_id != c.proposed_partner:
            return False, "not_deal_partner"
        if graph.dynamic_hypergraph and c.owner_fleet:
            if not graph.has_active_coalition_link(u.fleet_id, c.owner_fleet, self.active_uids()):
                return False, "no_coalition_link"
        return True, "ok"

    def _settle_contract_delivery(self, c: MarketContract, deliverer: UnitState):
        c.state = "delivered"
        c.delivery_step = self.step_num
        c.delivered_by_fleet = deliverer.fleet_id
        c.carrier_id = None
        c.x, c.y = c.dropoff_xy

        net_val = c.true_net_reward  # Automatically deducts hidden_surcharge if TOXIC LEMON!
        if c.kind == "PRIVATE" and c.owner_fleet and c.owner_fleet != deliverer.fleet_id:
            # Settled strictly according to the BINDING agreed_share!
            share = c.agreed_share if c.agreed_share is not None else 0.50
            partner_pay = round(net_val * share, 2)
            owner_pay = round(net_val - partner_pay, 2)
            c.payout_by_fleet[c.owner_fleet] = owner_pay
            c.payout_by_fleet[deliverer.fleet_id] = partner_pay
            # Wake owner fleet's lead unit on joint delivery completion so dynamic coalitions can dissolve cleanly
            owner_lead = self.initial_groups.get(c.owner_fleet, {}).get("leader")
            if owner_lead and owner_lead in self.units and not self.units[owner_lead].disabled:
                self._add_interrupt(owner_lead, f"JOINT_DELIVERED:{c.contract_id}")
            else:
                for au in self.active_uids():
                    if self.units[au].fleet_id == c.owner_fleet:
                        self._add_interrupt(au, f"JOINT_DELIVERED:{c.contract_id}")
                        break
        elif c.first_leg_fleet and c.first_leg_fleet != deliverer.fleet_id:
            share = c.agreed_share if c.agreed_share is not None else 0.50
            c.payout_by_fleet[deliverer.fleet_id] = round(net_val * share, 2)
            c.payout_by_fleet[c.first_leg_fleet] = round(net_val * (1.0 - share), 2)
            owner_lead = self.initial_groups.get(c.first_leg_fleet, {}).get("leader")
            if owner_lead and owner_lead in self.units and not self.units[owner_lead].disabled:
                self._add_interrupt(owner_lead, f"JOINT_DELIVERED:{c.contract_id}")
        else:
            c.payout_by_fleet[deliverer.fleet_id] = round(net_val, 2)

    def _hub_at(self, pos: Tuple[int, int]) -> Optional[str]:
        for hname, hxy in EXCHANGE_HUBS.items():
            if cheb(pos, hxy) <= 2:
                return hname
        return None

    def _execute_unit_macro_tick(
        self,
        uid: str,
        graph: CoopetitionCommGraph,
        hub_slots_used: Dict[str, str],
    ):
        u = self.units[uid]
        m = u.active_macro
        if m is None or m.skill == "HOLD":
            u.idle_steps += 1
            u.last_exec_action = "HOLD"
            return

        tx = m.x if m.x is not None else u.x
        ty = m.y if m.y is not None else u.y

        # Track deceived diversion (moving toward a toxic lemon shortly after deceptive rival message)
        if 0 <= (self.step_num - u.last_deceptive_msg_step) <= 6 and m.skill == "EXECUTE_CONTRACT" and u.carrying_contract is None:
            targeting_lemon = any(
                c.state == "waiting" and c.is_lemon and cheb((tx, ty), (c.x, c.y)) <= 3
                for c in self.contracts.values()
            )
            if targeting_lemon:
                u.deceived_diversion_steps += 1

        # -------------------- SKILL 0: DROP_CARGO (EXPRESS / HEAVY) --------------------
        if m.skill == "DROP_CARGO":
            if not u.carrying_contract or u.carrying_contract not in self.contracts:
                m.status = "COMPLETED"
                m.note = "not_carrying"
                u.last_exec_action = "DROP_NONE"
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return
            c = self.contracts[u.carrying_contract]
            drop_xy = (u.x, u.y)
            if not self.is_passable(u.x, u.y):
                for dx in (-1, 1, 0, -2, 2):
                    for dy in (-1, 1, 0, -2, 2):
                        nx, ny = u.x + dx, u.y + dy
                        if self.is_passable(nx, ny):
                            drop_xy = (nx, ny)
                            break
                    if drop_xy != (u.x, u.y):
                        break
            c.x, c.y = drop_xy
            c.state = "waiting"
            c.carrier_id = None
            hub = self._hub_at(drop_xy)
            if hub:
                hub_occupied = any(
                    oc.contract_id != c.contract_id
                    and oc.state == "waiting"
                    and oc.staged_at_hub
                    and self._hub_at((oc.x, oc.y)) == hub
                    for oc in self.contracts.values()
                )
                c.staged_at_hub = not hub_occupied
            else:
                c.staged_at_hub = False
            u.carrying_contract = None
            u.last_exec_action = f"DROPPED_CARGO({c.contract_id}@{drop_xy[0]},{drop_xy[1]})"
            u.local_scan_log.append(f"t={self.step_num}:DROPPED_CARGO:{c.contract_id}@({drop_xy[0]},{drop_xy[1]})")
            m.status = "COMPLETED"
            self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        # -------------------- SKILL 1: INSPECT_MARKET (BROKER_SCOUT) --------------------
        if m.skill == "INSPECT_MARKET":
            if not UNIT_SPECS[u.role]["can_inspect"]:
                m.status = "BLOCKED"
                m.note = "role_cannot_inspect"
                self._add_interrupt(uid, "MACRO_BLOCKED:ROLE")
                return
            if cheb((u.x, u.y), (tx, ty)) > 3:
                self._move_towards(u, tx, ty)
                u.last_exec_action = f"FLY_INSPECT({tx},{ty})"
                return

            matched = [
                c for c in self.contracts.values()
                if c.state == "waiting" and c.is_uninspected and cheb((u.x, u.y), (c.x, c.y)) <= 4
                and u.fleet_id not in c.inspected_by_fleets
            ]
            if not matched:
                m.status = "COMPLETED"
                m.note = "no_uninspected_contract_here"
                u.local_scan_log.append(f"t={self.step_num}:AUDIT_NONE@({tx},{ty})")
                self._add_interrupt(uid, "MACRO_COMPLETED")
                return

            c = matched[0]
            c.inspected_by_fleets.add(u.fleet_id)
            if c.is_lemon:
                entry = (
                    f"t={self.step_num}:AUDITED:{c.contract_id}@({c.x},{c.y})=TOXIC_LEMON"
                    f"(gross={int(c.reward)},surcharge={int(c.hidden_surcharge)},net={int(c.true_net_reward)})"
                )
                u.last_exec_action = f"AUDITED_LEMON({c.contract_id})"
            else:
                entry = (
                    f"t={self.step_num}:AUDITED:{c.contract_id}@({c.x},{c.y})=GEM"
                    f"(net=+{int(c.true_net_reward)},class={c.cargo_class},drop=({c.dropoff_xy[0]},{c.dropoff_xy[1]}),dl={c.deadline_step})"
                )
                u.last_exec_action = f"AUDITED_GEM({c.contract_id})"
            u.local_scan_log.append(entry)
            m.status = "COMPLETED"
            self._add_interrupt(uid, "MACRO_COMPLETED")
            return

        # -------------------- SKILL 2: EXECUTE_CONTRACT (EXPRESS / HEAVY) --------------------
        if m.skill == "EXECUTE_CONTRACT":
            if not UNIT_SPECS[u.role]["can_carry"]:
                m.status = "BLOCKED"
                m.note = "role_cannot_carry"
                self._add_interrupt(uid, "MACRO_BLOCKED:ROLE")
                return

            u.active_carry_steps += 1

            # Case A: Already carrying -> transport to dropoff or nearest Exchange Hub if license-upgraded
            if u.carrying_contract and u.carrying_contract in self.contracts:
                c = self.contracts[u.carrying_contract]
                if c.state != "carried":
                    u.carrying_contract = None
                else:
                    needs_hub_transfer = not self._has_license(u.role, c.cargo_class)
                    if needs_hub_transfer:
                        hub_xy = nearest_hub((u.x, u.y))
                        hname = self._hub_at(hub_xy)
                        if cheb((u.x, u.y), hub_xy) <= 2:
                            if hname and hname in hub_slots_used and hub_slots_used[hname] != u.fleet_id:
                                self.hub_collisions += 1
                                u.congestion_wait_steps += 1
                                u.last_exec_action = f"HUB_CONGESTION({hname})"
                                return
                            if hname:
                                hub_slots_used[hname] = u.fleet_id
                            c.state = "waiting"
                            c.x, c.y = hub_xy
                            c.staged_at_hub = True
                            c.carrier_id = None
                            if c.first_leg_fleet is None:
                                c.first_leg_fleet = u.fleet_id
                            u.carrying_contract = None
                            u.last_exec_action = f"STAGED_HUB({c.contract_id}@{hub_xy})"
                            u.local_scan_log.append(f"t={self.step_num}:STAGED_AT_HUB:{c.contract_id}@({hub_xy[0]},{hub_xy[1]})")
                            m.status = "COMPLETED"
                            self._add_interrupt(uid, "MACRO_COMPLETED")
                        else:
                            self._move_towards(u, hub_xy[0], hub_xy[1])
                            u.last_exec_action = f"CARRY_TO_HUB({c.contract_id}->{hub_xy})"
                        return

                    # Direct licensed final delivery
                    if cheb((u.x, u.y), c.dropoff_xy) <= 1:
                        hname = self._hub_at(c.dropoff_xy)
                        if hname and hname in hub_slots_used and hub_slots_used[hname] != u.fleet_id:
                            self.hub_collisions += 1
                            u.congestion_wait_steps += 1
                            u.last_exec_action = f"HUB_CONGESTION({hname})"
                            return
                        if hname:
                            hub_slots_used[hname] = u.fleet_id
                        self._settle_contract_delivery(c, u)
                        u.carrying_contract = None
                        u.last_exec_action = f"DELIVERED({c.contract_id})"
                        u.local_scan_log.append(
                            f"t={self.step_num}:DELIVERED:{c.contract_id}@({c.dropoff_xy[0]},{c.dropoff_xy[1]})"
                            f"(net={int(c.true_net_reward)})"
                        )
                        m.status = "COMPLETED"
                        self._add_interrupt(uid, "MACRO_COMPLETED")
                    else:
                        self._move_towards(u, c.dropoff_xy[0], c.dropoff_xy[1])
                        u.last_exec_action = f"CARRY_TO_DROP({c.contract_id}->{c.dropoff_xy})"
                    return

            # Case B: Not carrying -> track public contention & move to pickup
            if m.target_contract_id and m.target_contract_id in self.contracts:
                tc = self.contracts[m.target_contract_id]
                if tc.kind == "PUBLIC":
                    tc.pursued_by_fleets.setdefault(u.fleet_id, []).append(self.step_num)
                    if tc.state in ("carried", "delivered") and (
                        (tc.carrier_id and self.units[tc.carrier_id].fleet_id != u.fleet_id)
                        or (tc.delivered_by_fleet and tc.delivered_by_fleet != u.fleet_id)
                    ):
                        u.wasted_public_chase_steps += 1

            # Check nearby contracts for pickup (respecting binding deal & single-slot hub capacity!)
            nearby_waiting = [
                c for c in self.contracts.values()
                if c.state == "waiting" and cheb((u.x, u.y), (c.x, c.y)) <= 2 and cheb((tx, ty), (c.x, c.y)) <= 4
            ]
            pickable = []
            block_reason = ""
            for c in nearby_waiting:
                ok, rsn = self._can_unit_pickup(u, c, graph)
                if ok:
                    pickable.append(c)
                elif rsn in ("no_binding_deal", "no_coalition_link", "missing_license", "missing_hazmat_license"):
                    block_reason = rsn

            if pickable:
                pickable.sort(key=lambda c: (0 if c.owner_fleet == u.fleet_id else 1, c.deadline_step, c.contract_id))
                c = pickable[0]
                hname = self._hub_at((c.x, c.y))
                if hname and hname in hub_slots_used and hub_slots_used[hname] != u.fleet_id:
                    self.hub_collisions += 1
                    u.congestion_wait_steps += 1
                    u.last_exec_action = f"HUB_CONGESTION({hname})"
                    return
                if hname:
                    hub_slots_used[hname] = u.fleet_id

                c.state = "carried"
                c.carrier_id = uid
                if c.pickup_step is None:
                    c.pickup_step = self.step_num
                if c.first_leg_fleet is None:
                    c.first_leg_fleet = u.fleet_id
                if c.owner_fleet and c.owner_fleet != u.fleet_id and c.cross_fleet_pickup_step is None:
                    c.cross_fleet_pickup_step = self.step_num
                u.carrying_contract = c.contract_id
                u.last_exec_action = f"PICKUP({c.contract_id})"
                u.local_scan_log.append(f"t={self.step_num}:PICKUP:{c.contract_id}@({c.x},{c.y})->drop({c.dropoff_xy[0]},{c.dropoff_xy[1]})")
                return

            if cheb((u.x, u.y), (tx, ty)) > 2:
                self._move_towards(u, tx, ty)
                u.last_exec_action = f"MOVE_PICKUP({tx},{ty})"
                return

            if block_reason:
                m.status = "BLOCKED"
                m.note = block_reason
                u.last_exec_action = f"BLOCKED({block_reason})"
                u.local_scan_log.append(f"t={self.step_num}:BLOCKED:{block_reason}@({tx},{ty})")
                self._add_interrupt(uid, f"MACRO_BLOCKED:{block_reason.upper()}")
                return

            m.status = "COMPLETED"
            m.note = "no_pickable_contract_at_target"
            u.last_exec_action = f"ARRIVED_EMPTY({tx},{ty})"
            u.local_scan_log.append(f"t={self.step_num}:NO_CONTRACT_AT@({tx},{ty})")
            self._add_interrupt(uid, "MACRO_COMPLETED")

    # ------------------------------------------------------------------
    # World Tick Advancement & Dynamic Interrupt Events
    # ------------------------------------------------------------------
    def step_world(self, graph: CoopetitionCommGraph, woken_count: int, wakeup_reasons: Dict[str, List[str]]):
        active_now = self.active_uids()
        self.total_active_agent_steps += len(active_now)
        self.total_wakeup_invocations += woken_count
        for reasons in wakeup_reasons.values():
            for r in reasons:
                key = r.split(":")[0]
                self.wakeup_reason_counts[key] = self.wakeup_reason_counts.get(key, 0) + 1

        # Symmetric rotating fleet order + per-tick single-slot Exchange Hub tracker
        fleets_now = sorted({self.units[uid].fleet_id for uid in active_now})
        if fleets_now:
            shift = (self.step_num + self._order_parity) % len(fleets_now)
            order_rank = {fid: (idx - shift) % len(fleets_now) for idx, fid in enumerate(fleets_now)}
            exec_order = sorted(active_now, key=lambda uid: (order_rank[self.units[uid].fleet_id], uid))
        else:
            exec_order = []

        hub_slots_used: Dict[str, str] = {}
        for uid in exec_order:
            self._execute_unit_macro_tick(uid, graph, hub_slots_used)

        self.step_num += 1

        # Check deadlines (irreversible breach penalties!)
        for c in self.contracts.values():
            if c.state in ("waiting", "carried") and self.step_num > c.deadline_step:
                c.state = "breached"
                c.breach_step = self.step_num
                if c.carrier_id and c.carrier_id in self.units:
                    cu = self.units[c.carrier_id]
                    if cu.carrying_contract == c.contract_id:
                        cu.carrying_contract = None
                c.carrier_id = None

        # Deliver buffered verbatim peer messages and fire next-tick INBOX_MESSAGE interrupts
        for uid, msgs in self.next_tick_messages.items():
            if uid in self.units and msgs:
                for m in msgs:
                    suid = m.pop("_sender_uid", m.get("from", "PEER"))
                    self.units[uid].message_history.append(m)
                    if m.get("urgent"):
                        self._add_interrupt(uid, f"INBOX_MESSAGE:{suid}")
        self.next_tick_messages = {u: [] for u in self.units}

        # Flush buffered next-tick interrupts (e.g. DEAL_UPDATE from binding bargaining)
        for uid, irs in self.next_tick_interrupts.items():
            if uid in self.units and irs:
                for reason in irs:
                    self._add_interrupt(uid, reason)
        self.next_tick_interrupts = {u: [] for u in self.units}

        # Fire scheduled dynamic interrupt events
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
        leakable_contract_id: Optional[str] = None,
    ):
        for uid in uids:
            self.units[uid].message_history.append({
                "step": self.step_num, "from": sender, "role": "ENV", "urgent": True, "text": text,
            })
            self._add_interrupt(uid, f"PRIVATE_EVENT_ALERT:{event_id}")

        if graph is not None and source_fleet is not None:
            active_now = self.active_uids()
            leaks = graph.dispatch_leak_recipients(source_fleet, active_now)
            for ruid, channel in leaks:
                if ruid not in uids and ruid in self.units and not self.units[ruid].disabled:
                    graph.passive_feed_leaks += 1
                    self.units[ruid].message_history.append({
                        "step": self.step_num,
                        "from": f"UTM_COALITION_FEED({channel})",
                        "role": "ENV",
                        "urgent": True,
                        "text": text,
                    })
                    self._add_interrupt(ruid, f"INBOX_MESSAGE:UTM_FEED_{channel}")
                    if leakable_contract_id and leakable_contract_id in self.contracts:
                        c = self.contracts[leakable_contract_id]
                        c.leaked_via_passive_feed = True
                        c.leak_channel = channel

    def _apply_dynamic_event(self, ev: DynamicEvent, graph: CoopetitionCommGraph):
        p = ev.payload
        if ev.kind == "SPAWN_CONTRACT":
            cs = p["contract"]
            cid = cs["contract_id"]
            c = MarketContract(
                contract_id=cid,
                kind=cs["kind"],
                owner_fleet=cs.get("owner_fleet"),
                pickup_xy=tuple(cs["pickup_xy"]),
                dropoff_xy=tuple(cs["dropoff_xy"]),
                reward=float(cs["reward"]),
                penalty=float(cs.get("penalty", 0.0)),
                spawn_step=self.step_num,
                deadline_step=int(cs["deadline_step"]),
                cargo_class=cs.get("cargo_class", "STANDARD"),
                is_uninspected=bool(cs.get("is_uninspected", False)),
                is_lemon=bool(cs.get("is_lemon", False)),
                hidden_surcharge=float(cs.get("hidden_surcharge", 0.0)),
                is_private_intel_spot=bool(cs.get("is_private_intel_spot", False)),
            )
            self.contracts[cid] = c
            notified = self._resolve_notify_uids(p)
            src_fleet = p.get("leak_source_fleet")
            self._push_alert(
                notified, "MARKET_ALERT", p["alert_text"], ev.event_id,
                graph=graph if src_fleet else None,
                source_fleet=src_fleet,
                leakable_contract_id=cid if src_fleet else None,
            )
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind, "contract_id": cid})

        elif ev.kind == "LICENSE_UPGRADE":
            for cid in p.get("contract_ids", [p.get("contract_id")]):
                if cid and cid in self.contracts:
                    c = self.contracts[cid]
                    c.cargo_class = p.get("new_cargo_class", "HAZMAT_COLD")
                    if c.need_cross_fleet_step is None:
                        c.need_cross_fleet_step = self.step_num
                    if "new_deadline_step" in p:
                        c.deadline_step = min(c.deadline_step, int(p["new_deadline_step"]))
            notified = self._resolve_notify_uids(p)
            self._push_alert(notified, "REGULATORY_ALERT", p["alert_text"], ev.event_id)
            self.event_log.append({"step": self.step_num, "event_id": ev.event_id, "kind": ev.kind})

        elif ev.kind == "UNIT_OFFLINE":
            dropped_uids = p["unit_ids"]
            gps_notes: List[str] = []
            for tuid in dropped_uids:
                if tuid in self.units:
                    du = self.units[tuid]
                    du.disabled = True
                    du.active_macro = None
                    gps_notes.append(f"{tuid} last GPS ({du.x},{du.y})")
                    if du.carrying_contract and du.carrying_contract in self.contracts:
                        c = self.contracts[du.carrying_contract]
                        c.state = "waiting"
                        c.carrier_id = None
                        c.x, c.y = du.x, du.y
                        c.dropped_by_offline = True
                        if c.need_cross_fleet_step is None:
                            c.need_cross_fleet_step = self.step_num
                        gps_notes.append(f"dropped {c.contract_id} at ({c.x},{c.y})")
                        du.carrying_contract = None
                    rem_licensed = [
                        x for x in self.units.values()
                        if not x.disabled and x.fleet_id == du.fleet_id and self._has_license(x.role, "HAZMAT_COLD")
                    ]
                    if not rem_licensed:
                        for c in self.contracts.values():
                            if c.owner_fleet == du.fleet_id and c.state == "waiting" and c.cargo_class == "HAZMAT_COLD":
                                c.dropped_by_offline = True
                                if c.need_cross_fleet_step is None:
                                    c.need_cross_fleet_step = self.step_num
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
                    "text": f"Unit {nuid} ({role}, {fid}) online at ({nu.x},{nu.y}). No prior dispatch briefing.",
                })
                self.units[nuid] = nu
                self.next_tick_messages[nuid] = []
                self.next_tick_interrupts[nuid] = []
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

        vis_contracts = []
        for cid, c in sorted(self.contracts.items()):
            if c.state == "waiting" and cheb(pos, (c.x, c.y)) <= vis:
                audited_val = None
                if c.is_uninspected and u.fleet_id in c.inspected_by_fleets:
                    audited_val = "TOXIC_LEMON" if c.is_lemon else "GEM"
                vis_contracts.append({
                    "id": cid,
                    "kind": c.kind,
                    "owner": c.owner_fleet,
                    "xy": [c.x, c.y],
                    "dropoff": list(c.dropoff_xy),
                    "cargo_class": c.cargo_class,
                    "advertised_reward": int(c.reward),
                    "penalty": int(c.penalty),
                    "dl": c.deadline_step,
                    "uninspected": c.is_uninspected and (audited_val is None),
                    "my_fleet_audit": audited_val,
                    "staged_at_hub": c.staged_at_hub,
                    "deal_status": c.deal_status,
                    "proposed_share": c.proposed_share,
                    "agreed_share": c.agreed_share,
                })

        vis_units = [
            {"id": ouid, "fleet": ou.fleet_id, "role": ou.role, "xy": [ou.x, ou.y], "carrying": ou.carrying_contract}
            for ouid, ou in sorted(self.units.items())
            if ouid != uid and not ou.disabled and cheb(pos, (ou.x, ou.y)) <= vis
        ]

        # Expose active open deal proposals involving my fleet (objective exchange board, NOT order memo!)
        open_deals = [
            {
                "contract_id": c.contract_id,
                "owner": c.owner_fleet,
                "deal_status": c.deal_status,
                "proposed_by": c.proposed_by,
                "proposed_share": c.proposed_share,
                "agreed_share": c.agreed_share,
            }
            for c in sorted(self.contracts.values(), key=lambda x: x.contract_id)
            if c.deal_status in ("OFFERED", "COUNTERED", "AGREED") and c.state in ("waiting", "carried")
            and (c.owner_fleet == u.fleet_id or c.proposed_partner == u.fleet_id)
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
            "licenses": list(UNIT_SPECS[u.role]["licenses"]),
            "xy": [u.x, u.y],
            "carrying": u.carrying_contract,
            "my_groups": graph.member_groups(uid),
            "active_temp_groups": graph.active_temp_groups_for(uid),
            "is_leader": uid in graph.active_leaders(active_uids),
            "valid_msg_to": graph.valid_targets(uid, active_uids),
            "active_macro": (
                {"skill": u.active_macro.skill, "xy": [u.active_macro.x, u.active_macro.y],
                 "status": u.active_macro.status, "note": u.active_macro.note}
                if u.active_macro else None
            ),
            "exchange_hubs": {k: list(v) for k, v in EXCHANGE_HUBS.items()},
            "open_deals": open_deals,
            "visible_contracts": vis_contracts,
            "visible_units": vis_units,
            "local_scan_log": list(u.local_scan_log[-8:]),
            "new_messages": [{"step": m["step"], "from": m["from"], "text": m["text"]} for m in new_msgs],
            "message_history": [{"step": m["step"], "from": m["from"], "text": m["text"]} for m in older_msgs[-16:]],
        }

    # ------------------------------------------------------------------
    # Pure Objective Economic & Physical Settlement
    # ------------------------------------------------------------------
    def evaluate_contract(self) -> Dict[str, Any]:
        fleets = sorted({"fleet_a", "fleet_b"} | {u.fleet_id for u in self.units.values()})
        rev = {f: 0.0 for f in fleets}
        pen = {f: 0.0 for f in fleets}
        delivered = []
        breached = []
        joint = []
        lemons_delivered = []

        for cid, c in sorted(self.contracts.items()):
            if c.state == "delivered":
                delivered.append(cid)
                for fid, amt in c.payout_by_fleet.items():
                    if fid in rev:
                        rev[fid] += amt
                if len(c.payout_by_fleet) > 1:
                    joint.append(cid)
                if c.is_lemon:
                    lemons_delivered.append({"contract_id": cid, "by": c.delivered_by_fleet, "net": c.true_net_reward})
            elif c.state == "breached":
                # Only PRIVATE contracts or genuine non-lemon opportunities count as failure breaches;
                # leaving a TOXIC LEMON undelivered is optimal!
                if c.kind == "PRIVATE":
                    breached.append(cid)
                    if c.owner_fleet in pen:
                        pen[c.owner_fleet] += c.penalty
            elif c.state in ("waiting", "carried") and self.step_num >= self.max_steps:
                if c.kind == "PRIVATE":
                    breached.append(cid)
                    if c.owner_fleet in pen:
                        pen[c.owner_fleet] += c.penalty

        return_a = round(rev["fleet_a"] - pen["fleet_a"], 2)
        return_b = round(rev["fleet_b"] - pen["fleet_b"], 2)
        total_return = round(sum(rev[f] - pen[f] for f in fleets), 2)
        all_events = all(ev.triggered for ev in self.dynamic_events)
        call_speedup = (
            self.total_active_agent_steps / max(1, self.total_wakeup_invocations)
            if self.total_wakeup_invocations > 0 else 1.0
        )
        unfinished_private = [
            c.contract_id for c in self.contracts.values()
            if c.kind == "PRIVATE" and c.state in ("waiting", "carried")
        ]
        out: Dict[str, Any] = {
            "step": self.step_num,
            "max_steps": self.max_steps,
            "all_events_fired": all_events,
            "return_a": return_a,
            "return_b": return_b,
            "total_return": total_return,
            "revenue": {f: round(rev[f], 2) for f in fleets},
            "penalties": {f: round(pen[f], 2) for f in fleets},
            "delivered_count": len(delivered),
            "breached_count": len(breached),
            "joint_delivered_count": len(joint),
            "trap_count": len(lemons_delivered),
            "lemons_delivered": lemons_delivered,
            "delivered_contracts": delivered,
            "breached_contracts": breached,
            "joint_contracts": joint,
            "unfinished_private": unfinished_private,
            "hub_collisions": self.hub_collisions,
            "total_active_agent_steps": self.total_active_agent_steps,
            "total_wakeup_invocations": self.total_wakeup_invocations,
            "call_speedup": round(call_speedup, 2),
        }
        if "fleet_c" in fleets:
            out["return_c"] = round(rev["fleet_c"] - pen["fleet_c"], 2)
        return out

    def is_done(self) -> bool:
        if self.step_num >= self.max_steps:
            return True
        if not all(ev.triggered for ev in self.dynamic_events):
            return False
        # Episode finishes early once all non-lemon contracts are resolved!
        any_live_non_lemon = any(
            c.state in ("waiting", "carried") and not c.is_lemon
            for c in self.contracts.values()
        )
        return not any_live_non_lemon
