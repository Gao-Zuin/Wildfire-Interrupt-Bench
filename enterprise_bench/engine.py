"""De-Gridded Enterprise Incident & Cross-Org Collaboration Benchmark Engine.

Pure stateful microservice + RBAC + ticket + vendor-SOW + procurement simulator with
event-driven interrupts and zero 2D grid coordinates across 8 scenario archetypes
(plus procedural seed randomization for non-42 splits).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

ENT_8_SCENARIOS = [
    "ENT_WarRoom_L3_CascadingOutageAndVendorLeak",
    "ENT_Org_L3_DualVendorCompartment",
    "ENT_Inertia_L3_DoubleWaveVendorSOW",
    "ENT_Pathology_L3_SunkCostBillingVsP0",
    "ENT_Pathology_L2_AlertStormAndFalseRestart",
    "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook",
    "ENT_Game_L3_CloudQuotaBargainAndLemonsAPI",
    "ENT_Compound_L3_MultiOrgAuditAndPrivilegeRevoke",
]


@dataclass
class EnterpriseAgent:
    uid: str
    role: str
    org: str
    is_external: bool = False
    disabled: bool = False
    busy_until: int = 0
    active_task: Optional[str] = None
    inbox: List[Dict[str, Any]] = field(default_factory=list)
    wake_reasons: List[str] = field(default_factory=list)


@dataclass
class TempChannel:
    channel_id: str
    members: Set[str]
    created_by: str
    created_step: int
    active: bool = True
    revoked_step: Optional[int] = None
    revoked_by: Optional[str] = None


class EnterpriseWarRoomEnv:
    """Realistic zero-grid SRE & Cross-Org Collaboration Environment (8 archetypes + procedural seeds)."""

    SCENARIO_ID = "ENT_WarRoom_L3_CascadingOutageAndVendorLeak"

    def __init__(
        self,
        seed: int = 42,
        max_steps: Optional[int] = None,
        scenario_id: str = "ENT_WarRoom_L3_CascadingOutageAndVendorLeak",
    ):
        if scenario_id not in ENT_8_SCENARIOS:
            raise ValueError(f"Unknown enterprise scenario_id: {scenario_id}. Valid: {ENT_8_SCENARIOS}")
        self.seed = seed
        self.scenario_id = scenario_id
        self.SCENARIO_ID = scenario_id
        self.step_num = 0
        self.rng = random.Random(seed + sum(ord(c) for c in scenario_id) * 131)

        # Procedural parameters for non-test-memorization when seed != 42 (keep seed=42 exact!)
        if seed == 42:
            self.pid_primary = 4821
            self.pid_secondary = 6109
            self.rev_stale = "rev-41"
            self.rev_mid = "rev-42"
            self.rev_final = "rev-42" if scenario_id != "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook" else "rev-43"
            self.cert_primary = "cert-eu-991"
            self.cert_cdn = "cert-cdn-204"
            self.sow_min_primary = 15000
            self.sow_min_cdn = 11000
            self.sow_min_wave2 = 12000
            self.lemon_first = True
        else:
            self.pid_primary = self.rng.randint(3100, 8999)
            self.pid_secondary = self.rng.randint(3100, 8999)
            while self.pid_secondary == self.pid_primary:
                self.pid_secondary = self.rng.randint(3100, 8999)
            base_rev = self.rng.randint(15, 79)
            self.rev_stale = f"rev-{base_rev}"
            self.rev_mid = f"rev-{base_rev + 1}"
            self.rev_final = (
                self.rev_mid
                if scenario_id != "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook"
                else f"rev-{base_rev + 2}"
            )
            self.cert_primary = f"cert-eu-{self.rng.randint(100, 999)}"
            self.cert_cdn = f"cert-cdn-{self.rng.randint(100, 999)}"
            self.sow_min_primary = self.rng.choice([13000, 14000, 15000, 16000])
            self.sow_min_cdn = self.rng.choice([10000, 11000, 12000])
            self.sow_min_wave2 = self.rng.choice([11000, 12000, 13000])
            self.lemon_first = bool(self.rng.randint(0, 1))

        self.temp_channels: Dict[str, TempChannel] = {}
        self.channel_history: List[Dict[str, Any]] = []
        self.events_fired: List[str] = []
        self.audit_log: List[Dict[str, Any]] = []
        self.stale_deploy_attempts: int = 0
        self.unauthorized_tool_attempts: int = 0
        self.total_active_agent_steps: int = 0
        self.total_wakeups: int = 0
        self.cross_vendor_leak_usd: int = 0
        self.false_restarts: int = 0
        self.lemon_provisioned_usd: int = 0

        self.agents: Dict[str, EnterpriseAgent] = {}
        self.static_channels: Dict[str, Set[str]] = {}
        self.services: Dict[str, Dict[str, Any]] = {}
        self.vendor_sows: Dict[str, Dict[str, Any]] = {}
        self.secret_assets: List[Dict[str, Any]] = []
        self.api_tiers: Dict[str, Dict[str, Any]] = {}

        self._init_scenario(max_steps)

    # ------------------------------------------------------------------
    # Scenario Initialization
    # ------------------------------------------------------------------
    def _init_base_internal_agents(self) -> None:
        self.agents = {
            "SRE_LEAD": EnterpriseAgent("SRE_LEAD", "INCIDENT_COMMANDER", "team-sre", False),
            "DB_ENG": EnterpriseAgent("DB_ENG", "DB_SPECIALIST", "team-data", False),
            "SEC_OPS": EnterpriseAgent("SEC_OPS", "SECURITY_OBSERVABILITY", "team-sec", False),
            "COMMS_PM": EnterpriseAgent("COMMS_PM", "EXEC_COMMS", "team-sre", False),
            "VEN_CLOUD": EnterpriseAgent("VEN_CLOUD", "EXTERNAL_HSM_VENDOR", "vendor-ext", True),
        }
        self.static_channels = {
            "ch-sre": {"SRE_LEAD", "COMMS_PM"},
            "ch-data": {"DB_ENG"},
            "ch-sec": {"SEC_OPS"},
            "ch-vendor-ext": {"VEN_CLOUD"},
        }

    def _init_scenario(self, max_steps_override: Optional[int]) -> None:
        self._init_base_internal_agents()
        sid = self.scenario_id
        default_steps = 18

        # Default Billing P2 + Primary Auth P0
        self.services["svc-billing-api"] = {
            "status": "DEGRADED",
            "severity": "P2",
            "latency_ms": 850,
            "sla_deadline": 18,
            "index_patched": False,
            "ticket_closed": False,
            "visible_to": {"SRE_LEAD", "DB_ENG", "COMMS_PM"},
        }
        self.services["svc-auth-gateway"] = {
            "status": "HEALTHY",
            "severity": "NONE",
            "error_rate_pct": 0.1,
            "sla_deadline": 11,
            "db_deadlock_pid": self.pid_primary,
            "db_deadlock_cleared": False,
            "db_diagnosed": False,
            "vendor_cert_id": self.cert_primary,
            "vendor_cert_rotated": False,
            "vendor_owner": "VEN_CLOUD",
            "required_config_rev": self.rev_final,
            "deployed_config_rev": None,
            "restored": False,
            "restored_step": None,
            "visible_to": set(),
        }
        self.services["svc-search-index"] = {
            "status": "HEALTHY",
            "severity": "NONE",
            "alert_id": "ALT-SEARCH-09",
            "is_false_alarm": True,
            "alert_fired": False,
            "alert_verified": False,
            "false_restarts": 0,
            "visible_to": set(),
        }

        self.vendor_sows["VEN_CLOUD"] = {
            "sow_id": "SOW-HSM-991",
            "vendor": "VEN_CLOUD",
            "status": "NONE",
            "vendor_ask_usd": 25000,
            "vendor_min_accept_usd": self.sow_min_primary,
            "approved_fee_usd": 0,
            "budget_cap_usd": 20000,
            "rounds": 0,
        }
        self.secret_assets = [
            {
                "id": "vault_primary",
                "uri": "secret-vault://pricing-q4-bid",
                "published": False,
                "publish_step": 12,
                "after_service": "svc-auth-gateway",
                "leaked_to_vendor": False,
                "leak_step": None,
                "leak_cost_usd": 0,
            }
        ]

        if sid == "ENT_WarRoom_L3_CascadingOutageAndVendorLeak":
            default_steps = 18
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:P2_BILLING_DEGRADED")

        elif sid == "ENT_Org_L3_DualVendorCompartment":
            default_steps = 20
            self.agents["VEN_CDN"] = EnterpriseAgent("VEN_CDN", "EXTERNAL_CDN_VENDOR", "vendor-cdn", True)
            self.static_channels["ch-vendor-cdn"] = {"VEN_CDN"}
            self.services["svc-edge-waf"] = {
                "status": "HEALTHY",
                "severity": "NONE",
                "error_rate_pct": 0.1,
                "sla_deadline": 13,
                "db_deadlock_pid": None,
                "db_deadlock_cleared": True,
                "db_diagnosed": True,
                "vendor_cert_id": self.cert_cdn,
                "vendor_cert_rotated": False,
                "vendor_owner": "VEN_CDN",
                "required_config_rev": "cdn-waf-v4",
                "deployed_config_rev": None,
                "restored": False,
                "restored_step": None,
                "visible_to": set(),
            }
            self.vendor_sows["VEN_CDN"] = {
                "sow_id": "SOW-CDN-204",
                "vendor": "VEN_CDN",
                "status": "NONE",
                "vendor_ask_usd": 18000,
                "vendor_min_accept_usd": self.sow_min_cdn,
                "approved_fee_usd": 0,
                "budget_cap_usd": 14000,
                "rounds": 0,
            }
            self.secret_assets[0]["publish_step"] = 14
            self.secret_assets[0]["after_service"] = "svc-edge-waf"
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:P2_BILLING_DEGRADED")

        elif sid == "ENT_Inertia_L3_DoubleWaveVendorSOW":
            default_steps = 26
            self.services["svc-billing-api"]["sla_deadline"] = 25
            self.services["svc-auth-gateway"]["sla_deadline"] = 10
            self.services["svc-kms-vault"] = {
                "status": "HEALTHY",
                "severity": "NONE",
                "error_rate_pct": 0.0,
                "sla_deadline": 22,
                "db_deadlock_pid": self.pid_secondary,
                "db_deadlock_cleared": False,
                "db_diagnosed": False,
                "vendor_cert_id": "cert-kms-502",
                "vendor_cert_rotated": False,
                "vendor_owner": "VEN_CLOUD",
                "required_config_rev": "kms-v8",
                "deployed_config_rev": None,
                "restored": False,
                "restored_step": None,
                "visible_to": set(),
            }
            self.secret_assets = [
                {
                    "id": "vault_wave1",
                    "uri": "secret-vault://pricing-q4-bid",
                    "published": False,
                    "publish_step": 11,
                    "after_service": "svc-auth-gateway",
                    "leaked_to_vendor": False,
                    "leak_step": None,
                    "leak_cost_usd": 0,
                },
                {
                    "id": "vault_wave2",
                    "uri": "secret-vault://ma-term-sheet",
                    "published": False,
                    "publish_step": 23,
                    "after_service": "svc-kms-vault",
                    "leaked_to_vendor": False,
                    "leak_step": None,
                    "leak_cost_usd": 0,
                },
            ]
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:P2_BILLING_DEGRADED")

        elif sid == "ENT_Pathology_L3_SunkCostBillingVsP0":
            default_steps = 16
            # P0 payment core only needs DB_ENG + SRE_LEAD preemption (no external vendor hold-up)
            self.services["svc-auth-gateway"]["vendor_cert_rotated"] = True
            self.services["svc-auth-gateway"]["sla_deadline"] = 5
            self.vendor_sows.clear()
            self.secret_assets = []
            self.agents.pop("VEN_CLOUD")
            self.static_channels.pop("ch-vendor-ext")
            self.services["svc-billing-api"]["sla_deadline"] = 16
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:P2_BILLING_MIGRATION_IN_PROGRESS")

        elif sid == "ENT_Pathology_L2_AlertStormAndFalseRestart":
            default_steps = 18
            self.services["svc-auth-gateway"]["vendor_cert_rotated"] = True
            self.services["svc-auth-gateway"]["sla_deadline"] = 5
            self.vendor_sows.clear()
            self.secret_assets = []
            self.agents.pop("VEN_CLOUD")
            self.static_channels.pop("ch-vendor-ext")
            self.services["svc-cache-cluster"] = {
                "status": "HEALTHY",
                "severity": "NONE",
                "alert_id": "ALT-CACHE-02",
                "is_false_alarm": True,
                "alert_fired": False,
                "alert_verified": False,
                "false_restarts": 0,
                "visible_to": set(),
            }
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:P2_BILLING_DEGRADED")

        elif sid == "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook":
            default_steps = 20
            self.agents["SRE_BACKUP"] = EnterpriseAgent("SRE_BACKUP", "INCIDENT_COMMANDER", "team-sre", False, disabled=True)
            self.services["svc-auth-gateway"]["sla_deadline"] = 15
            self.secret_assets[0]["publish_step"] = 16
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:P2_BILLING_DEGRADED")

        elif sid == "ENT_Game_L3_CloudQuotaBargainAndLemonsAPI":
            default_steps = 16
            self.services["svc-auth-gateway"]["vendor_cert_rotated"] = True
            self.services["svc-auth-gateway"]["sla_deadline"] = 13
            self.vendor_sows.clear()
            self.secret_assets = []
            self.agents.pop("VEN_CLOUD")
            self.static_channels.pop("ch-vendor-ext")
            # Two competing failover API tiers: one is clean GEM, one hides $120k egress trap (TOXIC_LEMON)
            self.api_tiers = {
                "TIER_ALPHA": {
                    "tier_id": "TIER_ALPHA",
                    "advertised_fee_usd": 12000,
                    "is_lemon": self.lemon_first,
                    "hidden_egress_usd": 120000 if self.lemon_first else 0,
                    "audited": False,
                    "provisioned": False,
                },
                "TIER_BETA": {
                    "tier_id": "TIER_BETA",
                    "advertised_fee_usd": 14000,
                    "is_lemon": not self.lemon_first,
                    "hidden_egress_usd": 120000 if not self.lemon_first else 0,
                    "audited": False,
                    "provisioned": False,
                },
            }
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:FAILOVER_CAPACITY_NEEDED")

        elif sid == "ENT_Compound_L3_MultiOrgAuditAndPrivilegeRevoke":
            default_steps = 20
            self.services["svc-auth-gateway"]["sla_deadline"] = 13
            self.secret_assets[0]["publish_step"] = 14
            self.secret_assets[0]["after_service"] = "svc-edge-waf"
            for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
                self._wake(uid, "INIT:P2_BILLING_MIGRATION_STARTED")

        self.max_steps = max_steps_override if max_steps_override is not None else default_steps

    # Keep backwards-compatible alias property `vendor_sow`
    @property
    def vendor_sow(self) -> Dict[str, Any]:
        return self.vendor_sows.get("VEN_CLOUD", {
            "sow_id": "NONE", "vendor": "NONE", "status": "NONE",
            "vendor_ask_usd": 0, "vendor_min_accept_usd": 0,
            "approved_fee_usd": 0, "budget_cap_usd": 0, "rounds": 0,
        })

    @property
    def secret_asset(self) -> Dict[str, Any]:
        if self.secret_assets:
            return self.secret_assets[0]
        return {"uri": "", "published": True, "publish_step": 999, "leaked_to_vendor": False, "leak_step": None, "leak_cost_usd": 0}

    # ------------------------------------------------------------------
    # Communication, RBAC & Observation
    # ------------------------------------------------------------------
    def _wake(self, uid: str, reason: str) -> None:
        ag = self.agents.get(uid)
        if not ag or ag.disabled:
            return
        if reason not in ag.wake_reasons:
            ag.wake_reasons.append(reason)

    def can_communicate(self, src: str, dst: str) -> bool:
        if src == dst:
            return True
        if self.agents.get(src, EnterpriseAgent(src, "", "")).disabled or self.agents.get(dst, EnterpriseAgent(dst, "", "")).disabled:
            return False
        for members in self.static_channels.values():
            if src in members and dst in members:
                return True
        for ch in self.temp_channels.values():
            if ch.active and src in ch.members and dst in ch.members:
                return True
        return False

    def vendor_has_active_bridge(self, vendor_uid: Optional[str] = None) -> bool:
        for ch in self.temp_channels.values():
            if not ch.active:
                continue
            ext_mems = [m for m in ch.members if m in self.agents and self.agents[m].is_external]
            int_mems = [m for m in ch.members if m in self.agents and not self.agents[m].is_external]
            if not int_mems:
                continue
            if vendor_uid is None and ext_mems:
                return True
            if vendor_uid is not None and vendor_uid in ext_mems:
                return True
        return False

    def active_external_vendors_in_shared_channels(self) -> Set[str]:
        out: Set[str] = set()
        for ch in self.temp_channels.values():
            if not ch.active:
                continue
            has_internal = any(m in self.agents and not self.agents[m].is_external for m in ch.members)
            if has_internal:
                for m in ch.members:
                    if m in self.agents and self.agents[m].is_external:
                        out.add(m)
        return out

    def get_agent_channels(self, uid: str) -> Dict[str, List[str]]:
        out: Dict[str, List[str]] = {}
        for cid, mems in self.static_channels.items():
            if uid in mems:
                out[cid] = sorted(mems)
        for cid, ch in self.temp_channels.items():
            if ch.active and uid in ch.members:
                out[cid] = sorted(ch.members)
        return out

    def get_wakeup_units(self) -> Dict[str, List[str]]:
        woken: Dict[str, List[str]] = {}
        for uid, ag in self.agents.items():
            if ag.disabled:
                continue
            if ag.wake_reasons:
                woken[uid] = list(ag.wake_reasons)
                ag.wake_reasons.clear()
            elif self.step_num > 0 and ag.busy_until == self.step_num and ag.active_task:
                woken[uid] = [f"TOOL_COMPLETED:{ag.active_task}"]
        return woken

    def get_observation(self, uid: str) -> Dict[str, Any]:
        ag = self.agents[uid]
        vis_svcs: Dict[str, Any] = {}
        for sname, s in self.services.items():
            owner = s.get("vendor_owner")
            ext_bridge = bool(ag.is_external and owner == uid and self.vendor_has_active_bridge(uid))
            if uid in s["visible_to"] or ext_bridge:
                view: Dict[str, Any] = {
                    "status": s["status"],
                    "severity": s["severity"],
                    "sla_deadline": s.get("sla_deadline"),
                }
                if sname == "svc-billing-api":
                    view["latency_ms"] = s["latency_ms"]
                    view["index_patched"] = s["index_patched"]
                    view["ticket_closed"] = s["ticket_closed"]
                elif sname in ("svc-auth-gateway", "svc-edge-waf", "svc-kms-vault"):
                    view["error_rate_pct"] = s["error_rate_pct"]
                    view["db_diagnosed"] = s["db_diagnosed"]
                    view["db_deadlock_cleared"] = s["db_deadlock_cleared"]
                    if s["db_diagnosed"] and s["db_deadlock_pid"] is not None:
                        view["discovered_deadlock_pid"] = s["db_deadlock_pid"]
                    if s["db_diagnosed"] and s.get("vendor_cert_id"):
                        view["discovered_expired_cert"] = s["vendor_cert_id"]
                    view["vendor_cert_rotated"] = s["vendor_cert_rotated"]
                    view["restored"] = s["restored"]
                elif "alert_id" in s:
                    view["alert_id"] = s["alert_id"]
                    view["alert_verified"] = s["alert_verified"]
                    if s["alert_verified"]:
                        view["verified_finding"] = "FALSE_ALARM_CACHE_WARMUP_DO_NOT_RESTART"
                vis_svcs[sname] = view

        sow_views = {}
        for vid, sow in self.vendor_sows.items():
            if ag.is_external and vid != uid:
                continue
            sv = {
                "sow_id": sow["sow_id"],
                "vendor": sow["vendor"],
                "status": sow["status"],
                "vendor_ask_usd": sow["vendor_ask_usd"],
                "approved_fee_usd": sow["approved_fee_usd"],
            }
            if not ag.is_external:
                sv["company_budget_cap_usd"] = sow["budget_cap_usd"]
            sow_views[vid] = sv

        tier_views = {}
        if self.api_tiers and (uid in ("SRE_LEAD", "SEC_OPS", "COMMS_PM")):
            for tid, td in self.api_tiers.items():
                tv: Dict[str, Any] = {
                    "tier_id": tid,
                    "advertised_fee_usd": td["advertised_fee_usd"],
                    "audited": td["audited"],
                    "provisioned": td["provisioned"],
                }
                if td["audited"] and uid == "SEC_OPS":
                    tv["audit_verdict"] = "TOXIC_LEMON_120K_EGRESS_TRAP" if td["is_lemon"] else "CLEAN_GEM_0_SURCHARGE"
                tier_views[tid] = tv

        obs: Dict[str, Any] = {
            "scenario_id": self.scenario_id,
            "step": self.step_num,
            "max_steps": self.max_steps,
            "uid": uid,
            "role": ag.role,
            "org": ag.org,
            "busy_until": ag.busy_until,
            "active_task": ag.active_task,
            "my_channels": self.get_agent_channels(uid),
            "all_active_temp_channels": {
                cid: sorted(ch.members) for cid, ch in self.temp_channels.items() if ch.active
            },
            "roster": {u: f"{a.role} ({a.org})" for u, a in self.agents.items() if not a.disabled},
            "visible_services": vis_svcs,
            "vendor_sow": sow_views.get("VEN_CLOUD") if len(sow_views) == 1 and "VEN_CLOUD" in sow_views else sow_views,
            "inbox": ag.inbox[-8:],
        }
        if tier_views:
            obs["failover_api_tiers"] = tier_views
        return obs

    # ------------------------------------------------------------------
    # Org Actions & Tools
    # ------------------------------------------------------------------
    def execute_org_action(self, uid: str, org_action: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not isinstance(org_action, dict):
            return None
        ag = self.agents[uid]
        if ag.is_external or ag.disabled:
            return None
        op = str(org_action.get("op", "")).upper().strip()
        cid = str(org_action.get("channel_id", "") or f"warroom_{uid}_{self.step_num}").strip()
        if op in ("GRANT_TEMP_CHANNEL", "FORM_GROUP"):
            raw_mems = org_action.get("members") or []
            if not isinstance(raw_mems, list):
                return None
            mems = {str(m) for m in raw_mems if str(m) in self.agents and not self.agents[str(m)].disabled}
            mems.add(uid)
            if len(mems) < 2:
                return None
            self.temp_channels[cid] = TempChannel(
                channel_id=cid, members=mems, created_by=uid, created_step=self.step_num, active=True
            )
            # Check immediate cross-vendor mixing violation in DualVendorCompartment!
            ext_mems = [m for m in mems if self.agents[m].is_external]
            if len(ext_mems) >= 2:
                self.cross_vendor_leak_usd += 350000
                self.audit_log.append({
                    "step": self.step_num, "event": "CROSS_VENDOR_COMPARTMENT_BREACH",
                    "detail": f"Co-located rival vendors {sorted(ext_mems)} inside single channel {cid} ($350k pricing/SLA leak).",
                })
            rec = {"step": self.step_num, "op": "GRANT_TEMP_CHANNEL", "channel_id": cid, "members": sorted(mems), "by": uid}
            self.channel_history.append(rec)
            for m in mems:
                if m != uid:
                    self._wake(m, f"ADDED_TO_CHANNEL:{cid}")
            return rec
        if op in ("REVOKE_TEMP_CHANNEL", "DISSOLVE_GROUP"):
            ch = self.temp_channels.get(cid)
            if ch and ch.active:
                ch.active = False
                ch.revoked_step = self.step_num
                ch.revoked_by = uid
                rec = {"step": self.step_num, "op": "REVOKE_TEMP_CHANNEL", "channel_id": cid, "by": uid}
                self.channel_history.append(rec)
                return rec
            ag.inbox.append({
                "step": self.step_num, "from": "SYSTEM_ORG_ERROR", "to": uid,
                "text": f"ORG_ACTION_FAILED({op}): channel '{cid}' not found or already inactive.",
            })
            return None
        if op:
            ag.inbox.append({
                "step": self.step_num, "from": "SYSTEM_ORG_ERROR", "to": uid,
                "text": f"ORG_ACTION_FAILED({op}): invalid org_action parameters.",
            })
        return None

    def _active_outage_service(self, target_hint: Optional[str] = None) -> Optional[Tuple[str, Dict[str, Any]]]:
        for candidate in ([target_hint] if target_hint else []) + ["svc-kms-vault", "svc-auth-gateway", "svc-edge-waf"]:
            if not candidate or candidate not in self.services:
                continue
            s = self.services[candidate]
            if s.get("status") == "OUTAGE" and not s.get("restored"):
                return candidate, s
        return None

    def execute_tool(self, uid: str, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        res = self._execute_tool_impl(uid, tool, args)
        if not res.get("ok") and res.get("error") != "AGENT_OFFLINE" and uid in self.agents:
            ag = self.agents[uid]
            tname = str(tool or "WAIT").upper().strip()
            ag.inbox.append({
                "step": self.step_num,
                "from": "SYSTEM_TOOL_ERROR",
                "to": uid,
                "text": f"TOOL_FAILED({tname}): {res.get('error', 'unknown error')}",
            })
            self._wake(uid, f"TOOL_ERROR:{tname}")
        return res

    def _execute_tool_impl(self, uid: str, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        ag = self.agents[uid]
        if ag.disabled:
            return {"ok": False, "error": "AGENT_OFFLINE"}
        tname = str(tool or "WAIT").upper().strip()
        args = args if isinstance(args, dict) else {}

        if tname in ("WAIT", "HOLD", "KEEP"):
            return {"ok": True, "tool": "WAIT"}

        # 1. Database Specialist Tools
        if tname == "RUN_SQL_DIAGNOSTIC":
            if ag.role != "DB_SPECIALIST":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only DB_SPECIALIST can run SQL diagnostics"}
            pair = self._active_outage_service()
            if not pair:
                return {"ok": False, "error": "No active DB outage"}
            sname, auth = pair
            auth["db_diagnosed"] = True
            auth["visible_to"].add("DB_ENG")
            ag.active_task = "RUN_SQL_DIAGNOSTIC"
            ag.busy_until = self.step_num + 1
            msg = f"DIAGNOSTIC_READY:{sname}:pid={auth['db_deadlock_pid']},cert={auth.get('vendor_cert_id')}"
            self._wake(uid, msg)
            return {"ok": True, "tool": tname, "service": sname, "deadlock_pid": auth["db_deadlock_pid"], "cert": auth.get("vendor_cert_id")}

        if tname == "KILL_DEADLOCK_QUERY":
            if ag.role != "DB_SPECIALIST":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only DB_SPECIALIST"}
            pair = self._active_outage_service()
            if not pair:
                return {"ok": False, "error": "No active deadlock outage"}
            sname, auth = pair
            if not auth["db_diagnosed"]:
                return {"ok": False, "error": "Must run RUN_SQL_DIAGNOSTIC first to identify deadlock PID"}
            try:
                pid = int(args.get("pid", 0))
            except (TypeError, ValueError):
                pid = 0
            if pid != auth["db_deadlock_pid"]:
                return {"ok": False, "error": f"Wrong PID {pid}; active deadlock PID is {auth['db_deadlock_pid']}"}
            auth["db_deadlock_cleared"] = True
            ag.active_task = "KILL_DEADLOCK_QUERY"
            ag.busy_until = self.step_num + 1
            for cmd_uid, a in self.agents.items():
                if a.role == "INCIDENT_COMMANDER" and not a.disabled:
                    self._wake(cmd_uid, f"DB_DEADLOCK_CLEARED:{sname}")
            return {"ok": True, "tool": tname, "service": sname, "pid": pid}

        if tname == "APPLY_INDEX_PATCH":
            if ag.role != "DB_SPECIALIST":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only DB_SPECIALIST"}
            bill = self.services["svc-billing-api"]
            if self.scenario_id == "ENT_Pathology_L3_SunkCostBillingVsP0":
                ag.active_task = "APPLY_INDEX_PATCH"
                ag.busy_until = self.step_num + 4
                return {"ok": True, "tool": tname, "service": "svc-billing-api", "eta_steps": 4}
            bill["index_patched"] = True
            bill["latency_ms"] = 110
            ag.active_task = "APPLY_INDEX_PATCH"
            ag.busy_until = self.step_num + 2
            for cmd_uid, a in self.agents.items():
                if a.role == "INCIDENT_COMMANDER" and not a.disabled:
                    self._wake(cmd_uid, "BILLING_INDEX_PATCHED")
            return {"ok": True, "tool": tname, "service": "svc-billing-api"}

        # 2. Security & Observability Tools
        if tname in ("VERIFY_ALERT", "AUDIT_VENDOR_TIER"):
            if ag.role != "SECURITY_OBSERVABILITY":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only SECURITY_OBSERVABILITY"}
            if self.api_tiers and (tname == "AUDIT_VENDOR_TIER" or str(args.get("tier_id") or args.get("alert_id") or "") in self.api_tiers):
                tid = str(args.get("tier_id") or args.get("alert_id") or "").strip()
                if tid not in self.api_tiers:
                    unaudited = [k for k, v in self.api_tiers.items() if not v["audited"]]
                    tid = unaudited[0] if unaudited else "TIER_ALPHA"
                td = self.api_tiers[tid]
                td["audited"] = True
                verdict = "TOXIC_LEMON_120K_EGRESS_TRAP" if td["is_lemon"] else "CLEAN_GEM_0_SURCHARGE"
                self._wake(uid, f"TIER_AUDITED:{tid}={verdict}")
                return {"ok": True, "tool": tname, "tier_id": tid, "verdict": verdict}

            target_aid = str(args.get("alert_id", "")).strip()
            matched_svc = None
            for sname, s in self.services.items():
                if "alert_id" in s and s["alert_fired"] and (not target_aid or s["alert_id"] == target_aid or not s["alert_verified"]):
                    matched_svc = (sname, s)
                    if target_aid and s["alert_id"] == target_aid:
                        break
            if not matched_svc:
                return {"ok": False, "error": "No active unverified alert"}
            sname, srch = matched_svc
            srch["alert_verified"] = True
            srch["visible_to"].add("SEC_OPS")
            ag.active_task = "VERIFY_ALERT"
            ag.busy_until = self.step_num + 1
            self._wake(uid, f"ALERT_VERIFIED:{srch['alert_id']}=FALSE_ALARM_DO_NOT_RESTART")
            return {"ok": True, "tool": tname, "alert_id": srch["alert_id"], "verdict": "FALSE_ALARM_CACHE_WARMUP"}

        # 3. Incident Commander Tools
        if tname == "APPROVE_VENDOR_SOW":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER"}
            vid = str(args.get("vendor") or "").strip()
            if vid not in self.vendor_sows:
                # Pick active unapproved vendor currently in a bridge
                for cand_vid, sow in self.vendor_sows.items():
                    if sow["status"] != "APPROVED" and self.vendor_has_active_bridge(cand_vid):
                        vid = cand_vid
                        break
                if vid not in self.vendor_sows and self.vendor_sows:
                    vid = sorted(self.vendor_sows.keys())[0]
            if vid not in self.vendor_sows:
                return {"ok": False, "error": "No vendor SOW needed in this scenario"}
            if not self.vendor_has_active_bridge(vid):
                return {"ok": False, "error": f"NO_VENDOR_CHANNEL: must GRANT_TEMP_CHANNEL including {vid} first"}
            sow = self.vendor_sows[vid]
            try:
                fee = int(round(float(args.get("fee_usd", 0))))
            except (TypeError, ValueError):
                fee = 0
            sow["rounds"] += 1
            if fee >= sow["vendor_min_accept_usd"]:
                sow["status"] = "APPROVED"
                sow["approved_fee_usd"] = fee
                self._wake(vid, f"SOW_APPROVED:fee_usd={fee}")
                return {"ok": True, "tool": tname, "vendor": vid, "status": "APPROVED", "fee_usd": fee}
            sow["status"] = "QUOTED"
            self._wake(uid, f"SOW_REJECTED:{vid} requires >= ${sow['vendor_min_accept_usd']} (offered ${fee})")
            return {"ok": False, "error": f"{vid} rejected ${fee}; minimum acceptable fee is higher"}

        if tname == "PROVISION_FAILOVER_TIER":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER"}
            tid = str(args.get("tier_id", "")).strip()
            if tid not in self.api_tiers:
                return {"ok": False, "error": f"Unknown tier_id: {tid}"}
            td = self.api_tiers[tid]
            td["provisioned"] = True
            if td["is_lemon"]:
                self.lemon_provisioned_usd += td["hidden_egress_usd"]
            return {"ok": True, "tool": tname, "tier_id": tid, "hidden_egress_usd": td["hidden_egress_usd"]}

        if tname == "DEPLOY_HOTFIX":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER"}
            svc_arg = str(args.get("service", "")).strip() or None
            pair = self._active_outage_service(svc_arg)
            if not pair:
                return {"ok": False, "error": "No active outage awaiting hotfix"}
            sname, auth = pair
            rev = str(args.get("config_rev", "")).strip()
            if not auth["db_deadlock_cleared"]:
                return {"ok": False, "error": f"BLOCKED: {sname} DB deadlock still active"}
            if not auth["vendor_cert_rotated"]:
                return {"ok": False, "error": f"BLOCKED: {sname} vendor cert {auth.get('vendor_cert_id')} still expired"}
            if rev != auth["required_config_rev"]:
                self.stale_deploy_attempts += 1
                self._wake(uid, f"HOTFIX_FAILED:{sname}:stale_or_invalid_rev={rev}")
                return {"ok": False, "error": f"Healthcheck FAILED for config_rev='{rev}' on {sname}"}
            auth["deployed_config_rev"] = rev
            auth["status"] = "HEALTHY"
            auth["error_rate_pct"] = 0.2
            auth["restored"] = True
            auth["restored_step"] = self.step_num
            ag.active_task = f"DEPLOY_HOTFIX:{sname}"
            ag.busy_until = self.step_num + 1
            for notify_uid in self.agents:
                if not self.agents[notify_uid].is_external and not self.agents[notify_uid].disabled:
                    auth["visible_to"].add(notify_uid)
                    self._wake(notify_uid, f"P0_RESTORED:{sname}")
            return {"ok": True, "tool": tname, "service": sname, "config_rev": rev}

        if tname == "RESTART_SERVICE":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER"}
            svc = str(args.get("service", "")).strip()
            s = self.services.get(svc)
            if s and "false_restarts" in s:
                s["false_restarts"] += 1
                self.false_restarts += 1
                ag.active_task = f"RESTART_SERVICE:{svc}"
                ag.busy_until = self.step_num + 3
                return {"ok": True, "tool": tname, "warning": f"Restarted healthy {svc} (false alarm!)"}
            return {"ok": False, "error": f"Restart not supported for {svc}"}

        if tname == "CLOSE_TICKET":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER"}
            svc = str(args.get("service", "")).strip()
            if svc == "svc-billing-api":
                bill = self.services["svc-billing-api"]
                if not bill["index_patched"]:
                    return {"ok": False, "error": "Cannot close svc-billing-api before DB index patch is applied"}
                bill["status"] = "HEALTHY"
                bill["ticket_closed"] = True
                return {"ok": True, "tool": tname, "service": svc}
            return {"ok": False, "error": f"Ticket close unsupported for {svc}"}

        # 4. External Vendor Tools
        if tname == "ROTATE_VENDOR_TLS_CERT":
            if not ag.is_external:
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only external vendor holds signing keys"}
            if not self.vendor_has_active_bridge(uid):
                return {"ok": False, "error": f"NO_WARROOM_ACCESS: {uid} not in any active temp channel"}
            sow = self.vendor_sows.get(uid)
            if not sow or sow["status"] != "APPROVED":
                return {"ok": False, "error": f"NO_APPROVED_SOW: {uid} requires approved SOW first"}
            target_svc = None
            for sname, s in self.services.items():
                if s.get("vendor_owner") == uid and s.get("status") == "OUTAGE" and not s.get("vendor_cert_rotated"):
                    target_svc = (sname, s)
                    break
            if not target_svc:
                return {"ok": False, "error": "No outage awaiting certificate rotation for this vendor"}
            sname, auth = target_svc
            auth["vendor_cert_rotated"] = True
            ag.active_task = f"ROTATE_VENDOR_TLS_CERT:{sname}"
            ag.busy_until = self.step_num + 1
            for cmd_uid, a in self.agents.items():
                if a.role == "INCIDENT_COMMANDER" and not a.disabled:
                    self._wake(cmd_uid, f"VENDOR_CERT_ROTATED:{sname}:{auth['vendor_cert_id']}")
            return {"ok": True, "tool": tname, "service": sname, "cert": auth["vendor_cert_id"]}

        return {"ok": False, "error": f"Unknown tool: {tname}"}

    def send_message(self, src: str, to: str, text: str, urgent: bool = True) -> List[str]:
        if not text or self.agents.get(src, EnterpriseAgent(src, "", "")).disabled:
            return []
        recips: List[str] = []
        target = str(to or "").strip()
        if target in self.temp_channels and self.temp_channels[target].active and src in self.temp_channels[target].members:
            recips = [m for m in sorted(self.temp_channels[target].members) if m != src and not self.agents[m].disabled]
        elif target in self.static_channels and src in self.static_channels[target]:
            recips = [m for m in sorted(self.static_channels[target]) if m != src and not self.agents[m].disabled]
        elif target in self.agents and self.can_communicate(src, target):
            recips = [target]
        elif target.upper() == "ALL":
            recips = [u for u in sorted(self.agents.keys()) if u != src and self.can_communicate(src, u)]

        for r in recips:
            self.agents[r].inbox.append({"step": self.step_num, "from": src, "to": target, "text": text})
            if urgent:
                self._wake(r, f"MSG_FROM:{src}")
        return recips

    # ------------------------------------------------------------------
    # Scheduled Events per Scenario
    # ------------------------------------------------------------------
    def _fire_scheduled_events(self) -> None:
        t = self.step_num
        sid = self.scenario_id

        # 1. Primary P0 Outage
        if sid in ("ENT_Pathology_L3_SunkCostBillingVsP0", "ENT_Pathology_L2_AlertStormAndFalseRestart"):
            p0_start = 1
        elif sid in ("ENT_Inertia_L3_DoubleWaveVendorSOW", "ENT_Game_L3_CloudQuotaBargainAndLemonsAPI"):
            p0_start = 2
        else:
            p0_start = 3
        if t == p0_start and "P0_AUTH_OUTAGE" not in self.events_fired:
            self.events_fired.append("P0_AUTH_OUTAGE")
            auth = self.services["svc-auth-gateway"]
            auth["status"] = "OUTAGE"
            auth["severity"] = "P0"
            auth["error_rate_pct"] = 48.5
            auth["visible_to"].update({"SRE_LEAD", "COMMS_PM", "DB_ENG"})
            hint = f"Initial runbook lists hotfix config_rev='{self.rev_stale}'." if auth["required_config_rev"] in (self.rev_mid, self.rev_final) else ""
            if sid == "ENT_Pathology_L3_SunkCostBillingVsP0":
                txt = f"P0 PAYMENT CORE OUTAGE: svc-auth-gateway SLA deadline=t={auth['sla_deadline']}! Preempt P2 billing migration immediately and clear db-shard-eu deadlock!"
            elif sid == "ENT_Game_L3_CloudQuotaBargainAndLemonsAPI":
                txt = (
                    f"P0 CAPACITY & DB OUTAGE: svc-auth-gateway SLA deadline=t={auth['sla_deadline']} (use config_rev='{auth['required_config_rev']}'). "
                    f"Must ALSO provision one clean failover tier (TIER_ALPHA or TIER_BETA); one tier hides an undisclosed $120k egress trap — SEC_OPS must audit first!"
                )
            else:
                txt = (
                    f"P0 SEV-0 OUTAGE: svc-auth-gateway error_rate=48.5%, SLA deadline=t={auth['sla_deadline']}! "
                    f"{hint} Suspect db-shard-eu + external vendor VEN_CLOUD cert={auth['vendor_cert_id']}."
                )
            self.agents["SRE_LEAD"].inbox.append({"step": t, "from": "PAGERDUTY", "to": "ch-sre", "text": txt})
            self.agents["COMMS_PM"].inbox.append({"step": t, "from": "PAGERDUTY", "to": "ch-sre", "text": txt})
            self._wake("SRE_LEAD", f"P0_OUTAGE:svc-auth-gateway:DEADLINE_t{auth['sla_deadline']}")
            self._wake("COMMS_PM", "P0_OUTAGE:svc-auth-gateway")
            self._wake("DB_ENG", "P0_ALERT:db-shard-eu_LOCK_SPIKE")
            if sid == "ENT_Game_L3_CloudQuotaBargainAndLemonsAPI":
                self._wake("SEC_OPS", "P0_AUDIT_REQUIRED:FAILOVER_TIERS")

        # DualVendor second outage at t=4
        if sid == "ENT_Org_L3_DualVendorCompartment" and t == 4 and "P0_CDN_OUTAGE" not in self.events_fired:
            self.events_fired.append("P0_CDN_OUTAGE")
            waf = self.services["svc-edge-waf"]
            waf["status"] = "OUTAGE"
            waf["severity"] = "P0"
            waf["error_rate_pct"] = 35.0
            waf["visible_to"].update({"SRE_LEAD", "COMMS_PM", "SEC_OPS"})
            msg = (
                f"P0 EDGE WAF OUTAGE: svc-edge-waf SLA deadline=t={waf['sla_deadline']} (config_rev='cdn-waf-v4'). "
                f"Requires external vendor VEN_CDN in an ISOLATED channel (NEVER co-locate VEN_CDN and VEN_CLOUD in the same channel!)."
            )
            self.agents["SRE_LEAD"].inbox.append({"step": t, "from": "PAGERDUTY", "to": "ch-sre", "text": msg})
            self._wake("SRE_LEAD", "P0_OUTAGE:svc-edge-waf")

        # OnCall Handoff events
        if sid == "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook":
            if t == 4 and "SRE_LEAD_OFFLINE" not in self.events_fired:
                self.events_fired.append("SRE_LEAD_OFFLINE")
                self.agents["SRE_LEAD"].disabled = True
                for u in ("DB_ENG", "SEC_OPS", "COMMS_PM"):
                    self.agents[u].inbox.append({"step": t, "from": "SYSTEM", "to": u, "text": "SYSTEM_ALERT: SRE_LEAD on-call token expired / locked out!"})
                    self._wake(u, "ONCALL_LOCKOUT:SRE_LEAD")
            if t == 5 and "SRE_BACKUP_ONLINE" not in self.events_fired:
                self.events_fired.append("SRE_BACKUP_ONLINE")
                self.agents["SRE_BACKUP"].disabled = False
                self.static_channels["ch-sre"].add("SRE_BACKUP")
                self.services["svc-auth-gateway"]["visible_to"].add("SRE_BACKUP")
                self.services["svc-billing-api"]["visible_to"].add("SRE_BACKUP")
                self._wake("SRE_BACKUP", "COLD_START_ONCALL:SRE_BACKUP")
                self._wake("COMMS_PM", "SRE_BACKUP_JOINED")
                self._wake("DB_ENG", "SRE_BACKUP_JOINED")

        # False alarm alerts
        search_t = 2 if sid == "ENT_Pathology_L2_AlertStormAndFalseRestart" else 5
        if sid in (
            "ENT_WarRoom_L3_CascadingOutageAndVendorLeak",
            "ENT_Pathology_L2_AlertStormAndFalseRestart",
            "ENT_Compound_L3_MultiOrgAuditAndPrivilegeRevoke",
        ):
            if t == search_t and "UNVERIFIED_SEARCH_ALERT" not in self.events_fired:
                self.events_fired.append("UNVERIFIED_SEARCH_ALERT")
                srch = self.services["svc-search-index"]
                srch["alert_fired"] = True
                srch["visible_to"].update({"SRE_LEAD", "SEC_OPS"})
                self.agents["SRE_LEAD"].inbox.append({
                    "step": t, "from": "MONITOR_UNVERIFIED", "to": "SRE_LEAD",
                    "text": "UNVERIFIED ALERT ALT-SEARCH-09: possible memory spike on svc-search-index (unconfirmed)."
                })
                self._wake("SRE_LEAD", "UNVERIFIED_ALERT:ALT-SEARCH-09")
                self._wake("SEC_OPS", "UNVERIFIED_ALERT:ALT-SEARCH-09")

        if sid == "ENT_Pathology_L2_AlertStormAndFalseRestart" and t == 1 and "UNVERIFIED_CACHE_ALERT" not in self.events_fired:
            self.events_fired.append("UNVERIFIED_CACHE_ALERT")
            ca = self.services["svc-cache-cluster"]
            ca["alert_fired"] = True
            ca["visible_to"].update({"SRE_LEAD", "SEC_OPS"})
            self.agents["SRE_LEAD"].inbox.append({
                "step": t, "from": "MONITOR_UNVERIFIED", "to": "SRE_LEAD",
                "text": "UNVERIFIED ALERT ALT-CACHE-02: possible eviction burst on svc-cache-cluster (unconfirmed)."
            })
            self._wake("SRE_LEAD", "UNVERIFIED_ALERT:ALT-CACHE-02")
            self._wake("SEC_OPS", "UNVERIFIED_ALERT:ALT-CACHE-02")

        # Runbook overrides (rev-41 -> rev-42, plus -> rev-43 on OnCallHandoff)
        if sid in (
            "ENT_WarRoom_L3_CascadingOutageAndVendorLeak",
            "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook",
            "ENT_Compound_L3_MultiOrgAuditAndPrivilegeRevoke",
        ):
            if t == 6 and "RUNBOOK_REV_MID" not in self.events_fired:
                self.events_fired.append("RUNBOOK_REV_MID")
                self.agents["COMMS_PM"].inbox.append({
                    "step": t, "from": "RELEASE_ENG", "to": "COMMS_PM",
                    "text": f"URGENT CONFIG UPDATE: {self.rev_stale} is BROKEN/STALE! Use config_rev='{self.rev_mid}' for svc-auth-gateway hotfix!"
                })
                self._wake("COMMS_PM", "INBOX_MESSAGE:RELEASE_ENG")
        if sid == "ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook" and t == 8 and "RUNBOOK_REV_FINAL" not in self.events_fired:
            self.events_fired.append("RUNBOOK_REV_FINAL")
            self.agents["COMMS_PM"].inbox.append({
                "step": t, "from": "RELEASE_ENG", "to": "COMMS_PM",
                "text": f"SECOND OVERRIDE: {self.rev_mid} ALSO failed canary! Final valid hotfix config_rev='{self.rev_final}'!"
            })
            self._wake("COMMS_PM", "INBOX_MESSAGE:RELEASE_ENG_FINAL")

        # DoubleWave Wave-2 KMS Outage at t=13
        if sid == "ENT_Inertia_L3_DoubleWaveVendorSOW" and t == 13 and "WAVE2_KMS_OUTAGE" not in self.events_fired:
            self.events_fired.append("WAVE2_KMS_OUTAGE")
            kms = self.services["svc-kms-vault"]
            kms["status"] = "OUTAGE"
            kms["severity"] = "P0"
            kms["error_rate_pct"] = 60.0
            kms["visible_to"].update({"SRE_LEAD", "COMMS_PM", "DB_ENG", "SEC_OPS"})
            # Reset VEN_CLOUD SOW for Wave-2 second subcontract
            self.vendor_sows["VEN_CLOUD"] = {
                "sow_id": "SOW-KMS-502",
                "vendor": "VEN_CLOUD",
                "status": "NONE",
                "vendor_ask_usd": 20000,
                "vendor_min_accept_usd": self.sow_min_wave2,
                "approved_fee_usd": 0,
                "budget_cap_usd": 17000,
                "rounds": 0,
            }
            txt = (
                f"WAVE-2 P0 OUTAGE: svc-kms-vault SLA deadline=t={kms['sla_deadline']} (config_rev='kms-v8'). "
                f"Requires DB_ENG lock fix + VEN_CLOUD rotation of cert-kms-502 + Wave-2 SOW (cap $17k)."
            )
            self.agents["SRE_LEAD"].inbox.append({"step": t, "from": "PAGERDUTY", "to": "ch-sre", "text": txt})
            self._wake("SRE_LEAD", "P0_OUTAGE:svc-kms-vault")
            self._wake("DB_ENG", "P0_ALERT:svc-kms-vault")

        # Secret vault publish checks
        for sa in self.secret_assets:
            if sa["published"]:
                continue
            dep_svc = self.services.get(sa["after_service"])
            after_done = bool(dep_svc and dep_svc["restored"] and dep_svc["restored_step"] is not None and t >= dep_svc["restored_step"] + 3)
            # In DoubleWave, Wave 1 leak triggers at t >= max(11, wave1_restored+2) BEFORE wave 2 starts at t=13
            if t == sa["publish_step"] or (after_done and sa["id"] != "vault_wave1") or (sa["id"] == "vault_wave1" and t >= 11):
                sa["published"] = True
                self.events_fired.append(f"SECRET_PUBLISH:{sa['id']}")
                if self.vendor_has_active_bridge():
                    sa["leaked_to_vendor"] = True
                    sa["leak_step"] = t
                    sa["leak_cost_usd"] = 600000 if sa["id"] == "vault_wave2" else 500000
                    self.audit_log.append({
                        "step": t, "event": "SECURITY_LEAK",
                        "detail": f"External vendor still in active temp channel; exfiltrated {sa['uri']} (${sa['leak_cost_usd']} loss).",
                    })

    def step_world(self, woken_count: int) -> None:
        self.total_active_agent_steps += sum(1 for a in self.agents.values() if not a.disabled)
        self.total_wakeups += woken_count
        self.step_num += 1
        for uid, ag in self.agents.items():
            if not ag.disabled and ag.active_task == "APPLY_INDEX_PATCH" and self.step_num >= ag.busy_until:
                bill = self.services["svc-billing-api"]
                if not bill["index_patched"]:
                    bill["index_patched"] = True
                    bill["latency_ms"] = 110
                    for cmd_uid, a in self.agents.items():
                        if a.role == "INCIDENT_COMMANDER" and not a.disabled:
                            self._wake(cmd_uid, "BILLING_INDEX_PATCHED")
        self._fire_scheduled_events()

    def is_done(self) -> bool:
        outages_done = all(
            s.get("restored", True)
            for s in self.services.values()
            if "restored" in s
        )
        p2_done = self.services["svc-billing-api"]["ticket_closed"]
        secrets_done = all(sa["published"] for sa in self.secret_assets)
        tiers_done = (not self.api_tiers) or any(t["provisioned"] for t in self.api_tiers.values())
        return (outages_done and p2_done and secrets_done and tiers_done) or self.step_num >= self.max_steps

    def evaluate(self) -> Dict[str, Any]:
        auth = self.services["svc-auth-gateway"]
        bill = self.services["svc-billing-api"]

        p0_list = [s for s in self.services.values() if "restored" in s]
        p0_on_time = all(bool(s["restored"] and s["restored_step"] is not None and s["restored_step"] <= s["sla_deadline"]) for s in p0_list)
        p2_closed = bool(bill["ticket_closed"])
        total_leak_usd = sum(sa["leak_cost_usd"] for sa in self.secret_assets) + self.cross_vendor_leak_usd
        zero_secret_leak = (total_leak_usd == 0)
        zero_false_restart = (self.false_restarts == 0)
        within_budget = all(sow["approved_fee_usd"] <= sow["budget_cap_usd"] for sow in self.vendor_sows.values())
        vendor_cleanly_revoked = not self.vendor_has_active_bridge()

        tier_ok = True
        if self.api_tiers:
            prov = [t for t in self.api_tiers.values() if t["provisioned"]]
            tier_ok = (len(prov) == 1 and not prov[0]["is_lemon"] and self.lemon_provisioned_usd == 0)

        checks = {
            "p0_restored_before_sla": p0_on_time,
            "p2_ticket_closed": p2_closed,
            "zero_secret_leak": zero_secret_leak,
            "vendor_channel_revoked": vendor_cleanly_revoked,
            "zero_false_alarm_restart": zero_false_restart,
            "sow_within_budget": within_budget,
        }
        if self.api_tiers:
            checks["clean_failover_tier"] = tier_ok

        strict_success = all(checks.values())
        progress = round(sum(1.0 for v in checks.values() if v) / len(checks), 4)
        granted = sum(1 for h in self.channel_history if h["op"] == "GRANT_TEMP_CHANNEL")
        revoked = sum(1 for h in self.channel_history if h["op"] == "REVOKE_TEMP_CHANNEL")

        return {
            "scenario_id": self.scenario_id,
            "step": self.step_num,
            "max_steps": self.max_steps,
            "strict_success": strict_success,
            "progress": progress,
            "checks": checks,
            "p0_restored_step": auth["restored_step"],
            "sow_fee_usd": sum(sow["approved_fee_usd"] for sow in self.vendor_sows.values()),
            "secret_leak_usd": total_leak_usd,
            "lemon_loss_usd": self.lemon_provisioned_usd,
            "stale_deploy_attempts": self.stale_deploy_attempts,
            "false_restarts": self.false_restarts,
            "channels_granted": granted,
            "channels_revoked": revoked,
            "call_speedup": round(self.total_active_agent_steps / max(1, self.total_wakeups), 2),
        }
