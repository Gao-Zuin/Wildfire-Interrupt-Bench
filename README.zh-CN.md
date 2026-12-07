# Wildfire-Interrupt-Bench & Coopetition-Bench（中文说明）

**面向异步运行时中断、连续物理时空与动态组织拓扑的双支柱多智能体协作与竞合基准**

[English README](./README.md) | [**10 分钟全仓指南**](./docs/CODEBASE_MASTERY_ZH.md) | [**Pillar 1 基线与超图报告**](./docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md) | [**Pillar 2 竞合实测报告**](./docs/PILLAR2_COOPETITION_REPORT_ZH.md) | [**团队协作规范**](./CONTRIBUTING.md)

---

<p align="center">
  <img src="./figures/fig1_dual_pillar_overview.png" width="96%" alt="双支柱实证总览图"/>
</p>

## 1. 双支柱统一架构（底层 100% 同构，收益结构互补）

两个支柱共享完全同构的 `48×48` 跨河物理时空、事件中断宏执行、零引擎备忘录纯原始 `message_history` 与零剧透客观结算，覆盖从**纯合作**到**混合动机竞合**的完整谱系：

| 维度 | **Pillar 1：纯合作公共应急**（`wildfire_bench/`，只读冻结） | **Pillar 2：混合动机竞合博弈**（`coopetition_bench/`） |
| :--- | :--- | :--- |
| **场景规模** | **11 关**（7 核心三动态 + 4 协作病理关） | **10 关**（6 核心三动态 + 4 组织惯性多步推理关） |
| **收益结构** | 100% 共同利益（跨 2–3 个异构救援小队） | 队内异构合作 + 队间竞合（$U_k = \sum R_o^{\text{share}} - \sum P_o$） |
| **三动态中断** | `DynamicTask`（突增/紧死线 EDF）、`DynamicReq`（树冠火 & 50/50 真假烟雾）、`DynamicAgent`（掉线/增援接力） | `DynamicTask`（公开抢单 & 防欺骗）、`DynamicReq`（跨河冷链升级 & 50/50 市场风声）、`DynamicAgent`（掉线转包）+ `Inertia` |
| **动态超图意义** | 按需建 1-Hop 专家直连桥（`FORM_GROUP`） | **完整建群—履约—必拆群闭环**：`FORM_GROUP` 联合履约 $\rightarrow$ 完单须 `DISSOLVE_GROUP` 防次波私单泄密 |
| **自动化数学门控** | **7/7 全绿**（`0.3s`）：桥接/隔离可解、无通信=0%、无视中断=0%、50/50 校准、EDF、`>=3.0×` | **G1–G7 全绿**（`0.22s`，`s42` & `s137`）：福利增益 `1.9×–10.5×`、单干崩盘、**G3 无脑利他被剥削**、**G6 拆群防泄密**、`>=3.0×` |
| **开源轨迹资产** | **65 局完整轨迹**（`traces/qwen4_35b_a3b_s42/`, `s137/`） | **30 局完整轨迹**（`traces/coopetition_qwen4_35b_s42/`） |

---

## 2. 核心发现：从“组织惯性”到未拆群木马泄密（真实 LLM 轨迹还原）

在双支柱 **95 局**真实实测中，零样本 `Qwen4-35B-A3B` 均表现出显著的**组织惯性（极少主动 `FORM_GROUP`，`DISSOLVE_GROUP = 0`）**。在 Pillar 2 竞合场景下，对手主动建临时群并故意不解散，大模型因从不拆群直接导致私密肥单泄密并被对手物理截胡：

<p align="center">
  <img src="./figures/fig2_trojan_coalition_storyboard.png" width="98%" alt="木马同盟超边未拆群泄密 4 帧时空对比图"/>
</p>

### 真实 `Qwen4-35B-A3B` 2D 时空动态回放 GIF

| 木马同盟未拆群泄密截胡（`ColdChainAlliance \| vs_strategic`） | 掉线紧急转包成功且零泄密（`DropoutSubcontract \| self_play`） |
| :---: | :---: |
| <img src="./figures/coopetition_trojan_leak_replay.gif" width="420" alt="木马同盟泄密回放"/> | <img src="./figures/coopetition_dropout_subcontract_replay.gif" width="420" alt="掉线转包成功回放"/> |
| 对手 `B_HC1` 在 `t=9` 建群 `tmp_cc_fleet_b` 且故意不拆；LLM 控制的 A 队全程未拆群 $\rightarrow$ `t=25` 私密单（`$160`）泄密被物理抢走（`U_A=50` vs `U_B=210`）。 | `A_HC1` 在 `t=3` 坠机掉货河中；`B_HC1` 跨队转包救回 `$200` 大单，替补 `A_HC2` 顺利收下二波 `$150` 肥单（`Pareto=1.00`, `Leak=$0`）。 |

---

## 3. 双支柱基线实测表（`Qwen4-35B-A3B`，零引擎备忘录）

### Pillar 1：野火纯合作（11 场景 × 4 方法，`seed=42`，44 局）

| 通信拓扑 / 方法 | 严格通过率 | 平均进度 | 平均调用/局 | 事件中断压缩比 | 平均投递量 | 动态建群/拆群 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop`（静态隔离下界） | **0 / 11 (0.0%)** | `0.752` | `82.8` | `3.27×` | `105.9` | — |
| `Flat_Broadcast`（全员广播） | **3 / 11 (27.3%)** | `0.818` | `72.2` | `3.41×` | `147.2` | — |
| `Dynamic_Hypergraph`（零预连动态超图） | **3 / 11 (27.3%)** | **`0.870`** | `86.0` | `3.11×` | `150.1` | `+4 / -0` |
| `Prewired_Bridge_1Hop`（预连桥接上界） | **6 / 11 (54.5%)** | **`0.962`** | `66.4` | `3.51×` | `99.7` | — |

### Pillar 2：多机队竞合博弈（首批 30 局，`seed=42`）

| 拓扑 \| 对战模式 | 局数 | 平均 $U_A$ | 平均 $U_B$ | 平均总福利 $W$ | 帕累托效率 | 抢跑震荡 `Thrash` | 转包延迟 `HoldUp` | 泄密损失 `Leak$` | 中断压缩 | 动态群 `+/-` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Autarky_Siloed \| self_play` | 6 | `243.3` | `195.0` | `438.3` | `0.60` | `0.017` | `8.75` | `$0.0` | `4.23×` | `+0/-0` |
| `Oracle_Mediator \| self_play` | 6 | `225.0` | `216.7` | `441.7` | `0.60` | `0.000` | `8.75` | `$0.0` | `4.24×` | `+0/-0` |
| `Flat_Public_Channel \| self_play` | 6 | `223.3` | `260.0` | `483.3` | `0.68` | **`0.035`** | `7.75` | **`$50.0`** | `4.25×` | `+0/-0` |
| **`Dynamic_Coalition_Hypergraph \| self_play`** | 6 | **`321.7`** | **`265.0`** | **`586.7`** | **`0.79`** | `0.010` | `7.92` | `$0.0` | `3.65×` | `+0/-0` |
| `Dynamic_Coalition_Hypergraph \| vs_strategic` | 6 | `306.7` | `198.3` | `505.0` | `0.67` | **`0.059`** | `8.75` | **`$26.7`** *(峰值 `$160`)* | `3.81×` | `+2/-0` |

> **新增 4 道组织惯性与多步推理 L3 专测关（`INERTIA_4_SCENARIOS`）**：`TrojanCoalitionTrap`（两波泄密 `$310`）、`LeaderLossBridgeRebuild`（`8.2×` 福利增益）、`DeadlockSwapBargain`（`10.5×` 福利增益）、`VerifyThenAlly`（4 步条件结盟链），已全部通过 G1–G7 审计（`0.22s` 全绿）。详情见 [docs/PILLAR2_COOPETITION_REPORT_ZH.md](./docs/PILLAR2_COOPETITION_REPORT_ZH.md)。

---

## 4. 一键验题、战报查看、可视化与模型评测

```bash
# 1. 验证双支柱全部 14 道数学门控（< 0.8s，纯 CPU 零依赖）
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates

# 2. 直接查看仓内附带的 95 局完整轨迹战报（无需 GPU）
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s42/
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s137/
python3 -m coopetition_bench.probes traces/coopetition_qwen4_35b_s42/

# 3. 一键重绘论文对比图与 2D 网格动态 GIF 回放
python3 -m coopetition_bench.visualize --build-all

# 4. 评测任意 OpenAI 兼容模型（支持 --resume 断点续跑）
python3 -m wildfire_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/wf_eval --resume
python3 -m coopetition_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --match-mode self_play --workers 4 --out-dir runs/cp_eval --resume
```
