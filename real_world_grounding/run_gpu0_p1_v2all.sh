#!/usr/bin/env bash
set -e
cd /data/gzy/bench/Wildfire-Interrupt-Bench
export PYTHONPATH=/home/gzy/.local/lib/mas_pkgs
PY=/data/gzy/venvs/vllm/bin/python

SCENS=$($PY -c "import wildfire_bench.scenarios as ws; print(' '.join([k for k in ws.BUILDERS if k.startswith('WF_V2_')]))")
echo "=== [GPU0 P1-A] All 12 Authentic Historical Fires (Clean, NT-1024) ==="
$PY -u real_world_grounding/run_v2_authentic_llm_eval.py \
  --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 \
  --scenarios $SCENS \
  --archs Dynamic_Hypergraph LangGraph_Supervisor Flat_Broadcast \
  --seed 42 --max-tokens 1024 --noise-level clean \
  --out-dir runs/v2_authentic_llm_nt_s42

echo "=== [GPU0 P1-B] 3 Large Scales (64/80/96) under Realistic Noise (NT-1024) ==="
$PY -u real_world_grounding/run_v2_authentic_llm_eval.py \
  --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 \
  --scenarios WF_V2_Rice_Ridge_2017_MT_64x64 WF_V2_North_Complex_2020_CA_80x80 WF_V2_AUGUST_COMPLEX_2020_CA_96x96 \
  --archs Dynamic_Hypergraph LangGraph_Supervisor Flat_Broadcast \
  --seed 42 --max-tokens 1024 --noise-level realistic \
  --out-dir runs/v2_authentic_llm_nt_realistic_s42

echo "=== [GPU0 P1 DONE] ==="
