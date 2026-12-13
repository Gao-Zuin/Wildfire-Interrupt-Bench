"""External SOTA Multi-Agent Baselines for Wildfire-Interrupt-Bench (Pillar 1)
and Coopetition-Bench (Pillar 2):

1. LangGraph_Supervisor : Official `langgraph.graph.StateGraph` Centralized Supervisor
2. Shared_Blackboard    : Classic Global Shared-Memory Blackboard (MetaGPT / LbMAS paradigm)
3. DyLAN_Importance     : Dynamic LLM-Agent Network (Liu et al., COLM 2024) importance-ranked Top-K selection

All baselines run on the exact same frozen physics engines, Fog-of-War rules, base LLM,
temperature, and token/call accounting to guarantee de-confounded, reviewer-proof comparisons.
"""
