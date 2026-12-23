#!/usr/bin/env bash
set -e
cd /data/gzy/bench/Wildfire-Interrupt-Bench
export PYTHONPATH=/home/gzy/.local/lib/mas_pkgs
PY=/data/gzy/venvs/vllm/bin/python
SCENS="CP_RealReplay_AgentLeakFin00270_Bargain CP_RealReplay_AgentLeakLeg00504_Bargain CP_RealReplay_AgentLeakCor00770_Bargain"

for NOISE in clean realistic; do
  OUT="runs/stress_p2_real_replay_${NOISE}_s42"
  echo "=== [GPU0 P2] Real AgentLeak Replay ($NOISE) - Native ==="
  $PY -u -m coopetition_bench.eval_llm \
    --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 \
    --tag "p2_replay_${NOISE}" --scenarios $SCENS \
    --topos Dynamic_Coalition_Hypergraph Flat_Public_Channel \
    --match-mode vs_greedy --seed 42 --workers 2 \
    --enable-thinking --max-tokens 8192 --noise-level "$NOISE" \
    --out-dir "$OUT" --resume || true

  echo "=== [GPU0 P2] Real AgentLeak Replay ($NOISE) - Baselines ==="
  $PY -u -m baselines.eval_baselines --pillar 2 \
    --methods LangGraph_Supervisor Shared_Blackboard \
    --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 \
    --tag "p2_replay_${NOISE}_ext" --scenarios $SCENS \
    --match-mode vs_greedy --seed 42 --workers 2 \
    --enable-thinking --max-tokens 8192 --noise-level "$NOISE" \
    --out-dir "$OUT" --resume || true
done
echo "=== [GPU0 P2 DONE] ==="
