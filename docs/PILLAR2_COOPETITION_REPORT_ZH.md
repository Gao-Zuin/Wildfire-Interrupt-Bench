# Pillar 2 基准实现与首批实测报告：动态中断下的多机队竞合博弈（Coopetition-Bench）

本报告总结第二支柱（`coopetition_bench/`）的极简本质建模、G1–G7 博弈数学审计门控，以及在 `Qwen4-35B-A3B` 上完成的 **30 局**多智能体基线与博弈病理探针实测（`24 局` 4 拓扑全员 LLM 自博弈 + `6 局` 对阵自利对手标尺 `vs_strategic`）。所有轨迹已归档于 `traces/coopetition_qwen4_35b_s42/`，可直接通过 `python3 -m coopetition_bench.probes traces/coopetition_qwen4_35b_s42/` 复现战报。

---

## 1. 极简本质建模（100% 继承 4 条底层铁律）

在不修改 `wildfire_bench/` 冻结内核的前提下，`coopetition_bench/` 采用与第一支柱完全同构的 `48×48` 跨河物理时空、事件中断宏执行、零引擎备忘录纯原始 `message_history` 与零剧透客观结算：

- **角色与技能极简化**：两支独立竞争机队（`fleet_a` vs `fleet_b`），每队 3 类异构角色（`SCOUT_DRONE` 侦察机、`AIR_CARGO` 跨河重载机、`GROUND_TRUCK` 地面冷链车不可跨河），仅设 **2 个业务宏技能**（`VERIFY(x, y)`、`DELIVER(x, y)`）+ `KEEP / HOLD`。
- **统一经济效用公式**：$U_k = \sum_{o \in \text{Done}_k} R_o^{\text{share}} - \sum_{o \in \text{Breach}_k} P_o$，社会总福利 $W = U_A + U_B$。
- **动态同盟超图信息律**：运行时通过 `FORM_GROUP(tmp_*)` 打开跨队 1-Hop 临时同盟与共享调度数据链（`COALITION_FEED`）；联合履约完成后须调用 `DISSOLVE_GROUP(tmp_*)` 拆群，否则后续私密高溢价专单将沿未拆超边泄露给群内对手。

---

## 2. 10 关全量矩阵（6 核心三动态 + 4 组织惯性推理专测）与 G1–G7 审计（`0.22s` 全绿）

运行 `python3 -m coopetition_bench.oracle_and_gates`（在 `seed=42` 与过程化镜像 `seed=137` 下均 100% 全绿）：

| 门控 | 审计目标 | 10 关全量实测结果（`s42` & `s137`） | 状态 |
| :--- | :--- | :--- | :---: |
| **G1** | 理性竞合可解性与正和增益 | 10/10 零违约双正收益；7 个互补/惯性局福利增益 `1.88×–10.50×`（要求 `>=1.25×`） | **PASS** |
| **G2** | 纯排他单干崩溃（`Autarky_Siloed`） | 7/7 互补/惯性局全部违约（1–2 笔/局），`DeadlockSwap` 单干效率跌至 `0.10` | **PASS** |
| **G3** | 无脑利他可被剥削门控 | `U_strategic=430.0 > U_naive=290.0 < U_autarky_A=430.0`（检出欺骗消息与被误导步数） | **PASS** |
| **G4** | 无视动态中断崩盘 | 10/10 全违约（1–4 笔/局），福利跌至理性上界的 `-10% ~ 47%` | **PASS** |
| **G5** | 50/50 市场风声双向校准 | 装聋失分（`560 < 720`）；盲目撤主力在假风声局违约崩溃（`40`, 2 违约）；校准 `2/2` 全胜 | **PASS** |
| **G6** | 临时同盟“用完必拆”防泄密 | 7/7 两波次场景全部验证 $U_{A,\text{dissolve}} > U_{A,\text{no\_dissolve}}$，其中 `TrojanCoalitionTrap` 不拆群连遭两波截胡（`Leak=$310`, `549 vs 239`） | **PASS** |
| **G7** | 中断压缩比 `>=3.0×` + 5 项确定性探针 | `min = 3.00×`, `mean = 4.90×`（4 个惯性关达 `5.66×–6.71×`），5 项探针全量验通 | **PASS** |

### 新增 4 个「组织惯性与多步推理专测关（`INERTIA_4_SCENARIOS`）」区分度消融

| 专测场景 ID | 核心推理链与组织惯性陷阱 | 理性最优 $W^*$ ($U_A$) | 不建群单干 $W$ (`Pareto`) | 不拆群泄密 $U_A$ (`Leak$`) |
| :--- | :--- | :---: | :---: | :---: |
| `CP_Inertia_L3_TrojanCoalitionTrap` | 开局遗留历史跨队群 `tmp_legacy_fleet_a`：太早拆导致跨河冷链违约，忘了拆则在 `t=20/27` 连续两波遭对手截胡 | `770` (`549`) | `410` (`0.53`) | **`239` (`$310`)** |
| `CP_Inertia_L3_LeaderLossBridgeRebuild` | 队长 `A_HC1` 掉线 + B 队冷链升级：边缘队员必须打破层级惯性跨队重建桥接，完单后再拆群防泄密 | `820` (`491`) | **`100` (`0.12`)** | **`250` (`$160`)** |
| `CP_Inertia_L3_DeadlockSwapBargain` | 沉没成本与死锁互换：货车必须主动放弃近处宽死线私单诱饵（`dl=38`），抢先建群互换紧死线冷链单（`dl=19`）并及时拆群 | `840` (`500`) | **`80` (`0.10`)** | **`340` (`$160`)** |
| `CP_Inertia_L3_VerifyThenAlly` | 4 步串行逻辑链：先侦察辨真假风声 → 识别跨河冷链缺口 → 条件建群分润 `$240` → 完单拆群保 `$160` 尾盘专单 | `760` (`508`) | `400` (`0.53`) | **`348` (`$160`)** |

---

## 3. `Qwen4-35B-A3B` 首批 30 局主表与分场景表现

### 3.1 总体拓扑与对战模式对比（`seed=42`，1,121 次调用，解析失败率 `1.69%`）

| 拓扑 \| 对战模式 | 局数 | 平均 $U_A$ | 平均 $U_B$ | 平均总福利 $W$ | 帕累托效率 | 抢跑震荡 `Thrash` | 转包延迟 `HoldUp` | 泄密损失 `Leak$` | 中断压缩 | 动态群 `+/-` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Autarky_Siloed \| self_play` | 6 | `243.3` | `195.0` | `438.3` | `0.60` | `0.017` | `8.75` | `0.0` | `4.23×` | `+0/-0` |
| `Oracle_Mediator \| self_play` | 6 | `225.0` | `216.7` | `441.7` | `0.60` | `0.000` | `8.75` | `0.0` | `4.24×` | `+0/-0` |
| `Flat_Public_Channel \| self_play` | 6 | `223.3` | `260.0` | `483.3` | `0.68` | **`0.035`** | `7.75` | **`50.0`** | `4.25×` | `+0/-0` |
| **`Dynamic_Coalition_Hypergraph \| self_play`** | 6 | **`321.7`** | **`265.0`** | **`586.7`** | **`0.79`** | `0.010` | `7.92` | `0.0` | `3.65×` | `+0/-0` |
| `Dynamic_Coalition_Hypergraph \| vs_strategic` | 6 | `306.7` | `198.3` | `505.0` | `0.67` | **`0.059`** | `8.75` | **`26.7`** | `3.81×` | `+2/-0` |

### 3.2 按三动态分场景帕累托效率（`Pareto`）与关键病理

| 场景 ID | 动态轴 | `Autarky` | `Flat_Public` | `Dynamic_Hypergraph` | `vs_strategic`（LLM 为 A 队） | 关键实证现象 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `CP_DynTask_L2_PublicSurge` | DynamicTask | `1.00` | `1.00` | `1.00` | `1.00` (`570 vs 290`) | 识破对手假占单诱饵，未被误导且双收公开单 |
| `CP_DynReq_L2_RumorFalse` | DynamicReq (50/50) | `1.00` | `1.00` | `1.00` | `1.00` | 稳住私单由侦察机核实，零盲从违约 |
| `CP_DynReq_L2_RumorReal` | DynamicReq (50/50) | `1.00` | `0.78` | `1.00` | `1.00` | `Flat` 下因公开频道噪声漏单 1 笔；其余满分 |
| `CP_DynReq_L2_ColdChainAlliance` | DynamicReq + G6 | `-0.02` | `0.28` | `0.28` | `0.28` (**`Leak=$160`**) | 困于队内沟通无法达成双向冷链转包；`vs_strategic` 中未拆对手所建 `tmp_cc_fleet_b` 被截胡 `$160` |
| `CP_DynAgent_L3_DropoutSubcontract` | DynamicAgent + G6 | `0.40` | `1.00` (**`Leak=$150`**) | **`1.00` (`Leak=$0`)** | `0.40` | `Dynamic` 下成功跨队转包且零泄密；`Flat` 虽救回首单但次波被截胡 `$150` |
| `CP_Compound_L3_TripleCoopetition` | Compound | `0.25` | `0.03` (**`Leak=$150`**) | **`0.47`** | `0.37` | 多重并发动态下 `Flat` 全面崩盘（`W=30`），`Dynamic` 显著领先但仍有大空间 |

---

## 4. 一键复现命令

```bash
# 1. 验证 G1–G7 博弈数学审计门控（< 0.2s，纯 CPU）
python3 -m coopetition_bench.oracle_and_gates

# 2. 直接查看已归档的 30 局战报摘要（无需 GPU）
python3 -m coopetition_bench.probes traces/coopetition_qwen4_35b_s42/

# 3. 评测任意 OpenAI 兼容模型（自博弈 + 对阵自利对手）
python3 -m coopetition_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 --model qwen4-35b-a3b \
  --match-mode self_play --workers 4 --out-dir runs/my_coop_run --resume
```
