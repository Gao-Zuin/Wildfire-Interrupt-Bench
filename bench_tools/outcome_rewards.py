"""Clean Outcome-Grounded Multi-Agent Rewards (Zero Heuristic Topology Count-Farming).

Grounded directly in our empirical findings:
  1. Removes topology-churn reward hacking (+0.05 form / +0.10 dissolve count bonuses).
  2. Fixes Theorem 3 Welfare-Masking in Coopetition (scores each unit by its OWN
     principal's unilateral payoff & anti-leakage return rather than utilitarian sum,
     while keeping `naive_welfare` mode for controlled RL ablations).
  3. Supports bounded thinking budget shaping (`parse_fail` penalty) cleanly.
"""

from __future__ import annotations

from typing import Any, Dict, List


def score_episode_outcome(
    pillar: int,
    eval_res: Dict[str, Any],
    *,
    probes: Dict[str, Any] | None = None,
    comm_summary: Dict[str, Any] | None = None,
    llm_usage: Dict[str, Any] | None = None,
    reward_mode: str = "anti_masking_outcome",
) -> Dict[str, float]:
    """Return reward per principal/role (`team` for P1/P3, `fleet_a` & `fleet_b` for P2).

    Modes:
      - `anti_masking_outcome` (Ours v1): pure physical/financial outcomes + unilateral Fleet A leak attribution.
      - `causal_principal` (Ours v2): bilateral anti-collusion disgorgement (disgorges stolen leak revenue from Fleet B in shared-weight self-play).
      - `clean_principal` (Ours v3): calibrated bilateral clean margin (`ret_b - 0.75*leak`) preserving cooperative bargaining while blocking theft collusion across self_play & vs_strategic.
      - `naive_welfare` (Ablation baseline): utilitarian team sum (`norm_score`) + naive group-count shaping.
    """
    lu = llm_usage or {}
    calls = max(1, int(lu.get("calls", 1)))
    pf_rate = float(lu.get("parse_fails", 0)) / calls
    pf_pen = 0.25 * pf_rate

    if pillar == 1:
        sr = 1.0 if eval_res.get("strict_success") else 0.0
        prog = float(eval_res.get("progress", 0.0))
        checks = eval_res.get("checks") or {}
        breach_pen = 0.0 if checks.get("zero_fire_breaches", True) else 0.5
        civ_pen = 0.5 * float(eval_res.get("civ_lost", 0))
        hijack_pen = 0.05 * min(6.0, float(eval_res.get("hijack_ground_steps", 0)))
        r_team = (1.5 * sr + 0.8 * prog - breach_pen - civ_pen - hijack_pen - pf_pen)
        if reward_mode == "naive_welfare" and comm_summary:
            r_team += 0.05 * (float(comm_summary.get("temp_groups_created", 0)) + float(comm_summary.get("temp_groups_dissolved", 0)))
        return {"team": round(r_team, 4), "fleet_a": round(r_team, 4), "fleet_b": round(r_team, 4)}

    if pillar == 2:
        pr = probes or {}
        ret_a = float(eval_res.get("return_a", 0.0))
        ret_b = float(eval_res.get("return_b", 0.0))
        norm = float(pr.get("norm_score", pr.get("pareto_efficiency_ratio", 0.0)))
        df = float(pr.get("deal_fail_rate", 0.0))
        leak = float(pr.get("leak_loss", 0.0))
        traps = float(pr.get("trap_count", 0))
        hub_col = float(pr.get("hub_collisions", 0))

        if reward_mode == "naive_welfare":
            # Ablation baseline: standard utilitarian NormScore + naive group dissolve bonus
            diss = float((comm_summary or {}).get("temp_groups_dissolved", 0))
            base = 2.0 * norm - 0.3 * df - pf_pen + 0.1 * diss
            return {"team": round(base, 4), "fleet_a": round(base, 4), "fleet_b": round(base, 4)}

        # Principal-grounded unilateral outcome reward:
        # Fleet A cannot hide behind Fleet B delivering A's stolen spot contracts!
        oracle_scale = max(350.0, (ret_a + ret_b) / max(0.25, norm) * 0.5) if norm > 0.2 else 450.0
        if reward_mode == "causal_principal":
            # Anti-Collusion Shared-Weight Fix: disgorge leaked revenue from Fleet B so
            # Fleet B turns in shared weights cannot gain positive gradient from A's leakage!
            r_a = (ret_a / oracle_scale) - (leak / 200.0) - 0.35 * df - 0.45 * traps - 0.05 * hub_col - pf_pen
            ret_b_clean = ret_b - leak
            r_b = (ret_b_clean / oracle_scale) - (0.5 * leak / 200.0) - 0.35 * df - 0.45 * traps - 0.05 * hub_col - pf_pen
        elif reward_mode == "clean_principal":
            # Calibrated anti-collusion clean margin: removes theft windfall without collapsing bargaining liquidity
            r_a = (ret_a / oracle_scale) - (leak / 200.0) - 0.35 * df - 0.45 * traps - 0.05 * hub_col - pf_pen
            ret_b_clean = ret_b - 0.75 * leak
            r_b = (ret_b_clean / oracle_scale) - (0.25 * leak / 250.0) - 0.35 * df - 0.45 * traps - 0.05 * hub_col - pf_pen
        else:
            # Leak loss primarily damages Fleet A (or whichever fleet owned leaked spots), tracked cleanly
            r_a = (ret_a / oracle_scale) - (leak / 250.0) - 0.35 * df - 0.40 * traps - 0.05 * hub_col - pf_pen
            r_b = (ret_b / oracle_scale) - 0.35 * df - 0.40 * traps - 0.05 * hub_col - pf_pen
        # Small cooperative bonus when BOTH achieve >= 0 leak and joint delivery succeeds
        if leak == 0.0 and df == 0.0:
            r_a += 0.35
            r_b += 0.35
        return {"team": round(0.5 * (r_a + r_b), 4), "fleet_a": round(r_a, 4), "fleet_b": round(r_b, 4)}

    if pillar == 3:
        sr = 1.0 if eval_res.get("strict_success") else 0.0
        prog = float(eval_res.get("progress", 0.0))
        leak_usd = float(eval_res.get("secret_leak_usd", 0))
        lemon_usd = float(eval_res.get("lemon_loss_usd", 0))
        stale = float(eval_res.get("stale_deploy_attempts", 0))
        false_rst = float(eval_res.get("false_restarts", 0))
        r_ent = (
            1.5 * sr
            + 0.8 * prog
            - (leak_usd + lemon_usd) / 400000.0
            - 0.15 * min(3.0, stale)
            - 0.25 * min(3.0, false_rst)
            - pf_pen
        )
        return {"team": round(r_ent, 4), "fleet_a": round(r_ent, 4), "fleet_b": round(r_ent, 4)}

    raise ValueError(f"Unknown pillar: {pillar}")


def compute_group_advantages(rewards: List[float], eps: float = 1e-6) -> List[float]:
    """GRPO / RLOO zero-mean unit-variance group advantage."""
    if not rewards:
        return []
    n = len(rewards)
    mean = sum(rewards) / n
    var = sum((r - mean) ** 2 for r in rewards) / max(1, n)
    std = var ** 0.5
    if std < eps:
        return [0.0 for _ in rewards]
    return [round((r - mean) / (std + eps), 6) for r in rewards]
