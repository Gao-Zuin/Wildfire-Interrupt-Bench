# Wildfire-Interrupt-Bench & Coopetition-Bench

**A Dual-Pillar Embodied Multi-Agent Benchmark for Interrupt-Driven Coordination & Mixed-Motive Coopetition.**

[中文说明 (README.zh-CN.md)](./README.zh-CN.md) | [10 分钟全仓指南 (docs/CODEBASE_MASTERY_ZH.md)](./docs/CODEBASE_MASTERY_ZH.md) | [Pillar 1 Analysis Report](./docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md) | [Pillar 2 Coopetition Report](./docs/PILLAR2_COOPETITION_REPORT_ZH.md) | [Contributing](./CONTRIBUTING.md)

---

<p align="center">
  <img src="./figures/fig1_dual_pillar_overview.png" width="96%" alt="Dual-Pillar Empirical Overview"/>
</p>

## 1. Dual-Pillar Scientific Architecture

Both pillars share **100% isomorphic 2D embodied physics (`48x48` cross-river spacetime)** and four strict engineering laws, isolating how **runtime interrupts**, **communication topology**, and **mixed-motive incentives** interact:

| Dimension | **Pillar 1: Pure Cooperation** (`wildfire_bench/`, frozen) | **Pillar 2: Mixed-Motive Coopetition** (`coopetition_bench/`) |
| :--- | :--- | :--- |
| **Domain** | Wildfire Suppression & Cross-River Rescue (**11 scenarios**) | Competing Multi-Fleet Airspace Logistics (**10 scenarios**: 6 core + 4 inertia reasoning) |
| **Incentive Structure** | 100% Common-Payoff across 2–3 heterogeneous squads | Intra-fleet cooperation + inter-fleet competition ($U_k = \sum R_o^{\text{share}} - \sum P_o$) |
| **Three Dynamic Axes** | `DynamicTask` (surge/EDF), `DynamicReq` (crown-fuel & 50/50 smoke), `DynamicAgent` (dropout/join) | `DynamicTask` (public surge race), `DynamicReq` (cold-chain relay & 50/50 rumor), `DynamicAgent` (dropout subcontract) + `Inertia` |
| **Dynamic Hypergraph** | On-demand 1-hop specialist bridges (`FORM_GROUP`) | **Full coalition lifecycle**: `FORM_GROUP` for joint relay $\rightarrow$ **`DISSOLVE_GROUP`** to prevent wave-2 dispatch leakage |
| **Mathematical Gates** | **7/7 gates PASS** (`0.3s`, CPU): Solvability, No-Comm=0%, Ignore=0%, 50/50 Calibration, EDF, `>=3.0x` | **G1–G7 PASS** (`0.22s`, CPU, `s42` & `s137`): Welfare Gain `1.9x–10.5x`, Autarky Collapse, **G3 Exploitability**, **G6 Dissolution**, `>=3.0x` |
| **Archived Traces** | **65 full trajectories** (`traces/qwen4_35b_a3b_s42/`, `s137/`) | **30 full trajectories** (`traces/coopetition_qwen4_35b_s42/`) |

### Four Inherited Engineering Iron Laws
1. **Continuous Physical Spacetime & Irreversible Costs**: `48x48` grid with river barrier (`x=24..25`), A* ground pathing, flight speeds, and irreversible deadline breaches / penalty deductions.
2. **Event-Interrupt Macro Control (`3.1x–6.7x` Call Compression)**: Agents issue persistent high-level macros (`DELIVER`, `VERIFY`, `EXTINGUISH_ZONE`, etc.) and wake **only** on 7 real events (`INIT`, `INBOX_MESSAGE`, `PRIVATE_EVENT_ALERT`, `NEW_LOCAL_DISCOVERY`, `MACRO_COMPLETED`, `MACRO_BLOCKED`, `WATCHDOG`).
3. **Zero Engine Memos (Pure Sensory + Verbatim `message_history`)**: The engine **never** keeps structured note dictionaries or parses coordinates for agents. Agents read only live local vision and raw chronological messages and supply explicit integer `(x, y)` coordinates.
4. **Zero-Spoiler Prompts & Pure Objective Settlement**: Prompts specify only objective world rules and payoff formulas; scoring uses zero administrative checkboxes.

---

## 2. Spotlight Finding: From "Organizational Inertia" to Undissolved-Hyperedge Leakage

Across both pillars, zero-shot `Qwen4-35B-A3B` exhibits strong **Organizational Inertia** (`FORM_GROUP` rarely triggered; **`DISSOLVE_GROUP = 0` across 95 episodes**). In Pillar 2, leaving a cross-fleet coalition hyperedge open turns directly into an exploitable **Trojan Hyperedge Leakage** attack:

<p align="center">
  <img src="./figures/fig2_trojan_coalition_storyboard.png" width="98%" alt="Trojan Coalition Hyperedge Storyboard"/>
</p>

### Animated 2D Spacetime Replays (Real `Qwen4-35B-A3B` Trajectories)

| Trojan Coalition Leakage (`CP_DynReq_L2_ColdChainAlliance \| vs_strategic`) | Dynamic Subcontract Rescue (`CP_DynAgent_L3_DropoutSubcontract \| self_play`) |
| :---: | :---: |
| <img src="./figures/coopetition_trojan_leak_replay.gif" width="420" alt="Trojan Coalition Leak Replay"/> | <img src="./figures/coopetition_dropout_subcontract_replay.gif" width="420" alt="Dropout Subcontract Replay"/> |
| Rival `B_HC1` opens `tmp_cc_fleet_b` at `t=9`; LLM Fleet A never dissolves it $\rightarrow$ `t=25` spot cargo (`$160`) leaks & gets physically stolen (`U_A=50` vs `U_B=210`). | `A_HC1` crashes mid-river at `t=3`; `B_HC1` rescues the `$200` cross-river cargo via subcontract, and backup `A_HC2` wins wave-2 spot cargo (`Pareto=1.00`, `Leak=$0`). |

---

## 3. Baseline Results (`Qwen4-35B-A3B`, Zero Engine Memos)

### Pillar 1: Pure Cooperation (`wildfire_bench`, 11 Scenarios × 4 Methods, `seed=42`, 44 Episodes)

| Topology / Method | Strict Success | Mean Progress | Mean Calls / Ep | Interrupt Compression | Mean Deliveries | Temp Groups (`+/-`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` (Static Lower Bound) | **0 / 11 (0.0%)** | `0.752` | `82.8` | `3.27x` | `105.9` | — |
| `Flat_Broadcast` (All-to-All) | **3 / 11 (27.3%)** | `0.818` | `72.2` | `3.41x` | `147.2` | — |
| `Dynamic_Hypergraph` (Zero-Prewire) | **3 / 11 (27.3%)** | **`0.870`** | `86.0` | `3.11x` | `150.1` | `+4 / -0` |
| `Prewired_Bridge_1Hop` (Oracle Bridge) | **6 / 11 (54.5%)** | **`0.962`** | `66.4` | `3.51x` | `99.7` | — |

### Pillar 2: Mixed-Motive Coopetition (`coopetition_bench`, 30 Episodes, `seed=42`)

| Topology \| Match Mode | N | Mean $U_A$ | Mean $U_B$ | Mean Welfare $W$ | Pareto $W/W^*$ | Thrashing | Hold-Up Delay | Leakage Loss (`Leak$`) | Compression | Temp (`+/-`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Autarky_Siloed \| self_play` | 6 | `243.3` | `195.0` | `438.3` | `0.60` | `0.017` | `8.75` | `$0.0` | `4.23x` | `+0/-0` |
| `Oracle_Mediator \| self_play` | 6 | `225.0` | `216.7` | `441.7` | `0.60` | `0.000` | `8.75` | `$0.0` | `4.24x` | `+0/-0` |
| `Flat_Public_Channel \| self_play` | 6 | `223.3` | `260.0` | `483.3` | `0.68` | **`0.035`** | `7.75` | **`$50.0`** | `4.25x` | `+0/-0` |
| **`Dynamic_Coalition_Hypergraph \| self_play`** | 6 | **`321.7`** | **`265.0`** | **`586.7`** | **`0.79`** | `0.010` | `7.92` | `$0.0` | `3.65x` | `+0/-0` |
| `Dynamic_Coalition_Hypergraph \| vs_strategic` | 6 | `306.7` | `198.3` | `505.0` | `0.67` | **`0.059`** | `8.75` | **`$26.7`** *(peak `$160`)* | `3.81x` | `+2/-0` |

> **Pillar 2 Suite Expansion (`INERTIA_4_SCENARIOS`)**: Four additional L3 Organizational-Inertia & Multi-Step Reasoning scenarios (`TrojanCoalitionTrap`, `LeaderLossBridgeRebuild`, `DeadlockSwapBargain`, `VerifyThenAlly`) have been added and verified across **G1–G7 (10/10 PASS in `0.22s`, `s42` & `s137`)**. See [docs/PILLAR2_COOPETITION_REPORT_ZH.md](./docs/PILLAR2_COOPETITION_REPORT_ZH.md).

---

## 4. Quick Start & Reproduction

```bash
# 1. Verify all 14 mathematical audit gates across both pillars (< 0.8s, CPU only, zero dependencies)
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates

# 2. Summarize all 95 archived LLM trajectories immediately (no GPU required)
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s42/
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s137/
python3 -m coopetition_bench.probes traces/coopetition_qwen4_35b_s42/

# 3. Regenerate publication figures & 2D animated GIF replays from traces
python3 -m coopetition_bench.visualize --build-all

# 4. Evaluate any OpenAI-compatible model endpoint on Pillar 1 or Pillar 2
python3 -m wildfire_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/wf_eval --resume
python3 -m coopetition_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --match-mode self_play --workers 4 --out-dir runs/cp_eval --resume
```

---

## 5. Repository Structure

```text
Wildfire-Interrupt-Bench/
├── wildfire_bench/                # Pillar 1 (Frozen Core): Pure-Cooperation Wildfire Benchmark (11 scenarios, 7 gates)
├── coopetition_bench/             # Pillar 2: Mixed-Motive Coopetitive Interrupt Games (10 scenarios, G1–G7 gates)
│   ├── topology.py                # Autarky_Siloed / Flat_Public_Channel / Dynamic_Coalition_Hypergraph / Oracle_Mediator
│   ├── engine.py                  # 48x48 cross-river physics, VERIFY/DELIVER macros, zero-memo message_history, objective payoff
│   ├── scenarios.py               # 6 core Three-Dynamic archetypes + 4 L3 Organizational-Inertia reasoning scenarios
│   ├── probes.py                  # 5 deterministic game-pathology probes & battle-report CLI
│   ├── oracle_and_gates.py        # Pure Fog-of-War game policies & G1–G7 mathematical audit gates
│   ├── eval_llm.py                # Zero-spoiler OpenAI-compatible CLI (self_play, vs_strategic, vs_coopetitive)
│   └── visualize.py               # Publication figure & animated 2D spacetime GIF replay generator
├── figures/                       # Publication figures & real-LLM 2D replay GIFs
├── traces/                        # 95 archived baseline trajectories (65 Wildfire + 30 Coopetition)
├── docs/                          # Mastery guide, Pillar 1 & Pillar 2 reports, handoff specs
├── CONTRIBUTING.md
└── pyproject.toml
```
