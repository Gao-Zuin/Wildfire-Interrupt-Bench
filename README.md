# Wildfire-Interrupt-Bench

**Embodied Multi-Agent Coordination under Runtime Interrupts, Partial Observability, and Scarce Resource Contention.**

[中文说明 (README.zh-CN.md)](./README.zh-CN.md) | [10 分钟全仓摸透指南 (docs/CODEBASE_MASTERY_ZH.md)](./docs/CODEBASE_MASTERY_ZH.md)

---

## Overview

`Wildfire-Interrupt-Bench` is a zero-dependency, 100% deterministic 2D multi-agent benchmark (`48x48` spatial grid, 8–10 heterogeneous embodied agents across 2–3 squads) designed to evaluate how LLM agent teams handle **runtime interrupts** without step-by-step polling blowups or artificial rule traps:

1. **Event-Interrupt Macro Execution (`3.3x–4.3x` fewer LLM calls)**: Agents issue persistent physical macros (`EXTINGUISH_ZONE`, `INSPECT_ZONE`, `CUT_FIREBREAK`, `EVACUATE_ZONE`, `AIRLIFT_EVAC`, `VERIFY_REPORT`) and are woken **only** upon genuine events (`INIT`, `INBOX_MESSAGE`, `PRIVATE_EVENT_ALERT`, `NEW_LOCAL_DISCOVERY`, `MACRO_COMPLETED`, `MACRO_BLOCKED`, `WATCHDOG`).
2. **Three Orthogonal Runtime Interrupt Axes**:
   - **DynamicTask**: Mid-episode fire/civilian surges and tight 3-squad priority inversions (`EDF` required; naive `FIFO` physically fails).
   - **DynamicReq**: Fog-of-war wind-shift crown-fuel escalations + **50/50 paired unverified smoke reports** (`UnverifiedFalse` vs. `UnverifiedReal`) testing **Type I Deafness vs. Type II Hijacking** via pure physical outcomes.
   - **DynamicAgent**: Mid-episode unit failures (`UNIT_OFFLINE`), riverbank ground-to-air staging relays, and zero-context reinforcement handoffs (`REINFORCEMENT_JOIN`).
3. **100% Pure Physical Evaluation (Zero Spoilers, Zero Admin Traps)**:
   -Prompts and radio alerts contain **zero strategy coaching**.
   - Evaluation checks **only** physical outcomes (`all_fires_extinguished`, `zero_fire_breaches`, `all_civilians_rescued`).
   - Peers acquire coordinates from messages **only** if the sender knew them and explicitly included `(x, y)` coordinates in text.

---

## Quick Start (Zero Third-Party Dependencies)

```bash
# 1. Verify all 7 mathematical quality gates (<0.3s)
python3 -m wildfire_bench.oracle_and_gates

# 2. Run unit & anti-loophole test suite
python3 tests/test_bench.py

# 3. Evaluate any OpenAI-compatible model endpoint
python3 -m wildfire_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 \
  --model qwen4-35b-a3b \
  --workers 4 \
  --tag qwen4_35b_a3b \
  --out-dir runs/qwen4_35b_a3b
```

---

## Repository Structure

```text
Wildfire-Interrupt-Bench/
├── wildfire_bench/
│   ├── topology.py          # Siloed_3Hop, Prewired_Bridge_1Hop, Flat_Broadcast + dynamic join
│   ├── engine.py            # 48x48 A* physics, persistent macros, 7 wakeup interrupts, sender-bounded comm
│   ├── scenarios.py         # 7 canonical zero-spoiler scenarios (incl. L3_Tight & 50/50 calibration pair)
│   ├── oracle_and_gates.py  # Decentralized Fog-of-War reference solver & 7 mathematical gates
│   └── eval_llm.py          # Zero-dependency OpenAI-compatible evaluation CLI
├── tests/
│   └── test_bench.py        # 7-gate verification + anti-telepathy, zero-spoiler & river-relay tests
└── docs/
    └── CODEBASE_MASTERY_ZH.md
```
