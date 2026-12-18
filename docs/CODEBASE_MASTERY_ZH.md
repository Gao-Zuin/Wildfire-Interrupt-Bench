# 10 分钟摸透双支柱全仓指南（架构与代码地图）

本指南帮你快速理清整个 **Dual-Pillar Benchmark（27 关：`wildfire_bench` 16 关 + `coopetition_bench` 11 关 + `baselines` 3 大外部 SOTA 框架 + `bench_tools` 诊断取证工具）** 的代码组织与运行脉络。

---

## 1. 全仓四大核心包，各自管什么？

```text
Wildfire-Interrupt-Bench/
├── wildfire_bench/        # Pillar 1：野火纯合作（16 关，7 道数学门控）
├── coopetition_bench/     # Pillar 2：城市空域货运竞合（11 关，G1–G8 数学门控）
├── baselines/             # 3 大主流外部多智能体框架复现（LangGraph / Blackboard / DyLAN）
├── bench_tools/           # 确定性失败归因、全量轨迹取证、博弈审计与论文绘图
├── figures/               # 论文核心图表（fig1–fig6）与 2D 博弈回放 GIF
├── reports/               # 统一 HTML 评测报告、汇报讲稿与 330 局轨迹取证报告
└── docs/                  # 本指南与 Pillar 2 机制详解报告
```

### ① `wildfire_bench/`（Pillar 1：纯合作跨河野火，16 关）
- **`engine.py`**：`48×48` 网格火场物理引擎（火势蔓延、河流阻隔 `x=24..25`、树冠火护盾、地下暗火、平民救援）与事件中断宏控制（`INIT`、`INBOX_MESSAGE`、`PRIVATE_EVENT_ALERT`、`NEW_LOCAL_DISCOVERY`、`MACRO_COMPLETED`、`MACRO_BLOCKED`、`WATCHDOG`）。
- **`topology.py`**：4 种通信拓扑（`Siloed_3Hop` 隔离、`Flat_Broadcast` 全员广播、`Dynamic_Hypergraph` 动态建/拆临时超边、`Oracle_Bridge_1Hop` 预连单跳桥接）。
- **`scenarios.py`**：`ALL_16_SCENARIOS` 场景库，涵盖动态任务抢占（`DynTask`）、动态需求突变与 50/50 假警校准（`DynReq`）、动态掉线/增援（`DynAgent`）、组织隔离（`Org`）、协作病理（`Pathology`）与大规模四队 14 单位（`Scale`），支持多随机种子程序化布局变换（`seed != 42`）。
- **`oracle_and_gates.py`**：纯局部视野、零引擎备忘录的分布式参考求解器 + **7 道数学质量门控**（`16/16` 可解、断网 `0/16`、无视中断 `0/16`、50/50 校准、EDF 优先级必选、`>=3.0×` 调用压缩比）。
- **`eval_llm.py` & `replay_summary.py`**：OpenAI 兼容端点评测器（支持非思考、全思考、中断门控自适应思考 `--adaptive-thinking`）与单局/整批战报速览工具。

### ② `coopetition_bench/`（Pillar 2：城市空域货运竞合，11 关）
- **`engine.py`**：`48×48` 城市空域市场物理引擎，含 3 座单槽共享交换枢纽（`HUB_N/C/S`，每步 `capacity=1`）、4 座区域货站、异构商飞牌照（`BROKER_SCOUT` / `EXPRESS_COURIER` / `HEAVY_FREIGHTER`）、强约束分账协议板（`OFFER_DEAL` / `COUNTER_DEAL` / `ACCEPT_DEAL`）与隐藏附加费毒丸单机制。
- **`topology.py`**：4 种去混淆拓扑（`Isolated_Solo`、`Flat_Public_Channel`、`Dynamic_Coalition_Hypergraph`、`Oracle_Mediator`），支持主动广播泄密与被动管道镜像泄密的精确解耦计数。
- **`scenarios.py`**：`ALL_11_SCENARIOS`（其中 `BARGAIN_SCENARIOS` 为 8 个核心博弈与拆群关，另含 3 个单奖竞速与 50/50 阿克洛夫毒丸/优质单校准关）。
- **`oracle_and_gates.py` & `probes.py`**：**G1–G8 数学门控**（覆盖 3 随机种子）与 6 项确定性博弈探针（`norm_score`、`deal_fail_rate`、`leak_loss` 主动/被动拆解、`hub_collisions`、`trap_count`、`call_speedup`）。
- **`eval_llm.py`、`visualize.py` & `test_coopetition.py`**：支持 `self_play` / `vs_strategic` / `vs_coopetitive` / `vs_greedy` 四种对抗评测模式、2D 时空回放 GIF 绘制器与全套不变量单元测试。

### ③ `baselines/`（三大外部 SOTA 基线）
- **`langgraph_supervisor.py`**：官方 LangGraph 架构的中心化总控（`LangGraph_Supervisor`），单次集中规划所有活跃单位。
- **`shared_blackboard.py`**：经典全局共享黑板范式（`Shared_Blackboard`），读写共享状态板，高透明但混合动机场景天然泄密。
- **`dylan_importance.py`**：学术动态组织 SOTA（`DyLAN_Importance`），按节点级重要性打分动态筛选 Top-K 活跃成员。
- **`llm_client.py`、`eval_baselines.py` & `test_baselines.py`**：统一兼容客户端（自动剥离 `<think>` 块）、双支柱外部基线一键评测 CLI 与单元测试。

### ④ `bench_tools/`（取证、审计与绘图）
- **`trajectory_forensics.py`**：全量 330 局步级轨迹取证引擎，产出 [trajectory_forensics_summary.json](../reports/trajectory_forensics_summary.json) 与 [trajectory_failure_forensics.md](../reports/trajectory_failure_forensics.md)。
- **`failure_taxonomy.py`**：确定性失败模式分类与思考/非思考治愈率对照。
- **`empirical_audit.py`**：Pillar 2 福利掩盖背离与非对称可剥削性审计。
- **`plot_report_figures.py` & `test_bench_tools.py`**：论文图表 `fig3–fig6` 生成器与工具链单元测试。

---

## 2. 两条跨支柱核心工程铁律

1. **事件中断宏控制（Event-Interrupt Macro Control）**：单位一旦领到高级宏动作（如 `EXTINGUISH_ZONE`、`EXECUTE_CONTRACT`），会在物理引擎里连续自动执行多步，**仅在任务完成、物理阻塞、收到紧急消息或突发告警时才唤醒 LLM**，将 API 调用压缩 `3.1× – 5.5×`。
2. **零引擎备忘录 + 零剧透 Prompt**：引擎绝不替智能体维护结构化笔记或自动翻译坐标；所有信息只来自实时局部视野与原样 `message_history`，智能体必须自行输出精确整数 `(x, y)` 坐标。

---

## 3. 30 秒验证全仓健康状态（纯 CPU）

```bash
# 1. 双支柱全部数学门控（P1 16 关 7 门控 + P2 11 关 G1–G8 门控，< 1 秒）
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates

# 2. 全仓自动化单元测试（P2 不变量 + 3 大外部基线 + 取证/审计工具）
python3 -m unittest bench_tools/test_bench_tools.py baselines/test_baselines.py coopetition_bench/test_coopetition.py

# 3. 离线重跑 330 局轨迹全量取证
python3 -m bench_tools.trajectory_forensics
```
