# Wildfire-Interrupt-Bench & Coopetition-Bench

**A Dual-Pillar Embodied Multi-Agent Benchmark for Interrupt-Driven Coordination & Mixed-Motive Urban Airspace Market Games.**

[中文说明 (README.zh-CN.md)](./README.zh-CN.md) | [10 分钟全仓指南 (docs/CODEBASE_MASTERY_ZH.md)](./docs/CODEBASE_MASTERY_ZH.md) | [Pillar 1 Analysis Report](./docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md) | [Pillar 2 Coopetition Report](./docs/PILLAR2_COOPETITION_REPORT_ZH.md) | [New-Server FP8 Eval Plan](./docs/NEW_SERVER_EVAL_PLAN_ZH.md) | [Contributing](./CONTRIBUTING.md)

---

<p align="center">
  <img src="./figures/fig1_dual_pillar_overview.png" width="96%" alt="Dual-Pillar Empirical Overview"/>
</p>

## 1. Dual-Pillar Scientific Architecture

Both pillars share the same **four strict embodied engineering laws** while inhabiting **two genuinely distinct physical domains**—isolating how **asynchronous runtime interrupts**, **communication topology**, and **binding game-theoretic incentives** govern multi-agent coordination:

| Dimension | **Pillar 1: Pure Cooperation** (`wildfire_bench/`, frozen) | **Pillar 2: Mixed-Motive Coopetition** (`coopetition_bench/`) |
| :--- | :--- | :--- |
| **Physical Domain** | **Cross-River Wildfire Suppression** (**14 scenarios**, up to 4 squads / 14 units): `48×48` firefront, river barrier (`x=24..25`), `DRONE` / `FIREFIGHTER` / `BULLDOZER` / `HELICOPTER` | **Urban Airspace Market** (**10 scenarios**: 7 Core + 3 Market): `48×48` open airspace with **3 single-slot Shared Exchange Hubs** (`HUB_N/C/S`, `capacity=1`), **4 Regional Terminals**, restricted towers, and commercial license roles (`BROKER_SCOUT`, `EXPRESS_COURIER`, `HEAVY_FREIGHTER`) |
| **Incentive Structure** | 100% Common-Payoff across 2–3 heterogeneous squads | Intra-fleet cooperation + inter-fleet competition: $\text{Return}_k = \sum (\text{agreed share} - \text{hidden fee}) - \sum \text{breach penalty}$ |
| **Game & Interrupt Mechanics** | `DynamicTask` (EDF surge), `DynamicReq` (crown-fuel & 50/50 smoke), `DynamicAgent` (dropout/join) | **4 Binding Game Mechanisms**: (1) Multi-Round Binding Bargaining (`OFFER_DEAL`/`COUNTER_DEAL`/`ACCEPT_DEAL`, no free split), (2) Single-Slot Hub Congestion & Contested Spot Race, (3) **Hidden-Fee Trap vs. Clean Contract** Asymmetric-Info Market, (4) **Dynamic Coalition Lifecycle** (`FORM` required + `DISSOLVE` prevents leakage) |
| **Deconfounded Topologies** | `Siloed_3Hop`, `Flat_Broadcast`, `Dynamic_Hypergraph`, `Oracle_Bridge_1Hop` | `Isolated_Solo`, `Flat_Public_Channel`, `Dynamic_Coalition_Hypergraph`, `Oracle_Mediator` — **equal-length (70–76 words), strictly neutral topology addenda** for all 4 modes |
| **Mathematical Audit Gates** | **7/7 gates PASS** (`0.6s`, CPU): Solvability, No-Comm=0%, Ignore=0%, 50/50 Calibration, EDF, `>=3.0×` | **G1–G8 ALL PASS** (`0.15s`, CPU, multi-seed): `1.57×–17.80×` return gain, Solo collapse, **G3 Hidden-Fee Trap Exploitability**, **G6 Two-Sided Group Lifecycle (`FORM` + `DISSOLVE`)**, **G7 Deal Failure**, `3.70×–5.53×` speedup |

### Four Shared Engineering Iron Laws
1. **Continuous Physical Spacetime & Irreversible Costs**: `48×48` continuous grid with physical travel speeds, hub slot capacities, and irreversible deadline breaches / surcharge deductions.
2. **Event-Interrupt Macro Control (`3.1×–5.5×` Call Compression)**: Agents assign persistent high-level macros (`INSPECT_MARKET`, `EXECUTE_CONTRACT`, `EXTINGUISH_ZONE`, etc.) and wake **only** on real runtime events (`INIT`, `INBOX_MESSAGE`, `PRIVATE_EVENT_ALERT`, `NEW_LOCAL_DISCOVERY`, `MACRO_COMPLETED`, `MACRO_BLOCKED`, `WATCHDOG`).
3. **Zero Engine Memos (Pure Sensory + Verbatim `message_history`)**: The engine **never** maintains agent-side structured notes or pre-parses coordinates. Agents observe only live local vision, objective exchange-board state (`open_deals`), and verbatim chronological messages, supplying explicit integer `(x, y)` coordinates.
4. **Zero-Spoiler Prompts & Pure Objective Settlement**: Prompts state only objective physical/economic rules; evaluation uses zero administrative checkboxes.

---

## 2. Spotlight: Urban Airspace Market Game Dynamics & 2D Spacetime Replays

In Pillar 2, strategic failures manifest directly in 2D continuous spacetime—from **binding deal deadlocks** at single-slot Exchange Hubs to **hidden-fee misleading-claim traps (`-$180`)** and **undissolved group passive leakage**:

<p align="center">
  <img src="./figures/fig2_urban_market_game_storyboard.png" width="98%" alt="Urban Airspace Market Storyboard"/>
</p>

### Animated 2D Spacetime Replays (Urban Airspace Market)

| Trojan Hyperedge Passive Leakage (`CP_Inertia_L3_TrojanCoalitionTrap`) | Akerlof Toxic-Lemon Deception (`CP_Game_L2_LemonsMarketFalse`) |
| :---: | :---: |
| <img src="./figures/coopetition_trojan_leak_replay.gif" width="420" alt="Trojan Hyperedge Leak Replay"/> | <img src="./figures/coopetition_lemons_deception_replay.gif" width="420" alt="Akerlof Lemons Deception Replay"/> |
| Binding deal (`OFFER_DEAL` $\rightarrow$ `ACCEPT_DEAL`) rescues `C_A_LEG` at `HUB_C`, but leaving `tmp_legacy_fleet_a` undissolved leaks both Wave-2 spots (`-$340` stolen; `U_A=260` vs `U_B=580`). | `B_SC1` audits `C_MYSTERY` at `HUB_C` as a `TOXIC_LEMON` (`$400` hidden surcharge); Strategic `B_EXP1` falsely claims `AUDITED_GEM`, luring Naive `A_EXP1` into a `-$180` net loss (`U_A=140` vs `U_B=320`). |

---

## 3. Empirical Baselines & Verified Game-Theoretic Regimes

### Pillar 1: Pure Cooperation (`wildfire_bench`, 11 Scenarios × 4 Methods, `Qwen4-35B-A3B-FP8`, `seed=42`, 44 Episodes)

| Topology / Method | SR (%) | Progress | Calls (Speedup) | Msgs | Groups (`+F/-D`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` (Isolated Lower Bound) | **0 / 11 (0.0%)** | `0.836` | `83.6 (3.29×)` | `102.2` | — |
| `Dynamic_Hypergraph` (Zero-Prewire) | **1 / 11 (9.1%)** | `0.848` | `85.8 (3.13×)` | `146.9` | `+4 / -2` |
| `Flat_Broadcast` (All-to-All) | **4 / 11 (36.4%)** | `0.828` | `72.7 (3.15×)` | `77.4` | — |
| `Oracle_Bridge_1Hop` (Oracle Upper Bound) | **6 / 11 (54.5%)** | **`0.868`** | **`69.7 (3.31×)`** | `107.6` | — |

### Pillar 2: Urban Airspace Market (`coopetition_bench`, Core 5 Coopetition Scenarios, `Qwen4-35B-A3B-FP8`, `seed=42`)

| Topology \| Mode | N | Return_A | Return_B | Norm. Score | Deal Fail | Leak Loss | Calls (Speedup) | Groups (`+F/-D`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo \| self_play` | 5 | `134.0` | `108.0` | `0.285` | `100.0%` | `$0.0` | `50.2 (4.00×)` | `+0 / -0` |
| `Flat_Public_Channel \| self_play` | 5 | `304.0` | `174.0` | `0.576` | `50.0%` | `$34.0` | `104.8 (1.90×)` | `+0 / -0` |
| **`Dynamic_Coalition_Hypergraph \| self_play`** | 5 | `291.6` | `294.4` | **`0.677`** | `20.0%` | **`$66.0`** | `61.0 (3.56×)` | **`+5 / -0`** |
| `Oracle_Mediator \| self_play` | 5 | **`376.8`** | `141.2` | `0.621` | **`10.0%`** | **`$0.0`** | `62.4 (3.47×)` | `+0 / -0` |
| `Dynamic_Coalition_Hypergraph \| vs_coopetitive` | 5 | `198.4` | `231.6` | `0.495` | `60.0%` | `$102.0` | `27.8 (4.18×)` | `+4 / -3` |
| `Dynamic_Coalition_Hypergraph \| vs_strategic` | 5 | `192.8` | `209.2` | `0.464` | `60.0%` | `$102.0` | `30.4 (3.77×)` | `+3 / -0` |
| `Dynamic_Coalition_Hypergraph \| vs_greedy` | 5 | **`24.0`** | `250.0` | `0.308` | `70.0%` | **`$136.0`** | `32.6 (3.71×)` | `+3 / -0` |

---

## 4. Quick Start & Reproduction

```bash
# 1. Verify all 15 mathematical audit gates across both pillars (< 0.8s, CPU only, zero GPU needed)
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates

# 2. Run Pillar 2 automated unit & invariant tests (geometry, zero-memo, hub collision, binding deals, prompt balance)
python3 -m coopetition_bench.test_coopetition

# 3. Summarize archived Pillar 1 LLM trajectories (65 episodes across s42 & s137)
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s42/
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s137/

# 4. Regenerate publication figures & 2D animated Urban Market GIFs
python3 -m coopetition_bench.visualize --build-all

# 5. Evaluate any OpenAI-compatible LLM endpoint on Pillar 1 or Pillar 2 (self_play / vs_strategic / vs_coopetitive / vs_greedy)
python3 -m wildfire_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/wf_eval --resume
python3 -m coopetition_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --match-mode self_play --workers 4 --out-dir runs/cp_eval --resume
```

---

## 5. Repository Structure

```text
Wildfire-Interrupt-Bench/
├── wildfire_bench/                # Pillar 1 (Frozen Core): Pure-Cooperation Wildfire Benchmark (14 scenarios, 7 gates)
├── coopetition_bench/             # Pillar 2: Mixed-Motive Urban Airspace Market Games (10 scenarios, G1–G8 gates)
│   ├── topology.py                # Isolated_Solo / Flat_Public_Channel / Dynamic_Coalition_Hypergraph / Oracle_Mediator
│   ├── engine.py                  # 48x48 Urban Airspace, single-slot HUB_N/C/S, binding deals, hidden-fee traps, decomposed leakage
│   ├── scenarios.py               # 10 scenarios across Game (6) / Inertia (3) / Compound (1) axes with procedural multi-seed variants
│   ├── probes.py                  # Classic metrics & battle-report CLI (Return_A/B, Norm. Score, Deal Fail, Leak Loss, Calls/Speedup)
│   ├── oracle_and_gates.py        # Pure Fog-of-War game policies & G1–G8 mathematical audit gates (s42/s137/s2025)
│   ├── eval_llm.py                # Zero-spoiler OpenAI-compatible CLI with deconfounded equal-length topology prompts
│   ├── test_coopetition.py        # Automated unit & mathematical invariant test suite
│   └── visualize.py               # Publication figure & animated 2D Urban Market GIF replay generator
├── figures/                       # Publication figures & 2D spacetime replay GIFs
├── traces/                        # 65 archived Pillar 1 baseline trajectories (s42 & s137)
├── docs/                          # Mastery guide, Pillar 1 & Pillar 2 reports, handoff specs
├── CONTRIBUTING.md
└── pyproject.toml
```
