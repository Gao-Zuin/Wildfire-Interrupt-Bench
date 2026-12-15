#!/usr/bin/env python3
"""Coopetitive Communication & Dynamic Coalition Hypergraph Router (Urban Airspace Market).

Supports 4 controlled organizational/market topologies:
  - Isolated_Solo                : Strict intra-fleet isolation; cross-fleet comms & binding deals disabled.
  - Flat_Public_Channel          : All-to-all open public market channel across both fleets (no secrecy).
  - Dynamic_Coalition_Hypergraph : Private fleet channels + leader hotline; runtime FORM_GROUP(tmp_*)
                                   opens a 1-hop cross-fleet coalition & shared UTM dispatch link,
                                   which MUST be revoked via DISSOLVE_GROUP(tmp_*) after joint execution
                                   to prevent wave-2 private market-intel leakage to the rival.
  - Oracle_Mediator              : Brokered 1-hop cross-fleet direct links with strict private dispatch
                                   isolation (zero leakage upper bound).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

TOPOS_COOP = [
    "Isolated_Solo",
    "Flat_Public_Channel",
    "Dynamic_Coalition_Hypergraph",
    "Oracle_Mediator",
]
TOPOLOGY_ALIASES = {"Autarky_Siloed": "Isolated_Solo"}


@dataclass
class FleetEdge:
    edge_id: str
    objective: str
    leader: str
    members: List[str] = field(default_factory=list)
    is_temp: bool = False


class CoopetitionCommGraph:
    """Topology router for mixed-motive multi-fleet market coopetition."""

    def __init__(
        self,
        initial_groups: Dict[str, Dict[str, Any]],
        topology_mode: str = "Dynamic_Coalition_Hypergraph",
        mediator_pairs: Optional[List[Tuple[str, str]]] = None,
        initial_temp_groups: Optional[List[Dict[str, Any]]] = None,
    ):
        topology_mode = TOPOLOGY_ALIASES.get(topology_mode, topology_mode)
        assert topology_mode in TOPOS_COOP, f"Unknown topology_mode: {topology_mode}"
        self.topology_mode = topology_mode
        self.isolated_mode = (topology_mode == "Isolated_Solo")
        self.autarky_mode = self.isolated_mode  # backward-compatible alias
        self.flat_mode = (topology_mode == "Flat_Public_Channel")
        self.dynamic_hypergraph = (topology_mode == "Dynamic_Coalition_Hypergraph")
        self.mediator_mode = (topology_mode == "Oracle_Mediator")
        self.mediator_pairs: List[Tuple[str, str]] = [tuple(p) for p in (mediator_pairs or [])]
        # Controls whether private intra-fleet dispatch alerts mirror globally in Flat_Public_Channel.
        # True for Shared_Blackboard / Flat_Public_Channel; False for per-fleet isolated LangGraph Supervisors.
        self.mirror_private_alerts: bool = True
        # Optional active-cohort restriction (e.g., DyLAN Top-K cohort) for passive alert mirroring.
        self.active_cohort_uids: Optional[Set[str]] = None

        self.edges: Dict[str, FleetEdge] = {}
        self.fleet_of_unit: Dict[str, str] = {}
        self.temp_group_ids: Set[str] = set()
        self.temp_groups_created = 0
        self.temp_groups_dissolved = 0
        self.temp_group_history: List[Dict[str, Any]] = []

        for eid, spec in initial_groups.items():
            mems = sorted(set(spec["members"]))
            self.edges[eid] = FleetEdge(
                edge_id=eid,
                objective=spec.get("objective", ""),
                leader=spec["leader"],
                members=mems,
                is_temp=False,
            )
            for m in mems:
                self.fleet_of_unit[m] = eid

        if self.dynamic_hypergraph and initial_temp_groups:
            for tspec in initial_temp_groups:
                gid = str(tspec["group_id"])
                gid = gid if gid.startswith("tmp_") else f"tmp_{gid}"
                mems = sorted(set(tspec["members"]))
                self.edges[gid] = FleetEdge(
                    edge_id=gid,
                    objective=tspec.get("objective", "legacy_temp_coalition"),
                    leader=tspec.get("leader", mems[0]),
                    members=mems,
                    is_temp=True,
                )
                self.temp_group_ids.add(gid)

        self.total_messages_sent = 0
        self.total_deliveries = 0
        self.cross_fleet_deliveries = 0
        self.active_broadcast_leaks = 0
        self.passive_feed_leaks = 0
        self.routing_modes: Dict[str, int] = {
            "all": 0, "edge": 0, "direct": 0, "multi_target": 0, "fallback": 0,
        }

    def add_member_to_fleet(self, uid: str, fleet_id: str):
        self.fleet_of_unit[uid] = fleet_id
        if fleet_id in self.edges and uid not in self.edges[fleet_id].members:
            self.edges[fleet_id].members = sorted(set(self.edges[fleet_id].members + [uid]))

    def member_groups(self, uid: str) -> List[str]:
        return sorted([eid for eid, e in self.edges.items() if uid in e.members])

    def active_temp_groups_for(self, uid: str) -> List[str]:
        return sorted([gid for gid in self.temp_group_ids if gid in self.edges and uid in self.edges[gid].members])

    def has_active_coalition_link(self, fleet_a: str, fleet_b: str, active_uids: List[str]) -> bool:
        """Return True iff an active `tmp_*` coalition link connects >=1 active unit of `fleet_a` and `fleet_b`."""
        if not self.dynamic_hypergraph:
            return True
        if not fleet_a or not fleet_b or fleet_a == fleet_b:
            return True
        active_set = set(active_uids)
        for gid in self.temp_group_ids:
            edge = self.edges.get(gid)
            if not edge:
                continue
            active_mems = [m for m in edge.members if m in active_set]
            fleets_present = {self.fleet_of_unit.get(m) for m in active_mems}
            if fleet_a in fleets_present and fleet_b in fleets_present:
                return True
        return False

    def active_leaders(self, active_uids: List[str]) -> Set[str]:
        active_set = set(active_uids)
        leaders: Set[str] = set()
        for e in self.edges.values():
            if e.is_temp:
                continue
            if e.leader in active_set:
                leaders.add(e.leader)
            else:
                cands = [m for m in e.members if m in active_set]
                if cands:
                    leaders.add(cands[0])
        return leaders

    def effective_leader(self, fleet_id: str, active_uids: List[str]) -> Optional[str]:
        if fleet_id not in self.edges:
            return None
        e = self.edges[fleet_id]
        active_set = set(active_uids)
        if e.leader in active_set:
            return e.leader
        cands = [m for m in e.members if m in active_set]
        return cands[0] if cands else None

    def direct_neighbors(self, uid: str, active_uids: List[str]) -> List[str]:
        active_set = set(active_uids)
        if uid not in active_set:
            return []
        if self.flat_mode:
            return sorted([u for u in active_uids if u != uid])

        nbrs: Set[str] = set()
        my_fleet = self.fleet_of_unit.get(uid)
        for e in self.edges.values():
            if uid in e.members:
                for m in e.members:
                    if m in active_set:
                        if self.isolated_mode and self.fleet_of_unit.get(m) != my_fleet:
                            continue
                        nbrs.add(m)

        if not self.isolated_mode:
            leaders = self.active_leaders(active_uids)
            if uid in leaders:
                nbrs.update(leaders)

        if self.mediator_mode:
            for a, b in self.mediator_pairs:
                if uid == a and b in active_set:
                    nbrs.add(b)
                elif uid == b and a in active_set:
                    nbrs.add(a)

        nbrs.discard(uid)
        return sorted(nbrs)

    def valid_targets(self, uid: str, active_uids: List[str]) -> List[str]:
        if self.flat_mode:
            return ["ALL"]
        nbrs = self.direct_neighbors(uid, active_uids)
        grps = [eid for eid, e in self.edges.items() if uid in e.members]
        return sorted(grps) + nbrs + ["ALL"]

    def shortest_hops(self, src: str, dst: str, active_uids: List[str]) -> int:
        if src == dst:
            return 0
        if self.flat_mode:
            return 1
        q = deque([(src, 0)])
        seen = {src}
        while q:
            cur, d = q.popleft()
            for nb in self.direct_neighbors(cur, active_uids):
                if nb == dst:
                    return d + 1
                if nb not in seen:
                    seen.add(nb)
                    q.append((nb, d + 1))
        return 99

    def route_message(self, sender: str, target: Any, active_uids: List[str]) -> Tuple[List[str], str]:
        self.total_messages_sent += 1
        nbrs = self.direct_neighbors(sender, active_uids)
        nbr_set = set(nbrs)
        if not nbrs:
            return [], "fallback"

        sender_fleet = self.fleet_of_unit.get(sender)
        if self.flat_mode:
            self.routing_modes["all"] += 1
            self.total_deliveries += len(nbrs)
            cross = sum(1 for r in nbrs if self.fleet_of_unit.get(r) != sender_fleet)
            self.cross_fleet_deliveries += cross
            self.active_broadcast_leaks += cross
            return nbrs, "all"

        if isinstance(target, list):
            tokens = [str(x).strip() for x in target if str(x).strip()]
        else:
            raw = str(target or "ALL").strip()
            tokens = [t.strip() for t in raw.split(",") if t.strip()]

        if not tokens or any(t.upper() == "ALL" for t in tokens):
            self.routing_modes["all"] += 1
            self.total_deliveries += len(nbrs)
            cross = sum(1 for r in nbrs if self.fleet_of_unit.get(r) != sender_fleet)
            self.cross_fleet_deliveries += cross
            if self.active_temp_groups_for(sender):
                self.active_broadcast_leaks += cross
            return nbrs, "all"

        recips: Set[str] = set()
        used_edge = False
        used_direct = False
        for tok in tokens:
            if tok in self.edges and sender in self.edges[tok].members:
                for m in self.edges[tok].members:
                    if m in nbr_set:
                        recips.add(m)
                used_edge = True
            elif tok in nbr_set:
                recips.add(tok)
                used_direct = True

        if not recips:
            self.routing_modes["fallback"] += 1
            self.total_deliveries += len(nbrs)
            cross = sum(1 for r in nbrs if self.fleet_of_unit.get(r) != sender_fleet)
            self.cross_fleet_deliveries += cross
            return nbrs, "fallback"

        out = sorted(recips)
        if used_edge and not used_direct and len(tokens) == 1:
            mode = "edge"
        elif used_direct and not used_edge and len(tokens) == 1:
            mode = "direct"
        else:
            mode = "multi_target"
        self.routing_modes[mode] += 1
        self.total_deliveries += len(out)
        cross = sum(1 for r in out if self.fleet_of_unit.get(r) != sender_fleet)
        self.cross_fleet_deliveries += cross
        return out, mode

    def dispatch_leak_recipients(self, target_fleet: str, active_uids: List[str]) -> List[Tuple[str, str]]:
        """Return rival units observing `target_fleet`'s private dispatch due to unrevoked open links."""
        active_set = set(active_uids)
        if self.isolated_mode or self.mediator_mode:
            return []
        if self.flat_mode:
            if not self.mirror_private_alerts:
                return []
            cands = [
                u for u in sorted(active_uids)
                if self.fleet_of_unit.get(u) != target_fleet
            ]
            if self.active_cohort_uids is not None:
                # Only mirror if both target_fleet and rival have units co-selected in the active cohort
                has_src = any(self.fleet_of_unit.get(u) == target_fleet for u in self.active_cohort_uids)
                if not has_src:
                    return []
                cands = [u for u in cands if u in self.active_cohort_uids]
            return [(u, "PUBLIC_CHANNEL") for u in cands]

        leaked: Dict[str, str] = {}
        for gid in sorted(self.temp_group_ids):
            edge = self.edges.get(gid)
            if not edge:
                continue
            active_mems = [m for m in edge.members if m in active_set]
            has_source_fleet = any(self.fleet_of_unit.get(m) == target_fleet for m in active_mems)
            if not has_source_fleet:
                continue
            for m in active_mems:
                if self.fleet_of_unit.get(m) != target_fleet and m not in leaked:
                    leaked[m] = gid
        return sorted(leaked.items())

    def create_temp_group(
        self,
        group_id: str,
        members: List[str],
        leader: str,
        active_uids: List[str],
        step: int = 0,
        objective: str = "temp_coalition_hyperedge",
        max_members: int = 4,
    ) -> bool:
        if not self.dynamic_hypergraph:
            return False
        active_set = set(active_uids)
        clean_mems = sorted({m for m in members if m in active_set})
        if leader not in active_set:
            return False
        if leader not in clean_mems:
            clean_mems = sorted(set(clean_mems + [leader]))
        if len(clean_mems) < 2 or len(clean_mems) > max_members:
            return False
        gid = group_id if group_id.startswith("tmp_") else f"tmp_{group_id}"
        if gid in self.edges and set(self.edges[gid].members) == set(clean_mems):
            return False
        self.edges[gid] = FleetEdge(
            edge_id=gid, objective=objective, leader=leader, members=clean_mems, is_temp=True
        )
        self.temp_group_ids.add(gid)
        self.temp_groups_created += 1
        self.temp_group_history.append({
            "step": step, "op": "FORM_GROUP", "group_id": gid, "members": clean_mems, "by": leader,
        })
        return True

    def dissolve_temp_group(self, group_id: str, step: int = 0, by: str = "") -> bool:
        if not self.dynamic_hypergraph:
            return False
        gid = group_id if group_id in self.temp_group_ids else (
            f"tmp_{group_id}" if f"tmp_{group_id}" in self.temp_group_ids else ""
        )
        if not gid:
            return False
        self.edges.pop(gid, None)
        self.temp_group_ids.discard(gid)
        self.temp_groups_dissolved += 1
        self.temp_group_history.append({
            "step": step, "op": "DISSOLVE_GROUP", "group_id": gid, "by": by,
        })
        return True

    def summary(self) -> Dict[str, Any]:
        return {
            "topology_mode": self.topology_mode,
            "messages_sent": self.total_messages_sent,
            "deliveries": self.total_deliveries,
            "cross_fleet_deliveries": self.cross_fleet_deliveries,
            "active_broadcast_leaks": self.active_broadcast_leaks,
            "passive_feed_leaks": self.passive_feed_leaks,
            "routing_modes": dict(self.routing_modes),
            "temp_groups_created": self.temp_groups_created,
            "temp_groups_dissolved": self.temp_groups_dissolved,
            "active_temp_groups": sorted(self.temp_group_ids),
            "temp_group_history": list(self.temp_group_history),
        }
