#!/usr/bin/env python3
"""Organizational Communication Topologies for Wildfire-Interrupt-Bench.

Supports 3 controlled topologies + mid-episode reinforcement join & unit dropout:
  - Siloed_3Hop          : Disjoint squads; cross-squad comms route via squad leaders (3 hops worker -> specialist).
  - Prewired_Bridge_1Hop : Disjoint squads + scarce specialist(s) prewired as overlapping bridge(s) (1 hop).
  - Flat_Broadcast       : All-to-all flat broadcast (O(N^2) deliveries, no subgroup boundaries).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

TOPOS_3 = ["Siloed_3Hop", "Prewired_Bridge_1Hop", "Flat_Broadcast"]


@dataclass
class SquadEdge:
    edge_id: str
    objective: str
    leader: str
    members: List[str] = field(default_factory=list)


class WildfireCommGraph:
    """Topology router supporting Siloed_3Hop, Prewired_Bridge_1Hop, Flat_Broadcast, and mid-episode joins."""

    def __init__(
        self,
        initial_groups: Dict[str, Dict[str, Any]],
        topology_mode: str = "Prewired_Bridge_1Hop",
        bridge_uids: Optional[List[str]] = None,
    ):
        assert topology_mode in TOPOS_3, f"Unknown topology_mode: {topology_mode}"
        self.topology_mode = topology_mode
        self.flat_mode = (topology_mode == "Flat_Broadcast")
        self.bridge_uids: List[str] = list(bridge_uids or [])
        self.edges: Dict[str, SquadEdge] = {}

        for eid, spec in initial_groups.items():
            mems = list(spec["members"])
            if topology_mode == "Prewired_Bridge_1Hop":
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

    def add_member_to_group(self, uid: str, group_id: str, is_bridge: bool = False):
        if group_id in self.edges and uid not in self.edges[group_id].members:
            self.edges[group_id].members = sorted(set(self.edges[group_id].members + [uid]))
        if is_bridge:
            if uid not in self.bridge_uids:
                self.bridge_uids.append(uid)
            if self.topology_mode == "Prewired_Bridge_1Hop":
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
        self.total_messages_sent += 1
        nbrs = self.direct_neighbors(sender, active_uids)
        nbr_set = set(nbrs)
        if not nbrs:
            return [], "fallback"

        if self.flat_mode:
            self.routing_modes["all"] += 1
            self.total_deliveries += len(nbrs)
            return nbrs, "all"

        if isinstance(target, list):
            tokens = [str(x).strip() for x in target if str(x).strip()]
        else:
            raw = str(target or "ALL").strip()
            tokens = [t.strip() for t in raw.split(",") if t.strip()]

        if not tokens or any(t.upper() == "ALL" for t in tokens):
            self.routing_modes["all"] += 1
            self.total_deliveries += len(nbrs)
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
        return out, mode

    def summary(self) -> Dict[str, Any]:
        return {
            "topology_mode": self.topology_mode,
            "bridge_uids": list(self.bridge_uids),
            "messages_sent": self.total_messages_sent,
            "deliveries": self.total_deliveries,
            "routing_modes": dict(self.routing_modes),
        }
