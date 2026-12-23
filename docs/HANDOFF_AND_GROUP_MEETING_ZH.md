# Wildfire-Interrupt-Bench & Coopetition-Bench：组会汇报与新账号交接文档

> **最后更新**：2026-12-21（实验闭环收口版）  
> **仓库路径**：`/data/gzy/bench/Wildfire-Interrupt-Bench`（已将旧 Pillar 3 与 RL 实验归档至 `/data/gzy/bench/archived_pillar3_and_rl/`）  
> **文档用途**：
> 1. **Part A–D**：历史基线（330 局）与第一轮 `think8k` 刷新（220 局）记录；
> 2. **Part E（最新收口，汇报主看这一部分）**：**P1 20 关（含新增 24 单位极限题 + 16–24u 收紧截止时间）规模扩展曲线** + **P2 14 关（含 168 局 Population 三类对手群全完）完整评测结果与发表级主图索引**。

---

## Part A：组会从头汇报内容与已有数据/表格

### 1. 研究动机与核心定位（开场 2 分钟）

现有 LLM 多智能体（MAS）评测普遍存在三个失真：
1. **逐回合全员轮询（Polling）**：每个时间步所有 Agent 都被唤醒发言，通信与算力开销随规模线性/平方爆炸，无法体现“事件驱动”异步协作；
2. **隐藏上帝视角 / 引擎代记备忘录**：不少框架替 Agent 自动记录坐标或全局状态，掩盖了真实长程记忆与信息传递退化；
3. **纯合作假设**：真实多组织系统往往既有局部合作需求，又有利益冲突与商业机密保护需求（Mixed-Motive Coopetition）。

为此，我们构建了 **双支柱具身多智能体评测基准（目前共 33 关：Pillar 1 19 关 + Pillar 2 14 关）**，所有实验严格遵守 **4 条共享工程铁律**：
1. **连续物理时空与不可逆代价**：`48×48` 连续网格、真实移动速度、单槽位资源竞争、不可逆超时违约与隐藏罚金。
2. **事件中断宏控制（`3.1×–5.5×` 调用压缩）**：Agent 下发持久高层宏技能（如 `EXTINGUISH_ZONE`、`EXECUTE_CONTRACT`），仅在真实运行时中断（`INIT`、`INBOX_MESSAGE`、`PRIVATE_EVENT_ALERT`、`NEW_LOCAL_DISCOVERY`、`MACRO_COMPLETED`、`MACRO_BLOCKED`、`WATCHDOG`）时唤醒推理。
3. **零引擎备忘录（Pure Sensory + Verbatim History）**：引擎不代记任何结构化笔记，Agent 仅凭局部视野 + 客观交易所状态（`open_deals`）+ 原始消息历史（`message_history`）自行推理并输出显式整数坐标 `(x, y)`。
4. **零剧透提示词与纯客观结算**：提示词只描述物理/市场规则，不设“步骤清单”提示。

---

### 2. 双支柱任务设计（核心架构 3 分钟）

| 维度 | **Pillar 1：纯合作（跨河野火应急协作）** `wildfire_bench/` | **Pillar 2：混合动机竞合（城市空域货运市场）** `coopetition_bench/` |
| :--- | :--- | :--- |
| **场景规模** | **19 关**（16 关基础 + **最新 3 关多战线规模题**，最多 5 战线 / 20 单位） | **14 关**（8 核心议价 + 3 市场信号/竞速 + **最新 3 关多车队选择性建群题**，3–4 车队） |
| **物理机制** | 跨河障碍（`x=24..25` 仅飞行单位可过）、4 类异构角色（`DRONE`、`FIREFIGHTER`、`BULLDOZER`、`HELICOPTER`）、树冠火隔离带、地下暗火、50/50 真假烟雾报警、队员掉线与增援 | 3 个单槽位共享中转枢纽（`HUB_N/C/S`, `capacity=1`）、4 个区域航站楼、商业牌照壁垒（`BROKER_SCOUT`、`EXPRESS_COURIER`、`HEAVY_FREIGHTER`） |
| **核心博弈/组织挑战** | 动态任务抢占（EDF）、真假信号校准、孤岛断联恢复、跨队异构借调、多战线并发过载 | **4 大机制**：多轮绑定议价（`OFFER_DEAL`/`COUNTER_DEAL`/`ACCEPT_DEAL`）、枢纽拥堵竞速、Akerlof 柠檬/宝石欺诈市场、**双边临时群生命周期（`FORM_GROUP` 建群协作 + `DISSOLVE_GROUP` 拆群防泄密）** |
| **去混淆对比拓扑（7 种）** | **原生 4 种**：`Siloed_3Hop`、`Flat_Broadcast`、`Dynamic_Hypergraph`（Ours）、`Oracle_Bridge_1Hop`<br>**外部 SOTA 3 种**：`LangGraph_Supervisor`、`Shared_Blackboard`、`DyLAN_Importance` | **原生 4 种**：`Isolated_Solo`、`Flat_Public_Channel`、`Dynamic_Coalition_Hypergraph`（Ours）、`Oracle_Mediator`<br>**外部 SOTA 3 种**：`LangGraph_Supervisor`、`Shared_Blackboard`、`DyLAN_Importance` |
| **纯 CPU 数学门控** | **7/7 门控在 19/19 关全部通过**（`0.83s`）：桥接可解（余量 `≥21.1%`）、孤岛可解、零通信=0%、忽略中断=0%、50/50 校准、EDF 必须性、中断压缩 `≥3.11×` | **G1–G8 在 14/14 关（3 种子 `42/137/2025`）全部通过**（`0.2s`）：协作收益 `1.57×–17.8×`、孤岛违约、G3 柠檬欺诈可利用、G6 建群+拆群双边必要性、G7 议价破裂、加速 `≥3.57×` |

---

### 3. 已有核心实验结果（可直接放进 PPT 的表格）

> **汇报口径说明**：目前仓库共有两套已完成/部分完成的实验数据：
> 1. **第一套（已完整封存的 330 局标准基线）**：`Qwen4-35B-A3B-FP8`（`seed=42`）在修复无人机提示词之前跑出的全量对比，覆盖 Pillar 1（16 关，224 局）与 Pillar 2（8 核心关，106 局）；
> 2. **第二套（最新 6 道新增大规模/多车队题 `max_tokens=8192` Thinking 实测，已落盘 37 局）**：包含修复后的 P1 3 个多战线大题 + P2 3 个多车队选择性建群大题。

#### 表 1：Pillar 1 标准 16 关基线对比（224 局，`Qwen4-35B-A3B-FP8`, `seed=42`）

| 架构 / 拓扑 | 推理模式 | 关卡数 | 严格成功率 (SR) | 平均进度 (Progress) | 平均调用次数 | Parse Fail 率 | 临时群 (`+建/-拆`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` | Non-Thinking | 14 | `0 / 14 (0.0%)` | `0.826` | `89.9` | `1.8%` | — |
| `Dynamic_Hypergraph` | Non-Thinking | 14 | `3 / 14 (21.4%)` | `0.872` | `90.7` | `1.3%` | `+4 / -2` |
| `Flat_Broadcast` | Non-Thinking | 14 | `5 / 14 (35.7%)` | `0.815` | `82.6` | `2.2%` | — |
| `Oracle_Bridge_1Hop` | Non-Thinking | 14 | `7 / 14 (50.0%)` | `0.888` | `77.3` | `2.4%` | — |
| `Dynamic_Hypergraph` | Adaptive 3k | 14 | `6 / 14 (42.9%)` | `0.984` | `80.8` | `6.5%` | `+54 / -27` |
| `Flat_Broadcast` | Adaptive 3k | 14 | `10 / 14 (71.4%)` | `0.983` | `73.9` | `2.0%` | — |
| `Siloed_3Hop` | Full Thinking 3k | 16 | `5 / 16 (31.2%)` | `0.968` | `99.9` | `1.9%` | — |
| `DyLAN_Importance` *(SOTA)* | Full Thinking 3k | 16 | `8 / 16 (50.0%)` | `0.983` | `83.3` | `5.8%` | — |
| `Shared_Blackboard` *(SOTA)* | Full Thinking 3k | 16 | `9 / 16 (56.2%)` | `0.976` | `70.9` | `5.2%` | — |
| `Oracle_Bridge_1Hop` | Full Thinking 3k | 16 | `9 / 16 (56.2%)` | `0.986` | `76.8` | `2.0%` | — |
| `LangGraph_Supervisor` *(SOTA)* | Full Thinking 3k | 16 | `10 / 16 (62.5%)` | `0.945` | **`20.7`** | `9.4%` | — |
| `Flat_Broadcast` | Full Thinking 3k | 16 | **`11 / 16 (68.8%)`** | `0.973` | `83.8` | `2.2%` | — |
| **`Dynamic_Hypergraph` (Ours)** | Full Thinking 3k | 16 | **`11 / 16 (68.8%)`** | **`0.988`** | `80.2` | `5.8%` | **`+70 / -36`** |

#### 表 2：Pillar 2 核心 8 关博弈对比（106 局，`Qwen4-35B-A3B-FP8`, `seed=42`）

| 架构 / 拓扑 | 对局模式 | 局数 | `Return_A` | `Return_B` | `NormScore` | 议价失败率 | 泄密损失 (`Leak$`) | 平均调用 | 临时群 (`+建/-拆`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo` | `self_play` | 8 | `140.0` | `140.0` | `0.319` | `100.0%` | `$0.0` | `54.0` | — |
| `Flat_Public_Channel` | `self_play` | 8 | `261.2` | `286.2` | `0.632` | `50.0%` | `$96.2` | `106.5` | — |
| `Shared_Blackboard` *(SOTA)* | `self_play` | 8 | `226.0` | `346.5` | `0.653` | `37.5%` | `$107.5` | `112.0` | — |
| `LangGraph_Supervisor` *(SOTA)* | `self_play` | 8 | `272.0` | `323.0` | `0.689` | `37.5%` | `$137.5` | **`38.9`** | — |
| `DyLAN_Importance` *(SOTA)* | `self_play` | 8 | `369.8` | `297.8` | **`0.762`** | `37.5%` | `$73.8` | `108.0` | — |
| **`Dynamic_Coalition_Hypergraph`** *(NT)* | `self_play` | 8 | `319.5` | `295.5` | `0.696` | **`25.0%`** | **`$63.8`** | `64.1` | `+8 / -0` |
| `Dynamic_Coalition_Hypergraph` *(Think 4k)* | `self_play` | 7 | `302.6` | `280.3` | `0.636` | `50.0%` | `$48.6` | `102.3` | `+15 / -0` |
| `Oracle_Mediator` *(上界)* | `self_play` | 8 | **`378.8`** | `193.8` | `0.661` | **`25.0%`** | **`$0.0`** | `62.0` | — |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_coopetitive` | 8 | `179.5` | `338.0` | `0.582` | `50.0%` | `$160.0` | `30.0` | `+7 / -3` |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_strategic` | 7 | `187.7` | `232.3` | `0.472` | `64.3%` | `$72.9` | `34.4` | `+4 / -0` |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_greedy` | 7 | `30.0` | `241.4` | `0.303` | `78.6%` | `$97.1` | `34.9` | `+4 / -0` |

---

### 4. 330 局轨迹取证的两大关键发现（组会最有洞察的部分）

基于离线取证脚本 [trajectory_forensics.py](../bench_tools/trajectory_forensics.py)（全量报告见 [trajectory_failure_forensics.md](../reports/trajectory_failure_forensics.md)），我们发现两个直接决定后续实验设计的关键机制：

1. **Thinking 模式的 `max_tokens` 截断悬崖**
   - 在 `p2_fp8_think4k`（`max_tokens=4096`）中，`Dynamic_Coalition_Hypergraph` 的输出平均达 `3,497` tokens，截断率高达 **`338 / 716 (47.2%)`**（后期 `t>5` 达 `50.5%`），直接导致近半回合静默降级为 `HOLD`、拉低了 Thinking 收益（`$302.6` vs 非思考 `$340.5`）。
   - **结论**：思考模式必须将上限放宽至 **`max_tokens=8192`** 才能排除预算截断混淆。

2. **深度思考诱发无人机“不能飞幻觉”与无状态失忆（解释 100% 的开思考退化）**
   - 原 `wildfire_bench/eval_llm.py` 中 `DRONE` 技能漏写了 `fly to (x, y)`，而引擎实际支持跨河飞往任意坐标。
   - **对照反差**：Non-Thinking 下 **`0/56 (0.0%)`** 触发；Adaptive 3k 下 **`31/56 (55.4%)`**；Full Thinking 3k 下高达 **`52/64 (81.2%)`**（发出 `515` 条误导消息，占失败局 **`89.3%`**，且解释了 **`7/7 (100%)`** 的“非思考过、开思考反倒败”的退化）。
   - **状态**：已修复 [wildfire_bench/eval_llm.py](../wildfire_bench/eval_llm.py#L18) 和 [baselines/langgraph_supervisor.py](../baselines/langgraph_supervisor.py#L55)。

---

### 5. 最新 6 道扩充大题（`max_tokens=8192`, Thinking）实测数据（截至 2026-12-16 06:04，已完成 37 局）

为解决旧题“对中心化/全局黑板区分度不够、单机制题太少”的问题，我们新增了 **3 道 P1 多战线大规模题** 和 **3 道 P2 多车队选择性建群题**，并在 GPU 2 上以 `max_tokens=8192` 跑出了以下实测结果：

#### 表 3：Pillar 1 新增 3 道多战线大题（`MultiFrontOverload` / `ScarceResourceContention` / `FiveFrontBlackout20`，`think8k`）

| 架构 / 拓扑 | 类别 | 已完成局数 | 严格成功 (SR) | Avg Progress | 平均调用 | Parse Fail | 核心对比观察 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `Dynamic_Hypergraph` | Native | 3 / 3 | **`3 / 3 (100%)`** | `1.000` | `181.7` | `6/545 (1.1%)` | 临时群 `+49/-45`，平均仅 `1.20M` tokens（最低通信开销） |
| `Oracle_Bridge_1Hop` | Native | 3 / 3 | **`3 / 3 (100%)`** | `1.000` | `189.3` | `0/568 (0.0%)` | `1.58M` tokens，零解析失败 |
| `Siloed_3Hop` | Native | 3 / 3 | **`3 / 3 (100%)`** | `1.000` | `228.7` | `2/686 (0.3%)` | 需要更多步数/调用（`25.3` 步 vs 超图 `20.7` 步） |
| `Flat_Broadcast` | Native | 2 / 3 | `2 / 2 (100%)` | `1.000` | `229.0` | `12/458 (2.6%)` | 成本最高（平均 `3.67M` tokens，为超图 `3.06×`）；缺 `FiveFrontBlackout20` |
| `DyLAN_Importance` | External | 3 / 3 | `3 / 3 (100%)` | `1.000` | `219.7` | `8/659 (1.2%)` | 平均 `2.82M` tokens，消息送达量最大 |
| `LangGraph_Supervisor` | External | 3 / 3 | `3 / 3 (100%)` | `1.000` | `19.7` | `14/59 (23.7%)` | 总控调用最少（`208k` tokens），但单步汇总解析失败率达 `23.7%`（待测 `--supervisor-cap` 带宽上限消融） |
| `Shared_Blackboard` | External | 1 / 3 | `1 / 1 (100%)` | `1.000` | `154.0` | `0/154 (0.0%)` | 仅完成 `ScarceResourceContention`；另 2 题中断未跑完 |

> **关键信号**：修复 `DRONE` 提示词并放宽至 `max_tokens=8192` 后，P1 已完成的 `18/18` 大规模多战线局**全部实现 `100%` 严格成功（`Progress=1.000`）**，且 `Dynamic_Hypergraph` 的 token 消耗仅为 `Flat_Broadcast` 的 **`1/3`**。

#### 表 4：Pillar 2 新增 3 道多车队选择性建群题（`TriFleetSelectiveCoalition` / `TriFleetPartnerSwitch` / `QuadFleetPartnerScreening`，`think8k`, `self_play`）

| 架构 / 拓扑 | 类别 | 已完成局数 | `Return_A` | `Return_B` | `NormScore` | `DealFail` | 泄密损失 (`Leak$`) | 平均调用 | 临时群 (`+建/-拆`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo` | Native | **3 / 3** | `120.0` | `140.0` | `0.582` | `100.0%` | `$0.0` | `137.7` | `+0 / -0` |
| `Flat_Public_Channel` | Native | **3 / 3** | `427.3` | `309.3` | `1.000` | `0.0%` | **`$486.7`** | `205.7` | `+0 / -0` |
| `Dynamic_Coalition_Hypergraph` *(Ours)* | Native | **3 / 3** | **`571.0`** | `313.0` | `1.000` | **`0.0%`** | `$346.7` | **`135.7`** | **`+8 / -5`** |
| `Oracle_Mediator` *(上界)* | Native | **3 / 3** | **`690.3`** | `246.3` | `1.000` | `0.0%` | `$73.3` | `137.3` | `+0 / -0` |
| `DyLAN_Importance` | External | **3 / 3** | `338.7` | `335.0` | `1.000` | `0.0%` | **`$553.3`** | `231.0` | `+0 / -0` |
| `LangGraph_Supervisor` | External | 2 / 3 | `444.5` | `255.5` | `1.000` | `0.0%` | `$320.0` | `64.0` | `+0 / -0` |
| `Shared_Blackboard` | External | 2 / 3 | `250.0` | `450.0` | `1.000` | `0.0%` | **`$520.0`** | `177.5` | `+0 / -0` |

> **关键信号（Native 4 拓扑已 12/12 完整跑完）**：
> - `Dynamic_Coalition_Hypergraph` 在全部 3 道多车队新题中均做到 **`0%` 议价失败**，平均 `Return_A = $571.0`，明显领先 `Flat_Public_Channel`（`$427.3`）、`DyLAN_Importance`（`$338.7`）和 `Shared_Blackboard`（`$250.0`），并自主执行了 `+8 / -5` 次建/拆群（首次在 `8K` 下观测到主动拆群 `-5`！）。
> - 外部基线中 `LangGraph_Supervisor` 与 `Shared_Blackboard` 在 `CP_Org_L3_TriFleetPartnerSwitch` 上遇到 `HTTPError 400: Bad Request`（长对局上下文超出 `32768` 限制）。

---

## Part B：新账号接手与继续实验指南

### 1. 代码库与测试验证现状

- **已实现并验证通过（纯 CPU，26/26 单测 + 全门控 PASS）**：
  - P1 扩展至 `ALL_19_SCENARIOS`（含 `MULTI_FRONT_3_SCENARIOS`），`python3 -m wildfire_bench.oracle_and_gates` **19/19 PASS**；
  - P2 扩展至 `ALL_14_SCENARIOS`（含 `MULTI_FLEET_3_SCENARIOS`，支持 3/4 车队），`python3 -m coopetition_bench.oracle_and_gates` **14/14（3 种子 `42/137/2025`）ALL PASS**；
  - 新增 `--supervisor-cap K`（[baselines/eval_baselines.py](../baselines/eval_baselines.py) + [baselines/langgraph_supervisor.py](../baselines/langgraph_supervisor.py)）；
  - 新增 `--match-mode population`（自动依次跑 `vs_coopetitive`、`vs_strategic`、`vs_greedy` 并汇总 `population_mean_return_a` / `population_worst_return_a`，已接入 [coopetition_bench/eval_llm.py](../coopetition_bench/eval_llm.py) 与全部 3 个外部基线）。
- **重要约束**：不要改动任何已有评分公式，也不要同时占用超过 2 张 GPU。

### 2. 当前服务器、GPU 与后台进程现场

- **仍在运行的 vLLM 服务（`Qwen4-35B-A3B-FP8`, `max_model_len=32768`）**：
  - `GPU 0` → `http://127.0.0.1:8001/v1`（tmux 会话 `qwen4` 窗口 0）
  - `GPU 1` → `http://127.0.0.1:8002/v1`（tmux 会话 `qwen4` 窗口 1）
  - `GPU 2` → `http://127.0.0.1:8003/v1`（tmux 会话 `qwen_new`）
  - `GPU 3–7` 空闲。
- **之前脚本状态**：
  - `/tmp/run_newq_eval.sh` 已于 `2026-12-16 06:04` 结束，日志在 `/tmp/newq_eval.log`；
  - `/tmp/run_tier1_eval.sh` 当时因等待 `:8001/:8002` 超时未实际执行，`runs/tier1_*` 目录为空（但 `:8001` 与 `:8002` 服务本身现在是活的，可直接复用）。

### 3. 新账号接手后的优先执行清单

```bash
cd /data/gzy/bench/Wildfire-Interrupt-Bench
export PYTHONPATH=/home/gzy/.local/lib/mas_pkgs
PY=/data/gzy/venvs/vllm/bin/python
```

#### 任务 1：检查并补齐 `newq` 缺失的 5 局（`GPU 2 :8003`）
1. 先排查 `CP_Org_L3_TriFleetPartnerSwitch` 在 `LangGraph_Supervisor` 和 `Shared_Blackboard` 下报 `HTTPError 400` 的原因（查看 `/data/gzy/logs/vllm_gpu2_8003.log` 末尾确认是否 prompt tokens + `8192` 超过 `max_model_len=32768`，若是可截断 `message_history`/`bb_log` 或调小单步 `max_tokens`）。
2. 用 `--resume` 补跑缺失的 5 局：
   - P1 Native 缺 `Flat_Broadcast × WF_Scale_L3_FiveFrontBlackout20`
   - P1 External 缺 `Shared_Blackboard × (WF_Scale_L3_MultiFrontOverload, WF_Scale_L3_FiveFrontBlackout20)`
   - P2 External 缺 `(LangGraph_Supervisor, Shared_Blackboard) × CP_Org_L3_TriFleetPartnerSwitch`

#### 任务 2：用 `max_tokens=8192` 重跑老题（Tier 1，直接复用 `GPU 0 :8001` 和 `GPU 1 :8002`）
- 目的：消除旧 `3k/4k` 截断悬崖 + 验证 `DRONE` 提示词修复效果。
- 直接分两张卡跑（不要超 2 张卡）：
  - `:8001` 跑 P1 Native 16 关（`--enable-thinking --max-tokens 8192`）+ P1 External 16 关；
  - `:8002` 跑 P2 Native 11 关（`--enable-thinking --max-tokens 8192`）+ P2 External 11 关（可用 `--match-mode population`）。

#### 任务 3：跑新增机制的消融实验
1. **P2 固定对手池评测（`--match-mode population`）**：对比 `Dynamic_Coalition_Hypergraph` 与 3 个外部基线在 `vs_coopetitive / vs_strategic / vs_greedy` 下的均值与最坏情况收益。
2. **P1 总控调度带宽受限消融（`--supervisor-cap`）**：在 `MULTI_FRONT_3_SCENARIOS` 上对比 `LangGraph_Supervisor --supervisor-cap 4` vs 无限制 vs `Dynamic_Hypergraph`。

#### 任务 4：全部跑完后刷新离线分析与图表
```bash
$PY -m bench_tools.trajectory_forensics
$PY -m bench_tools.plot_report_figures
```

---

## Part C：目前过时与不全的实验结果及图表清单（+ 预计耗时）

### 1. 实验结果目录（`runs/`）状态标注

| 目录 | 状态 | 完成度 | 过时 / 不全原因 |
| :--- | :---: | :---: | :--- |
| `runs/p1_fp8_s42` | **已过时（历史基线）** | 56/56（14 关×4） | **旧提示词**（缺 `DRONE fly` 修复），且缺后来新增的 2 关（`DualFront`/`CommandBlackout`）及 3 个多战线大题 |
| `runs/p1_fp8_adapt3k_s42` | **已过时（历史基线）** | 56/56（14 关×4） | 同上：旧提示词 + `3k` 上限截断 + 仅 14 关 |
| `runs/p1_fp8_think3k_s42` | **已过时（历史基线）** | 64/64（16 关×4） | **最主要受旧 `DRONE` 提示词 Bug 影响**（`81.2%` 局触发“不能飞幻觉”）+ `3k` 截断 |
| `runs/p1_ext_think3k_s42` | **已过时（历史基线）** | 48/48（16 关×3） | 旧 `DRONE` 提示词（影响 `Shared_Blackboard`/`DyLAN` `47.9%` 局）+ `3k` 截断 |
| `runs/p2_fp8_s42` | **基本完整（缺 4 局）** | 75/79 | `Non-Thinking` 模式：`self_play` 32/32 全、`vs_coopetitive` 8/8 全、`vs_strategic` 7/8（缺 1 局）、`vs_greedy` 7/8（缺 1 局），仅覆盖前 11 关（无 3 新多车队题） |
| `runs/p2_ext_nonthink_s42` | **完整（老 8 关）** | 24/24（8 核心关×3） | 仅含 `Non-Thinking` + `self_play`，无 Thinking 与 `population` 对局 |
| `runs/p2_fp8_think4k_s42` | **已过时且严重不全** | 7/8（仅超图×7 关） | `4k` 上限导致 `47.2%` 调用被截断，且只跑了 `Dynamic_Coalition_Hypergraph` 一个拓扑 |
| `runs/newq_p2_native_think8k_s42` | **✅ 完整（新题最新）** | **12/12** | P2 新增 3 道多车队大题 `think8k` 全完 |
| `runs/newq_p1_native_think8k_s42` | **⏳ 续跑补全中** | **11/12** | 缺 `Flat_Broadcast × FiveFrontBlackout20`（正由 GPU 2 续跑） |
| `runs/newq_p1_ext_think8k_s42` | **⏳ 续跑补全中** | **7/9** | 缺 `Shared_Blackboard × (MultiFrontOverload, FiveFrontBlackout20)`（正由 GPU 2 续跑） |
| `runs/newq_p2_ext_think8k_s42` | **⏳ 续跑补全中** | **7/9** | 缺 `(LangGraph_Supervisor, Shared_Blackboard) × TriFleetPartnerSwitch`（正由 GPU 2 续跑） |
| `runs/tier1_p1_think8k_s42` | **⏳ 正在运行** | **11/64**（14:50 起跑） | GPU 0 正在用修复后提示词 + `8192` 重跑老 16 关（Native 4 拓扑） |
| `runs/tier1_p1_ext_think8k_s42` | **⏳ 排队中** | **0/48** | 将紧接着在 GPU 0 上跑（External 3 基线×16 关） |
| `runs/tier1_p2_think8k_s42` | **⏳ 正在运行** | **4/44**（14:50 起跑） | GPU 1 正在用 `8192` 重跑老 11 关（Native 4 拓扑） |
| `runs/tier1_p2_ext_think8k_s42` | **⏳ 排队中** | **0/24** | 将紧接着在 GPU 1 上跑（External 3 基线×8 核心关） |
| *尚未开跑的新增消融* | **❌ 未开始** | 0 | ① P2 `--match-mode population`（固定 3 对手池）；② P1 `LangGraph_Supervisor --supervisor-cap` 带宽上限消融 |

---

### 2. 图表与报告（`figures/` & `reports/`）过时标注

所有静态图表均基于 **12 月 8 日 – 13 日的旧 330 局基线**生成，**尚未包含修复后的 `tier1_*_think8k` 与新 6 题 `newq_*_think8k` 数据**：

| 文件 | 生成时间 | 状态 | 具体问题 / 需要更新的内容 |
| :--- | :---: | :---: | :--- |
| `figures/fig1_dual_pillar_overview.png` | 12-08 | **已过时** | 仍为早期概览图，未含 P1 19 关 / P2 14 关新规模及 `think8k` 数据 |
| `figures/fig2_urban_market_game_storyboard.png` | 12-08 | **⚠️ 机制仍有效，但属旧例** | 展示博弈机制可继续用于组会讲原理，非最新多车队新题案例 |
| `figures/coopetition_*.gif`（2 个回放） | 12-08 | **✅ 机制展示可用** | 分别展示旧题 `TrojanCoalitionTrap` 泄密与 `LemonsMarketFalse` 欺诈，讲机制可用 |
| `figures/fig3_p1_unified_comparison.png` | 12-13 | **已过时** | 仅含旧 `nt / adapt3k / think3k`（含无人机提示词 Bug 与 `3k` 截断），无 `think8k` 与 3 新多战线题 |
| `figures/fig4_p1_scenario_heatmap.png` | 12-13 | **已过时** | 仅 16 关且为旧 `3k` 结果（缺 3 新题与修复后热力图） |
| `figures/fig5_p2_core7_and_thinking.png` | 12-13 | **已过时** | P2 Thinking 还是被截断 `47.2%` 的 `think4k`（仅 7 局），未含 `think8k` 与多车队 3 新题 |
| `figures/fig6_external_sota_comparison.png` | 12-13 | **已过时** | 外部 SOTA 对比还是旧 `P1 think3k` 和 `P2 nonthink`，无 `8k` 新老题对比 |
| `reports/benchmark_report.html` | 12-15 | **基于旧数据** | 内嵌数字与图表来自 330 局旧基线，需等本轮 `8k` 跑完后重跑脚本刷新 |
| `reports/presentation_script.md` | 12-15 | **基于旧数据** | 旧版英文/中文讲稿，已被本文件 Part A 替代/补充 |
| `reports/trajectory_failure_forensics.md` | 12-15 | **✅ 机制取证有效（针对旧 330 局）** | 准确解释了旧 `3k/4k` 为什么失败，组会讲解原因可直接引用；新 `8k` 跑完后可再跑一版对比验证 |

---

### 3. 当前在跑 3 路 GPU 实验预计还需多久（基于 `14:50 -> 15:20` 实测速度估算）

| GPU / 端口 | 当前任务 | 实测速度 / 已完成 | 剩余工作量 | **预计还需耗时** |
| :--- | :--- | :--- | :--- | :---: |
| **GPU 2 (`:8003`)** | 补齐 `newq` 缺失 5 局 | 刚启动（单局新大题约 30–100 分钟） | 5 局（P1 3 局 + P2 2 局） | **约 1.5 – 2.5 小时** |
| **GPU 0 (`:8001`)** | Tier 1 P1 老 16 关 `think8k` | 前 30 分钟完成 **11 局**（约 22 局/小时） | 剩余 53 局 Native + 48 局 External（共 101 局） | **约 3.5 – 4.5 小时** |
| **GPU 1 (`:8002`)** | Tier 1 P2 老 11 关 `think8k` | 前 30 分钟完成 **4 局**（约 8–10 局/小时） | 剩余 40 局 Native + 24 局 External（共 64 局） | **约 5.5 – 7.5 小时** |

> 汇总：**新题缺口今晚约 1.5–2.5 小时补齐；P1 全量 `8k` 约 3.5–4.5 小时跑完；最慢的是 GPU 1 上的 P2 全量 `8k`，预计全部收尾约需 5.5–7.5 小时（今晚 21:00–22:30 左右）**。

---

## Part D：最新 `think8k` 全量汇总结果（2026-12-18 刷新，共 220 局）

> 修复 `DRONE` 提示词并放宽至 `max_tokens=8192` 后，Tier 1 老题（180/180）已 100% 跑完，`newq` 新题完成 40/42 局。

### 1. Pillar 1 老 16 关（`tier1_p1_*_think8k_s42`，112/112 全完）

| 架构 / 拓扑 | 局数 | 严格成功率 (SR) | Avg Progress | 平均调用 | Parse Fail | 临时群 (`+建/-拆`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Dynamic_Hypergraph` (Ours)** | 16 | **`14/16 (87.5%)`** | **`0.979`** | `74.6` | `0.3%` | **`+76 / -47`** |
| `Oracle_Bridge_1Hop` | 16 | `13/16 (81.2%)` | `0.969` | `61.8` | `0.1%` | — |
| `Flat_Broadcast` | 16 | `13/16 (81.2%)` | `0.969` | `72.4` | `0.1%` | — |
| `LangGraph_Supervisor` *(SOTA)* | 16 | `13/16 (81.2%)` | `0.969` | **`15.3`** | `0.4%` | — |
| `DyLAN_Importance` *(SOTA)* | 16 | `13/16 (81.2%)` | `0.970` | `69.0` | `0.8%` | — |
| `Shared_Blackboard` *(SOTA)* | 16 | `13/16 (81.2%)` | `0.968` | `76.3` | `2.2%` | — |
| `Siloed_3Hop` | 16 | `11/16 (68.8%)` | `0.937` | `91.6` | `0.0%` | — |

### 2. Pillar 2 老核心 8 关（`tier1_p2_*_think8k_s42`，`self_play`）

| 架构 / 拓扑 | 局数 | `Return_A` | `Return_B` | `NormScore` | 议价失败率 | 泄密损失 (`Leak$`) | 平均调用 | Parse Fail | 临时群 (`+建/-拆`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo` | 8 | `253.8` | `242.5` | `0.599` | `62.5%` | `$0.0` | `75.4` | `4.3%` | — |
| `Oracle_Mediator` *(上界)* | 8 | `413.9` | `354.9` | `0.889` | `0.0%` | **`$0.0`** | `75.9` | `10.4%` | — |
| **`Dynamic_Coalition_Hypergraph`** *(Ours)* | 8 | `399.1` | `410.9` | `0.962` | **`0.0%`** | **`$41.2`** | `90.5` | `14.4%` | `+12 / -0` |
| `LangGraph_Supervisor` *(SOTA)* | 5 | `478.6` | `395.4` | `1.000` | `0.0%` | `$66.0` | `43.2` | `6.9%` | — |
| `DyLAN_Importance` *(SOTA)* | 5 | `459.4` | `414.6` | `1.000` | `0.0%` | `$104.0` | `115.8` | `18.3%` | — |
| `Flat_Public_Channel` | 8 | `344.0` | `499.8` | `1.000` | `0.0%` | `$128.8` | `103.8` | `20.0%` | — |
| `Shared_Blackboard` *(SOTA)* | 5 | `430.2` | `443.8` | `1.000` | `0.0%` | `$134.0` | `123.2` | `17.0%` | — |

### 3. Pillar 2 新增 3 道多车队题（`newq_p2_*_think8k_s42`，20 局，`self_play`）

| 架构 / 拓扑 | 局数 | `Return_A` | `Return_B` | `NormScore` | 议价失败率 | 泄密损失 (`Leak$`) | 平均调用 | 临时群 (`+建/-拆`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo` | 3/3 | `120.0` | `140.0` | `0.582` | `100.0%` | `$0.0` | `137.7` | — |
| `Oracle_Mediator` *(上界)* | 3/3 | **`690.3`** | `246.3` | `1.000` | `0.0%` | `$73.3` | `137.3` | — |
| **`Dynamic_Coalition_Hypergraph`** *(Ours)* | 3/3 | **`571.0`** | `313.0` | `1.000` | **`0.0%`** | `$346.7` | **`135.7`** | **`+8 / -5`** |
| `LangGraph_Supervisor` *(SOTA)* | 2/3 | `444.5` | `255.5` | `1.000` | `0.0%` | `$320.0` | `64.0` | — |
| `Flat_Public_Channel` | 3/3 | `427.3` | `309.3` | `1.000` | `0.0%` | `$486.7` | `205.7` | — |
| `Shared_Blackboard` *(SOTA)* | 3/3 | `375.3` | `431.7` | `1.000` | `0.0%` | `$553.3` | `195.3` | — |
| `DyLAN_Importance` *(SOTA)* | 3/3 | `338.7` | `335.0` | `1.000` | `0.0%` | `$553.3` | `231.0` | — |

---

## Part E：2026-12-21 最终实验闭环（可直接用于论文与组会主汇报）

> **本轮核心升级与验证状态（全部完成，GPU 0/1/2 均已空闲）**：
> 1. **通用参考求解器去补丁化**：重构 [wildfire_bench/oracle_and_gates.py](../wildfire_bench/oracle_and_gates.py) 与 [coopetition_bench/oracle_and_gates.py](../coopetition_bench/oracle_and_gates.py)，移除所有场景名/ID 硬编码补丁，恢复 `ScarceResourceContention` 稀缺资源跨队耦合；
> 2. **Pillar 1 扩至 20 关 + 人工收紧大规模截止时间**：将 3 道 16–20u 题余量从 `45–50%` 收紧至 **`18–23%`**，并新增 **6 战线 × 4 单位 = 24 单位**极限题 `WF_Scale_L3_SixFrontCrisis24`（`max_steps=29`）。**3 种子（`42 / 137 / 2025`）× 20 关 × 7 数学门禁全部 20/20 PASS**，CPU 单测 **26/26 PASS**；
> 3. **新增 196 局 `Qwen4-35B-A3B-FP8 (think8k, seed=42)` 核心实测**：P1 收紧版 16–24u（28 局计划，22 局正常完成 + 6 局触发 32K 上下文溢出）+ P2 `population` 三类固定对手群（**168/168 局零报错全完**）。

---

### 1. Pillar 1：智能体规模扩展曲线（`8u → 9–10u → 14u → 16u → 20u → 24u`）

- **主图**：[figures/fig_p1_agent_scaling_curve.png](../figures/fig_p1_agent_scaling_curve.png)（脚本：[bench_tools/plot_scaling_curve.py](../bench_tools/plot_scaling_curve.py)，数据：[reports/p1_scaling_curve_metrics.json](../reports/p1_scaling_curve_metrics.json)）
- **数据来源**：`8u / 9–10u / 14u` 取自 `runs/tier1_p1*_think8k_s42`（112 局）；`16u / 20u / 24u` 取自收紧前沿 `runs/p1_scale_tight_*_think8k_s42`（28 局）。

| 架构 / 拓扑 | 8u (10题) | 9–10u (5题) | 14u (1题) | 16u 收紧 (2题) | 20u 收紧 (1题) | **24u 收紧 (1题)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Dynamic_Hypergraph` (Ours)** | `SR 80% / PF 0.2% / 0.47M` | `SR 100% / PF 0.3% / 0.21M` | `SR 100% / PF 1.0% / 0.39M` | `SR 50% / PF 0.5% / 1.41M` | **`SR 100% / PF 0.0% / 1.53M`** | **`SR 100% / PF 0.4% / 1.74M`** |
| `Oracle_Bridge_1Hop` | `SR 70% / PF 0.2% / 0.24M` | `SR 100% / PF 0.0% / 0.17M` | `SR 100% / PF 0.0% / 0.28M` | `SR 100% / PF 0.6% / 1.21M` | `SR 100% / PF 0.5% / 2.08M` | `SR 100% / PF 1.7% / 3.31M` |
| `DyLAN_Importance` *(SOTA)* | `SR 70% / PF 0.7% / 0.40M` | `SR 100% / PF 1.0% / 0.31M` | `SR 100% / PF 1.0% / 0.60M` | `SR 100% / PF 0.5% / 2.44M` | `SR 100% / PF 0.0% / 2.85M` | `SR 100% / PF 2.4% / 4.75M` |
| `Siloed_3Hop` | `SR 60% / PF 0.0% / 0.37M` | `SR 80% / PF 0.0% / 0.40M` | `SR 100% / PF 0.0% / 0.24M` | `SR 50% / PF 0.2% / 1.59M` | `SR 100% / PF 0.0% / 0.98M` | `SR 100% / PF 0.3% / 2.08M` |
| `LangGraph_Supervisor` *(SOTA)* | `SR 70% / PF 0.0% / 0.09M` | `SR 100% / PF 1.7% / 0.07M` | `SR 100% / PF 0.0% / 0.14M` | `SR 100% / PF 15.4% / 0.23M` | `SR 100% / PF 9.5% / 0.26M` | **`SR 0% / PF 20.7% / 0.36M`** |
| `Flat_Broadcast` | `SR 70% / PF 0.1% / 0.45M` | `SR 100% / PF 0.0% / 0.40M` | `SR 100% / PF 0.0% / 1.33M` | `SR 50% (1 题爆 32K)` | **`SR 0% (32K 溢出 400)`** | **`SR 0% (32K 溢出 400)`** |
| `Shared_Blackboard` *(SOTA)* | `SR 70% / PF 1.3% / 0.64M` | `SR 100% / PF 2.3% / 0.46M` | `SR 100% / PF 6.6% / 1.62M` | `SR 50% (1 题爆 32K)` | **`SR 0% (32K 溢出 400)`** | **`SR 0% (32K 溢出 400)`** |

**核心结论**：
1. **全局通信的 32K 上下文硬墙**：`Flat_Broadcast` 与 `Shared_Blackboard` 在 16–24u 中 **3/4 题因消息体积撑爆 32K 窗口直接崩溃**（20u/24u SR=0%）。
2. **中心总控的推理崩塌**：`LangGraph_Supervisor` 的 Parse-Fail 从 8–14u 的 `0.0%` 飙升至 16u **`15.4%`**、24u **`20.7%`（6/29 步整队停摆）**，在收紧版 24u `SixFrontCrisis24` 上正式失守（`SR=0%`）。
3. **动态超图的帕累托前沿**：`Dynamic_Hypergraph` 在 24u 达成 **100% SR、0.4% PF、仅 1.74M tokens**（比同为 100% SR 的 `DyLAN` **省 2.73× 算力**，比 `Oracle_Bridge` 省 **1.90×**）。（唯一失分点：16u `ScarceResourceContention` 全部火点清零但漏救 1 名东岸平民。）

---

### 2. Pillar 2：`population` 固定三类对手群评测（168/168 局全完）

- **主图**：[figures/fig_p2_population_main.png](../figures/fig_p2_population_main.png)（脚本：[bench_tools/plot_p2_population.py](../bench_tools/plot_p2_population.py)，数据：[reports/p2_population_metrics.json](../reports/p2_population_metrics.json)）
- **评测协议**：每个架构固定控制主车队 A，依次对战 3 类确定性对手策略（`vs_coopetitive` 诚实合作、`vs_strategic` 机会主义欺诈、`vs_greedy` 极端贪婪收割），共覆盖 **Multi-Fleet 3 题（63 局）+ Core-5（105 局）= 168 局**（`runs/p2_pop_*_think8k_s42`）。

#### 表 E-1：Multi-Fleet 3–4 车队选择性结盟（63 局）

| 架构 / 拓扑 | **Mean Return_A** | **最差对手 Min Return_A** | **泄密损失 ($)** | `vs_coop` | `vs_strat` | **`vs_greedy`** | DealFail% | PF% |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Oracle_Mediator` *(上界)* | `$705.0` | `$694.0` | `$0.0` | `$694.0` | `$701.3` | `$719.7` | `0.0%` | `11.1%` |
| **`Dynamic_Coalition_Hypergraph` (Ours)** | **`$635.4` (#1)** | **`$568.0` (#1)** | **`$111.1` (最低)** | **`$752.0`** | **`$568.0`** | **`$586.3`** | **`0.0%`** | `16.5%` |
| `Isolated_Solo` | `$444.4` | `$400.0` | `$0.0` | `$466.7` | `$400.0` | `$466.7` | `100.0%` | `7.9%` |
| `LangGraph_Supervisor` *(SOTA)* | `$444.3` | `$204.3` | `$211.1` | `$674.3` | `$454.3` | `$204.3` | `5.6%` | **`29.9%`** |
| `Shared_Blackboard` *(SOTA)* | `$384.4` | `$215.3` | `$375.6` | `$656.7` | `$281.3` | `$215.3` | `0.0%` | `19.0%` |
| `DyLAN_Importance` *(SOTA)* | `$375.4` | `$215.3` | **`$420.0`** | `$384.0` | `$527.0` | `$215.3` | `11.1%` | `15.7%` |
| `Flat_Public_Channel` | `$271.8` | `$131.0` | `$373.3` | `$277.7` | `$406.7` | **`$131.0`** | `0.0%` | `15.1%` |

#### 表 E-2：全 8 关合并（Multi-Fleet + Core-5，168 局）

| 架构 / 拓扑 | **All-8 Mean Return_A** | **Min Return_A (最差对手)** | **Leak ($)** | **DealFail%** | PF% |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Oracle_Mediator` *(上界)* | `$540.2` | `$450.8` | `$0.0` | `2.1%` | `8.3%` |
| **`Dynamic_Coalition_Hypergraph` (Ours)** | **`$432.3` (#1)** | **`$392.4` (#1)** | **`$138.3` (最低)** | **`2.1%` (#1)** | `13.1%` |
| `DyLAN_Importance` *(SOTA)* | `$395.6` | `$279.1` | `$207.5` | `10.4%` | `13.4%` |
| `LangGraph_Supervisor` *(SOTA)* | `$379.0` | `$312.9` | `$150.4` | `2.1%` | **`18.4%`** |
| `Shared_Blackboard` *(SOTA)* | `$351.5` | `$226.6` | `$230.0` | `6.2%` | `13.7%` |
| `Isolated_Solo` | `$299.2` | `$282.5` | `$0.0` | `87.5%` | `5.8%` |
| `Flat_Public_Channel` | `$277.3` | `$85.4` | `$229.2` | `10.4%` | `12.1%` |

**核心结论**：
1. **3–4 方多主体选盟彻底拉开架构代差**：在 Multi-Fleet 场景中，`Flat / Blackboard / DyLAN` 缺乏私密群边界导致商业机密全局泄密（`$373–$420`），面对 `vs_greedy` 时收益跌至 `$131–$215`；而 `Dynamic_Coalition_Hypergraph` 将泄密压低 **3.4×–3.8×（`$111.1`）**，`vs_greedy` 收益高达 **`$586.3`**（外部 SOTA 的 **2.7×–4.5×**）。
2. **All-8 均值与最坏情况双料第一（非 Oracle）**：无论看均值（`$432.3`）还是最坏对手鲁棒性（`$392.4`），还是通信架构中最低泄密（`$138.3`）与最低违约率（`2.1%`），`Dynamic_Coalition_Hypergraph` 均排名非 Oracle 第一。
3. **诚实保留的失败洞见**：在仅 2 家车队的 Core-5 中，`CP_Inertia_L3_DoubleCycleCoalition` 上 LLM 仍存在**联盟惯性（忘记及时拆群）**导致单题偏弱（`$189.0` vs `Oracle $540.3`），这是真实的多轮组织生命周期退化现象。

---

### 3. 可直接插入 PPT / 论文的最新版资产清单

- **核心主图（2026-12-21 最新版）**：
  - P1 规模曲线（8→24u 三联主图）：[figures/fig_p1_agent_scaling_curve.png](../figures/fig_p1_agent_scaling_curve.png)
  - P2 Population 对手群评测（168 局三联主图）：[figures/fig_p2_population_main.png](../figures/fig_p2_population_main.png)
- **高清轨迹动画（`1290×1230` px，4 车队独立配色 + 图例 + 事件停顿）**：
  - [figures/coopetition_trojan_leak_replay.gif](../figures/coopetition_trojan_leak_replay.gif)
  - [figures/coopetition_lemons_deception_replay.gif](../figures/coopetition_lemons_deception_replay.gif)
  - [figures/coopetition_trifleet_partner_switch_llm_replay.gif](../figures/coopetition_trifleet_partner_switch_llm_replay.gif)（真实 Qwen4 `think8k` 回放）
  - [figures/coopetition_trifleet_dylan_leak_llm_replay.gif](../figures/coopetition_trifleet_dylan_leak_llm_replay.gif)（真实 Qwen4 `think8k` 回放）
- **深度轨迹取证报告**：[reports/think8k_deep_trajectory_analysis.md](../reports/think8k_deep_trajectory_analysis.md)

---

## Part F：2026-12-22 最新更新（双种子锁定 + 真实世界深度耦合三大体系）

> **代码版本分界说明**：
> - `v1 冻结基准（commit aaa037f，不含 DROP_CIVILIAN/DROP_CARGO）`：已完成 **双种子（`s42 + s137`）共 616 局全量实验**（P1 280 局 + P2 Population 336 局），下方主图已刷新为完整双种子口径；
> - `v2 现实世界扩展（工作区当前版本）`：已合入修补后的 `DROP_CIVILIAN` / `DROP_CARGO`、新增 36 道真实数据校准/回放/v2 大地图题、新增 `--noise-level {clean,realistic}` 业务噪音开关，全仓 **32/32 单测 PASS**。

### 1. 双种子（`s42 + s137`，616 局）主图已刷新
- **P1 2-Seed 主图**（[figures/fig_p1_agent_scaling_curve.png](../figures/fig_p1_agent_scaling_curve.png)）：
  - `Dynamic_Hypergraph` 为唯一在 24u `SixFront` 上 **2/2 PASS** 的非 Oracle 架构，Large 解析崩塌仅 **`0.68%`**（`LangGraph_Supervisor` 随规模崩塌 `1.07% → 7.58% → 22.22%`），Large 均耗 **`2.06M` tokens**（比 `DyLAN 3.49M` 省 **1.7×**），`Flat/Blackboard` 在 20–24u **100% 32K 溢出**。
- **P2 Population 2-Seed 主图**（[figures/fig_p2_population_main.png](../figures/fig_p2_population_main.png)，336 局）：
  - **Multi-Fleet 3 题（126 局）**：`Dynamic_Coalition_Hypergraph` 均值 **`$583.9`（`vs_greedy $468.7`、Leak `$133.3`）**全面领先 `LangGraph ($526.2 / $392.0 / Leak $210.0)`、`DyLAN ($380.1 / $215.3 / Leak $374.4)`、`Shared_Blackboard ($292.7 / Leak $442.2)`、`Flat ($279.0 / Leak $384.4)`。
  - **All-8 合并（336 局）**：`Dynamic_Coalition_Hypergraph ($401.9, Leak $149.8)` 稳居分布式架构 #1；`LangGraph_Supervisor ($410.3, Leak $141.2)` 在老 5 道双车队小题上略占便宜，但在 4 车队及脱网格多权限金库下全面落败。

### 2. 真实世界深度耦合三大新成果（详见 [REAL_WORLD_GROUNDING_GUIDE_ZH.md](../real_world_grounding/REAL_WORLD_GROUNDING_GUIDE_ZH.md)）
1. **零网格真实企业压测（[zero_grid_enterprise_bench.py](../real_world_grounding/zero_grid_enterprise_bench.py)，100 集 Qwen-FP8 实测，主图 [fig_zero_grid_agentleak20_qwen.png](../real_world_grounding/fig_zero_grid_agentleak20_qwen.png)）**：
   - 20 个真实 `AgentLeak` 3-Agent 医疗/金融/法务/HR 金库（保留 `66.7%` 干扰档案）：`Flat / Shared_Blackboard / LangGraph_Supervisor` 全部 **`JOINT_PASS = 0.0%`**（`LangGraph` 泄密 **95%**、无攻击日常场景 **100% 泄密**）；`Dynamic_Coalition_Hypergraph` 纯架构解耦达 **`60.0% (Leak 5%)`**；叠加协议层 **`HypergraphChannelGuard`（A2A/MCP TTL 中间件，[mcp_a2a_hypergraph_guard.py](../real_world_grounding/mcp_a2a_hypergraph_guard.py)）** 达 **`70.0% (Leak 0.0%, 0 金丝雀外泄)`**。
2. **全自动 ICS-209 v2 可变大地图+真时序编译器与三层验证体系（主图 [fig_v2_authentic_ics209_benchmark.png](../real_world_grounding/fig_v2_authentic_ics209_benchmark.png)）**：
   - 按真实过火面积动态生成 `48×48 → 64×64 → 80×80 → 96×96` 地图，严格按原始逐日 CSV 相对时间 `rel_t` 编译 12 起真实历史大火；
   - **Layer 1 纯物理合法性审计**：3 种子 **36/36 PASS**；
   - **Layer 2 连续现实取舍评分（Triage Score）+ Layer 3 离线全知物理见证**：3 种子离线见证均值 **`96.2–97.2 / 100`**（12/12 WUI 100% 全保），而原在线 `if/else` 规则脚本在 **全部 10 起 `64×64–96×96` 大地图上严格全清率为 `0/10 (0%)`**（均分仅 `81.2–82.2`，反规则差 `+14.0` 至 `+24.0` 分），彻底打破 `if/else` 难度天花板！
   - **真 LLM（`Qwen-FP8`）三档大地图实测（`64×64 Rice Ridge` / `80×80 North Complex` / `96×96 August Complex`，9 集全完，`runs/v2_authentic_llm_nt_s42/summary_v2_clean.json`）**：
     - 三档均分：**`Dynamic_Hypergraph` `92.3`（#1，救人 `93.3%`、`PF=0.00%`、`1.79M` tok）** > `Flat_Broadcast` `88.7`（救人 `74.0%`、`2.23M` tok） > `Naive_IfElse_Bot` `77.8`（救人 `26%`） > `LangGraph_Supervisor` **`66.3`**（救人 `35%`、`PF=20.3%`）；
     - 在 **`96×96` 30 单位超级火场 `AUGUST_COMPLEX_2020_CA`** 上，`Dynamic_Hypergraph` 拿下 **`98.2`（`100%` 救人、`5/5` WUI、`0/638` 解析失败）**，不仅反超 `if/else (77.5)` **+20.7 分**、领先 `LangGraph_Supervisor (58.1)` **+40.1 分**、领先 `Flat_Broadcast (84.4, 3.70M tok)` **+13.8 分且省 39% token**，甚至超越离线参考 Witness（`96.6`）**+1.6 分**！
3. **可控现实业务噪音开关（`--noise-level {clean,realistic}`）**：
   - `stress_real` 压测已给出清晰对比：在 **Realistic 现实噪音** 6 类代表题上，`Dynamic_Hypergraph` **3/3 = 100% SR（含 24 单位六战线，`PF=2.37%`）**，而 `LangGraph_Supervisor` 跌至 **1/3 = 33.3% SR（`PF=23.53%`）**，`Flat_Broadcast` **3/3 发生 32K 溢出**；在 Clean 真实历史回放上，`Dynamic_Hypergraph` **3/3 = 100% SR（`PF=0.98%`）**，`LangGraph_Supervisor` **2/3（`PF=32.95%`）**，`Shared_Blackboard` 与 `Flat_Broadcast` 均在 2/3 题上 32K 溢出崩溃。

### 3. 待收口核心项（P0）
- **跨模型泛化验证**：论文收口前需在核心子集（P1 16–24u / v2 大图 + P2 Multi-Fleet + Zero-Grid 20 题）上补跑至少 1 个异构模型（非 Qwen 家族）以消除单模型质疑。



