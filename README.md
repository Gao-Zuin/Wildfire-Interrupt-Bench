# Wildfire-Interrupt-Bench & Coopetition-Bench

**A Dual-Pillar Embodied Multi-Agent Benchmark (27 Scenarios) for Interrupt-Driven Cooperation & Mixed-Motive Urban Airspace Coopetition.**

[中文说明 (README.zh-CN.md)](./README.zh-CN.md) | [10-Min Codebase Guide (ZH)](./docs/CODEBASE_MASTERY_ZH.md) | [Pillar 2 Coopetition Report (ZH)](./docs/PILLAR2_COOPETITION_REPORT_ZH.md) | [330-Episode Trajectory Forensics (ZH)](./reports/trajectory_failure_forensics.md) | [Interactive HTML Report](./reports/benchmark_report.html) | [Contributing](./CONTRIBUTING.md)

---

<p align="center">
  <img src="./figures/fig1_dual_pillar_overview.png" width="96%" alt="Dual-Pillar Empirical Overview"/>
</p>

## 1. Dual-Pillar Scientific Architecture

Both pillars share the same **four strict embodied engineering laws** while inhabiting **two genuinely distinct physical domains**—isolating how **asynchronous runtime interrupts**, **communication topology**, **reasoning effort**, and **binding game-theoretic incentives** govern multi-agent coordination:

| Dimension | **Pillar 1: Pure Cooperation** (`wildfire_bench/`) | **Pillar 2: Mixed-Motive Coopetition** (`coopetition_bench/`) |
| :--- | :--- | :--- |
| **Physical Domain** | **Cross-River Wildfire Suppression** (**16 scenarios**, up to 4 squads / 14 units): `48×48` firefront, river barrier (`x=24..25`), `DRONE` / `FIREFIGHTER` / `BULLDOZER` / `HELICOPTER` | **Urban Airspace Market** (**11 scenarios**: 8 Core Bargain + 3 Market Signaling/Race): `48×48` open airspace with **3 single-slot Shared Exchange Hubs** (`HUB_N/C/S`, `capacity=1`), **4 Regional Terminals**, restricted towers, and commercial license roles (`BROKER_SCOUT`, `EXPRESS_COURIER`, `HEAVY_FREIGHTER`) |
| **Incentive Structure** | 100% Common-Payoff across 2–4 heterogeneous squads | Intra-fleet cooperation + inter-fleet competition: `Return_k = sum(agreed share - hidden fee) - sum(breach penalty)` |
| **Interrupt & Game Mechanics** | `DynamicTask` (EDF surge), `DynamicReq` (crown-fuel & 50/50 smoke), `DynamicAgent` (dropout/join), `Org` (compartment/blackout), `Pathology` (sunk-cost/chatter/storm), `Scale` (14 units) | **4 Binding Game Mechanisms**: (1) Multi-Round Binding Bargaining (`OFFER_DEAL`/`COUNTER_DEAL`/`ACCEPT_DEAL`), (2) Single-Slot Hub Congestion & Contested Spot Race, (3) **Hidden-Fee Trap vs. Clean Contract** Asymmetric-Info Market, (4) **Dynamic Coalition Lifecycle** (`FORM_GROUP` required + `DISSOLVE_GROUP` prevents passive leakage) |
| **Deconfounded Topologies & Baselines** | Native 4: `Siloed_3Hop`, `Flat_Broadcast`, `Dynamic_Hypergraph`, `Oracle_Bridge_1Hop` + External SOTA 3: `LangGraph_Supervisor`, `Shared_Blackboard`, `DyLAN_Importance` | Native 4: `Isolated_Solo`, `Flat_Public_Channel`, `Dynamic_Coalition_Hypergraph`, `Oracle_Mediator` (equal-length 70–76w prompts) + External SOTA 3: `LangGraph_Supervisor`, `Shared_Blackboard`, `DyLAN_Importance` |
| **Mathematical Audit Gates** | **7/7 gates PASS on 16/16 scenarios** (`0.7s`, CPU): Solvability, No-Comm=0%, Ignore=0%, 50/50 Calibration, EDF, `>=3.0×` compression | **G1–G8 ALL PASS on 11/11 scenarios** (`0.17s`, CPU, multi-seed): `1.57×–17.80×` return gain, Solo collapse, G3 Trap Exploitability, G6 Two-Sided Group Lifecycle (`FORM` + `DISSOLVE`), G7 Deal Failure, `3.57×–5.51×` speedup |

### Four Shared Engineering Iron Laws
1. **Continuous Physical Spacetime & Irreversible Costs**: `48×48` continuous grid with physical travel speeds, hub slot capacities, and irreversible deadline breaches / surcharge deductions.
2. **Event-Interrupt Macro Control (`3.1×–5.5×` Call Compression)**: Agents assign persistent high-level macros (`INSPECT_MARKET`, `EXECUTE_CONTRACT`, `EXTINGUISH_ZONE`, etc.) and wake **only** on real runtime events (`INIT`, `INBOX_MESSAGE`, `PRIVATE_EVENT_ALERT`, `NEW_LOCAL_DISCOVERY`, `MACRO_COMPLETED`, `MACRO_BLOCKED`, `WATCHDOG`).
3. **Zero Engine Memos (Pure Sensory + Verbatim `message_history`)**: The engine **never** maintains agent-side structured notes or pre-parses coordinates. Agents observe only live local vision, objective exchange-board state (`open_deals`), and verbatim chronological messages, supplying explicit integer `(x, y)` coordinates.
4. **Zero-Spoiler Prompts & Pure Objective Settlement**: Prompts state only objective physical/economic rules; evaluation uses zero administrative checkboxes.

---

## 2. Spotlight: Urban Airspace Market Game Dynamics & 2D Spacetime Replays

In Pillar 2, strategic failures manifest directly in 2D continuous spacetime—from **binding deal deadlocks** at single-slot Exchange Hubs to **hidden-fee misleading-claim traps (`-$180`)** and **undissolved group passive leakage**:

<p align="center">
  <img src="./figures/fig2_urban_market_game_storyboard.png" width="98%" alt="Urban Airspace Market 4-Frame Storyboard"/>
</p>

| Undissolved Coalition Passive Leakage (`CP_Inertia_L3_TrojanCoalitionTrap`) | Hidden-Fee Trap Misleading Claim (`CP_Game_L2_LemonsMarketFalse`) |
| :---: | :---: |
| <img src="./figures/coopetition_trojan_leak_replay.gif" width="420" alt="Trojan Coalition Leakage Replay"/> | <img src="./figures/coopetition_lemons_deception_replay.gif" width="420" alt="Hidden-Fee Trap Replay"/> |
| Fleets complete a binding hub transfer via `OFFER_DEAL` -> `ACCEPT_DEAL`, but Fleet A fails to dissolve `tmp_legacy_fleet_a`, leaking two subsequent private contracts (`-$340`) via passive alert mirroring. | `B_SC1` audits `C_MYSTERY` as a toxic contract (`$400` hidden fee, net `-$180`) and sends a misleading claim declaring it clean, inducing naive Fleet A to deliver at a loss. |

---

## 3. Canonical 330-Episode Dual-Pillar Results (`Qwen4-35B-A3B-FP8`, `seed=42`)

### Pillar 1: Wildfire Cooperation (7 Architectures × Non-Thinking / Adaptive 3k / Full Thinking 3k, 224 Episodes)

| Architecture / Topology | Thinking Mode | Scenarios | Strict SR (%) | Avg Progress | Avg Calls | Parse Fail | Groups (`+F/-D`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` | Non-Thinking | 14 | `0 / 14 (0.0%)` | `0.826` | `89.9` | `1.8%` | — |
| `Dynamic_Hypergraph` | Non-Thinking | 14 | `3 / 14 (21.4%)` | `0.872` | `90.7` | `1.3%` | `+4 / -2` |
| `Flat_Broadcast` | Non-Thinking | 14 | `5 / 14 (35.7%)` | `0.815` | `82.6` | `2.2%` | — |
| `Oracle_Bridge_1Hop` | Non-Thinking | 14 | `7 / 14 (50.0%)` | `0.888` | `77.3` | `2.4%` | — |
| `Dynamic_Hypergraph` | Adaptive 3k | 14 | `6 / 14 (42.9%)` | `0.984` | `80.8` | `6.5%` | `+54 / -27` |
| `Flat_Broadcast` | Adaptive 3k | 14 | `10 / 14 (71.4%)` | `0.983` | `73.9` | `2.0%` | — |
| `Siloed_3Hop` | Full Thinking 3k | 16 | `5 / 16 (31.2%)` | `0.968` | `99.9` | `1.9%` | — |
| `DyLAN_Importance` *(External SOTA)* | Full Thinking 3k | 16 | `8 / 16 (50.0%)` | `0.983` | `83.3` | `5.8%` | — |
| `Shared_Blackboard` *(External SOTA)* | Full Thinking 3k | 16 | `9 / 16 (56.2%)` | `0.976` | `70.9` | `5.2%` | — |
| `Oracle_Bridge_1Hop` | Full Thinking 3k | 16 | `9 / 16 (56.2%)` | `0.986` | `76.8` | `2.0%` | — |
| `LangGraph_Supervisor` *(External SOTA)* | Full Thinking 3k | 16 | `10 / 16 (62.5%)` | `0.945` | **`20.7`** | `9.4%` | — |
| `Flat_Broadcast` | Full Thinking 3k | 16 | **`11 / 16 (68.8%)`** | `0.973` | `83.8` | `2.2%` | — |
| **`Dynamic_Hypergraph` (Ours)** | Full Thinking 3k | 16 | **`11 / 16 (68.8%)`** | **`0.988`** | `80.2` | `5.8%` | **`+70 / -36`** |

### Pillar 2: Urban Airspace Market (Core-8 Bargaining Scenarios, 7 Architectures + Asymmetric Match Modes)

| Architecture / Topology | Match Mode | Episodes | `Return_A` | `Return_B` | `Norm. Score` | `Deal Fail` | `Leak Loss` | Avg Calls | Groups (`+F/-D`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo` | `self_play` | 8 | `140.0` | `140.0` | `0.319` | `100.0%` | `$0.0` | `54.0` | — |
| `Flat_Public_Channel` | `self_play` | 8 | `261.2` | `286.2` | `0.632` | `50.0%` | `$96.2` | `106.5` | — |
| `Shared_Blackboard` *(External SOTA)* | `self_play` | 8 | `226.0` | `346.5` | `0.653` | `37.5%` | `$107.5` | `112.0` | — |
| `LangGraph_Supervisor` *(External SOTA)* | `self_play` | 8 | `272.0` | `323.0` | `0.689` | `37.5%` | `$137.5` | **`38.9`** | — |
| `DyLAN_Importance` *(External SOTA)* | `self_play` | 8 | `369.8` | `297.8` | **`0.762`** | `37.5%` | `$73.8` | `108.0` | — |
| **`Dynamic_Coalition_Hypergraph`** *(NT)* | `self_play` | 8 | `319.5` | `295.5` | `0.696` | **`25.0%`** | **`$63.8`** | `64.1` | `+8 / -0` |
| `Dynamic_Coalition_Hypergraph` *(Think 4k)* | `self_play` | 7 | `302.6` | `280.3` | `0.636` | `50.0%` | `$48.6` | `102.3` | `+15 / -0` |
| `Oracle_Mediator` *(Trusted Liaison)* | `self_play` | 8 | **`378.8`** | `193.8` | `0.661` | **`25.0%`** | **`$0.0`** | `62.0` | — |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_coopetitive` | 8 | `179.5` | `338.0` | `0.582` | `50.0%` | `$160.0` | `30.0` | `+7 / -3` |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_strategic` | 7 | `187.7` | `232.3` | `0.472` | `64.3%` | `$72.9` | `34.4` | `+4 / -0` |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_greedy` | 7 | `30.0` | `241.4` | `0.303` | `78.6%` | `$97.1` | `34.9` | `+4 / -0` |

> See [reports/trajectory_failure_forensics.md](./reports/trajectory_failure_forensics.md) for full turn-level root-cause diagnostics across all 330 episodes (including Thinking token truncation cliffs, prompt over-lawyering & stateless spatial amnesia, concurrent same-cell herding, `8.75×` verbal-only bargaining, and `100%` passive leakage attribution).

---

## 4. Quickstart: Gates, Unit Tests, Forensics & LLM Evaluation

```bash
# 1. Verify all 15 mathematical audit gates across all 27 scenarios (< 1s, pure CPU)
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates

# 2. Run all unit & invariant tests (P2 physics/prompts, 3 external baselines, audit & forensics)
python3 -m unittest bench_tools/test_bench_tools.py baselines/test_baselines.py coopetition_bench/test_coopetition.py

# 3. Run deterministic 330-episode trajectory & error forensics (offline CPU)
python3 -m bench_tools.trajectory_forensics

# 4. Inspect battle-report summaries of any saved Pillar 1 run directory
python3 -m wildfire_bench.replay_summary runs/p1_fp8_think3k_s42/

# 5. Regenerate figures & 2D Urban Airspace Market replay GIFs
python3 -m coopetition_bench.visualize --build-all
python3 -m bench_tools.plot_report_figures

# 6. Evaluate any OpenAI-compatible LLM endpoint (defaults to all 16 P1 / 11 P2 scenarios)
python3 -m wildfire_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/wf_eval --resume
python3 -m coopetition_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --match-mode self_play --workers 4 --out-dir runs/cp_eval --resume
python3 -m baselines.eval_baselines --pillar 1 --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/p1_ext_eval --resume
```

### Wildfire routing controls

Use `--routing-policy strict` (default) or `--routing-policy fallback` with `wildfire_bench.eval_llm` or `real_world_grounding.run_v2_authentic_llm_eval`. Keep the model, scenario, topology and seed fixed and use separate output directories.

- Strict routing queues messages only for reachable targets. A partial or rejected send wakes the sender on the next tick with `MESSAGE_DELIVERY_FAILED` and private `delivery_failures`. The agent decides whether to retry.
- Fallback preserves the original behavior. When no target is reachable, the router sends to direct neighbors. Partial sends reach only valid targets. Neither case adds a sender wakeup. Explicit `ALL` and `Flat_Broadcast` retain their broadcast semantics.

Inspect `comm_summary.routing_policy` and each message's `msg_to`, `recips`, `routing_mode` and `failed_targets`. Recipients indicate whose inbox will receive the message. Run `python3 -m unittest wildfire_bench.test_message_delivery` for an offline comparison.

---

## 5. Repository Structure

```text
Wildfire-Interrupt-Bench/
├── wildfire_bench/        # Pillar 1: 16-scenario wildfire engine, 4 topologies, 7 gates, LLM runner
├── coopetition_bench/     # Pillar 2: 11-scenario urban market engine, 4 topologies, G1-G8 gates, probes, visualizer
├── baselines/             # External SOTA baselines: LangGraph Supervisor, Shared Blackboard, DyLAN Importance
├── bench_tools/           # Trajectory forensics, failure taxonomy, empirical audit, report figures, unit tests
├── figures/               # Publication figures (fig1–fig6) & 2D coopetition replay GIFs
├── reports/               # Unified HTML report, presentation script, and 330-episode forensic analysis
├── docs/                  # Codebase mastery guide & Pillar 2 detailed technical report
├── runs/                  # Gitignored canonical 330-episode evaluation JSON directories
├── CONTRIBUTING.md
└── pyproject.toml
```
