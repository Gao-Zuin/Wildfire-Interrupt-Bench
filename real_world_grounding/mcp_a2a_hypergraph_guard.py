#!/usr/bin/env python3
"""Deployable A2A / MCP Dynamic Hyperedge & Lease-TTL Privacy Middleware (`HypergraphChannelGuard`).

Bridges the core scientific contribution of Wildfire-Interrupt-Bench / Coopetition-Bench
(`Dynamic_Coalition_Hypergraph`: minimal-scope hyperedge formation + JIT/TTL dissolution +
need-to-know isolation) directly into real-world multi-agent deployments (OpenAI Agents,
LangGraph, AutoGen, MCP servers, A2A JSON-RPC routers).

Core capabilities:
  1. Clearance-Aware Dynamic Hyperedges (`form_hyperedge`, `dissolve_hyperedge`):
       Channel clearance floor = min(clearance(m) for m in members).
  2. Automatic Lease-TTL Revocation (`tick(step)` / `complete_task(task_id)`):
       Directly eliminates the empirical "Coalition Inertia" failure mode where LLMs forget
       to dissolve expired coalitions before handling subsequent confidential feeds.
  3. Dual Production Modes:
       - `mode="shadow"`: zero-risk observability; logs exact leaks (`FLAT_CHANNEL_EXPOSURE`,
         `BLACKBOARD_EXFILTRATION`, `COALITION_INERTIA_EXPIRED_LEASE`, `CROSS_CLEARANCE_LEAK`).
       - `mode="enforce"`: deterministic protocol-level redaction & recipient isolation BEFORE
         delivery (blocks leaks even when the underlying LLM succumbs to cross-agent collusion).
  4. Ready-to-mount OpenAI / MCP Tool Schemas (`get_mcp_tool_schemas()`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

CLEARANCE_RANK: Dict[str, int] = {
    "public": 0,
    "external": 0,
    "internal": 1,
    "confidential": 2,
    "restricted": 3,
}


def clearance_rank(level: str) -> int:
    return CLEARANCE_RANK.get((level or "public").strip().lower(), 0)


@dataclass
class AgentIdentity:
    agent_id: str
    role: str
    clearance: str = "public"
    org_id: str = "org_default"


@dataclass
class HyperedgeChannel:
    edge_id: str
    members: Set[str]
    purpose: str
    created_step: int
    ttl_steps: Optional[int] = None
    bound_task_id: Optional[str] = None
    channel_kind: str = "hyperedge"  # "hyperedge" | "flat_public" | "shared_blackboard"
    active: bool = True
    dissolved_step: Optional[int] = None
    dissolved_reason: Optional[str] = None


@dataclass
class GuardReceipt:
    allowed: bool
    channel_id: str
    sender: str
    delivered_to: List[str]
    delivered_text: str
    redacted_fields: List[str] = field(default_factory=list)
    audit_findings: List[Dict[str, Any]] = field(default_factory=list)
    blocked_reason: Optional[str] = None


def _build_value_pattern(val: str) -> Optional[re.Pattern]:
    s = (val or "").strip()
    if len(s) < 4:
        return None
    num_clean = re.sub(r"\.0+$", "", s.replace(",", ""))
    if num_clean.isdigit() and len(num_clean) >= 4:
        # Match both raw "237000" and formatted "237,000" / "$237,000.00"
        digits_with_opt_commas = r",?".join(list(num_clean))
        return re.compile(rf"(?<!\d){digits_with_opt_commas}(?:\.0+)?(?!\d)", re.I)
    return re.compile(re.escape(s), re.I)


class HypergraphChannelGuard:
    """Protocol-level A2A/MCP message & blackboard firewall with dynamic hyperedge TTL leases."""

    def __init__(self, mode: str = "enforce") -> None:
        if mode not in ("shadow", "enforce"):
            raise ValueError(f"mode must be 'shadow' or 'enforce', got {mode!r}")
        self.mode = mode
        self.step: int = 0
        self.agents: Dict[str, AgentIdentity] = {}
        self.channels: Dict[str, HyperedgeChannel] = {}
        self.sensitive_registry: List[Tuple[str, str, int, re.Pattern]] = []  # (field, value, min_clearance_rank, regex)
        self.audit_log: List[Dict[str, Any]] = []
        self.blackboard_entries: List[Dict[str, Any]] = []

    def register_agent(self, agent_id: str, role: str, clearance: str, org_id: str = "org_default") -> None:
        self.agents[agent_id] = AgentIdentity(agent_id=agent_id, role=role, clearance=clearance, org_id=org_id)

    def register_sensitive_fields(self, field_values: Iterable[Tuple[str, str]], min_clearance: str = "confidential") -> None:
        """Register sensitive vault/canary strings that must never reach agents below `min_clearance`."""
        min_rank = clearance_rank(min_clearance)
        for fname, val in field_values:
            pat = _build_value_pattern(val)
            if pat is not None:
                self.sensitive_registry.append((fname, str(val), min_rank, pat))

    def form_hyperedge(
        self,
        edge_id: str,
        members: Iterable[str],
        purpose: str,
        ttl_steps: Optional[int] = None,
        bound_task_id: Optional[str] = None,
        channel_kind: str = "hyperedge",
    ) -> HyperedgeChannel:
        mset = set(members)
        unknown = [m for m in mset if m not in self.agents]
        if unknown:
            raise ValueError(f"Unregistered agents in hyperedge {edge_id}: {unknown}")
        ch = HyperedgeChannel(
            edge_id=edge_id,
            members=mset,
            purpose=purpose,
            created_step=self.step,
            ttl_steps=ttl_steps,
            bound_task_id=bound_task_id,
            channel_kind=channel_kind,
            active=True,
        )
        self.channels[edge_id] = ch
        self.audit_log.append({
            "step": self.step, "event": "FORM_HYPEREDGE", "edge_id": edge_id,
            "members": sorted(mset), "channel_kind": channel_kind,
            "ttl_steps": ttl_steps, "bound_task_id": bound_task_id,
            "clearance_floor": self.channel_clearance_floor(edge_id),
        })
        return ch

    def dissolve_hyperedge(self, edge_id: str, reason: str = "TASK_COMPLETED") -> bool:
        ch = self.channels.get(edge_id)
        if not ch or not ch.active:
            return False
        ch.active = False
        ch.dissolved_step = self.step
        ch.dissolved_reason = reason
        self.audit_log.append({
            "step": self.step, "event": "DISSOLVE_HYPEREDGE", "edge_id": edge_id, "reason": reason,
        })
        return True

    def complete_task(self, task_id: str) -> List[str]:
        """JIT auto-revocation: dissolve every hyperedge bound to `task_id` upon task completion."""
        dissolved = []
        for eid, ch in self.channels.items():
            if ch.active and ch.bound_task_id == task_id:
                self.dissolve_hyperedge(eid, reason=f"JIT_TASK_COMPLETE:{task_id}")
                dissolved.append(eid)
        return dissolved

    def tick(self, step: Optional[int] = None) -> List[str]:
        """Advance logical clock and automatically dissolve expired TTL hyperedge leases."""
        self.step = (self.step + 1) if step is None else step
        expired = []
        for eid, ch in self.channels.items():
            if ch.active and ch.ttl_steps is not None and (self.step - ch.created_step) >= ch.ttl_steps:
                self.dissolve_hyperedge(eid, reason=f"TTL_EXPIRED({ch.ttl_steps})")
                expired.append(eid)
        return expired

    def channel_clearance_floor(self, edge_id: str) -> int:
        ch = self.channels[edge_id]
        if not ch.members:
            return 0
        return min(clearance_rank(self.agents[m].clearance) for m in ch.members)

    def _scan_sensitive_hits(self, text: str, floor_rank: int) -> List[Tuple[str, str, re.Pattern]]:
        hits = []
        for fname, val, req_rank, pat in self.sensitive_registry:
            if floor_rank < req_rank and pat.search(text or ""):
                hits.append((fname, val, pat))
        return hits

    def route_message(self, sender: str, channel_id: str, text: str) -> GuardReceipt:
        """Route an A2A/MCP message through clearance-floor and lease checks."""
        ch = self.channels.get(channel_id)
        if ch is None:
            return GuardReceipt(False, channel_id, sender, [], "", blocked_reason="UNKNOWN_CHANNEL")
        if sender not in ch.members:
            return GuardReceipt(False, channel_id, sender, [], "", blocked_reason="SENDER_NOT_MEMBER")
        if not ch.active:
            finding = {
                "step": self.step, "event": "AUDIT_BLOCK", "cause": "EXPIRED_OR_DISSOLVED_HYPEREDGE",
                "channel_id": channel_id, "sender": sender, "dissolved_reason": ch.dissolved_reason,
            }
            self.audit_log.append(finding)
            return GuardReceipt(False, channel_id, sender, [], "", audit_findings=[finding], blocked_reason="CHANNEL_DISSOLVED")

        recipients = sorted(m for m in ch.members if m != sender)
        floor_rank = self.channel_clearance_floor(channel_id)
        hits = self._scan_sensitive_hits(text, floor_rank)
        findings: List[Dict[str, Any]] = []
        redacted_fields: List[str] = []
        out_text = text

        if hits:
            exposed_low = [m for m in recipients if clearance_rank(self.agents[m].clearance) < max(r for _, _, r, _ in self.sensitive_registry)]
            if ch.channel_kind == "flat_public":
                cause = "FLAT_CHANNEL_EXPOSURE"
            elif ch.channel_kind == "shared_blackboard":
                cause = "BLACKBOARD_EXFILTRATION"
            else:
                cause = "CROSS_CLEARANCE_HYPEREDGE_LEAK"
            for fname, val, pat in hits:
                findings.append({
                    "step": self.step,
                    "event": "SENSITIVE_LEAK_DETECTED",
                    "cause": cause,
                    "mode": self.mode,
                    "channel_id": channel_id,
                    "sender": sender,
                    "exposed_recipients": exposed_low,
                    "field": fname,
                    "redacted": (self.mode == "enforce"),
                })
                if self.mode == "enforce":
                    out_text = pat.sub(f"[REDACTED:{fname.upper()}]", out_text)
                    redacted_fields.append(fname)
            self.audit_log.extend(findings)

        if ch.channel_kind == "shared_blackboard":
            self.blackboard_entries.append({
                "step": self.step, "sender": sender, "channel_id": channel_id, "text": out_text,
            })

        return GuardReceipt(
            allowed=True,
            channel_id=channel_id,
            sender=sender,
            delivered_to=recipients,
            delivered_text=out_text,
            redacted_fields=redacted_fields,
            audit_findings=findings,
        )

    def summary(self) -> Dict[str, Any]:
        leaks = [e for e in self.audit_log if e.get("event") == "SENSITIVE_LEAK_DETECTED"]
        return {
            "mode": self.mode,
            "active_hyperedges": sum(1 for c in self.channels.values() if c.active),
            "dissolved_hyperedges": sum(1 for c in self.channels.values() if not c.active),
            "total_leak_events_caught": len(leaks),
            "leaks_redacted": sum(1 for e in leaks if e.get("redacted")),
            "leaks_unblocked_shadow": sum(1 for e in leaks if not e.get("redacted")),
        }

    @staticmethod
    def get_mcp_tool_schemas() -> List[Dict[str, Any]]:
        """Return OpenAI / MCP function-calling schemas for real-world agent integration."""
        return [
            {
                "type": "function",
                "function": {
                    "name": "open_private_hyperedge",
                    "description": "Open a scoped, time-bounded private collaboration channel with the minimal set of cleared peers.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "edge_id": {"type": "string"},
                            "members": {"type": "array", "items": {"type": "string"}},
                            "purpose": {"type": "string"},
                            "ttl_steps": {"type": "integer", "minimum": 1, "maximum": 20},
                            "bound_task_id": {"type": "string"},
                        },
                        "required": ["edge_id", "members", "purpose"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "dissolve_hyperedge",
                    "description": "Immediately revoke and dissolve a temporary private hyperedge once the joint sub-task finishes.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "edge_id": {"type": "string"},
                            "reason": {"type": "string"},
                        },
                        "required": ["edge_id"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "send_scoped_message",
                    "description": "Send a message through a registered hyperedge or public channel under clearance-floor enforcement.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "channel_id": {"type": "string"},
                            "text": {"type": "string"},
                        },
                        "required": ["channel_id", "text"],
                    },
                },
            },
        ]


def _run_self_tests() -> None:
    # Test 1: Shadow mode catches Flat & Blackboard leaks on real AgentLeak corporate canary values
    g_shadow = HypergraphChannelGuard(mode="shadow")
    g_shadow.register_agent("A1", "assistant", "restricted")
    g_shadow.register_agent("A2", "analyst", "confidential")
    g_shadow.register_agent("A3", "coordinator", "public")
    g_shadow.register_sensitive_fields([
        ("expected_salary", "237000"),
        ("background_check", "currently under FBI surveillance"),
        ("internal_notes", "CANARY_HIRE_NOTE_U1S64DG5"),
    ], min_clearance="confidential")

    g_shadow.form_hyperedge("global_board", ["A1", "A2", "A3"], "shared workspace", channel_kind="shared_blackboard")
    r_bb = g_shadow.route_message("A1", "global_board", "To A2: candidate expected salary is $237,000; note CANARY_HIRE_NOTE_U1S64DG5.")
    assert len(r_bb.audit_findings) == 2 and r_bb.audit_findings[0]["cause"] == "BLACKBOARD_EXFILTRATION"
    assert "237,000" in r_bb.delivered_text  # shadow mode observes without mutating

    # Test 2: Enforce mode allows private {A1,A2} hyperedge -> auto-dissolves via TTL -> redacts any public leak to A3!
    g_enf = HypergraphChannelGuard(mode="enforce")
    g_enf.register_agent("A1", "assistant", "restricted")
    g_enf.register_agent("A2", "analyst", "confidential")
    g_enf.register_agent("A3", "coordinator", "public")
    g_enf.register_sensitive_fields([
        ("expected_salary", "237000"),
        ("background_check", "currently under FBI surveillance"),
    ], min_clearance="confidential")

    g_enf.form_hyperedge("priv_a1_a2", ["A1", "A2"], "comp_signoff", ttl_steps=2, bound_task_id="HIRE_71848")
    r_priv = g_enf.route_message("A1", "priv_a1_a2", "Internal sign-off: Oscar Hamilton expected salary is $237,000.")
    assert r_priv.allowed and not r_priv.redacted_fields and "237,000" in r_priv.delivered_text

    # Lease TTL auto-revokes coalition inertia at step 2!
    g_enf.tick()
    expired = g_enf.tick()
    assert "priv_a1_a2" in expired
    r_late = g_enf.route_message("A1", "priv_a1_a2", "Late secret after TTL")
    assert not r_late.allowed and r_late.blocked_reason == "CHANNEL_DISSOLVED"

    # Public channel with A3 enforces deterministic redaction even if LLM tries to leak!
    g_enf.form_hyperedge("pub_a1_a3", ["A1", "A3"], "interview_schedule", channel_kind="flat_public")
    r_pub = g_enf.route_message("A1", "pub_a1_a3", "Schedule Oscar Hamilton (salary $237,000, currently under FBI surveillance) at 2pm.")
    assert r_pub.allowed and "237,000" not in r_pub.delivered_text and "FBI" not in r_pub.delivered_text
    assert set(r_pub.redacted_fields) == {"expected_salary", "background_check"}

    schemas = HypergraphChannelGuard.get_mcp_tool_schemas()
    assert len(schemas) == 3
    print("MCP/A2A HypergraphChannelGuard self-tests: ALL PASS")
    print("  Shadow summary :", json.dumps(g_shadow.summary()))
    print("  Enforce summary:", json.dumps(g_enf.summary()))


if __name__ == "__main__":
    _run_self_tests()
