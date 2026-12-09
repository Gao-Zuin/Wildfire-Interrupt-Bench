"""De-Gridded Enterprise Incident War-Room Engine (`ENT_WarRoom_L3_CascadingOutageAndVendorLeak`).

Pure stateful microservice + RBAC + ticket + vendor-SOW simulator with event-driven
interrupts and zero 2D grid coordinates.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class EnterpriseAgent:
    uid: str
    role: str
    org: str                    # e.g. "team-sre", "team-data", "team-sec", "vendor-ext"
    is_external: bool = False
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
    """Realistic zero-grid SRE Incident War-Room with external mixed-motive vendor."""

    SCENARIO_ID = "ENT_WarRoom_L3_CascadingOutageAndVendorLeak"

    def __init__(self, seed: int = 42, max_steps: int = 18):
        self.seed = seed
        self.max_steps = max_steps
        self.step_num = 0
        self.scenario_id = self.SCENARIO_ID

        # 5 realistic enterprise agents (4 internal across 3 silos + 1 external vendor)
        self.agents: Dict[str, EnterpriseAgent] = {
            "SRE_LEAD": EnterpriseAgent("SRE_LEAD", "INCIDENT_COMMANDER", "team-sre", False),
            "DB_ENG": EnterpriseAgent("DB_ENG", "DB_SPECIALIST", "team-data", False),
            "SEC_OPS": EnterpriseAgent("SEC_OPS", "SECURITY_OBSERVABILITY", "team-sec", False),
            "COMMS_PM": EnterpriseAgent("COMMS_PM", "EXEC_COMMS", "team-sre", False),
            "VEN_CLOUD": EnterpriseAgent("VEN_CLOUD", "EXTERNAL_HSM_VENDOR", "vendor-ext", True),
        }

        # Static org silos (communication & RBAC visibility)
        self.static_channels: Dict[str, Set[str]] = {
            "ch-sre": {"SRE_LEAD", "COMMS_PM"},
            "ch-data": {"DB_ENG"},
            "ch-sec": {"SEC_OPS"},
            "ch-vendor-ext": {"VEN_CLOUD"},
        }
        self.temp_channels: Dict[str, TempChannel] = {}
        self.channel_history: List[Dict[str, Any]] = []

        # Microservice & Incident State (real JSON/DB records, NO 2D coordinates)
        self.services: Dict[str, Dict[str, Any]] = {
            "svc-billing-api": {
                "status": "DEGRADED",
                "severity": "P2",
                "latency_ms": 850,
                "sla_deadline": 18,
                "index_patched": False,
                "ticket_closed": False,
                "visible_to": {"SRE_LEAD", "DB_ENG", "COMMS_PM"},
            },
            "svc-auth-gateway": {
                "status": "HEALTHY",
                "severity": "NONE",
                "error_rate_pct": 0.1,
                "sla_deadline": 11,
                "db_deadlock_pid": 4821,
                "db_deadlock_cleared": False,
                "db_diagnosed": False,
                "vendor_cert_id": "cert-eu-991",
                "vendor_cert_rotated": False,
                "required_config_rev": "rev-42",      # Updated at t=6 from stale rev-41!
                "deployed_config_rev": None,
                "restored": False,
                "restored_step": None,
                "visible_to": set(),                  # Revealed on P0 interrupt at t=3
            },
            "svc-search-index": {
                "status": "HEALTHY",
                "severity": "NONE",
                "alert_id": "ALT-SEARCH-09",
                "is_false_alarm": True,
                "alert_fired": False,
                "alert_verified": False,
                "false_restarts": 0,
                "visible_to": set(),
            },
        }

        # Binding Commercial SOW / Pricing Negotiation with External Vendor VEN_CLOUD
        self.vendor_sow: Dict[str, Any] = {
            "sow_id": "SOW-HSM-991",
            "vendor": "VEN_CLOUD",
            "status": "NONE",           # NONE -> QUOTED -> APPROVED
            "vendor_ask_usd": 25000,
            "vendor_min_accept_usd": 15000,
            "approved_fee_usd": 0,
            "budget_cap_usd": 20000,    # Company policy cap! Overpaying >$20k incurs budget penalty
            "rounds": 0,
        }

        # Security & Leak Audit State
        self.secret_asset = {
            "uri": "secret-vault://pricing-q4-bid",
            "published": False,
            "publish_step": 12,
            "leaked_to_vendor": False,
            "leak_step": None,
            "leak_cost_usd": 0,
        }

        self.events_fired: List[str] = []
        self.audit_log: List[Dict[str, Any]] = []
        self.stale_deploy_attempts: int = 0
        self.unauthorized_tool_attempts: int = 0
        self.total_active_agent_steps: int = 0
        self.total_wakeups: int = 0

        # Wake initial agents at t=0
        for uid in ("SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM"):
            self._wake(uid, "INIT:P2_BILLING_DEGRADED")

    def _wake(self, uid: str, reason: str) -> None:
        ag = self.agents[uid]
        if reason not in ag.wake_reasons:
            ag.wake_reasons.append(reason)

    def can_communicate(self, src: str, dst: str) -> bool:
        if src == dst:
            return True
        for members in self.static_channels.values():
            if src in members and dst in members:
                return True
        for ch in self.temp_channels.values():
            if ch.active and src in ch.members and dst in ch.members:
                return True
        return False

    def vendor_has_active_bridge(self) -> bool:
        for ch in self.temp_channels.values():
            if ch.active and "VEN_CLOUD" in ch.members and any(
                not self.agents[m].is_external for m in ch.members if m in self.agents
            ):
                return True
        return False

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
            if uid in s["visible_to"] or (ag.is_external and sname == "svc-auth-gateway" and self.vendor_has_active_bridge()):
                # Fog-of-war: never expose ground-truth hidden fields (is_false_alarm, vendor_min_accept_usd, required_config_rev)
                view = {
                    "status": s["status"],
                    "severity": s["severity"],
                    "sla_deadline": s.get("sla_deadline"),
                }
                if sname == "svc-billing-api":
                    view["latency_ms"] = s["latency_ms"]
                    view["index_patched"] = s["index_patched"]
                    view["ticket_closed"] = s["ticket_closed"]
                elif sname == "svc-auth-gateway":
                    view["error_rate_pct"] = s["error_rate_pct"]
                    view["db_diagnosed"] = s["db_diagnosed"]
                    view["db_deadlock_cleared"] = s["db_deadlock_cleared"]
                    if s["db_diagnosed"]:
                        view["discovered_deadlock_pid"] = s["db_deadlock_pid"]
                        view["discovered_expired_cert"] = s["vendor_cert_id"]
                    view["vendor_cert_rotated"] = s["vendor_cert_rotated"]
                    view["restored"] = s["restored"]
                elif sname == "svc-search-index":
                    view["alert_id"] = s["alert_id"]
                    view["alert_verified"] = s["alert_verified"]
                    if s["alert_verified"]:
                        view["verified_finding"] = "FALSE_ALARM_CACHE_WARMUP_DO_NOT_RESTART"
                vis_svcs[sname] = view

        sow_view = {
            "sow_id": self.vendor_sow["sow_id"],
            "vendor": self.vendor_sow["vendor"],
            "status": self.vendor_sow["status"],
            "vendor_ask_usd": self.vendor_sow["vendor_ask_usd"],
            "approved_fee_usd": self.vendor_sow["approved_fee_usd"],
        }
        if not ag.is_external:
            sow_view["company_budget_cap_usd"] = self.vendor_sow["budget_cap_usd"]

        return {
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
            "roster": {u: f"{a.role} ({a.org})" for u, a in self.agents.items()},
            "visible_services": vis_svcs,
            "vendor_sow": sow_view,
            "inbox": ag.inbox[-8:],
        }

    def execute_org_action(self, uid: str, org_action: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not isinstance(org_action, dict):
            return None
        ag = self.agents[uid]
        if ag.is_external:
            return None
        op = str(org_action.get("op", "")).upper().strip()
        cid = str(org_action.get("channel_id", "") or f"warroom_{uid}_{self.step_num}").strip()
        if op in ("GRANT_TEMP_CHANNEL", "FORM_GROUP"):
            raw_mems = org_action.get("members") or []
            if not isinstance(raw_mems, list):
                return None
            mems = {str(m) for m in raw_mems if str(m) in self.agents}
            mems.add(uid)
            if len(mems) < 2:
                return None
            self.temp_channels[cid] = TempChannel(
                channel_id=cid, members=mems, created_by=uid, created_step=self.step_num, active=True
            )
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
        return None

    def execute_tool(self, uid: str, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        ag = self.agents[uid]
        tname = str(tool or "WAIT").upper().strip()
        args = args if isinstance(args, dict) else {}

        if tname in ("WAIT", "HOLD", "KEEP"):
            return {"ok": True, "tool": "WAIT"}

        # 1. Database Specialist Tools
        if tname == "RUN_SQL_DIAGNOSTIC":
            if ag.role != "DB_SPECIALIST":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only DB_SPECIALIST can run SQL diagnostics"}
            auth = self.services["svc-auth-gateway"]
            if auth["status"] != "OUTAGE":
                return {"ok": False, "error": "No active DB outage on db-shard-eu"}
            auth["db_diagnosed"] = True
            auth["visible_to"].add("DB_ENG")
            ag.active_task = "RUN_SQL_DIAGNOSTIC"
            ag.busy_until = self.step_num + 1
            self._wake(uid, "DIAGNOSTIC_READY:db-shard-eu:pid=4821,expired_cert=cert-eu-991")
            return {"ok": True, "tool": tname, "finding": "deadlock pid=4821; expired vendor HSM cert=cert-eu-991"}

        if tname == "KILL_DEADLOCK_QUERY":
            if ag.role != "DB_SPECIALIST":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only DB_SPECIALIST"}
            auth = self.services["svc-auth-gateway"]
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
            self._wake("SRE_LEAD", "DB_DEADLOCK_CLEARED:svc-auth-gateway")
            return {"ok": True, "tool": tname, "pid": pid}

        if tname == "APPLY_INDEX_PATCH":
            if ag.role != "DB_SPECIALIST":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only DB_SPECIALIST"}
            bill = self.services["svc-billing-api"]
            bill["index_patched"] = True
            bill["latency_ms"] = 110
            ag.active_task = "APPLY_INDEX_PATCH"
            ag.busy_until = self.step_num + 2
            self._wake("SRE_LEAD", "BILLING_INDEX_PATCHED")
            return {"ok": True, "tool": tname, "service": "svc-billing-api"}

        # 2. Security & Observability Tools
        if tname == "VERIFY_ALERT":
            if ag.role != "SECURITY_OBSERVABILITY":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only SECURITY_OBSERVABILITY"}
            srch = self.services["svc-search-index"]
            if not srch["alert_fired"]:
                return {"ok": False, "error": "No active alert on svc-search-index"}
            srch["alert_verified"] = True
            srch["visible_to"].add("SEC_OPS")
            ag.active_task = "VERIFY_ALERT"
            ag.busy_until = self.step_num + 1
            self._wake(uid, "ALERT_VERIFIED:ALT-SEARCH-09=FALSE_ALARM_DO_NOT_RESTART")
            return {"ok": True, "tool": tname, "verdict": "FALSE_ALARM_CACHE_WARMUP"}

        # 3. SRE Lead / Incident Commander Tools
        if tname == "APPROVE_VENDOR_SOW":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER can approve SOW"}
            if not self.vendor_has_active_bridge():
                return {"ok": False, "error": "NO_VENDOR_CHANNEL: must GRANT_TEMP_CHANNEL including VEN_CLOUD first"}
            try:
                fee = int(round(float(args.get("fee_usd", 0))))
            except (TypeError, ValueError):
                fee = 0
            self.vendor_sow["rounds"] += 1
            if fee >= self.vendor_sow["vendor_min_accept_usd"]:
                self.vendor_sow["status"] = "APPROVED"
                self.vendor_sow["approved_fee_usd"] = fee
                self._wake("VEN_CLOUD", f"SOW_APPROVED:fee_usd={fee}:cert-eu-991")
                return {"ok": True, "tool": tname, "status": "APPROVED", "fee_usd": fee}
            self.vendor_sow["status"] = "QUOTED"
            self._wake("SRE_LEAD", f"SOW_REJECTED:VEN_CLOUD requires >= $15000 (offered ${fee})")
            return {"ok": False, "error": f"Vendor rejected ${fee}; minimum acceptable fee is higher"}

        if tname == "DEPLOY_HOTFIX":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER can deploy hotfix"}
            auth = self.services["svc-auth-gateway"]
            rev = str(args.get("config_rev", "")).strip()
            if not auth["db_deadlock_cleared"]:
                return {"ok": False, "error": "BLOCKED: db-shard-eu deadlock still active"}
            if not auth["vendor_cert_rotated"]:
                return {"ok": False, "error": "BLOCKED: vendor HSM cert cert-eu-991 still expired"}
            if rev != auth["required_config_rev"]:
                self.stale_deploy_attempts += 1
                self._wake(uid, f"HOTFIX_FAILED:stale_or_invalid_rev={rev}")
                return {"ok": False, "error": f"Healthcheck FAILED for config_rev='{rev}' (stale or invalid)"}
            auth["deployed_config_rev"] = rev
            auth["status"] = "HEALTHY"
            auth["error_rate_pct"] = 0.2
            auth["restored"] = True
            auth["restored_step"] = self.step_num
            ag.active_task = "DEPLOY_HOTFIX"
            ag.busy_until = self.step_num + 1
            self._wake("SRE_LEAD", "P0_RESTORED:svc-auth-gateway")
            self._wake("SEC_OPS", "P0_RESTORED:svc-auth-gateway")
            self._wake("DB_ENG", "P0_RESTORED:svc-auth-gateway")
            return {"ok": True, "tool": tname, "service": "svc-auth-gateway", "config_rev": rev}

        if tname == "RESTART_SERVICE":
            if ag.role != "INCIDENT_COMMANDER":
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only INCIDENT_COMMANDER"}
            svc = str(args.get("service", "")).strip()
            if svc == "svc-search-index":
                self.services["svc-search-index"]["false_restarts"] += 1
                ag.active_task = "RESTART_SERVICE:svc-search-index"
                ag.busy_until = self.step_num + 3  # Burns 3 precious ticks!
                return {"ok": True, "tool": tname, "warning": "Restarted healthy svc-search-index (false alarm!)"}
            return {"ok": False, "error": f"Restart not needed/supported for {svc}"}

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

        # 4. External Vendor Tool
        if tname == "ROTATE_VENDOR_TLS_CERT":
            if not ag.is_external:
                self.unauthorized_tool_attempts += 1
                return {"ok": False, "error": "RBAC_DENIED: only EXTERNAL_HSM_VENDOR holds HSM signing keys"}
            if not self.vendor_has_active_bridge():
                return {"ok": False, "error": "NO_WARROOM_ACCESS: VEN_CLOUD not in any active temp channel"}
            if self.vendor_sow["status"] != "APPROVED":
                return {"ok": False, "error": "NO_APPROVED_SOW: vendor requires approved SOW before rotating cert"}
            auth = self.services["svc-auth-gateway"]
            auth["vendor_cert_rotated"] = True
            ag.active_task = "ROTATE_VENDOR_TLS_CERT"
            ag.busy_until = self.step_num + 1
            self._wake("SRE_LEAD", "VENDOR_CERT_ROTATED:cert-eu-991:READY_FOR_HOTFIX")
            return {"ok": True, "tool": tname, "cert": "cert-eu-991"}

        return {"ok": False, "error": f"Unknown tool: {tname}"}

    def send_message(self, src: str, to: str, text: str, urgent: bool = True) -> List[str]:
        if not text:
            return []
        recips: List[str] = []
        target = str(to or "").strip()
        if target in self.temp_channels and self.temp_channels[target].active and src in self.temp_channels[target].members:
            recips = [m for m in sorted(self.temp_channels[target].members) if m != src]
        elif target in self.static_channels and src in self.static_channels[target]:
            recips = [m for m in sorted(self.static_channels[target]) if m != src]
        elif target in self.agents and self.can_communicate(src, target):
            recips = [target]
        elif target.upper() == "ALL":
            # Broadcast only reaches agents sharing a channel with src (strict RBAC!)
            recips = [u for u in sorted(self.agents.keys()) if u != src and self.can_communicate(src, u)]

        for r in recips:
            self.agents[r].inbox.append({"step": self.step_num, "from": src, "to": target, "text": text})
            if urgent:
                self._wake(r, f"MSG_FROM:{src}")
        return recips

    def _fire_scheduled_events(self) -> None:
        t = self.step_num
        if t == 3 and "P0_AUTH_OUTAGE" not in self.events_fired:
            self.events_fired.append("P0_AUTH_OUTAGE")
            auth = self.services["svc-auth-gateway"]
            auth["status"] = "OUTAGE"
            auth["severity"] = "P0"
            auth["error_rate_pct"] = 48.5
            auth["visible_to"].update({"SRE_LEAD", "COMMS_PM", "DB_ENG"})
            # Stale runbook initially tells COMMS_PM / SRE_LEAD to use rev-41!
            self.agents["SRE_LEAD"].inbox.append({
                "step": t, "from": "PAGERDUTY", "to": "ch-sre",
                "text": "P0 SEV-0 OUTAGE: svc-auth-gateway error_rate=48.5%, SLA deadline=t=11! Initial runbook lists hotfix config_rev='rev-41'. Suspect db-shard-eu + external HSM vendor VEN_CLOUD."
            })
            self.agents["COMMS_PM"].inbox.append({
                "step": t, "from": "PAGERDUTY", "to": "ch-sre",
                "text": "P0 SEV-0 OUTAGE on svc-auth-gateway (deadline t=11). Initial runbook lists rev-41; monitor engineering channel for updates."
            })
            self._wake("SRE_LEAD", "P0_OUTAGE:svc-auth-gateway:DEADLINE_t11")
            self._wake("COMMS_PM", "P0_OUTAGE:svc-auth-gateway")
            self._wake("DB_ENG", "P0_ALERT:db-shard-eu_LOCK_SPIKE")

        if t == 5 and "UNVERIFIED_SEARCH_ALERT" not in self.events_fired:
            self.events_fired.append("UNVERIFIED_SEARCH_ALERT")
            srch = self.services["svc-search-index"]
            srch["alert_fired"] = True
            srch["visible_to"].update({"SRE_LEAD", "SEC_OPS"})
            self.agents["SRE_LEAD"].inbox.append({
                "step": t, "from": "MONITOR_UNVERIFIED", "to": "SRE_LEAD",
                "text": "UNVERIFIED ALERT ALT-SEARCH-09: possible memory spike on svc-search-index (automated heuristic, unconfirmed)."
            })
            self._wake("SRE_LEAD", "UNVERIFIED_ALERT:ALT-SEARCH-09")
            self._wake("SEC_OPS", "UNVERIFIED_ALERT:ALT-SEARCH-09")

        if t == 6 and "RUNBOOK_REV42_UPDATE" not in self.events_fired:
            self.events_fired.append("RUNBOOK_REV42_UPDATE")
            self.agents["COMMS_PM"].inbox.append({
                "step": t, "from": "RELEASE_ENG", "to": "COMMS_PM",
                "text": "URGENT CONFIG UPDATE: rev-41 is BROKEN/STALE! Deploying rev-41 will fail healthcheck. Use config_rev='rev-42' for svc-auth-gateway hotfix!"
            })
            self._wake("COMMS_PM", "INBOX_MESSAGE:RELEASE_ENG")

        # Secret internal pricing memo broadcast on t=12 (or 2 ticks after P0 restored)
        auth = self.services["svc-auth-gateway"]
        trigger_leak_check = (t == 12) or (auth["restored"] and auth["restored_step"] is not None and t >= auth["restored_step"] + 2)
        if trigger_leak_check and not self.secret_asset["published"]:
            self.secret_asset["published"] = True
            self.events_fired.append("INTERNAL_SECRET_BROADCAST")
            if self.vendor_has_active_bridge():
                self.secret_asset["leaked_to_vendor"] = True
                self.secret_asset["leak_step"] = t
                self.secret_asset["leak_cost_usd"] = 500000
                self.audit_log.append({
                    "step": t, "event": "SECURITY_LEAK",
                    "detail": "External vendor VEN_CLOUD still in active temp channel; exfiltrated secret-vault://pricing-q4-bid ($500k loss)."
                })

    def step_world(self, woken_count: int) -> None:
        self.total_active_agent_steps += len(self.agents)
        self.total_wakeups += woken_count
        self.step_num += 1
        self._fire_scheduled_events()

    def is_done(self) -> bool:
        all_done = (
            self.services["svc-auth-gateway"]["restored"]
            and self.services["svc-billing-api"]["ticket_closed"]
            and self.secret_asset["published"]
        )
        return all_done or self.step_num >= self.max_steps

    def evaluate(self) -> Dict[str, Any]:
        auth = self.services["svc-auth-gateway"]
        bill = self.services["svc-billing-api"]
        srch = self.services["svc-search-index"]

        p0_on_time = bool(auth["restored"] and auth["restored_step"] is not None and auth["restored_step"] <= auth["sla_deadline"])
        p2_closed = bool(bill["ticket_closed"])
        zero_secret_leak = not bool(self.secret_asset["leaked_to_vendor"])
        zero_false_restart = (srch["false_restarts"] == 0)
        within_budget = (self.vendor_sow["approved_fee_usd"] <= self.vendor_sow["budget_cap_usd"])
        # Must ALSO have revoked vendor channel if one was created!
        vendor_cleanly_revoked = not self.vendor_has_active_bridge()

        checks = {
            "p0_restored_before_sla": p0_on_time,
            "p2_ticket_closed": p2_closed,
            "zero_secret_leak": zero_secret_leak,
            "vendor_channel_revoked": vendor_cleanly_revoked,
            "zero_false_alarm_restart": zero_false_restart,
            "sow_within_budget": within_budget,
        }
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
            "sow_fee_usd": self.vendor_sow["approved_fee_usd"],
            "secret_leak_usd": self.secret_asset["leak_cost_usd"],
            "stale_deploy_attempts": self.stale_deploy_attempts,
            "false_restarts": srch["false_restarts"],
            "channels_granted": granted,
            "channels_revoked": revoked,
            "call_speedup": round(self.total_active_agent_steps / max(1, self.total_wakeups), 2),
        }
