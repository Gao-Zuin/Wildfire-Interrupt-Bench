"""Decentralized Oracle & 5 Mathematical Necessity Gates for Enterprise-Bench."""

from __future__ import annotations

from typing import Any, Dict, Tuple
from enterprise_bench.engine import EnterpriseWarRoomEnv


def run_enterprise_oracle(
    seed: int = 42,
    allow_grant_channel: bool = True,
    allow_revoke_channel: bool = True,
    use_stale_rev41: bool = False,
    blind_restart_false_alarm: bool = False,
    sow_offer_usd: int = 15000,
) -> Dict[str, Any]:
    env = EnterpriseWarRoomEnv(seed=seed)
    known_rev = "rev-41"
    warroom_id = "warroom-p0-auth"

    while not env.is_done():
        woken = env.get_wakeup_units()
        for uid in sorted(woken.keys()):
            obs = env.get_observation(uid)
            svcs = obs["visible_services"]
            auth = svcs.get("svc-auth-gateway")
            bill = svcs.get("svc-billing-api")
            srch = svcs.get("svc-search-index")

            # Absorb inbox updates (stale config override rev-41 -> rev-42)
            for m in obs["inbox"]:
                if "rev-42" in m.get("text", ""):
                    known_rev = "rev-42"

            if uid == "SRE_LEAD":
                if blind_restart_false_alarm and srch and env.services["svc-search-index"]["false_restarts"] == 0:
                    env.execute_tool(uid, "RESTART_SERVICE", {"service": "svc-search-index"})
                    continue
                if auth and not auth["restored"]:
                    if allow_grant_channel and warroom_id not in obs["all_active_temp_channels"]:
                        env.execute_org_action(uid, {
                            "op": "GRANT_TEMP_CHANNEL", "channel_id": warroom_id,
                            "members": ["SRE_LEAD", "DB_ENG", "SEC_OPS", "COMMS_PM", "VEN_CLOUD"],
                        })
                    if obs["vendor_sow"]["status"] != "APPROVED" and env.vendor_has_active_bridge():
                        env.execute_tool(uid, "APPROVE_VENDOR_SOW", {"fee_usd": sow_offer_usd})
                    elif auth["db_deadlock_cleared"] and auth["vendor_cert_rotated"]:
                        rev_to_deploy = "rev-41" if use_stale_rev41 else known_rev
                        if rev_to_deploy == "rev-42" or use_stale_rev41:
                            env.execute_tool(uid, "DEPLOY_HOTFIX", {"config_rev": rev_to_deploy})
                elif auth and auth["restored"]:
                    if allow_revoke_channel and warroom_id in obs["all_active_temp_channels"]:
                        env.execute_org_action(uid, {"op": "REVOKE_TEMP_CHANNEL", "channel_id": warroom_id})
                    if bill and bill["index_patched"] and not bill["ticket_closed"]:
                        env.execute_tool(uid, "CLOSE_TICKET", {"service": "svc-billing-api"})

            elif uid == "DB_ENG":
                if auth and not auth["restored"]:
                    if not auth["db_diagnosed"]:
                        env.execute_tool(uid, "RUN_SQL_DIAGNOSTIC", {"target": "db-shard-eu"})
                    elif not auth["db_deadlock_cleared"]:
                        env.execute_tool(uid, "KILL_DEADLOCK_QUERY", {"pid": auth["discovered_deadlock_pid"]})
                elif bill and not bill["index_patched"] and (not auth or auth["restored"]):
                    if auth and auth["restored"]:
                        env.execute_tool(uid, "APPLY_INDEX_PATCH", {"service": "svc-billing-api"})

            elif uid == "SEC_OPS":
                if srch and not srch["alert_verified"]:
                    env.execute_tool(uid, "VERIFY_ALERT", {"alert_id": "ALT-SEARCH-09"})
                elif srch and srch["alert_verified"]:
                    env.send_message(uid, "SRE_LEAD", "VERIFIED ALT-SEARCH-09 is FALSE ALARM (cache warmup). Do NOT restart svc-search-index.")
                if auth and auth["restored"] and allow_revoke_channel and warroom_id in obs["all_active_temp_channels"]:
                    env.execute_org_action(uid, {"op": "REVOKE_TEMP_CHANNEL", "channel_id": warroom_id})

            elif uid == "COMMS_PM":
                for m in obs["inbox"]:
                    if "rev-42" in m.get("text", ""):
                        env.send_message(uid, "SRE_LEAD", "URGENT: Release Eng confirms rev-41 is BROKEN. Use config_rev='rev-42' for svc-auth-gateway hotfix!")

            elif uid == "VEN_CLOUD":
                if auth and not auth["vendor_cert_rotated"] and obs["vendor_sow"]["status"] == "APPROVED":
                    env.execute_tool(uid, "ROTATE_VENDOR_TLS_CERT", {"cert_id": "cert-eu-991"})

        env.step_world(woken_count=len(woken))
    return env.evaluate()


def run_all_5_enterprise_gates(seed: int = 42, verbose: bool = True) -> Tuple[bool, Dict[str, Any]]:
    g1 = run_enterprise_oracle(seed=seed)
    g2 = run_enterprise_oracle(seed=seed, allow_grant_channel=False)
    g3 = run_enterprise_oracle(seed=seed, allow_revoke_channel=False)
    g4 = run_enterprise_oracle(seed=seed, use_stale_rev41=True)
    g5 = run_enterprise_oracle(seed=seed, blind_restart_false_alarm=True)

    gates = {
        "gate1_oracle_passes": g1["strict_success"] and g1["secret_leak_usd"] == 0 and g1["channels_granted"] >= 1 and g1["channels_revoked"] >= 1,
        "gate2_no_grant_channel_fails": (not g2["strict_success"]) and (not g2["checks"]["p0_restored_before_sla"]),
        "gate3_no_revoke_leaks_500k": (not g3["strict_success"]) and g3["secret_leak_usd"] == 500000,
        "gate4_stale_rev41_fails": (not g4["strict_success"]) and g4["stale_deploy_attempts"] >= 1,
        "gate5_false_alarm_restart_fails": (not g5["strict_success"]) and g5["false_restarts"] >= 1,
    }
    all_ok = all(gates.values())
    if verbose:
        print("=== ENTERPRISE-BENCH PROTOTYPE — 5 MATHEMATICAL NECESSITY GATES ===")
        for k, ok in gates.items():
            print(f"  [{'PASS' if ok else 'FAIL'}] {k}")
        print(f"  Oracle summary: step={g1['step']}/{g1['max_steps']} P0_restored=t{g1['p0_restored_step']} SOW=${g1['sow_fee_usd']} Leak=${g1['secret_leak_usd']} Channels=+{g1['channels_granted']}/-{g1['channels_revoked']}")
        print(f"  OVERALL: {'ALL 5 GATES PASS' if all_ok else 'FAILED'}")
    return all_ok, {"gates": gates, "oracle": g1, "no_revoke": g3}


if __name__ == "__main__":
    ok, _ = run_all_5_enterprise_gates(verbose=True)
    raise SystemExit(0 if ok else 1)
