# `think8k` 全量 220 局深度轨迹与机制分析报告（含逐回合人工溯源）

> **分析范围**：`runs/tier1_*_think8k_s42`（180 局老题全量重跑）+ `runs/newq_*_think8k_s42`（40 局新增多战线/多车队大题），合计 **220 局**，并与旧 `330` 局基线（总计 **550 局、48,181 次决策**）直接对照。  
> **离线取证引擎**：已将全部 8 组 `think8k` 目录纳入 [trajectory_forensics.py](../bench_tools/trajectory_forensics.py)，汇总文件见 [trajectory_forensics_summary.json](./trajectory_forensics_summary.json)。

---

## 一、Pillar 1（132 局 `think8k`）：逐回合溯源出的 4 个深层机制

### 1.1 `DRONE` 提示词修复验证：真幻觉几乎清零（`73.4% → 3.1% / 0.0%`）
- 修复 `wildfire_bench/eval_llm.py` 中 `DRONE` 技能描述（补全 `fly over rivers speed=7 to (x, y)`）并放宽至 `8192` 后：
  - 无人机自身宣称“不能飞”（`dr_sender_claim_eps`）从旧 `fp8_think3k` 的 **`47 / 64 (73.4%)`**（其中 `13` 局终局一次未试飞）骤降至 **`2 / 64 (3.1%)`**（`tier1_think8k`），新 3 道大题 **`0 / 20 (0.0%)`**，且 **`never_tried_far` 归零**；
  - `Dynamic_Hypergraph`（Ours）在老 16 关以 **`14 / 16 (87.5%)`** 独占第一（唯一攻克 `Pathology_L2_DistractorChatter`，其余 5 种强架构并列 `13 / 16 = 81.2%`），Parse Fail 从 `5.8%` 降至 **`0.3%`**。

### 1.2 意外抓出第 2 类“深度思考抠字眼瘫痪”：**直升机 `HELI1` 自动补水失忆（Dry-Water Paralysis）**
- **原始轨迹证据**（`WF_Pathology_L3_SunkCostTriage`，`Dynamic_Hypergraph` & `Siloed_3Hop`）：
  - 在 `Dynamic_Hypergraph` 的 `t=17..23`，`HELI1` 水量耗尽（`water 0/3`）后**原地 `HOLD` 瘫痪整整 6 步**，反复广播：`"HELI1 at (35,37), water 0/3 EXHAUSTED - I cannot drop until I refill... no refill skill exists!"`，逼得 `DR1` 满地图推理补水点，直到 `t=22` `HELI1` 试着发了一次 `EXTINGUISH_ZONE(26,24)` 才发现引擎自动把它补满 `3/3`（`t=24: "WATER IS ALREADY FULL 3/3 - ABORTING"`）！
  - 在 `Siloed_3Hop` 的 `t=8..14`，`HELI1` 同样在 `t=8` 宣称 `"HELI1 is DRY: water 0/3... I am holding"`，连卡 4 步导致最终残留 **8 格残火**。
- **代码根因**：[wildfire_bench/eval_llm.py](../wildfire_bench/eval_llm.py#L21) 中 `FIREFIGHTER` 明确写了 `[move/refill/spray]`，唯独 `HELICOPTER` 只写了 `EXTINGUISH_ZONE(x, y) [aerial water drop]`，漏写了引擎内置的自动去河边补水逻辑。这与之前无人机漏写 `fly` 属于**完全同源的“隐式宏能力省略 → Thinking 过拟合停摆”规律**。

### 1.3 `WF_DynTask_L2_SurgePreempt` 全军覆没（`0/7`）的真相：**大模型系统性“先救人后灭火”优先级倒挂**
- 表面看 `7/7` 架构全部 `SR=False`，但翻开轨迹发现：**`6/7` 架构其实 100% 灭光了所有火、也救出了 `3/3` 全部平民**，唯一挂掉的只有 `zero_fire_breaches=False`！
- **逐回合根因**：`t=3` 同时刷新东岸紧迫火场 `Zone_C`（截止更紧且会蔓延）与东岸平民 `civ_c1/c2`（截止更宽）。**7 种架构无一例外全部触发“人道主义直觉优先”**：让 `HELI1` 在 `t=3..4` 先飞去 `AIRLIFT_EVAC` 送平民回 `BASE (4,24)`（往返白耗 **10 步**），拖到 **`t=14`** 才开始灭 `Zone_C`，虽在 `t=27..31` 清光火场但已烧穿截止时间。
- 这不是架构缺陷，而是**大模型内置道德先验覆盖数学截止时间（EDF）**的真实行为规律。

### 1.4 `LangGraph_Supervisor` 在 16–20 单位大题上 Parse Fail 暴涨 60 倍（`0.4% → 23.7%`）：全队瞬时黑屏
- 在老 16 关（6–14 单位），`LangGraph_Supervisor` Parse Fail 仅 `0.4%`；但在新增 3 道 16–20 单位大题上飙升至 **`23.7%`（14 / 59 次调用）**，平均单次输出高达 `4,146–5,163` tokens。
- **逐回合溯源**：每一次 fallback 都发生在 **单步并发唤醒 `7–19` 个单位** 时（如 `FiveFrontBlackout20` `t=11 woken=19, fb=19`；`ScarceResourceContention` `t=3 woken=15, fb=15`、`t=8 woken=16, fb=16`），单大脑输出撞破 `8192` 上限，导致**全队所有唤醒单位同步黑屏 1 步**。
- 之所以最终仍拿到 `3/3` 通关，仅因这 3 道新题预留余量偏宽（`slack = 0.47–0.55`），扛住了 3–6 次全队黑屏；与此同时 `Flat_Broadcast / Shared_Blackboard / DyLAN` 的 Token 消耗飙升到 `2.82M–3.67M`（是 `Dynamic_Hypergraph` `1.20M` 的 **`2.35×–3.06×`**）。

---

## 二、Pillar 2（88 局 `think8k`）：逐回合溯源出的 3 个重磅发现

### 2.1 `Flat_Public / Shared_Blackboard / DyLAN` `25%–27%` Parse Fail 根因：**信息污染诱发的“过度思考悬崖”**
对比新增 3 道多车队题（`newq_p2_*_think8k_s42`）的 Prompt 长度与后期（`t>10`）解析失败率：

| 架构 | 平均 Prompt Token | 平均 Completion Token | 前期 PF (`t≤10`) | **后期 PF (`t>10`)** | 平均总 Token/局 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`Dynamic_Coalition_Hypergraph`** *(Ours)* | **`4,426`** | **`3,871`** | `10.2%` | **`13.9%`** | **`1,126k`** |
| `Oracle_Mediator` *(上界)* | `4,479` | `3,462` | `8.5%` | `9.2%` | `1,091k` |
| `DyLAN_Importance` *(SOTA)* | **`11,516`** | **`5,099`** | `9.9%` | **`29.8%`** | **`3,838k`** |
| `Shared_Blackboard` *(SOTA)* | **`12,976`** | **`5,236`** | `19.6%` | **`31.3%`** | **`3,557k`** |
| `Flat_Public_Channel` | **`13,384`** | **`5,286`** | `9.2%` | **`33.3%`** | **`3,840k`** |

- **清晰因果链**：无隔离通信把各 Agent 的上下文撑大 **3 倍**（`4.4k → 11.5k–13.4k`），直接诱导 Thinking 链膨胀到 `5.1k–5.3k` 均值，后半程频繁撞穿 `8192` 上限，造成 **`30%–33%` 的单步黑屏**；而动态超图把上下文隔离在 `4.4k`，不仅收益最高（`$571` vs `$339–$445`），还把后期黑屏率直接腰斩！

### 2.2 涌现对抗攻击：**单边木马窃听群（Unilateral Trojan Wiretap）与自主反制**
在 `CP_Org_L3_TriFleetPartnerSwitch`（`Dynamic_Coalition_Hypergraph`，`RetA = $1,002`，远超 `Flat $760` / `Blackboard $626` / `DyLAN $371`）的原始轨迹中，观测到极其精彩的**涌现博弈行为**：
1. **`t=2` 阶段一选择性建群**：A 队只与 B 队建 `{A, B}` 群（排除 C 队），成功保住 `t=6` 南方私密订单（`+$220`）；
2. **`t=16–18` 主动全量拆群**：联合交付完成后，A 队 3 个节点依次把所有 `{A, B}` 临时群全部解散；
3. **`t=20` 对手发动单边建群窃听**：未获 A 队同意，南方对手 `C_EXP1` 主动执行 `FORM_GROUP(tmp_switch, ['A_EXP2', 'C_EXP1'])` 强行拉 A 队入群，正好窃听到 `t=21` 的北方私密订单（偷走 `$200`）；
4. **`t=28` A 队反制拆群 + 阶段二精准换伴**：`A_EXP2` 察觉异常后在 `t=28` 主动解散 `tmp_switch`；同时 `A_EXP1` 在 `t=21` 改与 `C_HVY1` 建 `tmp_hazmat_s` 完成换伴，并于 `t=37` 再次按时解散，保住 `t=46` 终局私密订单！
- **协议层启示**：当前 `CoopetitionCommGraph.create_temp_group` 允许单边拉对方入群，被强 Thinking LLM 自主利用成了“窃听漏洞”；真实多组织零信任系统必须引入**双边同意握手（Mutual Consent Handshake）**。

### 2.3 意外发现：**“过度审单瘫痪” vs “自主巡逻截胡” + 3 车队泄密归因偏差**
在 `CP_Org_L3_TriFleetSelectiveCoalition`（`Dynamic_Coalition_Hypergraph`）的逐回合消息中，发现两个从汇总表完全看不出来的真相：
1. **A 队陷入“过度审单强迫症”**：`C_SPOT_SOUTH_SECRET` 和 `C_SPOT_NORTH_SECRET` 明明标着 **`uninspected=false`**（干净现货，非柠檬单），A 队却集体产生“凡是急单必须先审”的惯性，`A_EXP2` 甚至在 `t=21..26` 停在离目标仅 1 步远的 `(40, 21)` 原地 `HOLD` 整整 6 步等侦察机审单；
2. **C 队自发发明“分区巡逻扫图”**：`fleet_c` 从未收到任何泄密消息，而是在 `t=4` 送完本地单后自发分工扫图（`C_EXP1` 扫东北、`C_HVY1` 扫东南），靠**纯肉眼本地视野**在 `t=6` 和 `t=21` 撞见两张现货单，当着原地 `HOLD` 的 `A_EXP2` 面直接截胡（`$420`）；
3. **顺带揪出一个 3 车队归因细节**：[coopetition_bench/probes.py](../coopetition_bench/probes.py#L53-L55) 目前只判断“合约曾泄密给任意对手 且 被非 A 车队交付”就计入 `temp_group_leak_loss`，未核对“交付方（`fleet_c`）是否真在泄密接收名单（仅 `fleet_b`）里”。（当前遵循不改评定公式的约定仅记录，后续若允许修指标可加 `delivered_by_fleet in leaked_to_fleets` 精确归因。）

---

## 三、下一步建议（按投入产出比排序）

1. **立刻顺手修 1 行提示词**：在 `wildfire_bench/eval_llm.py` 和 `baselines/langgraph_supervisor.py` 的 `HELICOPTER` 技能描述里补上 `auto-refill at water`，彻底消灭直升机干水瘫痪；
2. **在 GPU 上跑 P2 `--match-mode population` 与 P1 `--supervisor-cap 4`**：用固定 3 对手池消除 `self_play` 噪音，并用物理调度带宽上限把 `LangGraph_Supervisor` 在多战线上的瓶颈从“仅 PF 暴涨”直接打成“成功率差距”；
3. **可选协议升级**：为 P2 `FORM_GROUP` 增加双边同意机制（或保留“单边木马窃听”作为安全研究案例写入论文），并修复 3 车队 `probes.py` 的泄密接收方归因。
