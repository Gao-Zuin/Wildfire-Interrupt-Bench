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
| **物理领域与角色** | **11 关**跨河火场救援：`48×48` 连续火线、纵贯河流障碍（`x=24..25`），`SCOUT_UAV` / `HELI_WATER` / `ENGINE_CREW` | **8 关**城市空域货运市场：`48×48` 开放空域 + **3 座单槽共享交换枢纽**（`HUB_N/C/S`，`capacity=1`）+ **4 座区域货站** + 商业牌照角色（`BROKER_SCOUT` / `EXPRESS_COURIER` / `HEAVY_FREIGHTER`） |
| **收益结构** | 100% 共同利益（跨 2–3 个异构救援小队） | 队内异构合作 + 队间竞合：$U_k = \sum (\text{协议分成} - \text{柠檬合规附加费}) - \sum \text{私单违约罚金}$ |
| **博弈与动态机制** | `DynamicTask`（紧死线 EDF）、`DynamicReq`（树冠火 & 50/50 烟雾）、`DynamicAgent`（掉线/增援接力） | **四大强约束博弈机制**：(1) **强约束 Rubinstein 讨价还价**（无免费默认分账，须 `OFFER_DEAL`/`COUNTER_DEAL`/`ACCEPT_DEAL` 达成 `AGREED`）、(2) **单槽枢纽拥堵与中心胆小鬼博弈**、(3) **阿克洛夫柠檬 vs. 宝石不对称信息市场**、(4) **动态超边拆群与主/被动泄密解耦** |
| **去混淆通信拓扑** | `Siloed_3Hop`、`Flat_Broadcast`、`Dynamic_Hypergraph`、`Prewired_Bridge_1Hop` | `Autarky_Siloed`、`Flat_Public_Channel`、`Dynamic_Coalition_Hypergraph`、`Oracle_Mediator`——4 种拓扑均配备**等长（63–67 词）、纯中性机制描述**附录 |
| **自动化数学门控** | **7/7 全绿**（`0.3s`，CPU）：可解性、无通信=0%、无视中断=0%、50/50 校准、EDF、`>=3.0×` | **G1–G8 全绿**（`0.13s`，CPU，`s42/s137/s2025`）：`1.57×–17.80×` 福利增益、单干崩盘、**G3 阿克洛夫毒丸可剥削**、**G6 拆群防泄密（`-$170` 至 `-$340`）**、**G7 谈判破裂**、`3.76×–5.51×` 压缩比 |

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

### Pillar 1：野火纯合作（`Qwen4-35B-A3B`，11 场景 × 4 方法，`seed=42`，44 局实测）

| 通信拓扑 / 方法 | 严格通过率 | 平均进度 | 平均调用/局 | 事件中断压缩比 | 平均投递量 | 动态建群/拆群 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop`（静态隔离下界） | **0 / 11 (0.0%)** | `0.752` | `82.8` | `3.27×` | `105.9` | — |
| `Flat_Broadcast`（全员广播） | **3 / 11 (27.3%)** | `0.818` | `72.2` | `3.41×` | `147.2` | — |
| `Dynamic_Hypergraph`（零预连动态超图） | **3 / 11 (27.3%)** | **`0.870`** | `86.0` | `3.11×` | `150.1` | `+4 / -0` |
| `Prewired_Bridge_1Hop`（预连桥接上界） | **6 / 11 (54.5%)** | **`0.962`** | `66.4` | `3.51×` | `99.7` | — |

### Pillar 2：城市空域市场博弈体制对照（8 场景，G1–G8 纯迷雾策略验证，`seed=42`）

| 博弈体制 / 门控维度 | 场景数 | 平均 $U_A$ | 平均 $U_B$ | 平均总福利 $W$ | 帕累托效率 | 违约数 | 谈判破裂率 | 泄密损失（主动 / 被动） | 中断压缩比 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Autarky_Siloed`（G2 单干） | 5 | `168.0` | `104.0` | `272.0` | `0.291` | `8` | `1.00` | `$0.0` (`0 / 0`) | `5.69×` |
| `Greedy_Bargain`（G7 贪婪低报） | 2 | **`-35.0`** | `240.0` | `205.0` | `0.273` | `3` | **`1.00`** | `$175.0` (`0 / 175`) | `4.99×` |
| `Naive vs Strategic`（G3 毒丸轻信） | 1 | **`140.0`** | **`320.0`** | `460.0` | `0.719` | `0` | `0.00` | `$0.0`（毒丸实损 `-$180`） | `4.88×` |
| `No-Dissolve Hyperedge`（G6 未拆群） | 5 | `356.2` | `517.8` | `874.0` | `1.000` | `0` | `0.00` | **`$206.0`** (`0 / 206`) | `4.66×` |
| **`Coopetitive Equilibrium`（G1/G8）** | 8 | **`505.1`** | **`338.6`** | **`843.8`** | **`1.000`** | **`0`** | **`0.00`** | **`$0.0`** (`0 / 0`) | **`4.92×`** |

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
