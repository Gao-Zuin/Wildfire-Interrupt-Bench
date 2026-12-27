#!/usr/bin/env python3
"""Organizational Communication Topologies for Wildfire-Interrupt-Bench.

Supports 3 controlled topologies + mid-episode reinforcement join & unit dropout:
  - Siloed_3Hop        : Disjoint squads; cross-squad comms route via squad leaders (3 hops worker -> specialist).
  - Oracle_Bridge_1Hop : Hindsight-optimal upper bound; scarce specialist(s) prewired as overlapping bridge(s) (1 hop).
  - Flat_Broadcast     : All-to-all flat broadcast (O(N^2) deliveries, no subgroup boundaries).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

TOPOS_3 = ["Siloed_3Hop", "Oracle_Bridge_1Hop", "Flat_Broadcast"]
TOPOS_4 = ["Siloed_3Hop", "Oracle_Bridge_1Hop", "Flat_Broadcast", "Dynamic_Hypergraph"]
TOPOLOGY_ALIASES = {"Prewired_Bridge_1Hop": "Oracle_Bridge_1Hop"}
ROUTING_POLICIES = ("strict", "fallback")


@dataclass
class RouteResult:
    recipients: List[str]
    mode: str
    failed_targets: Dict[str, str] = field(default_factory=dict)


@dataclass
class SquadEdge:
    edge_id: str
    objective: str
    leader: str
    members: List[str] = field(default_factory=list)


class WildfireCommGraph:
    """Topology router supporting Siloed_3Hop, Oracle_Bridge_1Hop, Flat_Broadcast, Dynamic_Hypergraph, and mid-episode joins."""

    def __init__(
        self,
        initial_groups: Dict[str, Dict[str, Any]],
        topology_mode: str = "Oracle_Bridge_1Hop",
        bridge_uids: Optional[List[str]] = None,
        routing_policy: str = "strict",
    ):
        topology_mode = TOPOLOGY_ALIASES.get(topology_mode, topology_mode)
        assert topology_mode in TOPOS_4, f"Unknown topology_mode: {topology_mode}"
        self.topology_mode = topology_mode
        if routing_policy not in ROUTING_POLICIES:
            raise ValueError(f"Unknown routing policy: {routing_policy}")
        self.routing_policy = routing_policy
        self.flat_mode = (topology_mode == "Flat_Broadcast")
        self.dynamic_hypergraph = (topology_mode == "Dynamic_Hypergraph")
        self.bridge_uids: List[str] = list(bridge_uids or [])
        self.edges: Dict[str, SquadEdge] = {}
        self.temp_group_ids: Set[str] = set()
        self.temp_groups_created = 0
        self.temp_groups_dissolved = 0

        for eid, spec in initial_groups.items():
            mems = list(spec["members"])
            if topology_mode == "Oracle_Bridge_1Hop":
                for buid in self.bridge_uids:
                    if buid not in mems:
                        mems.append(buid)
            self.edges[eid] = SquadEdge(
                edge_id=eid,
                objective=spec.get("objective", ""),
                leader=spec["leader"],
                members=sorted(set(mems)),
            )

        self.total_messages_sent = 0
        self.total_deliveries = 0
        self.routing_modes: Dict[str, int] = {
            "all": 0, "edge": 0, "direct": 0, "multi_target": 0, "fallback": 0
        }
        if routing_policy == "strict":
            self.routing_modes.update(rejected=0, partial=0)

    def add_member_to_group(self, uid: str, group_id: str, is_bridge: bool = False):
        if group_id in self.edges and uid not in self.edges[group_id].members:
            self.edges[group_id].members = sorted(set(self.edges[group_id].members + [uid]))
        if is_bridge:
            if uid not in self.bridge_uids:
                self.bridge_uids.append(uid)
            if self.topology_mode == "Oracle_Bridge_1Hop":
                for e in self.edges.values():
                    if uid not in e.members:
                        e.members = sorted(set(e.members + [uid]))

    def member_groups(self, uid: str) -> List[str]:
        return sorted([eid for eid, e in self.edges.items() if uid in e.members])

    def active_leaders(self, active_uids: List[str]) -> Set[str]:
        active_set = set(active_uids)
        leaders: Set[str] = set()
        for e in self.edges.values():
            if e.leader in active_set:
                leaders.add(e.leader)
            else:
                cands = [m for m in e.members if m in active_set and m not in self.bridge_uids]
                if not cands:
                    cands = [m for m in e.members if m in active_set]
                if cands:
                    leaders.add(cands[0])
        return leaders

    def effective_leader(self, edge_id: str, active_uids: List[str]) -> Optional[str]:
        if edge_id not in self.edges:
            return None
        e = self.edges[edge_id]
        active_set = set(active_uids)
        if e.leader in active_set:
            return e.leader
        cands = [m for m in e.members if m in active_set and m not in self.bridge_uids]
        if not cands:
            cands = [m for m in e.members if m in active_set]
        return cands[0] if cands else None

    def direct_neighbors(self, uid: str, active_uids: List[str]) -> List[str]:
        active_set = set(active_uids)
        if uid not in active_set:
            return []
        if self.flat_mode:
            return sorted([u for u in active_uids if u != uid])

        nbrs: Set[str] = set()
        for e in self.edges.values():
            if uid in e.members:
                for m in e.members:
                    if m in active_set:
                        nbrs.add(m)
        leaders = self.active_leaders(active_uids)
        if uid in leaders:
            nbrs.update(leaders)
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
        result = self.route_with_receipt(sender, target, active_uids)
        return result.recipients, result.mode

    def route_with_receipt(self, sender: str, target: Any, active_uids: List[str]) -> RouteResult:
        """Resolve targets against the sender's current one-hop links."""
        self.total_messages_sent += 1
        nbrs = self.direct_neighbors(sender, active_uids)
        legacy = self.routing_policy == "fallback"
        if legacy and not nbrs:
            # Preserve the original no-neighbor accounting for archived runs.
            return RouteResult([], "fallback")
        raw = target if isinstance(target, list) else str(target or "").split(",")
        tokens = [str(t).strip() for t in raw if str(t).strip()]
        if self.flat_mode or any(t.upper() == "ALL" for t in tokens) or (legacy and not tokens):
            if nbrs:
                self.routing_modes["all"] += 1
                self.total_deliveries += len(nbrs)
                return RouteResult(nbrs, "all")
            self.routing_modes["rejected"] += 1
            return RouteResult([], "rejected", {"ALL": "NO_NEIGHBORS"})

        nbr_set = set(nbrs)
        recips: Set[str] = set()
        failures: Dict[str, str] = {}
        mode = "multi_target"
        if not tokens:
            failures[""] = "MISSING_TARGET"
        for tok in tokens:
            if tok in self.edges and sender in self.edges[tok].members:
                if len(tokens) == 1:
                    mode = "edge"
                members = nbr_set.intersection(self.edges[tok].members)
                recips.update(members)
                if not members:
                    failures[tok] = "EMPTY_GROUP"
            elif tok in nbr_set:
                if len(tokens) == 1:
                    mode = "direct"
                recips.add(tok)
            elif tok == sender:
                failures[tok] = "SELF_TARGET"
            elif tok in active_uids:
                failures[tok] = "NO_CROSS_SQUAD_LINK"
            else:
                failures[tok] = "TARGET_UNAVAILABLE"

        out = sorted(recips)
        if legacy and not out:
            out, mode = nbrs, "fallback"
        elif failures and not legacy:
            mode = "partial" if out else "rejected"
        self.routing_modes[mode] += 1
        self.total_deliveries += len(out)
        return RouteResult(out, mode, failures)

    def create_temp_group(
        self,
        group_id: str,
        members: List[str],
        leader: str,
        active_uids: List[str],
        objective: str = "temp_task_hyperedge",
        max_members: int = 4,
    ) -> bool:
        """Dynamically form a bounded temporary task hyperedge (only active in Dynamic_Hypergraph mode)."""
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
        self.edges[gid] = SquadEdge(edge_id=gid, objective=objective, leader=leader, members=clean_mems)
        self.temp_group_ids.add(gid)
        self.temp_groups_created += 1
        return True

    def dissolve_temp_group(self, group_id: str) -> bool:
        """Dissolve a temporary task hyperedge once its cross-squad task completes."""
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
        return True

    def summary(self) -> Dict[str, Any]:
        return {
            "topology_mode": self.topology_mode,
            "routing_policy": self.routing_policy,
            "bridge_uids": list(self.bridge_uids),
            "messages_sent": self.total_messages_sent,
            "deliveries": self.total_deliveries,
            "routing_modes": dict(self.routing_modes),
            "temp_groups_created": self.temp_groups_created,
            "temp_groups_dissolved": self.temp_groups_dissolved,
            "active_temp_groups": sorted(self.temp_group_ids),
        }
