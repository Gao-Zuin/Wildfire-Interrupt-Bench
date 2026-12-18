# Contributing to Wildfire-Interrupt-Bench & Coopetition-Bench

Welcome! This Dual-Pillar repository (`wildfire_bench/` 16 scenarios + `coopetition_bench/` 11 scenarios + `baselines/` 3 external SOTA methods) is structured so collaborators can work **in parallel without merge conflicts**.

---

## 1. Frozen Core vs. Parallel Extension Tracks

Treat the core simulation engines as **stable unless fixing a verified bug**:

- **Core Engines**: `wildfire_bench/engine.py`, `wildfire_bench/topology.py`, `coopetition_bench/engine.py`, `coopetition_bench/topology.py`

Pick one of the **3 parallel tracks**:

| Track | Files You Own | What You Deliver | Acceptance Bar |
| :--- | :--- | :--- | :--- |
| **1. Scenarios** | `wildfire_bench/scenarios.py`, `coopetition_bench/scenarios.py` | New interrupt or coopetition scenarios, tighter deadlines, pathology stress tests | Both `wildfire_bench.oracle_and_gates` (7/7 on all scenarios) and `coopetition_bench.oracle_and_gates` (G1–G8) pass **100%** |
| **2. Evaluation & Baselines** | `wildfire_bench/eval_llm.py`, `coopetition_bench/eval_llm.py`, `baselines/` | Frontier model evaluations, multi-agent coordination / routing / memory methods | Reproducible CLI command + passing `baselines/test_baselines.py` |
| **3. Forensics & Visualization** | `bench_tools/trajectory_forensics.py`, `bench_tools/plot_report_figures.py`, `wildfire_bench/replay_summary.py` | Quantitative trajectory diagnostics, 2D replay GIFs, publication plots | Passing `bench_tools/test_bench_tools.py` & clean reproducible outputs |

---

## 2. Checklist for Adding a New Scenario

Every new scenario must satisfy all 5 principles:

1. **Pure Physical / Economic Causality**: No arbitrary administrative checkboxes in `evaluate_contract()`. Every difficulty must arise from physical/economic constraints (deadlines, river crossings, hidden hotspots, crown-fuel shielding, single-slot hubs, binding deals, passive coalition leakage).
2. **Zero Engine Memo Crutches**: Initial squad/fleet intel must be delivered via verbatim `message_history`. Do not re-introduce structured `known_zones` lookups in the engine.
3. **Zero Strategy Spoilers**: Briefings and alerts report objective sensor/radio observations only—never instruct agents which squad to call or whether to divert.
4. **Every Deployed Role Has Real Work**: Avoid decorative units that sit idle from `t=0` to `t=max_steps`.
5. **Pass All Mathematical Gates & Unit Tests**:
   ```bash
   python3 -m wildfire_bench.oracle_and_gates
   python3 -m coopetition_bench.oracle_and_gates
   python3 -m unittest bench_tools/test_bench_tools.py baselines/test_baselines.py coopetition_bench/test_coopetition.py
   ```

---

## 3. Inspecting Episode Failures Quickly

Never read raw 500-line JSON traces by hand. Use the built-in forensics & battle-report tools:

```bash
# Run full cross-dataset quantitative forensics across all saved runs/ (CPU only)
python3 -m bench_tools.trajectory_forensics

# Summarize any saved Pillar 1 run directory
python3 -m wildfire_bench.replay_summary runs/p1_fp8_think3k_s42/

# Summarize a single episode in detail
python3 -m wildfire_bench.replay_summary runs/p1_fp8_think3k_s42/qwen_fp8_think3k__Dynamic_Hypergraph__WF_Pathology_L3_SunkCostTriage__s42.json
```
