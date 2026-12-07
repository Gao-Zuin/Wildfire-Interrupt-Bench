# Contributing to Wildfire-Interrupt-Bench

Welcome! This repository is structured so multiple collaborators can work **in parallel without merge conflicts**.

---

## 1. Frozen Core vs. Parallel Extension Tracks

To prevent stepping on each other's toes, treat the core engine as **read-only unless explicitly agreed**:

- **Frozen Core**: `wildfire_bench/engine.py`, `wildfire_bench/topology.py`
  *(Only open a PR here if you have a minimal, well-motivated physics or topology bug fix.)*

Pick one of the **3 parallel tracks**:

| Track | Files You Own | What You Deliver | Acceptance Bar |
| :--- | :--- | :--- | :--- |
| **1. Scenarios** | `wildfire_bench/scenarios.py` (or `scenarios/` modules) | New interrupt scenarios, tighter deadlines, distractor radio chatter, new failure modes | `python3 -m wildfire_bench.oracle_and_gates` passes **100%** (all 7 gates green) |
| **2. Evaluation & Methods** | `wildfire_bench/eval_llm.py` / new agent harnesses | Model baselines (8B / 35B / frontier APIs), memory/routing/summarization methods | Reproducible CLI command + summary table in README |
| **3. Analysis & Visualization** | `wildfire_bench/replay_summary.py` / plotting scripts | Battle-report summaries, 2D replay GIFs, failure-taxonomy tables & plots | Readable by non-authors in <60 seconds without opening raw JSON |

---

## 2. How to Add a New Scenario (Checklist)

Every new scenario must satisfy all 5 principles:

1. **Pure Physical Causality**: Do not add arbitrary administrative checkboxes to `evaluate_contract()`. Every difficulty must arise from physical constraints (fire spread, deadlines, river crossings, hidden hotspots, crown-fuel shielding, unit dropout).
2. **Zero Engine Memo Crutches**: Initial squad intel must be delivered via `initial_briefings={group_id: "..."}` into `message_history`. Do not re-introduce structured `known_zones` lookups in the engine.
3. **Zero Strategy Spoilers**: Briefings and alerts report objective sensor/radio observations only—never instruct agents which squad to call or whether to divert.
4. **Every Deployed Role Has Real Work**: Avoid decorative units that sit idle from `t=0` to `t=max_steps`.
5. **Pass All Mathematical Gates**:
   ```bash
   python3 -m wildfire_bench.oracle_and_gates
   ```
   - Solvable under both `Prewired_Bridge_1Hop` and `Siloed_3Hop` with feasible slack (`>= 15%`)
   - Unsolvable (`0%`) under `No-Comm` and `Ignore-Interrupts`
   - Event-interrupt compression `>= 3.0x`

---

## 3. Inspecting Episode Failures Quickly

Never read raw 500-line JSON traces by hand. Use the built-in battle-report summarizer:

```bash
# Summarize the included 65-episode baseline traces directly (no GPU needed)
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s42/

# Summarize a single episode in detail
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s42/qwen4_35b_a3b__Prewired_Bridge_1Hop__WF_Pathology_L3_SunkCostTriage__s42.json
```
