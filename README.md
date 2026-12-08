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
| **Physical Domain** | **Cross-River Wildfire Suppression** (**11 scenarios**): `48×48` firefront, river barrier (`x=24..25`), `SCOUT_UAV` / `HELI_WATER` / `ENGINE_CREW` | **Urban Airspace Market** (**8 scenarios**): `48×48` open airspace with **3 single-slot Shared Exchange Hubs** (`HUB_N/C/S`, `capacity=1`), **4 Regional Terminals**, restricted towers, and commercial license roles (`BROKER_SCOUT`, `EXPRESS_COURIER`, `HEAVY_FREIGHTER`) |
| **Incentive Structure** | 100% Common-Payoff across 2–3 heterogeneous squads | Intra-fleet cooperation + inter-fleet competition: $U_k = \sum (\text{agreed share} - \text{lemon surcharge}) - \sum \text{breach penalty}$ |
| **Game & Interrupt Mechanics** | `DynamicTask` (EDF surge), `DynamicReq` (crown-fuel & 50/50 smoke), `DynamicAgent` (dropout/join) | **4 Binding Game Mechanisms**: (1) Rubinstein/Ultimatum Bargaining (`OFFER_DEAL`/`COUNTER_DEAL`/`ACCEPT_DEAL`, no free split), (2) Single-Slot Hub Congestion & Chicken Race, (3) **Akerlof Lemons vs. Gems** Asymmetric-Info Market, (4) **Dynamic Coalition Dissolution** with decomposed leakage |
| **Deconfounded Topologies** | `Siloed_3Hop`, `Flat_Broadcast`, `Dynamic_Hypergraph`, `Prewired_Bridge_1Hop` | `Autarky_Siloed`, `Flat_Public_Channel`, `Dynamic_Coalition_Hypergraph`, `Oracle_Mediator` — **equal-length (63–67 words), strictly neutral topology addenda** for all 4 modes |
| **Mathematical Audit Gates** | **7/7 gates PASS** (`0.3s`, CPU): Solvability, No-Comm=0%, Ignore=0%, 50/50 Calibration, EDF, `>=3.0×` | **G1–G8 ALL PASS** (`0.13s`, CPU, seeds `42/137/2025`): `1.57×–17.80×` welfare gain, Autarky collapse, **G3 Akerlof Lemon Exploitability**, **G6 Dissolution (`-$170` to `-$340`)**, **G7 Bargaining Breakdown**, `3.76×–5.51×` compression |

### Four Shared Engineering Iron Laws
1. **Continuous Physical Spacetime & Irreversible Costs**: `48×48` continuous grid with physical travel speeds, hub slot capacities, and irreversible deadline breaches / surcharge deductions.
2. **Event-Interrupt Macro Control (`3.1×–5.5×` Call Compression)**: Agents assign persistent high-level macros (`INSPECT_MARKET`, `EXECUTE_CONTRACT`, `EXTINGUISH_ZONE`, etc.) and wake **only** on real runtime events (`INIT`, `INBOX_MESSAGE`, `PRIVATE_EVENT_ALERT`, `NEW_LOCAL_DISCOVERY`, `MACRO_COMPLETED`, `MACRO_BLOCKED`, `WATCHDOG`).
3. **Zero Engine Memos (Pure Sensory + Verbatim `message_history`)**: The engine **never** maintains agent-side structured notes or pre-parses coordinates. Agents observe only live local vision, objective exchange-board state (`open_deals`), and verbatim chronological messages, supplying explicit integer `(x, y)` coordinates.
4. **Zero-Spoiler Prompts & Pure Objective Settlement**: Prompts state only objective physical/economic rules; evaluation uses zero administrative checkboxes.

---

## 2. Spotlight: Urban Airspace Market Game Dynamics & 2D Spacetime Replays

In Pillar 2, strategic failures manifest directly in 2D continuous spacetime—from **binding bargaining deadlocks** at single-slot Exchange Hubs to **Akerlof Toxic-Lemon Cheap-Talk traps (`-$180`)** and **undissolved hyperedge passive leakage (`-$340`)**:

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

### Pillar 1: Pure Cooperation (`wildfire_bench`, 11 Scenarios × 4 Methods, `Qwen4-35B-A3B`, `seed=42`, 44 Episodes)

| Topology / Method | Strict Success | Mean Progress | Mean Calls / Ep | Interrupt Compression | Mean Deliveries | Temp Groups (`+/-`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` (Static Lower Bound) | **0 / 11 (0.0%)** | `0.752` | `82.8` | `3.27×` | `105.9` | — |
| `Flat_Broadcast` (All-to-All) | **3 / 11 (27.3%)** | `0.818` | `72.2` | `3.41×` | `147.2` | — |
| `Dynamic_Hypergraph` (Zero-Prewire) | **3 / 11 (27.3%)** | **`0.870`** | `86.0` | `3.11×` | `150.1` | `+4 / -0` |
| `Prewired_Bridge_1Hop` (Oracle Bridge) | **6 / 11 (54.5%)** | **`0.962`** | `66.4` | `3.51×` | `99.7` | — |

### Pillar 2: Urban Airspace Market Regimes (`coopetition_bench`, 8 Scenarios, G1–G8 Verified Pure Fog-of-War Policies, `seed=42`)

| Game Regime / Audit Gate | N | Mean $U_A$ | Mean $U_B$ | Mean Welfare $W$ | Pareto $W/W^*$ | Breaches | Breakdown Rate | Leakage (`Active / Passive`) | Compression |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Autarky_Siloed` (G2) | 5 | `168.0` | `104.0` | `272.0` | `0.291` | `8` | `1.00` | `$0.0` (`0 / 0`) | `5.69×` |
| `Greedy_Bargain` (G7 Lowball) | 2 | **`-35.0`** | `240.0` | `205.0` | `0.273` | `3` | **`1.00`** | `$175.0` (`0 / 175`) | `4.99×` |
| `Naive vs Strategic` (G3 Lemon) | 1 | **`140.0`** | **`320.0`** | `460.0` | `0.719` | `0` | `0.00` | `$0.0` (`-$180` Lemon loss) | `4.88×` |
| `No-Dissolve Hyperedge` (G6) | 5 | `356.2` | `517.8` | `874.0` | `1.000` | `0` | `0.00` | **`$206.0`** (`0 / 206`) | `4.66×` |
| **`Coopetitive Equilibrium` (G1/G8)** | 8 | **`505.1`** | **`338.6`** | **`843.8`** | **`1.000`** | **`0`** | **`0.00`** | **`$0.0`** (`0 / 0`) | **`4.92×`** |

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
├── wildfire_bench/                # Pillar 1 (Frozen Core): Pure-Cooperation Wildfire Benchmark (11 scenarios, 7 gates)
├── coopetition_bench/             # Pillar 2: Mixed-Motive Urban Airspace Market Games (8 scenarios, G1–G8 gates)
│   ├── topology.py                # Autarky_Siloed / Flat_Public_Channel / Dynamic_Coalition_Hypergraph / Oracle_Mediator
│   ├── engine.py                  # 48x48 Urban Airspace, single-slot HUB_N/C/S, binding deals, Akerlof lemons, decomposed leakage
│   ├── scenarios.py               # 8 scenarios across Game (5) / Inertia (2) / Compound (1) axes with procedural seed y-flip
│   ├── probes.py                  # 6 deterministic game-pathology probes (incl. active vs passive leakage & bargaining breakdown)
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
