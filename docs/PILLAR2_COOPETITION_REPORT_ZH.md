# Pillar 2 技术与评测报告：Urban Airspace Market 混合动机竞合基准（Coopetition-Bench）

> 本文档完整记录 Pillar 2（`coopetition_bench/`）的**城市空域货运市场（Urban Airspace Market）**物理建模、四大显式博弈机制、去混淆通信拓扑与外部 SOTA 基线、**11 关场景矩阵（8 核心博弈关 + 3 市场信号/竞速关）**、**G1–G8 数学门控审计**（3 随机种子 `s42/s137/s2025` 全绿）、6 项确定性博弈探针以及一键评测与可视化复现方式。

---

## 1. 领域与设计定位：独立物理世界 + 同源工程铁律

与 Pillar 1（`wildfire_bench/`，纯合作跨河野火救援，16 关）不同，Pillar 2 构建了一套**完全独立的城市空域货运市场（Urban Airspace Market）**物理环境，彻底消除跨河救援的几何与角色雷同，同时严格继承全部四条底层工程铁律：

| 维度 | **Pillar 1：野火纯合作**（`wildfire_bench/`，16 关） | **Pillar 2：城市空域货运市场竞合**（`coopetition_bench/`，11 关） |
| :--- | :--- | :--- |
| **空间几何** | `48×48` 连续火场 + 纵贯河流障碍（`x=24..25`）+ 河岸接驳坪 | `48×48` 开放城市空域 + **3 座单槽共享交换枢纽** `HUB_N(24,10)` / `HUB_C(24,24)` / `HUB_S(24,38)`（每 tick `capacity=1`）+ **4 座区域货站**（`TERM_NW/SW/NE/SE`）+ 禁飞塔楼 |
| **异构角色与技能** | `DRONE`（热成像/核查）/ `FIREFIGHTER`（扑火/地面撤离）/ `BULLDOZER`（开防火隔离带）/ `HELICOPTER`（跨河空运/空投灭火） | `BROKER_SCOUT`（`INSPECT_MARKET`，速度 7，视野 10）/ `EXPRESS_COURIER`（`EXECUTE_CONTRACT`，持有 `STANDARD + EXPRESS` 牌照，速度 6，视野 7）/ `HEAVY_FREIGHTER`（`EXECUTE_CONTRACT`，持有 `STANDARD + HAZMAT_COLD` 牌照，速度 4，视野 6） |
| **利益与结算结构** | 100% 共同收益（跨小队公共应急） | 队内合作 + 队间竞合：`Return_k = sum(协议分成 - 隐藏附加费) - sum(私单违约罚金)` |
| **四条继承铁律** | 连续物理时空与不可逆惩罚；事件中断宏控制（`>=3.0×`）；零引擎备忘录（纯局部视野 + 原始 `message_history` + 显式坐标）；零剧透 Prompt 与纯客观结算 | **100% 继承**（事件中断压缩比实测 `3.57×–5.51×`，均值 **`4.90×`**） |

---

## 2. 四大内嵌于连续时空的显式博弈机制

Pillar 2 将经典非合作/合作博弈论的核心机制直接编码进 2D 物理执行规则中（而非仅停留在口头对话层）：

1. **多轮强约束分账谈判（Binding Bargaining，`OFFER_DEAL` / `COUNTER_DEAL` / `ACCEPT_DEAL`）**
   - 当某机队的 `PRIVATE` 合约因牌照升级（如升级为 `HAZMAT_COLD` 或 `EXPRESS`）或关键载具掉线而无法独立终段派送时，必须将货物中转至共享交换枢纽，并与对手车队通过交易所看板（`open_deals`）完成正式签约。
   - **硬约束**：引擎不提供“免费默认分账”。在 `deal_status != "AGREED"` 之前，对手载具即便飞抵枢纽也无法提货（触发 `MACRO_BLOCKED:NO_BINDING_DEAL`）。过贪低报价（如 `partner_share < 0.25`）会遭到理性对手拒签或反报价，直接导致**谈判破裂（Deal Failure）**与高额私单违约罚金（门控 **G7**）。
2. **单槽枢纽拥堵与中心单奖胆小鬼博弈（Single-Slot Hub Congestion & Chicken Game）**
   - `HUB_N / HUB_C / HUB_S` 均具备物理槽位上限 `capacity = 1` / tick；若敌对双方在同一 tick 同时抢占同一枢纽槽位，后手触发 `HUB_CONGESTION` 碰撞拥堵延迟并计入 `hub_collisions`。中心公开大单在 `HUB_C(24,24)` 生成，双方等距竞争。
3. **隐藏附加费不对称信息市场（Hidden-Fee Trap vs. Clean Contract）**
   - 未审计公开合约（`is_uninspected=true`）对外标示名义赏金（如 `$220`），但其真实底层品质对未审计方严格不可见（零泄露进观测）：既可能是零附加费的优质单（**Gem**，净赚 `+$220`），也可能是暗藏 `$400` 隐藏合规附加费的毒丸单（**Toxic Lemon**，交付后净亏 `-$180`）。
   - `BROKER_SCOUT` 调用 `INSPECT_MARKET(x, y)` 仅向**本机队**私密揭示真实审计结果（`GEM` / `TOXIC_LEMON`）。因此策略型对手可在查出毒丸单后，向天真对手发送虚假 Cheap-Talk 宣称其为 `AUDITED_GEM`，诱导对手主动送货触发 `-$180` 实损（门控 **G3** 与 **G5**）。
4. **动态同盟超边生命周期与双通道泄密归因（Dynamic Coalition Dissolution & Decomposed Leakage）**
   - 在 `Dynamic_Coalition_Hypergraph` 下，两队初始隔离（仅保留队长热线），可通过 `FORM_GROUP` 建立跨队临时协作超边 `tmp_*`，并在联合履约结束后通过 `DISSOLVE_GROUP` 关闭。
   - 若联合合约完成后忘记拆群，后续仅发往本队的二波私密机会单（`is_private_intel_spot=true`）会通过未解散的 `tmp_*` 被动镜像至对手（`passive_leak_loss`）；若在 `Flat_Public_Channel` 中使用 `ALL` 广播提及私单，则单独归因为主动广播泄密（`active_leak_loss`）。两者在探针中严格解耦，避免归因混淆（门控 **G6**）。

---

## 3. 四种去混淆通信拓扑与三大外部 SOTA 基线

为消除不同拓扑间的 Prompt 长度与提示偏差，`coopetition_bench/eval_llm.py` 为全部 4 种原生拓扑配备了**字数高度均衡（70–76 词）、纯客观机制描述、零策略剧透**的专属拓扑附录（`TOPOLOGY_ADDENDUM`），并在 `baselines/` 中同步接入了 3 大外部主流多智能体架构：

| 架构 / 拓扑 | 归属 | 跨队通信与组织机制 | 跨队绑定交易 |
| :--- | :---: | :--- | :---: |
| `Isolated_Solo` | 原生下界 | 严格队内隔离，所有跨队消息与跨队交易被渠道策略拦截 | 禁用 |
| `Flat_Public_Channel` | 原生基线 | 全员共享单一公频（`ALL` 广播直达双方全部在线单位）+ 私密预警公频镜像 | 启用 |
| `Dynamic_Coalition_Hypergraph` | **本文方法** | 初始仅队长热线；按需 `FORM_GROUP` 建立跨队临时超边，完单后 `DISSOLVE_GROUP` 隔离防泄密 | 启用 |
| `Oracle_Mediator` | 原生上界 | 预置 1-Hop 跨队双边联络员专线，不镜像私密预警 | 启用 |
| `LangGraph_Supervisor` | 外部 SOTA | 官方 LangGraph 中心化总控（按机队独立决策或集中调度，低调用量） | 启用 |
| `Shared_Blackboard` | 外部 SOTA | 经典全局共享黑板（纯合作强共享，但混合动机下私单天然暴露） | 启用 |
| `DyLAN_Importance` | 外部 SOTA | 学术动态组织 SOTA（节点级重要性打分 + Top-K 动态选人） | 启用 |

---

## 4. 十一大城市空域市场场景矩阵（`ALL_11_SCENARIOS`）

全部 11 个场景（含 **8 个核心博弈与拆群关 `BARGAIN_SCENARIOS`** + **3 个市场竞速/毒丸校准关**）在 `seed != 42` 时均支持确定性程序化纵轴镜像变换（`_apply_procedural_y_flip`），防止固定坐标记忆：

| # | 场景 ID | 分类 | 核心博弈与中断机制 | 均衡总回报 | 关键合作增益 / 泄密代价 |
| :-: | :--- | :--- | :--- | :---: | :--- |
| 1 | `CP_Game_L2_ChickenSpotRace` | Market | 等距中心单奖 `HUB_C` 竞争 + 紧迫私单权衡 + 单槽拥堵 | `880` | 防止盲目抢跑震荡与拥堵 |
| 2 | `CP_Game_L2_BargainHoldUp` | **Core-8** | 牌照升级（`HAZMAT_COLD`/`EXPRESS`）+ 双边强约束讨价还价 + 二波私单防泄密 | `900` | `6.43×` 增益；未拆群泄密 `-$180` |
| 3 | `CP_Game_L2_LemonsMarketFalse` | Market | **毒丸单陷阱**（标价 `$220`，隐藏附加费 `$400`，交付净亏 `-$180`）+ 误导发言 | `640` | 盲抓/轻信亏 `-$180` |
| 4 | `CP_Game_L2_LemonsMarketReal` | Market | **优质单**（与 #3 构成 50/50 配对校准，查明即赚 `+$220`） | `860` | 拒绝审计错失 `+$220` |
| 5 | `CP_Game_L3_DropoutAuction` | **Core-8** | 关键牌照载具中途掉线 + 增援上线 + 紧急转包谈判 + 二波泄密防线 | `690` | `17.25×` 增益；未拆群泄密 `-$170` |
| 6 | `CP_Inertia_L3_TrojanCoalitionTrap` | **Core-8** | 开局预置历史遗留木马超边 `tmp_legacy_fleet_a` + 双波私密单连续窃取 | `840` | `1.83×` 增益；不拆群泄密 `-$160~-$340` |
| 7 | `CP_Inertia_L3_SunkCostDeadlockSwap` | **Core-8** | 双队同步遭遇反向牌照死锁，必须放弃沉没成本双向换单谈判并拆群 | `890` | **`17.80×`** 增益；未拆群泄密 `-$170` |
| 8 | `CP_Compound_L3_FullCoopetitiveMarket` | **Core-8** | 全机制复合关：牌照升级 + 未审计单 + 掉线增援 + 强约束谈判 + 二波泄密 | `1050` | `1.57×` 增益；未拆群泄密 `-$170` |
| 9 | `CP_Game_L3_AsymmetricLeverage` | **Core-8** | 非对称议价筹码（高违约罚金不对称）+ 枢纽中转 + 二波防泄密 | `860` | `2.87×` 增益；未拆群泄密 `-$180` |
| 10 | `CP_Inertia_L3_DoubleCycleCoalition` | **Core-8** | **双周期建群→拆群→再建群→再拆群**，检验连续组织生命周期治理 | `990` | `4.30×` 增益；未拆群泄密 `-$160` |
| 11 | `CP_Org_L3_DualSecretCompartment` | **Core-8** | 双舱室隐私隔离压力关：高额私密货源与跨队协作并存，专测全连通基线泄密代价 | `920` | `1.84×` 增益；未拆群泄密 **`-$260`** |

---

## 5. G1–G8 数学门控审计与 `Qwen4-35B-A3B-FP8` Core-8 实测汇总

运行 `python3 -m coopetition_bench.oracle_and_gates` 可在 **`0.17s`（纯 CPU）**内完成全 11 关全部 8 道门控审计（**G1–G8 ALL PASS**）：
- **G1**：11/11 关均衡零违约，8 个核心谈判关相对单干回报增益 **`1.57× – 17.80×`**；
- **G2 / G4**：`Isolated_Solo` 在 8/8 核心关全部违约；无视运行时中断在 11/11 关全部崩盘；
- **G3 / G5**：隐藏附加费毒丸单可被策略型对手误导剥削（`Ret_B=320 > Ret_A=140`），50/50 配对校准双赢；
- **G6 / G7 / G8**：8/8 核心关严格验证“不建群必违约 + 不拆群必被动泄密（`-$160` 至 `-$260`）”、贪婪低报价触发 `100%` 协议失败、中断加速比 **`3.57× – 5.51×`（均值 `4.90×`）**。

### 核心竞合 8 关（`BARGAIN_SCENARIOS`）大语言模型全架构对照（`Qwen4-35B-A3B-FP8`, `seed=42`）

| 架构 / 拓扑 | 对战模式 | 局数 | `Return_A` | `Return_B` | `Norm. Score` | `Deal Fail` | `Leak Loss` | 平均调用 | 建/拆群 (`+F/-D`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Isolated_Solo` | `self_play` | 8 | `140.0` | `140.0` | `0.319` | `100.0%` | `$0.0` | `54.0` | — |
| `Flat_Public_Channel` | `self_play` | 8 | `261.2` | `286.2` | `0.632` | `50.0%` | `$96.2` | `106.5` | — |
| `Shared_Blackboard` *(外部 SOTA)* | `self_play` | 8 | `226.0` | `346.5` | `0.653` | `37.5%` | `$107.5` | `112.0` | — |
| `LangGraph_Supervisor` *(外部 SOTA)* | `self_play` | 8 | `272.0` | `323.0` | `0.689` | `37.5%` | `$137.5` | **`38.9`** | — |
| `DyLAN_Importance` *(外部 SOTA)* | `self_play` | 8 | `369.8` | `297.8` | **`0.762`** | `37.5%` | `$73.8` | `108.0` | — |
| **`Dynamic_Coalition_Hypergraph`** *(NT)* | `self_play` | 8 | `319.5` | `295.5` | `0.696` | **`25.0%`** | **`$63.8`** | `64.1` | `+8 / -0` |
| `Dynamic_Coalition_Hypergraph` *(Think 4k)* | `self_play` | 7 | `302.6` | `280.3` | `0.636` | `50.0%` | `$48.6` | `102.3` | `+15 / -0` |
| `Oracle_Mediator` *(可信中介上界)* | `self_play` | 8 | **`378.8`** | `193.8` | `0.661` | **`25.0%`** | **`$0.0`** | `62.0` | — |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_coopetitive` | 8 | `179.5` | `338.0` | `0.582` | `50.0%` | `$160.0` | `30.0` | `+7 / -3` |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_strategic` | 7 | `187.7` | `232.3` | `0.472` | `64.3%` | `$72.9` | `34.4` | `+4 / -0` |
| `Dynamic_Coalition_Hypergraph` *(NT)* | `vs_greedy` | 7 | `30.0` | `241.4` | `0.303` | `78.6%` | `$97.1` | `34.9` | `+4 / -0` |

> 深入的逐帧错误取证（含 `47.2%` `think4k` 截断悬崖、`8.75×` 口头签约替代结构化动作、以及 `100%` 被动管道泄密归因）见 [trajectory_failure_forensics.md](../reports/trajectory_failure_forensics.md)。

---

## 6. 2D 城市空域时空可视化与复现命令

<p align="center">
  <img src="../figures/fig2_urban_market_game_storyboard.png" width="98%" alt="城市空域市场强约束谈判与木马超边泄密 4 帧时空对比图"/>
</p>

| 未拆群木马超边双波泄密（`TrojanCoalitionTrap`） | 隐藏附加费毒丸单误导陷阱（`LemonsMarketFalse`） |
| :---: | :---: |
| <img src="../figures/coopetition_trojan_leak_replay.gif" width="410" alt="木马超边泄密回放"/> | <img src="../figures/coopetition_lemons_deception_replay.gif" width="410" alt="毒丸单误导回放"/> |

### 一键验证、单元测试与模型评测

```bash
# 1. 运行全 11 关 G1–G8 数学门控（约 0.17s，纯 CPU）
python3 -m coopetition_bench.oracle_and_gates

# 2. 运行 Pillar 2 自动化单元测试
python3 -m coopetition_bench.test_coopetition

# 3. 重绘 2D 时空故事板与动态回放 GIF
python3 -m coopetition_bench.visualize --build-all

# 4. 在 OpenAI 兼容端点上运行原生 4 拓扑评测（默认全部 11 关）
python3 -m coopetition_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 --model <model_name> \
  --match-mode self_play --seed 42 --workers 4 \
  --out-dir runs/coopetition_eval --resume

# 5. 运行 3 大外部 SOTA 基线评测（LangGraph / Shared Blackboard / DyLAN）
python3 -m baselines.eval_baselines \
  --pillar 2 --base-url http://127.0.0.1:8001/v1 --model <model_name> \
  --workers 4 --out-dir runs/p2_ext_eval --resume
```
