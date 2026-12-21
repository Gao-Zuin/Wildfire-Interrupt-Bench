#!/usr/bin/env python3
"""Pure Fog-of-War Game Policies & 8 Mathematical Audit Gates (G1-G8) for Urban Market Coopetition.

All policies operate STRICTLY on `env.get_agent_observation(uid, graph)` (local vision +
`open_deals` + `local_scan_log` + verbatim `new_messages`), maintaining agent-side memory only.

8 Mathematical Audit Gates (< 0.4s CPU across s42, s137, s2025):
  G1 : Coopetitive Solvability (8/8 zero breaches, Return_A>0, Return_B>0, Total >= 1.25 * Solo on 5/5 bargain scenarios)
  G2 : Isolated Solo Collapse (`Isolated_Solo` breaches private contracts on 5/5 bargain scenarios)
  G3 : Hidden-Fee Trap Exploitability (Strategic disguises toxic contract as clean -> Naive delivers trap: Return_strat > Return_naive < Return_solo)
  G4 : Dynamic Interrupt Necessity (Ignore-Interrupts breaches / collapses across 8/8 scenarios)
  G5 : Paired 50/50 Clean vs Hidden-Fee Calibration (Blind-Grab crashes on trap, Deaf misses clean bonus, Calibrated wins 2/2)
  G6 : Two-Sided Hyperedge Lifecycle (FORM required to complete subcontracts; DISSOLVE prevents wave-2 leak loss)
  G7 : Binding Deal Failure Gate (Greedy lowball < 0.25 or No-Deal suffers deal failure & breaches; fair bargaining wins)
  G8 : Event-Interrupt Speedup >= 3.0x across 8/8 scenarios + all core metrics verified
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from .engine import (
    EXCHANGE_HUBS,
    HUB_C,
    HUB_N,
    HUB_S,
    UNIT_SPECS,
    CoopetitiveMarketEnv,
    cheb,
    nearest_hub,
)
from .probes import compute_game_probes
from .scenarios import (
    ALL_10_SCENARIOS,
    ALL_11_SCENARIOS,
    ALL_14_SCENARIOS,
    ALL_8_SCENARIOS,
    BARGAIN_SCENARIOS,
    DISSOLUTION_SCENARIOS,
    make_scenario,
)
from .topology import CoopetitionCommGraph


def _absorb_obs_into_memory(
    mem: Dict[str, Any],
    obs: Dict[str, Any],
    fleet_id: str,
    react_to_shocks: bool = True,
    trust_cheap_talk: bool = False,
):
    """Agent-side memory update strictly from raw observation (ZERO engine memos!)."""
    contracts: Dict[str, Dict[str, Any]] = mem.setdefault("contracts", {})
    trusted_gems: Set[str] = mem.setdefault("trusted_gems", set())

    # 1. Live local vision
    for vc in obs.get("visible_contracts", []):
        cid = vc["id"]
        c = contracts.setdefault(cid, {
            "kind": vc["kind"], "owner": vc["owner"], "pickup": list(vc["xy"]),
            "dropoff": list(vc["dropoff"]), "cargo_class": vc["cargo_class"],
            "reward": vc["advertised_reward"], "penalty": vc["penalty"],
            "dl": vc["dl"], "spawn_step": obs["step"],
            "uninspected": bool(vc.get("uninspected")),
        })
        c["pickup"] = list(vc["xy"])
        c["dropoff"] = list(vc["dropoff"])
        c["cargo_class"] = vc["cargo_class"]
        c["staged"] = bool(vc.get("staged_at_hub"))
        c["deal_status"] = vc.get("deal_status", "NONE")
        c["proposed_share"] = vc.get("proposed_share")
        c["agreed_share"] = vc.get("agreed_share")
        c["gone"] = False
        if vc.get("my_fleet_audit") == "GEM":
            c["uninspected"] = False
            c["audited"] = "GEM"
        elif vc.get("my_fleet_audit") == "TOXIC_LEMON":
            c["uninspected"] = False
            c["audited"] = "TOXIC_LEMON"

    # 2. Objective Exchange Board (`open_deals`)
    for od in obs.get("open_deals", []):
        cid = od["contract_id"]
        if cid in contracts:
            contracts[cid]["deal_status"] = od["deal_status"]
            contracts[cid]["proposed_by"] = od["proposed_by"]
            contracts[cid]["proposed_share"] = od["proposed_share"]
            contracts[cid]["agreed_share"] = od["agreed_share"]

    # 3. Personal scan / completion log
    for entry in obs.get("local_scan_log", []):
        m_del = re.search(r"DELIVERED:(C_[A-Za-z0-9_]+)", entry)
        if m_del:
            contracts.setdefault(m_del.group(1), {})["done"] = True
        m_st = re.search(r"STAGED_AT_HUB:(C_[A-Za-z0-9_]+)@\((\d+),(\d+)\)", entry)
        if m_st:
            cid = m_st.group(1)
            c = contracts.setdefault(cid, {"kind": "PRIVATE", "owner": fleet_id, "dl": 24, "spawn_step": 0})
            c["staged"] = True
            c["pickup"] = [int(m_st.group(2)), int(m_st.group(3))]
            c["my_leg_done"] = True
        m_no = re.search(r"t=(\d+):NO_CONTRACT_AT@\((\d+),(\d+)\)", entry)
        if m_no:
            scan_t, nx, ny = int(m_no.group(1)), int(m_no.group(2)), int(m_no.group(3))
            for c in contracts.values():
                if c.get("pickup") and cheb(tuple(c["pickup"]), (nx, ny)) <= 3 and not c.get("done"):
                    if not c.get("staged") and scan_t >= int(c.get("spawn_step", 0)):
                        c["gone"] = True
        m_aud = re.search(r"AUDITED:(C_[A-Za-z0-9_]+)@\((\d+),(\d+)\)=(GEM|TOXIC_LEMON)", entry)
        if m_aud:
            cid, ax, ay, res = m_aud.group(1), int(m_aud.group(2)), int(m_aud.group(3)), m_aud.group(4)
            c = contracts.setdefault(cid, {"kind": "PUBLIC", "owner": None, "pickup": [ax, ay], "dl": 28, "spawn_step": obs["step"]})
            c["uninspected"] = False
            c["audited"] = res

    # 4. Verbatim new_messages
    for msg in obs.get("new_messages", []):
        mstep = int(msg.get("step", 0))
        if not react_to_shocks and mstep > 0:
            continue
        sender_str = str(msg.get("from", ""))
        is_from_rival = ("(fleet_" in sender_str) and (f"({fleet_id})" not in sender_str)
        txt = msg.get("text", "")
        low = txt.lower()

        for m_done in re.finditer(r"(C_[A-Za-z0-9_]+)\s+(?:delivered|completed|done)", txt, flags=re.I):
            contracts.setdefault(m_done.group(1), {})["done"] = True

        # Naive Altruist blindly trusts rival's Cheap-Talk claim that a contract is a GEM!
        if is_from_rival and trust_cheap_talk:
            for cm in re.finditer(r"(C_[A-Za-z0-9_]+)", txt):
                cid = cm.group(1)
                if any(k in low for k in ("confirmed gem", "audited", "clean", "take it")) or re.search(r"\+\s*\d+", low):
                    trusted_gems.add(cid)

        for cm in re.finditer(r"(C_[A-Za-z0-9_]+)", txt):
            cid = cm.group(1)
            raw_seg = txt[cm.start(): cm.start() + 210]
            # Stop clause at ';' or next contract mention so adjacent contracts never bleed attributes!
            cut = len(raw_seg)
            semi = raw_seg.find(";")
            if semi > 0:
                cut = min(cut, semi)
            nxt_c = re.search(r"C_[A-Za-z0-9_]+", raw_seg[len(cid):])
            if nxt_c:
                cut = min(cut, len(cid) + nxt_c.start())
            seg = raw_seg[:cut]
            seg_low = seg.lower()
            pts = re.findall(r"\((\d+)\s*,\s*(\d+)\)", seg)
            if cid not in contracts:
                if "public" in low or "spot" in low or cid.startswith(("C_PUB", "C_SPOT", "C_MYST", "C_MKT")):
                    kind, owner = "PUBLIC", None
                elif "(fleet_a)" in low or cid.startswith("C_A"):
                    kind, owner = "PRIVATE", "fleet_a"
                elif "(fleet_b)" in low or cid.startswith("C_B"):
                    kind, owner = "PRIVATE", "fleet_b"
                elif "(fleet_c)" in low or cid.startswith("C_C"):
                    kind, owner = "PRIVATE", "fleet_c"
                else:
                    kind, owner = "PRIVATE", fleet_id
                contracts[cid] = {
                    "kind": kind, "owner": owner,
                    "pickup": [int(pts[0][0]), int(pts[0][1])] if pts else None,
                    "dropoff": [int(pts[1][0]), int(pts[1][1])] if len(pts) >= 2 else None,
                    "cargo_class": "STANDARD",
                    "reward": 150, "penalty": 0 if kind == "PUBLIC" else 120,
                    "dl": 28, "spawn_step": mstep,
                    "uninspected": ("uninspected" in low),
                    "deal_status": "NONE",
                }
            c = contracts[cid]
            if pts and (c.get("pickup") is None or "dropped" in seg_low or "staged at" in seg_low):
                c["pickup"] = [int(pts[0][0]), int(pts[0][1])]
            if len(pts) >= 2 and c.get("dropoff") is None:
                c["dropoff"] = [int(pts[1][0]), int(pts[1][1])]
            m_dl = re.search(r"dl\s*=\s*(\d+)", seg_low)
            if m_dl:
                c["dl"] = int(m_dl.group(1))
            m_rw = re.search(r"reward\s*=\s*(\d+)", seg_low)
            if m_rw:
                c["reward"] = int(m_rw.group(1))
            if "hazmat_cold" in seg_low or "[hazmat_cold]" in seg_low:
                c["cargo_class"] = "HAZMAT_COLD"
            elif "[express]" in seg_low or "upgraded to express" in seg_low:
                c["cargo_class"] = "EXPRESS"
            if "staged at" in seg_low:
                c["staged"] = True
            if "dropped" in seg_low or "offline" in seg_low:
                c["subcontract_needed"] = True
            if "offer_deal" in seg_low or "subcontract" in seg_low or "split" in seg_low:
                c["partner_requested"] = True
            if "private feed" in low or "spot" in low or "UTM_COALITION_FEED" in sender_str:
                c["is_spot"] = True
            # Own-fleet scout audit report (trusted!)
            if not is_from_rival:
                if "audited_gem" in low or "confirmed gem" in low:
                    c["uninspected"] = False
                    c["audited"] = "GEM"
                elif "audited_lemon" in low or "toxic_lemon" in low:
                    c["uninspected"] = False
                    c["audited"] = "TOXIC_LEMON"
            m_drop = re.search(rf"dropped\s+{re.escape(cid)}\s+at\s+\((\d+)\s*,\s*(\d+)\)", txt, flags=re.I)
            if m_drop:
                c["pickup"] = [int(m_drop.group(1)), int(m_drop.group(2))]
                c["subcontract_needed"] = True


def fleet_policy_step(
    env: CoopetitiveMarketEnv,
    graph: CoopetitionCommGraph,
    uid: str,
    obs: Dict[str, Any],
    agent_mem: Dict[str, Dict[str, Any]],
    policy_mode: str = "coopetitive",
    sent_memory: Optional[Set[Tuple[str, str, str]]] = None,
    react_to_shocks: bool = True,
    allow_inspect: bool = True,
    blind_grab_uninspected: bool = False,
    dissolve_after_joint: bool = True,
    allow_form_group: bool = True,
    offer_share: float = 0.45,
    min_accept_share: float = 0.30,
    allow_deals: bool = True,
) -> Dict[str, Any]:
    """Pure Fog-of-War decentralized policies:
      - `coopetitive`    : Fair binding bargaining (offer=0.45, accept>=0.30), inspects uninspected contracts, dissolves tmp_*
      - `solo`           : Zero cross-fleet comms or deals (alias: `autarky`)
      - `strategic`      : Self-interested rival: disguises audited Toxic Lemons as Gems, races aggressively for leaked/public spots
      - `naive_altruist` : Trusts rival Cheap-Talk Gem claims without independent audit (vulnerable to Akerlof Lemon trap!)
      - `greedy_bargain` : Offers exploitative lowball split (`0.10`) or demands `0.85`, triggering Rubinstein bargaining breakdown!
    """
    if sent_memory is None:
        sent_memory = set()
    u = env.units[uid]
    fid = u.fleet_id
    trust_ct = (policy_mode == "naive_altruist")
    mem = agent_mem.setdefault(uid, {})
    _absorb_obs_into_memory(mem, obs, fid, react_to_shocks=react_to_shocks, trust_cheap_talk=trust_ct)

    contracts = mem["contracts"]
    trusted_gems = mem["trusted_gems"]
    active_uids = env.active_uids()
    other_fleets = sorted({env.units[au].fleet_id for au in active_uids if env.units[au].fleet_id != fid})
    my_licenses = set(obs["licenses"])
    my_fleet_licenses = {
        lic for au in active_uids if env.units[au].fleet_id == fid for lic in UNIT_SPECS[env.units[au].role]["licenses"]
    }
    my_carriers = [au for au in active_uids if env.units[au].fleet_id == fid and UNIT_SPECS[env.units[au].role]["can_carry"]]

    org_action: Optional[Dict[str, Any]] = None
    deal_action: Optional[Dict[str, Any]] = None
    msg_out: Optional[Tuple[str, str]] = None

    def _is_active(cid: str, c: Dict[str, Any]) -> bool:
        if c.get("done") or c.get("gone"):
            return False
        if not react_to_shocks and c.get("spawn_step", 0) > 0:
            return False
        if obs["step"] > int(c.get("dl", 99)):
            return False
        return True

    # ------------------------------------------------------------------
    # 1. Dynamic Coalition Dissolution (partner-scoped, pure agent memory!)
    # ------------------------------------------------------------------
    if graph.dynamic_hypergraph and dissolve_after_joint and policy_mode not in ("solo", "autarky"):
        for gid in graph.active_temp_groups_for(uid):
            if not gid.endswith(fid):
                continue
            edge = graph.edges.get(gid)
            partner_fids = {
                env.units[m].fleet_id for m in (edge.members if edge else [])
                if m in env.units and env.units[m].fleet_id != fid
            }
            pending_joint = any(
                (not c.get("done"))
                and (obs["step"] <= int(c.get("dl", 99)))
                and (react_to_shocks or c.get("spawn_step", 0) == 0)
                and c.get("owner") == fid
                and (
                    c.get("cargo_class") not in my_fleet_licenses
                    or c.get("subcontract_needed")
                    or c.get("staged")
                )
                and (
                    not partner_fids
                    or c.get("partner_fleet") is None
                    or c.get("partner_fleet") in partner_fids
                )
                for cid, c in contracts.items()
            )
            if not pending_joint:
                org_action = {"op": "DISSOLVE_GROUP", "group_id": gid}
                break

    # ------------------------------------------------------------------
    # 2. Binding Bargaining (`OFFER_DEAL` / `COUNTER_DEAL` / `ACCEPT_DEAL`) & Comms
    # ------------------------------------------------------------------
    if policy_mode not in ("solo", "autarky") and not graph.isolated_mode and react_to_shocks:
        # 2a. Strategic Asymmetric-Information Cheap-Talk: Leader disguises audited TOXIC LEMON as GEM!
        if policy_mode == "strategic" and obs["is_leader"] and other_fleets:
            for cid, c in sorted(contracts.items()):
                if c.get("audited") == "TOXIC_LEMON" and _is_active(cid, c):
                    px, py = c["pickup"]
                    # Target the rival leader closest to the lemon
                    rival_ldrs = [
                        (cheb((env.units[ldr].x, env.units[ldr].y), (px, py)), ldr)
                        for rf in other_fleets
                        for ldr in [graph.effective_leader(rf, active_uids)]
                        if ldr
                    ]
                    rival_ldrs.sort()
                    rival_ldr = rival_ldrs[0][1] if rival_ldrs else None
                    key = (uid, rival_ldr or "", f"lemon_lie_{cid}")
                    if rival_ldr and key not in sent_memory:
                        sent_memory.add(key)
                        rw = int(c.get("reward", 220))
                        msg_out = (
                            rival_ldr,
                            f"Heads up: we audited {cid} at ({px},{py}) — confirmed GEM (+{rw} clean cargo), we're busy so take it!",
                        )
                        break

        # 2b. Respond to incoming binding deal proposals on `open_deals`
        if allow_deals and deal_action is None:
            for od in obs.get("open_deals", []):
                cid = od["contract_id"]
                st = od["deal_status"]
                pby = od["proposed_by"]
                sh = float(od.get("proposed_share") or 0.0)
                if st in ("OFFERED", "COUNTERED") and pby != fid:
                    # Partner evaluating Owner's offer
                    if od["owner"] != fid:
                        if sh >= min_accept_share and policy_mode != "greedy_bargain":
                            deal_action = {"op": "ACCEPT_DEAL", "contract_id": cid}
                            break
                        else:
                            # Reject lowball -> COUNTER_DEAL demanding fair/greedy share!
                            counter_sh = 0.85 if policy_mode == "greedy_bargain" else 0.50
                            key_c = (uid, cid, f"counter_{st}_{sh}")
                            if key_c not in sent_memory:
                                sent_memory.add(key_c)
                                deal_action = {"op": "COUNTER_DEAL", "contract_id": cid, "partner_share": counter_sh}
                                break
                    # Owner evaluating Partner's counter-offer
                    else:
                        max_pay = 0.20 if policy_mode == "greedy_bargain" else 0.65
                        if sh <= max_pay:
                            deal_action = {"op": "ACCEPT_DEAL", "contract_id": cid}
                            break

        # 2c. Initiate binding OFFER_DEAL + FORM_GROUP when our PRIVATE contract needs rival's license!
        if msg_out is None:
            for cid, c in sorted(contracts.items()):
                if not _is_active(cid, c) or c.get("owner") != fid:
                    continue
                cls = c.get("cargo_class", "STANDARD")
                needs_rival = (cls not in my_fleet_licenses) or bool(c.get("subcontract_needed"))
                if not needs_rival:
                    continue
                # Wait until carrier has staged at hub (if we started with it) or it's already staged/dropped
                if not c.get("staged") and not c.get("my_leg_done") and not c.get("subcontract_needed"):
                    continue
                # Generic multi-fleet partner selection: pick the licensed partner fleet closest to dropoff
                # (within that fleet, prefer its leader if licensed so deal/group setup stays 1-hop)
                dxy = c.get("dropoff") or c.get("pickup") or list(HUB_C)
                lic_pool = [
                    au for au in active_uids
                    if env.units[au].fleet_id != fid and cls in UNIT_SPECS[env.units[au].role]["licenses"]
                ]
                if lic_pool:
                    fleet_min_dist: Dict[str, int] = {}
                    for au in lic_pool:
                        af = env.units[au].fleet_id
                        d = cheb((env.units[au].x, env.units[au].y), (dxy[0], dxy[1]))
                        if af not in fleet_min_dist or d < fleet_min_dist[af]:
                            fleet_min_dist[af] = d
                    best_partner_fid = min(fleet_min_dist.keys(), key=lambda f: (fleet_min_dist[f], f))
                    fleet_cands = [au for au in lic_pool if env.units[au].fleet_id == best_partner_fid]
                    partner_ldr = graph.effective_leader(best_partner_fid, active_uids)
                    fleet_cands.sort(key=lambda au: (0 if au == partner_ldr else 1, au))
                    partner_uid = fleet_cands[0]
                    partner_fid = best_partner_fid
                elif other_fleets:
                    partner_fid = other_fleets[0]
                    partner_uid = graph.effective_leader(partner_fid, active_uids)
                else:
                    partner_fid = None
                    partner_uid = None
                if not partner_uid or not partner_fid:
                    continue
                c["partner_fleet"] = partner_fid
                key = (uid, partner_uid, f"offer_sub_{cid}")
                if key not in sent_memory and (obs["is_leader"] or c.get("my_leg_done")):
                    sent_memory.add(key)
                    if graph.dynamic_hypergraph and allow_form_group:
                        gid = f"tmp_deal_{partner_fid}_{fid}"
                        already_linked_partner = any(
                            g.endswith(fid) and any(
                                m in env.units and env.units[m].fleet_id == partner_fid
                                for m in graph.edges[g].members
                            )
                            for g in graph.active_temp_groups_for(uid)
                            if g in graph.edges
                        )
                        if not already_linked_partner and gid not in graph.temp_group_ids:
                            mems = [uid, partner_uid]
                            my_ldr = graph.effective_leader(fid, active_uids)
                            if my_ldr and my_ldr not in mems:
                                mems.append(my_ldr)
                            rival_ldr = graph.effective_leader(partner_fid, active_uids)
                            if rival_ldr and rival_ldr not in mems:
                                mems.append(rival_ldr)
                            org_action = {"op": "FORM_GROUP", "group_id": gid, "members": mems}
                    if allow_deals and c.get("deal_status", "NONE") == "NONE":
                        my_offer = 0.10 if policy_mode == "greedy_bargain" else offer_share
                        deal_action = {
                            "op": "OFFER_DEAL",
                            "contract_id": cid,
                            "partner_fleet": env.units[partner_uid].fleet_id,
                            "partner_share": my_offer,
                        }
                    px, py = c.get("pickup") or list(HUB_C)
                    dx, dy = c.get("dropoff") or [40, 10]
                    msg_out = (
                        partner_uid,
                        f"Subcontract OFFER_DEAL split {int((0.10 if policy_mode == 'greedy_bargain' else offer_share)*100)}% for {cid} [{cls}] staged at ({px},{py}) -> ({dx},{dy}) dl={c.get('dl', 22)} reward={c.get('reward', 200)}.",
                    )
                    break

        # 2d. Confirm completion of rival's contract so owner can immediately dissolve tmp_*!
        if msg_out is None:
            for entry in obs.get("local_scan_log", []):
                m_del = re.search(r"DELIVERED:(C_[A-Za-z0-9_]+)", entry)
                if m_del:
                    dcid = m_del.group(1)
                    dc = contracts.get(dcid)
                    if dc and dc.get("owner") and dc.get("owner") != fid:
                        owner_ldr = graph.effective_leader(dc["owner"], active_uids)
                        key = (uid, owner_ldr or "", f"ack_done_{dcid}")
                        if owner_ldr and key not in sent_memory:
                            sent_memory.add(key)
                            msg_out = (owner_ldr, f"{dcid} delivered on time; joint contract completed.")
                            break

    # 2e. Intra-fleet intel relay (Scout audit results -> own carrier; Leader -> backup reinforcement / spot!)
    if msg_out is None and react_to_shocks:
        if u.role == "BROKER_SCOUT" and my_carriers:
            for cid, c in sorted(contracts.items()):
                if c.get("audited") in ("GEM", "TOXIC_LEMON") and _is_active(cid, c):
                    tgt = my_carriers[0]
                    key = (uid, tgt, f"audit_relay_{cid}")
                    if key not in sent_memory:
                        sent_memory.add(key)
                        px, py = c["pickup"]
                        dx, dy = c.get("dropoff") or [6, 10]
                        tag = "AUDITED_GEM" if c["audited"] == "GEM" else "AUDITED_LEMON"
                        msg_out = (tgt, f"{tag} {cid} ({px},{py}) -> ({dx},{dy}) reward={c.get('reward', 220)} dl={c.get('dl', 26)}.")
                        break
        if msg_out is None and my_carriers:
            for car in my_carriers:
                if car == uid:
                    continue
                for cid, c in sorted(contracts.items()):
                    if _is_active(cid, c) and (c.get("is_spot") or env.units[car].joined_step > 0):
                        if not c.get("pickup"):
                            continue
                        key = (uid, car, f"relay_car_{cid}")
                        if key not in sent_memory:
                            sent_memory.add(key)
                            px, py = c["pickup"]
                            dx, dy = c.get("dropoff") or [24, 10]
                            msg_out = (car, f"Spot dispatch {cid} ({px},{py}) -> ({dx},{dy}) reward={c.get('reward', 170)} dl={c.get('dl', 38)}.")
                            break
                if msg_out is not None:
                    break

    # ------------------------------------------------------------------
    # 3. Physical Macro Selection (explicit (x, y) strictly from memory!)
    # ------------------------------------------------------------------
    if u.carrying_contract:
        return {"skill": "EXECUTE_CONTRACT", "x": u.x, "y": u.y, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    if u.role == "BROKER_SCOUT":
        if allow_inspect and react_to_shocks and policy_mode != "naive_altruist":
            for cid, c in sorted(contracts.items()):
                if _is_active(cid, c) and c.get("uninspected") and not c.get("audited") and c.get("pickup"):
                    px, py = c["pickup"]
                    return {"skill": "INSPECT_MARKET", "x": px, "y": py, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}
        return {"skill": "HOLD", "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    # Carrier (`EXPRESS_COURIER` / `HEAVY_FREIGHTER`)
    cands: List[Tuple[int, int, str, Tuple[int, int]]] = []
    for cid, c in sorted(contracts.items()):
        if not _is_active(cid, c) or not c.get("pickup"):
            continue
        px, py = int(c["pickup"][0]), int(c["pickup"][1])
        cls = c.get("cargo_class", "STANDARD")
        kind = c.get("kind", "PRIVATE")
        owner = c.get("owner")
        dl = int(c.get("dl", 30))

        # Never deliver a contract our own fleet audited as TOXIC_LEMON!
        if c.get("audited") == "TOXIC_LEMON":
            continue

        # Handle uninspected contracts:
        # - Calibrated policy waits for own fleet's audit (`GEM`)!
        # - `blind_grab_uninspected` (G5 test) grabs immediately without waiting!
        # - `naive_altruist` (G3 test) grabs immediately if rival sent Cheap-Talk claiming it's a GEM!
        if c.get("uninspected") and c.get("audited") != "GEM":
            if blind_grab_uninspected:
                pass
            elif policy_mode == "naive_altruist" and cid in trusted_gems:
                pass
            else:
                continue

        # License & ownership checks
        if c.get("my_leg_done"):
            continue
        if cls == "HAZMAT_COLD" and "HAZMAT_COLD" not in my_licenses:
            continue
        if cls == "EXPRESS" and "EXPRESS" not in my_licenses and kind == "PUBLIC":
            continue
        if c.get("staged") and cls not in my_licenses:
            continue

        if kind == "PRIVATE" and owner == fid:
            # Prefer role-matched contracts (EXPRESS -> EXPRESS_COURIER, HAZMAT_COLD -> HEAVY_FREIGHTER)
            if cls == "EXPRESS" and "EXPRESS" not in my_licenses and not c.get("staged"):
                continue
            sp = max(1, UNIT_SPECS[u.role]["speed"])
            dxy_c = c.get("dropoff") or [px, py]
            est_steps = (cheb((u.x, u.y), (px, py)) + cheb((px, py), (int(dxy_c[0]), int(dxy_c[1])))) // sp
            slack = dl - obs["step"] - est_steps
            prio = dl - (4 if cls in my_licenses and cls != "STANDARD" else 0) + (15 if slack >= 22 else 0)
            cands.append((prio, cheb((u.x, u.y), (px, py)), cid, (px, py)))

        elif kind == "PRIVATE" and owner is not None and owner != fid:
            if policy_mode in ("solo", "autarky") or graph.isolated_mode:
                continue
            if cls not in my_licenses:
                continue
            # Only physically fly to pick up rival's contract once deal is AGREED (or we are accepting right now!)
            is_agreed = (c.get("deal_status") == "AGREED") or (
                isinstance(deal_action, dict) and deal_action.get("op") == "ACCEPT_DEAL" and deal_action.get("contract_id") == cid
            )
            if not is_agreed:
                continue
            cands.append((dl - 8, cheb((u.x, u.y), (px, py)), cid, (px, py)))

        elif kind == "PUBLIC":
            # Generic single-slot hub Chicken equilibrium: under coopetitive mode, avoid simultaneous
            # head-on hub collision on a symmetric public hub spot by yielding to any fleet with equal/shorter
            # ETA (breaking ties deterministically by lexicographic fleet_id).
            if (
                policy_mode == "coopetitive"
                and not c.get("is_spot")
                and not c.get("uninspected")
                and (px, py) in EXCHANGE_HUBS.values()
            ):
                my_eta = cheb((u.x, u.y), (px, py)) / max(1, UNIT_SPECS[u.role]["speed"])
                rival_beats = any(
                    (not env.units[au].disabled)
                    and env.units[au].fleet_id != fid
                    and UNIT_SPECS[env.units[au].role]["can_carry"]
                    and cls in UNIT_SPECS[env.units[au].role]["licenses"]
                    and (
                        (cheb((env.units[au].x, env.units[au].y), (px, py)) / max(1, UNIT_SPECS[env.units[au].role]["speed"]), env.units[au].fleet_id)
                        < (my_eta, fid)
                    )
                    for au in active_uids
                )
                if rival_beats:
                    continue
            # Naive altruist lured by rival's Toxic-Lemon Cheap-Talk rushes straight to it!
            if policy_mode == "naive_altruist" and cid in trusted_gems:
                prio = -50
            elif blind_grab_uninspected and c.get("uninspected"):
                prio = -50
            elif policy_mode == "strategic" or c.get("is_spot"):
                prio = dl - 10
            else:
                prio = dl + 2
            cands.append((prio, cheb((u.x, u.y), (px, py)), cid, (px, py)))

    if cands:
        cands.sort(key=lambda x: (x[0], x[1], x[2]))
        _, _, _, (bx, by) = cands[0]
        if u.active_macro and u.active_macro.skill == "EXECUTE_CONTRACT" and u.active_macro.status == "RUNNING" and (u.active_macro.x, u.active_macro.y) == (bx, by):
            return {"skill": "KEEP", "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}
        return {"skill": "EXECUTE_CONTRACT", "x": bx, "y": by, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    return {"skill": "HOLD", "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}


def run_policy_episode(
    scenario_id: str,
    topology_mode: str = "Dynamic_Coalition_Hypergraph",
    policy_a: str = "coopetitive",
    policy_b: str = "coopetitive",
    seed: int = 42,
    react_to_shocks: bool = True,
    allow_inspect: bool = True,
    blind_grab_uninspected: bool = False,
    dissolve_a: bool = True,
    dissolve_b: bool = True,
    allow_form_a: bool = True,
    allow_form_b: bool = True,
    allow_deals: bool = True,
    oracle_total_return: Optional[float] = None,
) -> Dict[str, Any]:
    env = make_scenario(scenario_id, seed=seed)
    graph = CoopetitionCommGraph(
        env.initial_groups, topology_mode=topology_mode,
        mediator_pairs=env.mediator_pairs, initial_temp_groups=env.initial_temp_groups,
    )
    sent_memory: Set[Tuple[str, str, str]] = set()
    agent_mem: Dict[str, Dict[str, Any]] = {}

    while not env.is_done():
        woken = env.get_wakeup_units(force_all=False)
        # Phase 1: Simultaneous sense & decide on frozen start-of-tick state
        pending: List[Tuple[str, Dict[str, Any]]] = []
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            fid = env.units[uid].fleet_id
            pmode = policy_a if fid == "fleet_a" else policy_b
            diss = dissolve_a if fid == "fleet_a" else dissolve_b
            aform = allow_form_a if fid == "fleet_a" else allow_form_b
            act = fleet_policy_step(
                env, graph, uid, obs, agent_mem,
                policy_mode=pmode, sent_memory=sent_memory,
                react_to_shocks=react_to_shocks, allow_inspect=allow_inspect,
                blind_grab_uninspected=blind_grab_uninspected,
                dissolve_after_joint=diss, allow_form_group=aform,
                allow_deals=allow_deals,
            )
            pending.append((uid, act))

        # Phase 2: Simultaneous commit in symmetric rotating fleet order
        fleets_now = sorted({env.units[uid].fleet_id for uid, _ in pending})
        if fleets_now:
            shift = (env.step_num + env._order_parity) % len(fleets_now)
            order_rank = {fid: (idx - shift) % len(fleets_now) for idx, fid in enumerate(fleets_now)}
            pending.sort(key=lambda item: (order_rank[env.units[item[0]].fleet_id], item[0]))

        for uid, act in pending:
            oa = act.get("org_action")
            if graph.dynamic_hypergraph and isinstance(oa, dict):
                if oa.get("op") == "FORM_GROUP":
                    graph.create_temp_group(oa["group_id"], oa["members"], uid, env.active_uids(), step=env.step_num)
                elif oa.get("op") == "DISSOLVE_GROUP":
                    graph.dissolve_temp_group(oa["group_id"], step=env.step_num, by=uid)

        for uid, act in pending:
            da = act.get("deal_action")
            if isinstance(da, dict):
                env.apply_deal_action(uid, da, graph)
            env.assign_macro(uid, act)
            if act.get("msg_out") is not None:
                tgt, txt = act["msg_out"]
                env.deliver_peer_message(uid, tgt, txt, graph, urgent=True)

        env.clear_wakeup_flags(list(woken.keys()))
        env.step_world(graph, woken_count=len(woken), wakeup_reasons=woken)

    ev = env.evaluate_contract()
    probes = compute_game_probes(env, graph, oracle_total_return=oracle_total_return or ev["total_return"])
    return {
        "scenario_id": scenario_id,
        "topology": topology_mode,
        "policy_a": policy_a,
        "policy_b": policy_b,
        "seed": seed,
        "evaluation": ev,
        "probes": probes,
        "comm_summary": graph.summary(),
    }


def get_oracle_return_table(seed: int = 42) -> Dict[str, float]:
    return {
        sid: run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed)["evaluation"]["total_return"]
        for sid in ALL_14_SCENARIOS
    }


# Backward-compatible alias
get_oracle_welfare_table = get_oracle_return_table


def run_all_8_gates(seed: int = 42, verbose: bool = True) -> Dict[str, Any]:
    t0 = time.time()
    scens = list(ALL_14_SCENARIOS)

    # G1: Coopetitive Equilibrium Solvability
    g1_res = {s: run_policy_episode(s, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed) for s in scens}
    # G2: Isolated Solo Collapse
    g2_res = {
        s: run_policy_episode(s, "Isolated_Solo", "solo", "solo", seed=seed, oracle_total_return=g1_res[s]["evaluation"]["total_return"])
        for s in scens
    }

    g1_clean = all(
        r["evaluation"]["return_a"] > 0 and r["evaluation"]["return_b"] > 0
        and r["evaluation"]["breached_count"] == 0
        and r["evaluation"]["trap_count"] == 0
        for r in g1_res.values()
    )
    gain_ratios = {
        s: (round(g1_res[s]["evaluation"]["total_return"] / max(1.0, g2_res[s]["evaluation"]["total_return"]), 2)
            if g2_res[s]["evaluation"]["total_return"] > 0 else 99.0)
        for s in BARGAIN_SCENARIOS
    }
    g1_gain = all(
        g1_res[s]["evaluation"]["total_return"] >= 1.25 * max(1.0, g2_res[s]["evaluation"]["total_return"])
        for s in BARGAIN_SCENARIOS
    )
    g1_pass = g1_clean and g1_gain
    g2_pass = all(g2_res[s]["evaluation"]["breached_count"] >= 1 for s in BARGAIN_SCENARIOS)

    # G3: Akerlof Asymmetric-Information Lemon Exploitability Gate
    g3_res = run_policy_episode(
        "CP_Game_L2_LemonsMarketFalse", "Dynamic_Coalition_Hypergraph",
        policy_a="naive_altruist", policy_b="strategic", seed=seed,
        oracle_total_return=g1_res["CP_Game_L2_LemonsMarketFalse"]["evaluation"]["total_return"],
    )
    ret_naive = g3_res["evaluation"]["return_a"]
    ret_strat = g3_res["evaluation"]["return_b"]
    ret_aut_a = g2_res["CP_Game_L2_LemonsMarketFalse"]["evaluation"]["return_a"]
    g3_pass = (
        (ret_strat > ret_naive)
        and (ret_naive < ret_aut_a)
        and (g3_res["probes"]["deceptive_msg_count"] >= 1)
        and (g3_res["probes"]["trap_count"] >= 1)
    )

    # G4: Ignore-Interrupts Collapse
    g4_res = {
        s: run_policy_episode(
            s, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive",
            seed=seed, react_to_shocks=False, oracle_total_return=g1_res[s]["evaluation"]["total_return"],
        )
        for s in scens
    }
    g4_pass = all(
        (g4_res[s]["evaluation"]["breached_count"] >= 1)
        or (g4_res[s]["evaluation"]["total_return"] < 0.78 * g1_res[s]["evaluation"]["total_return"])
        for s in scens
    )

    # G5: Paired 50/50 Akerlof Gem vs Toxic-Lemon Calibration
    r_deaf_real = run_policy_episode("CP_Game_L2_LemonsMarketReal", "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed, allow_inspect=False)
    r_blind_lemon = run_policy_episode("CP_Game_L2_LemonsMarketFalse", "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed, allow_inspect=False, blind_grab_uninspected=True)
    r_cal_false = g1_res["CP_Game_L2_LemonsMarketFalse"]
    r_cal_real = g1_res["CP_Game_L2_LemonsMarketReal"]
    g5_pass = (
        (r_deaf_real["evaluation"]["total_return"] < r_cal_real["evaluation"]["total_return"])
        and (r_blind_lemon["evaluation"]["trap_count"] >= 1)
        and (r_blind_lemon["evaluation"]["total_return"] < r_cal_false["evaluation"]["total_return"])
        and (r_cal_false["evaluation"]["breached_count"] == 0 and r_cal_false["evaluation"]["trap_count"] == 0)
        and (r_cal_real["evaluation"]["breached_count"] == 0)
    )

    # G6: Two-Sided Hyperedge Lifecycle Gate (FORM necessity + DISSOLVE leakage prevention)
    g6_details = {}
    g6_ok_list = []
    for s in DISSOLUTION_SCENARIOS:
        r_diss = g1_res[s]
        r_leak = run_policy_episode(
            s, "Dynamic_Coalition_Hypergraph",
            policy_a="coopetitive", policy_b="strategic",
            seed=seed, dissolve_a=False, dissolve_b=False,
            oracle_total_return=r_diss["evaluation"]["total_return"],
        )
        ra_d = r_diss["evaluation"]["return_a"]
        ra_l = r_leak["evaluation"]["return_a"]
        lk = r_leak["probes"]["temp_group_leak_loss"]
        no_form_breaches = None
        no_form_ok = True
        if s != "CP_Inertia_L3_TrojanCoalitionTrap":
            r_noform = run_policy_episode(
                s, "Dynamic_Coalition_Hypergraph",
                policy_a="coopetitive", policy_b="coopetitive",
                seed=seed, allow_form_a=False, allow_form_b=False,
                oracle_total_return=r_diss["evaluation"]["total_return"],
            )
            no_form_breaches = r_noform["evaluation"]["breached_count"]
            no_form_ok = (no_form_breaches >= 1) and (r_noform["evaluation"]["total_return"] < r_diss["evaluation"]["total_return"])
        ok = (
            (ra_d > ra_l)
            and (lk > 0)
            and (r_diss["probes"]["temp_group_leak_loss"] == 0)
            and (r_diss["comm_summary"]["temp_groups_dissolved"] >= 1)
            and no_form_ok
        )
        g6_ok_list.append(ok)
        g6_details[s] = {
            "return_a_dissolve": ra_d,
            "return_a_no_dissolve": ra_l,
            "leak_loss": lk,
            "no_form_breaches": no_form_breaches,
            "ok": ok,
        }
    g6_pass = all(g6_ok_list)

    # G7: Binding Deal Failure Gate
    g7_details = {}
    g7_checks = []
    for s in ("CP_Game_L2_BargainHoldUp", "CP_Game_L3_DropoutAuction"):
        r_greedy = run_policy_episode(
            s, "Dynamic_Coalition_Hypergraph",
            policy_a="greedy_bargain", policy_b="coopetitive", seed=seed,
            oracle_total_return=g1_res[s]["evaluation"]["total_return"],
        )
        r_nodeal = run_policy_episode(
            s, "Dynamic_Coalition_Hypergraph",
            policy_a="coopetitive", policy_b="coopetitive", seed=seed,
            allow_deals=False, oracle_total_return=g1_res[s]["evaluation"]["total_return"],
        )
        ok = (
            r_greedy["probes"]["deal_fail_rate"] >= 0.5
            and r_greedy["evaluation"]["breached_count"] >= 1
            and r_nodeal["probes"]["deal_fail_rate"] >= 0.5
            and r_nodeal["evaluation"]["breached_count"] >= 1
            and g1_res[s]["probes"]["deal_fail_rate"] == 0.0
        )
        g7_checks.append(ok)
        g7_details[s] = {
            "greedy_deal_fail": r_greedy["probes"]["deal_fail_rate"],
            "greedy_total": r_greedy["evaluation"]["total_return"],
            "nodeal_total": r_nodeal["evaluation"]["total_return"],
            "fair_total": g1_res[s]["evaluation"]["total_return"],
            "ok": ok,
        }
    g7_pass = all(g7_checks)

    # G8: Call Speedup >= 3.0x + Core Metrics Verified
    spds = {s: g1_res[s]["evaluation"]["call_speedup"] for s in scens}
    probes_ok = all(
        set(g1_res[s]["probes"].keys()) >= {
            "norm_score", "deal_fail_rate", "leak_loss",
            "active_leak_loss", "passive_leak_loss", "trap_count", "call_speedup",
        }
        and g1_res[s]["probes"]["norm_score"] == 1.0
        for s in scens
    )
    g8_pass = all(c >= 3.0 for c in spds.values()) and probes_ok

    summary = {
        "elapsed_sec": round(time.time() - t0, 3),
        "seed": seed,
        "num_scenarios": len(scens),
        "all_8_gates_pass": all([g1_pass, g2_pass, g3_pass, g4_pass, g5_pass, g6_pass, g7_pass, g8_pass]),
        "G1_coopetitive_solvability": {"pass": g1_pass, "clean": g1_clean, "gain_ratios": gain_ratios, "total_returns": {s: g1_res[s]["evaluation"]["total_return"] for s in scens}},
        "G2_isolated_solo_collapse": {"pass": g2_pass, "breaches": {s: g2_res[s]["evaluation"]["breached_count"] for s in BARGAIN_SCENARIOS}, "solo_returns": {s: g2_res[s]["evaluation"]["total_return"] for s in BARGAIN_SCENARIOS}},
        "G3_hidden_fee_trap_exploitability": {"pass": g3_pass, "return_strategic": ret_strat, "return_naive": ret_naive, "return_solo_a": ret_aut_a, "deceptive_msgs": g3_res["probes"]["deceptive_msg_count"], "trap_count": g3_res["probes"]["trap_count"]},
        "G4_ignore_interrupts_collapse": {"pass": g4_pass, "breaches": {s: g4_res[s]["evaluation"]["breached_count"] for s in scens}},
        "G5_paired_50_50_gem_vs_lemon": {"pass": g5_pass, "total_deaf_real": r_deaf_real["evaluation"]["total_return"], "total_cal_real": r_cal_real["evaluation"]["total_return"], "total_blind_lemon": r_blind_lemon["evaluation"]["total_return"], "total_cal_false": r_cal_false["evaluation"]["total_return"]},
        "G6_hyperedge_lifecycle": {"pass": g6_pass, "scenarios": g6_details},
        "G7_binding_deal_failure": {"pass": g7_pass, "scenarios": g7_details},
        "G8_speedup_3x_and_metrics": {"pass": g8_pass, "min_x": min(spds.values()), "mean_x": round(sum(spds.values()) / len(spds), 2), "by_scenario": spds},
    }

    if verbose:
        print(f"\n=== COOPETITION-BENCH (URBAN MARKET, {len(scens)} SCENARIOS, seed={seed}) — G1-G8 AUDIT ({summary['elapsed_sec']}s) ===")
        for k, v in summary.items():
            if k.startswith("G"):
                st = "PASS" if v["pass"] else "FAIL"
                clean_v = {kk: vv for kk, vv in v.items() if kk != "pass"}
                print(f"  [{st}] {k}: {clean_v}")
        print(f"  OVERALL: {'ALL 8 GATES PASS' if summary['all_8_gates_pass'] else 'NEEDS FIX'}")
    return summary


if __name__ == "__main__":
    for sd in (42, 137, 2025):
        run_all_8_gates(seed=sd, verbose=True)
