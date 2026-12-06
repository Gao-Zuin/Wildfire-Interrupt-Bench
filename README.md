# Wildfire-Interrupt-Bench

**Embodied Multi-Agent Coordination under Runtime Interrupts, Partial Observability, and Scarce Resource Contention.**

[中文说明 (README.zh-CN.md)](./README.zh-CN.md) | [10 分钟全仓摸透指南 (docs/CODEBASE_MASTERY_ZH.md)](./docs/CODEBASE_MASTERY_ZH.md) | [Contributing (CONTRIBUTING.md)](./CONTRIBUTING.md)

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
# 3. Inspect human-readable battle reports from any episode or run directory
python3 -m wildfire_bench.replay_summary runs/my_run/
```

---

## Baseline Results (`Qwen4-35B-A3B`, seed=42, 7 Scenarios × 3 Static Topologies)

Evaluated with zero engine memo crutches (pure live local vision + verbatim `message_history`, `--workers 4`, `temperature=0.0`):

| Topology | Strict Success | Mean Progress | Mean Calls / Ep | Interrupt Compression |
| :--- | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` (Static Lower Bound) | **0 / 7 (0.0%)** | `0.816` | `87.4` | `3.17x` |
| `Flat_Broadcast` (All-to-All Broadcast) | **2 / 7 (28.6%)** | `0.817` | `72.0` | `3.52x` |
| `Prewired_Bridge_1Hop` (Oracle Static Bridge) | **5 / 7 (71.4%)** | `0.986` | `65.7` | `3.50x` |

> **Key Takeaway**: Removing engine-side memos produces a sharp **Inverted-U topology separation** (`Bridge 71.4% >> Broadcast 28.6% >> Siloed 0.0%`), leaving a clean `0% -> 71.4%` headroom for runtime dynamic organization methods (e.g., Dynamic Hypergraphs).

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
├── docs/
│   └── CODEBASE_MASTERY_ZH.md
├── CONTRIBUTING.md          # Collaborator contract & 3 zero-conflict parallel tracks
├── pyproject.toml
└── LICENSE
```
