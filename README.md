# Wildfire-Interrupt-Bench

**Embodied Multi-Agent Coordination under Runtime Interrupts, Partial Observability, and Scarce Resource Contention.**

[中文说明 (README.zh-CN.md)](./README.zh-CN.md) | [10 分钟全仓摸透指南 (docs/CODEBASE_MASTERY_ZH.md)](./docs/CODEBASE_MASTERY_ZH.md) | [基线与超图分析报告 (docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md)](./docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md) | [Contributing (CONTRIBUTING.md)](./CONTRIBUTING.md)

---

## Overview

`Wildfire-Interrupt-Bench` is a zero-dependency, 100% deterministic 2D multi-agent benchmark (`48x48` spatial grid, 8–10 heterogeneous embodied agents across 2–3 squads) for evaluating how LLM agent teams coordinate under **runtime interrupts** without step-by-step polling blowups or artificial rule traps:

1. **Event-Interrupt Macro Execution (`3.2x–4.0x` fewer LLM calls)**: Agents issue persistent physical macros (`EXTINGUISH_ZONE`, `INSPECT_ZONE`, `CUT_FIREBREAK`, `EVACUATE_ZONE`, `AIRLIFT_EVAC`, `VERIFY_REPORT`) and are woken **only** upon genuine events (`INIT`, `INBOX_MESSAGE`, `PRIVATE_EVENT_ALERT`, `NEW_LOCAL_DISCOVERY`, `MACRO_COMPLETED`, `MACRO_BLOCKED`, `WATCHDOG`).
2. **Three Orthogonal Runtime Interrupt Axes**:
   - **DynamicTask**: Mid-episode fire/civilian surges and tight 3-squad priority inversions (`EDF` required; naive `FIFO` physically fails).
   - **DynamicReq**: Fog-of-war wind-shift crown-fuel escalations + **50/50 paired unverified smoke reports** (`UnverifiedFalse` vs. `UnverifiedReal`) testing **Type I Deafness vs. Type II Hijacking** via pure physical outcomes.
   - **DynamicAgent**: Mid-episode unit failures (`UNIT_OFFLINE`), riverbank ground-to-air staging relays, and zero-context reinforcement handoffs (`REINFORCEMENT_JOIN`).
3. **Pure Sensory Observation & Verbatim Message History**:
   - The engine **never** keeps structured notes or parses coordinates for agents. Each agent observes **only** its own physical state, live local vision (`visible_fires`, `visible_civilians`, `local_scan_log`), and verbatim chronological `message_history` (`new_messages` + prior history).
   - Every movement/action macro requires explicit `(x, y)` coordinates supplied by the agent itself.
   - Evaluation checks **only** physical outcomes (`all_fires_extinguished`, `zero_fire_breaches`, `all_civilians_rescued`).

---

## Quick Start (Zero Third-Party Dependencies)

```bash
# 1. Verify all 7 mathematical quality gates (<0.3s)
python3 -m wildfire_bench.oracle_and_gates

# 2. Evaluate any OpenAI-compatible model endpoint
python3 -m wildfire_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 \
  --model <your-model-name> \
  --workers 4 \
  --tag my_run \
  --out-dir runs/my_run
# 3. Inspect included 65-episode baseline traces immediately (no GPU required)
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s42/
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s137/
```

---

## Baseline Results (`Qwen4-35B-A3B`, 11 Scenarios × 4 Methods, Zero Engine Memos)

Evaluated with pure live local vision + verbatim `message_history` (`--workers 4`, `temperature=0.0`):

### Full Suite (`seed=42`, 11 Scenarios = 7 Core + 4 Coordination-Pathology, 44 Episodes)

| Topology / Method | Strict Success | Mean Progress | Mean Calls / Ep | Interrupt Compression | Mean Deliveries | Temp Groups (`+/-`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` (Static Lower Bound) | **0 / 11 (0.0%)** | `0.752` | `82.8` | `3.27x` | `105.9` | — |
| `Flat_Broadcast` (All-to-All Broadcast) | **3 / 11 (27.3%)** | `0.818` | `72.2` | `3.41x` | `147.2` | — |
| `Dynamic_Hypergraph` (Zero-Prewire Dynamic) | **3 / 11 (27.3%)** | **`0.870`** | `86.0` | `3.11x` | `150.1` | `+4 / -0` |
| `Prewired_Bridge_1Hop` (Oracle Static Bridge) | **6 / 11 (54.5%)** | **`0.962`** | `66.4` | `3.51x` | `99.7` | — |

### Multi-Seed Verification (`seed=137`, 7 Representative Scenarios × 3 Core Methods, 21 Episodes)

| Topology / Method | Strict Success | Mean Progress | Mean Calls / Ep | Interrupt Compression | Temp Groups (`+/-`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` | **0 / 7 (0.0%)** | `0.815` | `84.9` | `3.22x` | — |
| `Dynamic_Hypergraph` | **1 / 7 (14.3%)** | `0.856` | `71.9` | `3.33x` | `+2 / -0` |
| `Prewired_Bridge_1Hop` | **4 / 7 (57.1%)** | `0.897` | `61.1` | `3.56x` | — |

> **Key Findings**: (1) Sharp Inverted-U topology separation (`Bridge 54.5%–57.1% >> Broadcast 27.3% >> Siloed 0.0%`); (2) Pathology scenarios `SunkCostTriage` and `InterruptStorm` remain **0%** across all methods and seeds; (3) Zero-shot `Dynamic_Hypergraph` rescues siloed failures (`0% -> 27.3%`, `+0.118` progress) but suffers from **Organizational Inertia** (`FORM_GROUP` rarely triggered, `DISSOLVE_GROUP = 0`). See [docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md](./docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md) for full details.

---

## Repository Structure

```text
Wildfire-Interrupt-Bench/
├── wildfire_bench/
│   ├── topology.py          # Siloed_3Hop, Prewired_Bridge_1Hop, Flat_Broadcast + dynamic join
│   ├── engine.py            # 48x48 A* physics, persistent macros, 7 wakeup interrupts, raw message history
│   ├── scenarios.py         # 7 canonical scenarios (incl. L3_Tight & 50/50 calibration pair)
│   ├── oracle_and_gates.py  # Decentralized Fog-of-War reference solver & 7 mathematical quality gates
│   ├── eval_llm.py          # Zero-dependency OpenAI-compatible evaluation CLI (supports --resume)
│   └── replay_summary.py    # Human-readable battle-report summarizer for JSON traces
├── traces/
│   ├── qwen4_35b_a3b_s42/   # 44 full trajectories (11 scenarios x 4 methods, seed=42)
│   └── qwen4_35b_a3b_s137/  # 21 full trajectories (7 scenarios x 3 methods, seed=137)
├── docs/
│   ├── CODEBASE_MASTERY_ZH.md
│   └── BASELINE_AND_HYPERGRAPH_REPORT_ZH.md
├── CONTRIBUTING.md          # Collaborator contract & 3 zero-conflict parallel tracks
├── pyproject.toml
└── LICENSE
```
