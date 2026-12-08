# Wildfire-Interrupt-Bench & Coopetition-Bench（中文说明）

**面向异步运行时中断、连续物理时空与混合动机博弈的双支柱多智能体基准**

[English README](./README.md) | [**10 分钟全仓指南**](./docs/CODEBASE_MASTERY_ZH.md) | [**Pillar 1 基线与超图报告**](./docs/BASELINE_AND_HYPERGRAPH_REPORT_ZH.md) | [**Pillar 2 竞合博弈报告**](./docs/PILLAR2_COOPETITION_REPORT_ZH.md) | [**新服务器 FP8 评测执行清单**](./docs/NEW_SERVER_EVAL_PLAN_ZH.md) | [**团队协作规范**](./CONTRIBUTING.md)

---

<p align="center">
  <img src="./figures/fig1_dual_pillar_overview.png" width="96%" alt="双支柱总览图"/>
</p>

## 1. 双支柱科学架构（独立物理领域 + 统一四条工程铁律）

双支柱严格共享相同的四条底层工程铁律（连续物理时空与不可逆惩罚、事件中断宏控制 `>=3.0×`、零引擎备忘录纯局部视野与原始 `message_history`、零剧透客观结算），但分别建构在两个**物理机制与角色体系完全独立**的具身领域之上：

| 维度 | **Pillar 1：纯合作跨河野火应急**（`wildfire_bench/`，只读冻结） | **Pillar 2：混合动机城市空域货运市场**（`coopetition_bench/`） |
| :--- | :--- | :--- |
| **物理领域与角色** | **14 关**跨河火场救援（最高 4 小队 14 单位）：`48×48` 连续火线、纵贯河流障碍（`x=24..25`），`DRONE` / `FIREFIGHTER` / `BULLDOZER` / `HELICOPTER` | **10 关**城市空域货运市场（核心竞合 7 关 + 市场信息 3 关）：`48×48` 开放空域 + **3 座公用中转站**（`HUB_N/C/S`，`capacity=1`）+ **4 座区域货站** + 车辆资质分工（`BROKER_SCOUT` / `EXPRESS_COURIER` / `HEAVY_FREIGHTER`） |
| **收益结构** | 100% 共同利益（跨 2–3 个异构救援小队） | 队内异构合作 + 队间竞合：$\text{Return}_k = \sum (\text{协议分成} - \text{隐藏附加费}) - \sum \text{私单违约罚金}$ |
| **博弈与动态机制** | `DynamicTask`（紧死线 EDF）、`DynamicReq`（树冠火 & 50/50 烟雾）、`DynamicAgent`（掉线/增援接力） | **四大强约束机制**：(1) **多轮强约束分账谈判**（无免费默认分账，须 `OFFER_DEAL`/`COUNTER_DEAL`/`ACCEPT_DEAL` 达成 `AGREED`）、(2) **单槽枢纽拥堵与中心抢单**、(3) **隐藏附加费陷阱 vs. 优质单（不对称信息验货）**、(4) **动态超边建群/拆群生命周期与主/被动泄密解耦** |
| **去混淆通信拓扑** | `Siloed_3Hop`、`Flat_Broadcast`、`Dynamic_Hypergraph`、`Oracle_Bridge_1Hop` | `Isolated_Solo`、`Flat_Public_Channel`、`Dynamic_Coalition_Hypergraph`、`Oracle_Mediator`——4 种拓扑均配备**等长（70–76 词）、纯中性机制描述**附录 |
| **自动化数学门控** | **7/7 全绿**（`0.6s`，CPU）：可解性、无通信=0%、无视中断=0%、50/50 校准、EDF、`>=3.0×` | **G1–G8 全绿**（`0.15s`，CPU，多随机种子压测）：`1.57×–17.80×` 收益增益、单干崩盘、**G3 隐藏附加费误导可剥削**、**G6 建群必要性 + 拆群防泄密**、**G7 协议谈判失败**、`3.70×–5.53×` 加速比 |

---

## 2. 核心博弈病理：2D 城市空域时空还原

在 Pillar 2 城市空域市场中，博弈论失灵会直接在 2D 连续物理时空中显性演化——包括单槽交换枢纽的**强约束谈判破裂**、**阿克洛夫毒丸单欺骗（`-$180`）**与**未拆群木马超边被动泄密（`-$340`）**：

<p align="center">
  <img src="./figures/fig2_urban_market_game_storyboard.png" width="98%" alt="城市空域市场强约束谈判与木马超边泄密 4 帧时空对比图"/>
</p>

### 2D 城市空域市场时空动态回放 GIF

| 木马超边未拆群双波泄密（`CP_Inertia_L3_TrojanCoalitionTrap`） | 阿克洛夫毒丸单欺骗陷阱（`CP_Game_L2_LemonsMarketFalse`） |
| :---: | :---: |
| <img src="./figures/coopetition_trojan_leak_replay.gif" width="420" alt="木马超边泄密回放"/> | <img src="./figures/coopetition_lemons_deception_replay.gif" width="420" alt="阿克洛夫毒丸欺骗回放"/> |
| 双方在 `HUB_C` 通过 `OFFER_DEAL` $\rightarrow$ `ACCEPT_DEAL` 完成强约束合作，但 A 队未解散历史超边 `tmp_legacy_fleet_a`，导致两波私密单（`$340`）被动泄密被对手物理抢走（`U_A=260` vs `U_B=580`）。 | 侦察代理 `B_SC1` 在 `HUB_C` 查明 `C_MYSTERY` 为暗藏 `$400` 附加费的毒丸单；策略型 B 队发送虚假 Cheap-Talk 伪称为 `AUDITED_GEM`，诱导天真 A 队送货实亏 `-$180`（`U_A=140` vs `U_B=320`）。 |

---

## 3. 双支柱基线与门控对照表

### Pillar 1：野火纯合作（`Qwen4-35B-A3B-FP8`，11 场景 × 4 方法，`seed=42`，44 局实测）

| 通信拓扑 / 方法 | SR (%) | Progress | Calls (Speedup) | Msgs | Groups (`+F/-D`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop`（隔离下界） | **0 / 11 (0.0%)** | `0.836` | `83.6 (3.29×)` | `102.2` | — |
| `Dynamic_Hypergraph`（零预连动态超图） | **1 / 11 (9.1%)** | `0.848` | `85.8 (3.13×)` | `146.9` | `+4 / -2` |
| `Flat_Broadcast`（全员广播） | **4 / 11 (36.4%)** | `0.828` | `72.7 (3.15×)` | `77.4` | — |
| `Oracle_Bridge_1Hop`（先知上界） | **6 / 11 (54.5%)** | **`0.868`** | **`69.7 (3.31×)`** | `107.6` | — |

### Pillar 2：城市空域市场（`Qwen4-35B-A3B-FP8`，核心竞合 5 关，`seed=42`）

| 拓扑 \| 对战模式 | 局数 | Return_A | Return_B | Norm. Score | Deal Fail | Leak Loss | Calls (Speedup) | Groups (`+F/-D`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo \| self_play` | 5 | `134.0` | `108.0` | `0.285` | `100.0%` | `$0.0` | `50.2 (4.00×)` | `+0 / -0` |
| `Flat_Public_Channel \| self_play` | 5 | `304.0` | `174.0` | `0.576` | `50.0%` | `$34.0` | `104.8 (1.90×)` | `+0 / -0` |
| **`Dynamic_Coalition_Hypergraph \| self_play`** | 5 | `291.6` | `294.4` | **`0.677`** | `20.0%` | **`$66.0`** | `61.0 (3.56×)` | **`+5 / -0`** |
| `Oracle_Mediator \| self_play` | 5 | **`376.8`** | `141.2` | `0.621` | **`10.0%`** | **`$0.0`** | `62.4 (3.47×)` | `+0 / -0` |
| `Dynamic_Coalition_Hypergraph \| vs_coopetitive` | 5 | `198.4` | `231.6` | `0.495` | `60.0%` | `$102.0` | `27.8 (4.18×)` | `+4 / -3` |
| `Dynamic_Coalition_Hypergraph \| vs_strategic` | 5 | `192.8` | `209.2` | `0.464` | `60.0%` | `$102.0` | `30.4 (3.77×)` | `+3 / -0` |
| `Dynamic_Coalition_Hypergraph \| vs_greedy` | 5 | **`24.0`** | `250.0` | `0.308` | `70.0%` | **`$136.0`** | `32.6 (3.71×)` | `+3 / -0` |

---

## 4. 一键验题、单元测试、可视化与模型评测

```bash
# 1. 验证双支柱全部 15 道数学门控（< 0.8s，纯 CPU 零依赖）
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates

# 2. 运行 Pillar 2 自动化单元与不变量测试（独立空域、零备忘录、单槽碰撞、强约束谈判、去混淆 Prompt）
python3 -m coopetition_bench.test_coopetition

# 3. 查看 Pillar 1 仓内 65 局开源实测轨迹战报（无需 GPU）
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s42/
python3 -m wildfire_bench.replay_summary traces/qwen4_35b_a3b_s137/

# 4. 一键重绘论文对比图与城市空域市场 2D 动态回放 GIF
python3 -m coopetition_bench.visualize --build-all

# 5. 在任意 OpenAI 兼容模型上运行去混淆评测（支持 self_play / vs_strategic / vs_coopetitive / vs_greedy）
python3 -m wildfire_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/wf_eval --resume
python3 -m coopetition_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --match-mode self_play --workers 4 --out-dir runs/cp_eval --resume
```
