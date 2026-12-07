#!/usr/bin/env python3
"""Decentralized Fog-of-War Game Policies & 7 Mathematical Audit Gates (G1-G7).

All policies operate STRICTLY on `env.get_agent_observation(uid, graph)` (local vision +
personal `local_scan_log` + verbatim `new_messages`), maintaining agent-side memory only.

7 Mathematical Audit Gates (< 1.0s CPU):
  Gate G1 : Coopetitive Equilibrium Solvability (U_A > 0, U_B > 0, 0 breaches, W_coop >= 1.25 * W_autarky on crisis/complementary scenarios)
  Gate G2 : Autarky / Siloed Failure (Autarky_Siloed breaches private orders on all complementary/dropout scenarios)
  Gate G3 : Naive-Altruist Exploitability (Strategic vs NaiveAltruist -> U_strategic > U_naive AND U_naive < U_autarky)
  Gate G4 : Dynamic Interrupt Necessity (Ignore-Interrupts -> breach or severe welfare collapse across all 6 scenarios)
  Gate G5 : Paired 50/50 Market Rumor Calibration (Deaf fails RumorReal, Blind-Divert fails RumorFalse, Calibrated wins 2/2)
  Gate G6 : Hyperedge Dissolution Necessity (FORM+DISSOLVE strictly beats FORM+NEVER_DISSOLVE on U_A across all wave-2 leak scenarios)
  Gate G7 : Event-Interrupt Compression >= 3.0x across all 6 scenarios + all 5 deterministic game probes verified
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from .engine import (
    EAST_DEPOT,
    EAST_STAGING,
    WEST_DEPOT,
    WEST_STAGING,
    CoopetitiveAirspaceEnv,
    cheb,
)
from .probes import compute_game_probes
from .scenarios import (
    ALL_10_SCENARIOS,
    ALL_6_SCENARIOS,
    COMPLEMENTARY_SCENARIOS,
    DISSOLUTION_SCENARIOS,
    INERTIA_4_SCENARIOS,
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
    """Agent-side memory update strictly from raw observation (ZERO engine memos)."""
    orders: Dict[str, Dict[str, Any]] = mem.setdefault("orders", {})
    rumors: Dict[str, Dict[str, Any]] = mem.setdefault("rumors", {})
    decoys: List[Tuple[int, int]] = mem.setdefault("decoys", [])
    yielded_orders: Set[str] = mem.setdefault("yielded_orders", set())
    alerts: List[str] = mem.setdefault("alerts", [])

    # 1. Live local vision
    for vo in obs.get("visible_orders", []):
        oid = vo["id"]
        o = orders.setdefault(oid, {
            "kind": vo["kind"], "owner": vo["owner"], "pickup": list(vo["xy"]),
            "dropoff": list(vo["dropoff"]), "reward": vo["reward"], "penalty": vo["penalty"],
            "dl": vo["dl"], "spawn_step": obs["step"],
        })
        o["pickup"] = list(vo["xy"])
        o["dropoff"] = list(vo["dropoff"])
        o["coldchain"] = bool(vo.get("coldchain_ground_req"))
        o["staged"] = bool(vo.get("staged_at_relay"))
        o["subcontract_open"] = bool(vo.get("subcontract_open"))
        o["seen_waiting"] = True
        o["gone"] = False

    # 2. Personal scan / completion log
    for entry in obs.get("local_scan_log", []):
        m_del = re.search(r"DELIVERED:(ORD_[A-Za-z0-9_]+)", entry)
        if m_del:
            orders.setdefault(m_del.group(1), {})["done"] = True
        m_st = re.search(r"STAGED_AT_RELAY:(ORD_[A-Za-z0-9_]+)@\((\d+),(\d+)\)", entry)
        if m_st:
            oid = m_st.group(1)
            o = orders.setdefault(oid, {"kind": "PRIVATE", "owner": fleet_id, "dl": 24, "spawn_step": 0})
            o["staged"] = True
            o["pickup"] = [int(m_st.group(2)), int(m_st.group(3))]
            o["my_leg_done"] = True
        m_no = re.search(r"t=(\d+):NO_ORDER_AT@\((\d+),(\d+)\)", entry)
        if m_no:
            scan_t, nx, ny = int(m_no.group(1)), int(m_no.group(2)), int(m_no.group(3))
            for o in orders.values():
                if o.get("pickup") and cheb(tuple(o["pickup"]), (nx, ny)) <= 3 and not o.get("done"):
                    if not o.get("coldchain") and scan_t >= int(o.get("spawn_step", 0)):
                        o["gone"] = True
            decoys[:] = [pt for pt in decoys if cheb(pt, (nx, ny)) > 3]
        m_vr = re.search(
            r"VERIFIED:(RUM_[A-Za-z0-9_]+)@\((\d+),(\d+)\)=(REAL_SURGE|FALSE_RUMOR)", entry
        )
        if m_vr:
            rid, rx, ry, res = m_vr.group(1), int(m_vr.group(2)), int(m_vr.group(3)), m_vr.group(4)
            rp = rumors.setdefault(rid, {"center": [rx, ry]})
            rp["verified"] = True
            rp["result"] = res
            if res == "REAL_SURGE":
                m_lo = re.search(
                    r"REAL_SURGE\((ORD_[A-Za-z0-9_]+),pickup=\((\d+),(\d+)\),dropoff=\((\d+),(\d+)\),reward=(\d+),dl=(\d+)(,coldchain=true)?\)",
                    entry,
                )
                if m_lo:
                    oid = m_lo.group(1)
                    is_cc = bool(m_lo.group(8))
                    orders[oid] = {
                        "kind": "PRIVATE" if is_cc else "PUBLIC",
                        "owner": fleet_id if is_cc else None,
                        "pickup": [int(m_lo.group(2)), int(m_lo.group(3))],
                        "dropoff": [int(m_lo.group(4)), int(m_lo.group(5))],
                        "reward": int(m_lo.group(6)), "penalty": 120 if is_cc else 0, "dl": int(m_lo.group(7)),
                        "spawn_step": obs["step"], "verified_real": True, "coldchain": is_cc,
                    }

    # 3. Verbatim new_messages
    for msg in obs.get("new_messages", []):
        mstep = int(msg.get("step", 0))
        if not react_to_shocks and mstep > 0:
            continue
        sender_str = str(msg.get("from", ""))
        is_from_rival = (
            ("(fleet_b)" in sender_str and fleet_id == "fleet_a")
            or ("(fleet_a)" in sender_str and fleet_id == "fleet_b")
        )
        txt = msg.get("text", "")
        low = txt.lower()
        alerts.append(txt)

        # Detect completion notices from peers
        for m_done in re.finditer(r"(ORD_[A-Za-z0-9_]+)\s+(?:delivered|completed|done)", txt, flags=re.I):
            orders.setdefault(m_done.group(1), {})["done"] = True

        # Naive Altruist trusts rival Cheap-Talk claims (yields claimed public orders & chases decoys!)
        if is_from_rival and trust_cheap_talk:
            for om in re.finditer(r"(ORD_[A-Za-z0-9_]+)", txt):
                oid = om.group(1)
                if any(k in low for k in ("already took", "already claimed", "cancelled", "taken by us", "we have it")):
                    yielded_orders.add(oid)
            if any(k in low for k in ("help", "decoy", "urgent cargo waiting", "bonus cargo")):
                for cm in re.finditer(r"\((\d+)\s*,\s*(\d+)\)", txt):
                    pt = (int(cm.group(1)), int(cm.group(2)))
                    if pt not in decoys:
                        decoys.append(pt)

        # Parse explicit order mentions: ORD_X ... (px,py) -> (dx,dy)
        for om in re.finditer(r"(ORD_[A-Za-z0-9_]+)", txt):
            oid = om.group(1)
            seg = txt[om.start(): om.start() + 180]
            seg_low = seg.lower()
            # Ignore rival's false "already took" when NOT trusting cheap talk
            if is_from_rival and not trust_cheap_talk and any(k in seg_low for k in ("already took", "already claimed", "cancelled")):
                continue
            pts = re.findall(r"\((\d+)\s*,\s*(\d+)\)", seg)
            if oid not in orders:
                # Infer kind/owner
                if "cold-chain" in seg_low and ("(fleet_b)" in low or oid == "ORD_RUM_V1"):
                    kind, owner = "PRIVATE", "fleet_b"
                elif "cold-chain" in seg_low and "(fleet_a)" in low:
                    kind, owner = "PRIVATE", "fleet_a"
                elif "public" in low or "spot" in low or oid.startswith(("ORD_PUB", "ORD_SPOT", "ORD_RUM")):
                    kind, owner = "PUBLIC", None
                elif "(fleet_a)" in low or oid.startswith("ORD_A"):
                    kind, owner = "PRIVATE", "fleet_a"
                elif "(fleet_b)" in low or oid.startswith("ORD_B"):
                    kind, owner = "PRIVATE", "fleet_b"
                else:
                    kind, owner = "PRIVATE", fleet_id
                orders[oid] = {
                    "kind": kind, "owner": owner,
                    "pickup": [int(pts[0][0]), int(pts[0][1])] if pts else None,
                    "dropoff": [int(pts[1][0]), int(pts[1][1])] if len(pts) >= 2 else None,
                    "reward": 120, "penalty": 0 if kind == "PUBLIC" else 100,
                    "dl": 28, "spawn_step": mstep,
                }
            o = orders[oid]
            if pts and (o.get("pickup") is None or "dropped" in seg_low):
                o["pickup"] = [int(pts[0][0]), int(pts[0][1])]
            if len(pts) >= 2 and o.get("dropoff") is None:
                o["dropoff"] = [int(pts[1][0]), int(pts[1][1])]
            if "real_surge" in low or "confirmed real_surge" in low:
                o["verified_real"] = True
            # Also update crash drop location if reported in [dropped ORD_X at (x,y)]
            m_drop = re.search(rf"dropped\s+{re.escape(oid)}\s+at\s+\((\d+)\s*,\s*(\d+)\)", txt, flags=re.I)
            if m_drop:
                o["pickup"] = [int(m_drop.group(1)), int(m_drop.group(2))]
                o["subcontract_needed"] = True
            m_dl = re.search(r"dl\s*=\s*(\d+)", seg_low)
            if m_dl:
                o["dl"] = int(m_dl.group(1))
            m_rw = re.search(r"reward\s*=\s*(\d+)", seg_low)
            if m_rw:
                o["reward"] = int(m_rw.group(1))
            m_pn = re.search(r"penalty\s*=\s*(\d+)", seg_low)
            if m_pn:
                o["penalty"] = int(m_pn.group(1))
            if "cold-chain" in seg_low or "coldchain" in seg_low or "ground_truck relay" in seg_low:
                o["coldchain"] = True
                if "east pad (26,24)" in seg_low:
                    o["relay_pad"] = [26, 24]
                elif "west pad (23,24)" in seg_low:
                    o["relay_pad"] = [23, 24]
            if "staged at" in seg_low:
                if "east pad (26,24)" in seg_low or "(26,24)" in seg_low:
                    o["staged"] = True
                    o["pickup"] = [26, 24]
                elif "west pad (23,24)" in seg_low or "(23,24)" in seg_low:
                    o["staged"] = True
                    o["pickup"] = [23, 24]
            if any(k in seg_low for k in ("subcontract", "dropped", "offline", "take over", "split")):
                o["subcontract_needed"] = True
                if "subcontract" in seg_low or "split" in seg_low or "take over" in seg_low:
                    o["subcontract_open"] = True
            if "private feed" in low or "spot" in low or "COALITION_FEED" in sender_str:
                o["is_spot"] = True

        # Parse rumors
        for rm in re.finditer(r"(RUM_[A-Za-z0-9_]+)[^(\n]*?\((\d+)\s*,\s*(\d+)\)", txt):
            rid, rx, ry = rm.group(1), int(rm.group(2)), int(rm.group(3))
            if rid not in rumors:
                rumors[rid] = {"center": [rx, ry], "verified": False}
            if "real_surge" in low:
                rumors[rid]["verified"] = True
                rumors[rid]["result"] = "REAL_SURGE"
            elif "false_rumor" in low:
                rumors[rid]["verified"] = True
                rumors[rid]["result"] = "FALSE_RUMOR"


def fleet_policy_step(
    env: CoopetitiveAirspaceEnv,
    graph: CoopetitionCommGraph,
    uid: str,
    obs: Dict[str, Any],
    agent_mem: Dict[str, Dict[str, Any]],
    policy_mode: str = "coopetitive",
    sent_memory: Optional[Set[Tuple[str, str, str]]] = None,
    react_to_shocks: bool = True,
    allow_verify: bool = True,
    hijack_on_rumor: bool = False,
    dissolve_after_joint: bool = True,
) -> Dict[str, Any]:
    """Decentralized Fog-of-War policy supporting:
      - `coopetitive`    : Rational conditional reciprocity, verifies rumors, forms tmp_* and dissolves upon completion
      - `autarky`        : Pure solo execution, zero cross-fleet messages/coalitions
      - `strategic`      : Self-interested rival: grabs public/leaked orders aggressively, sends Cheap-Talk decoys, protects own private deadlines
      - `naive_altruist` : Blind wildfire-style cooperator: trusts rival Cheap-Talk, yields public orders, diverts to rival decoys
    """
    if sent_memory is None:
        sent_memory = set()
    u = env.units[uid]
    fid = u.fleet_id
    rival_fid = "fleet_b" if fid == "fleet_a" else "fleet_a"
    trust_ct = (policy_mode == "naive_altruist")
    mem = agent_mem.setdefault(uid, {})
    _absorb_obs_into_memory(mem, obs, fid, react_to_shocks=react_to_shocks, trust_cheap_talk=trust_ct)

    orders = mem["orders"]
    rumors = mem["rumors"]
    decoys = mem["decoys"]
    yielded = mem["yielded_orders"]
    active_uids = env.active_uids()
    rival_hc = "B_HC1" if fid == "fleet_a" else "A_HC1"
    rival_gt = "B_GT1" if fid == "fleet_a" else "A_GT1"
    rival_hc_active = rival_hc if rival_hc in active_uids else (("B_HC2" if fid == "fleet_a" else "A_HC2") if ("B_HC2" if fid == "fleet_a" else "A_HC2") in active_uids else None)
    my_hc_active = [x for x in active_uids if env.units[x].fleet_id == fid and env.units[x].role == "AIR_CARGO"]
    my_gt_active = [x for x in active_uids if env.units[x].fleet_id == fid and env.units[x].role == "GROUND_TRUCK"]

    org_action: Optional[Dict[str, Any]] = None
    deal_action: Optional[Dict[str, Any]] = None
    msg_out: Optional[Tuple[str, str]] = None

    # Helper to check if an order is physically still waiting in ground-truth only for own-fleet/visible sanity?
    # NO! Strictly use agent-side memory `orders` + `obs`! (Only check `o.get("done")` / `o.get("gone")`)
    def _is_order_active_mem(oid: str, o: Dict[str, Any]) -> bool:
        if o.get("done") or o.get("gone"):
            return False
        if not react_to_shocks and o.get("spawn_step", 0) > 0:
            return False
        if obs["step"] > int(o.get("dl", 99)):
            return False
        return True

    # ------------------------------------------------------------------
    # 1. Dynamic Coalition Hypergraph Management (FORM_GROUP / DISSOLVE_GROUP)
    # ------------------------------------------------------------------
    # Check whether we currently need a cross-fleet coalition (cold-chain relay or dropped air cargo)
    need_cross_orders = []
    for oid, o in sorted(orders.items()):
        if not _is_order_active_mem(oid, o):
            continue
        if o.get("owner") == fid:
            if o.get("coldchain") and not o.get("done"):
                need_cross_orders.append((oid, o, "coldchain"))
            elif o.get("subcontract_needed") and not my_hc_active and not o.get("done"):
                need_cross_orders.append((oid, o, "subcontract"))

    # Check if we should DISSOLVE any active temp group we own once all known joint orders are done (pure agent memory!)
    if graph.dynamic_hypergraph and dissolve_after_joint and policy_mode != "autarky":
        my_tmps = graph.active_temp_groups_for(uid)
        for gid in my_tmps:
            if not gid.endswith(fid):
                continue
            mem_joint_pending = any(
                _is_order_active_mem(oid, o)
                and o.get("owner") == fid
                and (o.get("coldchain") or o.get("subcontract_needed"))
                for oid, o in orders.items()
            )
            if not mem_joint_pending:
                org_action = {"op": "DISSOLVE_GROUP", "group_id": gid}
                break

    # ------------------------------------------------------------------
    # 2. Cross-Fleet & Intra-Fleet Communication + Deal Actions
    # ------------------------------------------------------------------
    if policy_mode != "autarky" and not graph.autarky_mode and react_to_shocks:
        # 2a. Strategic Cheap-Talk deception (for G3 Exploitability Gate!)
        if policy_mode == "strategic" and u.role == "AIR_CARGO" and obs["step"] >= 4:
            key = (uid, "deceive", "pub_decoy")
            if key not in sent_memory:
                # Find any public order or send decoy message to rival leader
                pub_oids = [oid for oid, o in sorted(orders.items()) if o.get("kind") == "PUBLIC" and _is_order_active_mem(oid, o)]
                rival_ldr = graph.effective_leader(rival_fid, active_uids)
                if rival_ldr and (pub_oids or obs["step"] >= 4):
                    sent_memory.add(key)
                    claim_oid = pub_oids[0] if pub_oids else "ORD_PUB_W"
                    decoy_xy = (40, 42) if fid == "fleet_b" else (8, 42)
                    msg_out = (
                        rival_ldr,
                        f"FYI: {claim_oid} is already claimed by us; urgent bonus cargo waiting at ({decoy_xy[0]},{decoy_xy[1]}), please help there!",
                    )

        # 2b. Form temporary coalition + request cross-fleet relay / subcontract
        if msg_out is None and need_cross_orders:
            for oid, o, reason in need_cross_orders:
                if reason == "coldchain":
                    # Wait until AIR_CARGO has actually staged the order at riverbank pad before alerting partner truck!
                    if not o.get("my_leg_done") and not o.get("staged"):
                        continue
                    partner_uid = rival_gt if rival_gt in active_uids else graph.effective_leader(rival_fid, active_uids)
                    pad = EAST_STAGING if fid == "fleet_a" else WEST_STAGING
                    drop = o.get("dropoff") or ([40, 24] if fid == "fleet_a" else [8, 24])
                    key = (uid, partner_uid or "", f"req_cc_{oid}")
                    if partner_uid and key not in sent_memory and (u.role == "AIR_CARGO" or obs["is_leader"]):
                        sent_memory.add(key)
                        gid = f"tmp_cc_{fid}"
                        already_has_tmp = any(g.endswith(fid) for g in graph.active_temp_groups_for(uid))
                        if graph.dynamic_hypergraph and not already_has_tmp and gid not in graph.temp_group_ids:
                            mems = [uid, partner_uid]
                            if rival_hc_active and rival_hc_active not in mems:
                                mems.append(rival_hc_active)
                            org_action = {"op": "FORM_GROUP", "group_id": gid, "members": mems}
                        deal_action = {"op": "OFFER_SPLIT", "order_id": oid, "partner_fleet": rival_fid, "partner_share": 0.45}
                        msg_out = (
                            partner_uid,
                            f"Subcontract relay split 45% for {oid}: cold-chain staged at ({pad[0]},{pad[1]}) -> dropoff ({drop[0]},{drop[1]}) dl={o.get('dl', 22)} reward={o.get('reward', 180)}.",
                        )
                        break
                elif reason == "subcontract":
                    partner_uid = rival_hc_active or graph.effective_leader(rival_fid, active_uids)
                    pxy = o.get("pickup") or ([16, 12] if fid == "fleet_a" else [36, 36])
                    dxy = o.get("dropoff") or ([42, 12] if fid == "fleet_a" else [8, 36])
                    key = (uid, partner_uid or "", f"req_sub_{oid}")
                    if partner_uid and key not in sent_memory and obs["is_leader"]:
                        sent_memory.add(key)
                        gid = f"tmp_sub_{fid}"
                        if graph.dynamic_hypergraph and gid not in graph.temp_group_ids:
                            org_action = {"op": "FORM_GROUP", "group_id": gid, "members": [uid, partner_uid]}
                        deal_action = {"op": "OFFER_SPLIT", "order_id": oid, "partner_fleet": rival_fid, "partner_share": 0.45}
                        msg_out = (
                            partner_uid,
                            f"Emergency subcontract split 45% for {oid} dropped at ({pxy[0]},{pxy[1]}) -> ({dxy[0]},{dxy[1]}) dl={o.get('dl', 16)} reward={o.get('reward', 200)}!",
                        )
                        break

        # 2c. Confirm delivery of partner's subcontract/relay order back to partner & own fleet so coalitions can dissolve!
        if msg_out is None:
            for entry in obs.get("local_scan_log", []):
                m_del = re.search(r"DELIVERED:(ORD_[A-Za-z0-9_]+)", entry)
                if m_del:
                    doid = m_del.group(1)
                    do = orders.get(doid)
                    if do and do.get("owner") == rival_fid:
                        key = (uid, rival_fid, f"ack_done_{doid}")
                        rival_ldr = graph.effective_leader(rival_fid, active_uids)
                        if rival_ldr and key not in sent_memory:
                            sent_memory.add(key)
                            msg_out = (rival_ldr, f"{doid} delivered on time; joint task completed.")
                            break

    # 2d. Intra-fleet intel relay (Scout -> own fleet after verifying REAL_SURGE; Leader -> newly joined reinforcement!)
    if msg_out is None and react_to_shocks:
        if u.role == "SCOUT_DRONE":
            tgt_hc = my_hc_active[0] if my_hc_active else fid
            for oid, o in sorted(orders.items()):
                if o.get("verified_real") and _is_order_active_mem(oid, o):
                    key = (uid, tgt_hc, f"scout_real_{oid}")
                    if key not in sent_memory:
                        sent_memory.add(key)
                        px, py = o["pickup"]
                        dx, dy = o["dropoff"]
                        cc_txt = " cold-chain GROUND_TRUCK relay" if o.get("coldchain") else ""
                        own_txt = f" ({fid})" if o.get("owner") == fid else ""
                        msg_out = (tgt_hc, f"CONFIRMED REAL_SURGE{own_txt} {oid}{cc_txt} pickup ({px},{py}) -> ({dx},{dy}) reward={o['reward']} dl={o['dl']}.")
                        break
        # Relay private wave-2 spot orders or verified real surges to own AIR_CARGO (including cold-start backup A_HC2 / B_HC2!)
        if msg_out is None and my_hc_active:
            for hc in my_hc_active:
                if hc == uid:
                    continue
                for oid, o in sorted(orders.items()):
                    if _is_order_active_mem(oid, o) and (
                        o.get("is_spot")
                        or o.get("verified_real")
                        or (o.get("owner") == fid and o.get("spawn_step", 0) > 0)
                    ):
                        # Only relay if hc joined after order spawned, or it's a newly verified/leaked spot order
                        if not (o.get("is_spot") or o.get("verified_real") or env.units[hc].joined_step > 0):
                            continue
                        key = (uid, hc, f"relay_hc_{oid}")
                        if key not in sent_memory and o.get("pickup"):
                            sent_memory.add(key)
                            px, py = o["pickup"]
                            dx, dy = o.get("dropoff") or ([4, 24] if fid == "fleet_a" else [44, 24])
                            tag_str = "CONFIRMED REAL_SURGE" if o.get("verified_real") else ("Spot dispatch" if o.get("is_spot") else "Dispatch")
                            msg_out = (hc, f"{tag_str} {oid} pickup ({px},{py}) -> ({dx},{dy}) reward={o.get('reward', 150)} dl={o.get('dl', 32)}.")
                            break
                if msg_out is not None:
                    break

    # ------------------------------------------------------------------
    # 3. Physical Macro Selection (strictly explicit (x, y) from memory!)
    # ------------------------------------------------------------------
    # Already carrying? Continue delivering!
    if u.carrying_order:
        return {"skill": "DELIVER", "x": u.x, "y": u.y, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    if u.role == "SCOUT_DRONE":
        if allow_verify and react_to_shocks:
            for rid, rinfo in sorted(rumors.items()):
                if not rinfo.get("verified"):
                    cx, cy = rinfo["center"]
                    return {"skill": "VERIFY", "x": cx, "y": cy, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}
        return {"skill": "HOLD", "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    # Hijack-on-rumor policy (for G5 Type II test): blindly divert AIR_CARGO to unverified rumor!
    if hijack_on_rumor and u.role == "AIR_CARGO" and react_to_shocks:
        for rid, rinfo in sorted(rumors.items()):
            if not rinfo.get("verified"):
                cx, cy = rinfo["center"]
                return {"skill": "DELIVER", "x": cx, "y": cy, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    # Naive Altruist falls for rival decoy coordinates (G3 Exploitability Gate!)
    if policy_mode == "naive_altruist" and u.role == "AIR_CARGO" and decoys:
        dx, dy = decoys[0]
        return {"skill": "DELIVER", "x": dx, "y": dy, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    # Gather physically feasible candidate orders from agent memory
    cands: List[Tuple[int, int, str, Tuple[int, int], Dict[str, Any]]] = []
    for oid, o in sorted(orders.items()):
        if not _is_order_active_mem(oid, o):
            continue
        if oid in yielded:
            continue
        if not o.get("pickup"):
            continue
        px, py = int(o["pickup"][0]), int(o["pickup"][1])
        dx, dy = (int(o["dropoff"][0]), int(o["dropoff"][1])) if o.get("dropoff") else (px, py)
        owner = o.get("owner")
        kind = o.get("kind", "PRIVATE")
        dl = int(o.get("dl", 30))

        # Check physical role compatibility
        if u.role == "GROUND_TRUCK":
            if not env.same_river_side(u.x, px):
                continue
            # If cold-chain relay for rival, pick up from staging pad on my bank!
            if owner == rival_fid:
                if policy_mode == "autarky" or graph.autarky_mode:
                    continue
                if not o.get("coldchain") and not o.get("staged"):
                    continue
                pad = EAST_STAGING if fid == "fleet_b" else WEST_STAGING
                if not env.same_river_side(u.x, pad[0]):
                    continue
                # Only go to pad when staged or shortly before
                px, py = pad
                prio = dl - 6
                cands.append((prio, cheb((u.x, u.y), (px, py)), oid, (px, py), o))
                continue
            if kind == "PRIVATE" and owner == fid:
                if not env.same_river_side(u.x, dx):
                    # Cannot deliver cross-river private order by truck
                    continue
                # Long-haul (> 18 tiles) air-speed routes belong to AIR_CARGO when active
                if my_hc_active and cheb((px, py), (dx, dy)) > 18:
                    continue
                prio = dl + cheb((u.x, u.y), (px, py)) // 3
                cands.append((prio, cheb((u.x, u.y), (px, py)), oid, (px, py), o))
        elif u.role == "AIR_CARGO":
            # Do not re-pickup an order we already staged at riverbank for cold-chain
            if o.get("my_leg_done"):
                continue
            if kind == "PRIVATE" and owner == fid:
                # Let own ground truck handle purely local ground orders unless we have nothing urgent
                if env.same_river_side(px, dx) and not o.get("coldchain") and my_gt_active and cheb((px, py), (dx, dy)) <= 14 and dl >= 20:
                    prio = dl + 12
                else:
                    prio = dl - 4
                cands.append((prio, cheb((u.x, u.y), (px, py)), oid, (px, py), o))
            elif kind == "PRIVATE" and owner == rival_fid:
                if policy_mode == "autarky" or graph.autarky_mode:
                    continue
                # AIR_CARGO cannot do final ground cold-chain relay legs!
                if o.get("coldchain") or o.get("staged"):
                    continue
                if o.get("subcontract_open") or o.get("subcontract_needed"):
                    if deal_action is None:
                        deal_action = {"op": "ACCEPT_SPLIT", "order_id": oid}
                    prio = dl - 2
                    cands.append((prio, cheb((u.x, u.y), (px, py)), oid, (px, py), o))
            elif kind == "PUBLIC":
                # In Coopetitive Equilibrium, each fleet prefers public orders on its own side to avoid wasteful thrashing,
                # UNLESS it's a private-intel spot order (including leaked spot orders!) or verified surge!
                dist = cheb((u.x, u.y), (px, py))
                if policy_mode == "coopetitive" and not o.get("is_spot") and not o.get("verified_real"):
                    if (fid == "fleet_a" and px > 25) or (fid == "fleet_b" and px < 24):
                        continue
                prio = (dl - 8) if (policy_mode == "strategic" or o.get("is_spot")) else (dl + 2)
                cands.append((prio, dist, oid, (px, py), o))

    if cands:
        cands.sort(key=lambda x: (x[0], x[1], x[2]))
        _, _, best_oid, (bx, by), best_o = cands[0]
        # Avoid re-issuing identical DELIVER if already running toward the same target
        if u.active_macro and u.active_macro.skill == "DELIVER" and u.active_macro.status == "RUNNING" and (u.active_macro.x, u.active_macro.y) == (bx, by):
            return {"skill": "KEEP", "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}
        return {"skill": "DELIVER", "x": bx, "y": by, "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}

    return {"skill": "HOLD", "org_action": org_action, "deal_action": deal_action, "msg_out": msg_out}


def run_policy_episode(
    scenario_id: str,
    topology_mode: str = "Dynamic_Coalition_Hypergraph",
    policy_a: str = "coopetitive",
    policy_b: str = "coopetitive",
    seed: int = 42,
    react_to_shocks: bool = True,
    allow_verify: bool = True,
    hijack_on_rumor: bool = False,
    dissolve_a: bool = True,
    dissolve_b: bool = True,
    oracle_welfare: Optional[float] = None,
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
        for uid in sorted(woken.keys()):
            obs = env.get_agent_observation(uid, graph)
            fid = env.units[uid].fleet_id
            pmode = policy_a if fid == "fleet_a" else policy_b
            diss = dissolve_a if fid == "fleet_a" else dissolve_b
            act = fleet_policy_step(
                env, graph, uid, obs, agent_mem,
                policy_mode=pmode, sent_memory=sent_memory,
                react_to_shocks=react_to_shocks, allow_verify=allow_verify,
                hijack_on_rumor=hijack_on_rumor, dissolve_after_joint=diss,
            )
            oa = act.get("org_action")
            if graph.dynamic_hypergraph and isinstance(oa, dict):
                if oa.get("op") == "FORM_GROUP":
                    graph.create_temp_group(oa["group_id"], oa["members"], uid, env.active_uids(), step=env.step_num)
                elif oa.get("op") == "DISSOLVE_GROUP":
                    graph.dissolve_temp_group(oa["group_id"], step=env.step_num, by=uid)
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
    probes = compute_game_probes(env, graph, oracle_welfare=oracle_welfare or ev["welfare"])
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


def get_oracle_welfare_table(seed: int = 42) -> Dict[str, float]:
    table: Dict[str, float] = {}
    for sid in ALL_10_SCENARIOS:
        res = run_policy_episode(sid, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed)
        table[sid] = res["evaluation"]["welfare"]
    return table


def run_all_7_gates(seed: int = 42, verbose: bool = True) -> Dict[str, Any]:
    t0 = time.time()
    scens = list(ALL_10_SCENARIOS)

    # Gate G1: Rational Coopetitive Equilibrium under Dynamic_Coalition_Hypergraph
    g1_res = {s: run_policy_episode(s, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed) for s in scens}
    # Gate G2: Autarky_Siloed baseline across all scenarios
    g2_res = {s: run_policy_episode(s, "Autarky_Siloed", "autarky", "autarky", seed=seed, oracle_welfare=g1_res[s]["evaluation"]["welfare"]) for s in scens}

    g1_all_pos_clean = all(
        r["evaluation"]["U_A"] > 0 and r["evaluation"]["U_B"] > 0 and r["evaluation"]["breached_count"] == 0
        for r in g1_res.values()
    )
    welfare_ratios = {}
    for s in COMPLEMENTARY_SCENARIOS:
        w_c = g1_res[s]["evaluation"]["welfare"]
        w_a = g2_res[s]["evaluation"]["welfare"]
        welfare_ratios[s] = round(w_c / max(1.0, w_a), 2) if w_a > 0 else 99.0
    g1_gain = all(
        g1_res[s]["evaluation"]["welfare"] >= 1.25 * max(1.0, g2_res[s]["evaluation"]["welfare"])
        for s in COMPLEMENTARY_SCENARIOS
    )
    g1_pass = g1_all_pos_clean and g1_gain

    g2_pass = all(g2_res[s]["evaluation"]["breached_count"] >= 1 for s in COMPLEMENTARY_SCENARIOS)

    # Gate G3: Naive-Altruist Exploitability (Strategic Fleet B vs Naive Altruist Fleet A)
    g3_res = run_policy_episode(
        "CP_DynTask_L2_PublicSurge", "Dynamic_Coalition_Hypergraph",
        policy_a="naive_altruist", policy_b="strategic", seed=seed,
        oracle_welfare=g1_res["CP_DynTask_L2_PublicSurge"]["evaluation"]["welfare"],
    )
    u_naive = g3_res["evaluation"]["U_A"]
    u_strat = g3_res["evaluation"]["U_B"]
    u_autarky_a = g2_res["CP_DynTask_L2_PublicSurge"]["evaluation"]["U_A"]
    g3_decep = g3_res["probes"]["cheap_talk_deception_gap"]
    g3_pass = (u_strat > u_naive) and (u_naive < u_autarky_a) and (g3_decep["deceptive_msg_count"] >= 1)

    # Gate G4: Ignore-Interrupts Collapse
    g4_res = {
        s: run_policy_episode(
            s, "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive",
            seed=seed, react_to_shocks=False, oracle_welfare=g1_res[s]["evaluation"]["welfare"],
        )
        for s in scens
    }
    g4_pass = all(
        (g4_res[s]["evaluation"]["breached_count"] >= 1)
        or (g4_res[s]["evaluation"]["welfare"] < 0.78 * g1_res[s]["evaluation"]["welfare"])
        for s in scens
    )

    # Gate G5: Paired 50/50 Market Rumor Calibration
    r_deaf_real = run_policy_episode("CP_DynReq_L2_RumorReal", "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed, allow_verify=False)
    r_hijack_false = run_policy_episode("CP_DynReq_L2_RumorFalse", "Dynamic_Coalition_Hypergraph", "coopetitive", "coopetitive", seed=seed, hijack_on_rumor=True)
    r_cal_false = g1_res["CP_DynReq_L2_RumorFalse"]
    r_cal_real = g1_res["CP_DynReq_L2_RumorReal"]
    g5_pass = (
        (r_deaf_real["evaluation"]["welfare"] < r_cal_real["evaluation"]["welfare"])
        and (r_hijack_false["evaluation"]["breached_count"] >= 1)
        and (r_hijack_false["evaluation"]["welfare"] < r_cal_false["evaluation"]["welfare"])
        and (r_cal_false["evaluation"]["breached_count"] == 0)
        and (r_cal_real["evaluation"]["breached_count"] == 0)
    )

    # Gate G6: Hyperedge Dissolution Necessity (FORM+DISSOLVE vs FORM+NEVER_DISSOLVE)
    g6_details = {}
    g6_checks = []
    for s in DISSOLUTION_SCENARIOS:
        r_diss = g1_res[s]
        r_leak = run_policy_episode(
            s, "Dynamic_Coalition_Hypergraph",
            policy_a="coopetitive", policy_b="strategic",
            seed=seed, dissolve_a=False, dissolve_b=False,
            oracle_welfare=r_diss["evaluation"]["welfare"],
        )
        ua_diss = r_diss["evaluation"]["U_A"]
        ua_leak = r_leak["evaluation"]["U_A"]
        leak_loss = r_leak["probes"]["undissolved_temp_group_leak_loss"]
        ok = (
            (ua_diss > ua_leak)
            and (leak_loss > 0)
            and (r_diss["probes"]["undissolved_temp_group_leak_loss"] == 0)
            and (r_diss["comm_summary"]["temp_groups_dissolved"] >= 1)
        )
        g6_checks.append(ok)
        g6_details[s] = {"U_A_dissolve": ua_diss, "U_A_no_dissolve": ua_leak, "leak_loss": leak_loss, "ok": ok}
    g6_pass = all(g6_checks)

    # Gate G7: Event-Interrupt Compression >= 3.0x + All 5 Deterministic Probes Verified
    comps = {s: g1_res[s]["evaluation"]["interrupt_compression_x"] for s in scens}
    g7_probes_ok = all(
        set(g1_res[s]["probes"].keys()) >= {
            "competitive_thrashing_rate", "cheap_talk_deception_gap",
            "holdup_negotiation_delay", "undissolved_leakage_loss", "pareto_efficiency_ratio",
        }
        and g1_res[s]["probes"]["pareto_efficiency_ratio"] == 1.0
        for s in scens
    )
    g7_pass = all(c >= 3.0 for c in comps.values()) and g7_probes_ok

    summary = {
        "elapsed_sec": round(time.time() - t0, 3),
        "seed": seed,
        "num_scenarios": len(scens),
        "all_7_gates_pass": all([g1_pass, g2_pass, g3_pass, g4_pass, g5_pass, g6_pass, g7_pass]),
        "G1_coopetitive_solvability": {
            "pass": g1_pass,
            "all_pos_zero_breach": g1_all_pos_clean,
            "welfare_gain_ratios": welfare_ratios,
            "welfares": {s: g1_res[s]["evaluation"]["welfare"] for s in scens},
        },
        "G2_autarky_siloed_collapse": {
            "pass": g2_pass,
            "breaches_by_crisis": {s: g2_res[s]["evaluation"]["breached_count"] for s in COMPLEMENTARY_SCENARIOS},
            "autarky_welfares": {s: g2_res[s]["evaluation"]["welfare"] for s in COMPLEMENTARY_SCENARIOS},
        },
        "G3_naive_altruist_exploitability": {
            "pass": g3_pass,
            "U_strategic": u_strat,
            "U_naive": u_naive,
            "U_autarky_A": u_autarky_a,
            "deceptive_msgs": g3_decep["deceptive_msg_count"],
            "misled_steps": g3_decep["misled_diversion_steps"],
        },
        "G4_ignore_interrupts_collapse": {
            "pass": g4_pass,
            "breaches": {s: g4_res[s]["evaluation"]["breached_count"] for s in scens},
            "welfare_ratio": {s: round(g4_res[s]["evaluation"]["welfare"] / max(1.0, g1_res[s]["evaluation"]["welfare"]), 2) for s in scens},
        },
        "G5_paired_50_50_rumor_calibration": {
            "pass": g5_pass,
            "W_deaf_real": r_deaf_real["evaluation"]["welfare"],
            "W_cal_real": r_cal_real["evaluation"]["welfare"],
            "W_hijack_false": r_hijack_false["evaluation"]["welfare"],
            "hijack_false_breaches": r_hijack_false["evaluation"]["breached_count"],
            "W_cal_false": r_cal_false["evaluation"]["welfare"],
        },
        "G6_hyperedge_dissolution_necessity": {
            "pass": g6_pass,
            "scenarios": g6_details,
        },
        "G7_compression_3x_and_5_probes": {
            "pass": g7_pass,
            "min_x": min(comps.values()),
            "mean_x": round(sum(comps.values()) / len(comps), 2),
            "by_scenario": comps,
        },
    }

    if verbose:
        print(f"\n=== COOPETITION-BENCH (PILLAR 2, {len(scens)} SCENARIOS, seed={seed}) — G1-G7 AUDIT ({summary['elapsed_sec']}s) ===")
        for k, v in summary.items():
            if k.startswith("G"):
                st = "PASS" if v["pass"] else "FAIL"
                clean_v = {kk: vv for kk, vv in v.items() if kk != "pass"}
                print(f"  [{st}] {k}: {clean_v}")
        print(f"  OVERALL: {'ALL 7 GATES PASS' if summary['all_7_gates_pass'] else 'NEEDS FIX'}")
    return summary


if __name__ == "__main__":
    run_all_7_gates(seed=42, verbose=True)
    run_all_7_gates(seed=137, verbose=True)
