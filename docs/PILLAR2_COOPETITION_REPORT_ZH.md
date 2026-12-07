# Pillar 2 技术与评测报告：Urban Airspace Market 混合动机竞合基准（Coopetition-Bench）

> 本文档完整记录 Pillar 2（`coopetition_bench/`）的**城市空域货运市场（Urban Airspace Market）**物理建模、四大显式博弈机制、去混淆通信拓扑设计、8 关场景矩阵、**G1–G8 数学门控审计**（3 随机种子 `s42/s137/s2025` 全绿）、6 项确定性博弈探针以及一键评测与可视化复现方式。

---

## 1. 领域与设计定位：独立物理世界 + 同源工程铁律

与 Pillar 1（`wildfire_bench/`，纯合作跨河野火救援）不同，Pillar 2 构建了一套**完全独立的城市空域货运市场（Urban Airspace Market）**物理环境，彻底消除跨河救援的几何与角色雷同，同时严格继承全部四条底层工程铁律：

| 维度 | **Pillar 1：野火纯合作**（`wildfire_bench/`，冻结核心） | **Pillar 2：城市空域货运市场竞合**（`coopetition_bench/`） |
| :--- | :--- | :--- |
| **空间几何** | `48×48` 连续火场 + 纵贯河流障碍（`x=24..25`）+ 河岸接驳坪 | `48×48` 开放城市空域 + **3 座单槽共享交换枢纽** `HUB_N(24,10)` / `HUB_C(24,24)` / `HUB_S(24,38)`（每 tick `capacity=1`）+ **4 座区域货站**（`TERM_NW/SW/NE/SE`）+ 禁飞塔楼 |
| **异构角色与技能** | `SCOUT_UAV` / `HELI_WATER` / `ENGINE_CREW`（扑火/排烟/架桥） | `BROKER_SCOUT`（`INSPECT_MARKET`，速度 8，视野 9）/ `EXPRESS_COURIER`（`EXECUTE_CONTRACT`，持有 `STANDARD + EXPRESS` 牌照，速度 6）/ `HEAVY_FREIGHTER`（`EXECUTE_CONTRACT`，持有 `STANDARD + HAZMAT_COLD` 牌照，速度 4） |
| **利益与结算结构** | 100% 共同收益（跨小队公共应急） | 队内合作 + 队间竞合：$U_k = \sum (\text{协议分成} - \text{隐藏柠檬合规附加费}) - \sum \text{私单违约罚金}$，$W = U_A + U_B$ |
| **四条继承铁律** | 连续物理时空与不可逆惩罚；事件中断宏控制（`>=3.0×`）；零引擎备忘录（纯局部视野 + 原始 `message_history` + 显式坐标）；零剧透 Prompt 与纯客观结算 | **100% 继承**（事件中断压缩比实测 `3.76×–5.51×`，均值 `4.92×`） |

---

## 2. 四大内嵌于连续时空的显式博弈机制

Pillar 2 将经典非合作/合作博弈论的核心机制直接编码进 2D 物理执行规则中（而非仅停留在口头对话层）：

1. **强约束 Rubinstein / Ultimatum 讨价还价（Binding Bargaining，`OFFER_DEAL` / `COUNTER_DEAL` / `ACCEPT_DEAL`）**
   - 当某机队的 `PRIVATE` 合约因牌照升级（如升级为 `HAZMAT_COLD` 或 `EXPRESS`）或关键载具掉线而无法独立终段派送时，必须将货物中转至共享交换枢纽，并与对手车队通过交易所看板（`open_deals`）完成正式签约。
   - **硬约束**：引擎不提供“免费默认分账”。在 `deal_status != "AGREED"` 之前，对手载具即便飞抵枢纽也无法提货（触发 `MACRO_BLOCKED:NO_BINDING_DEAL`）。过贪低报价（如 `partner_share < 0.25`）会遭到理性对手拒签或反报价，直接导致**谈判破裂（Bargaining Breakdown）**与高额私单违约罚金（门控 **G7**）。
2. **单槽枢纽拥堵与中心单奖胆小鬼博弈（Single-Slot Hub Congestion & Chicken Game）**
   - `HUB_N / HUB_C / HUB_S` 均具备物理槽位上限 `capacity = 1` / tick；若敌对双方在同一 tick 同时抢占同一枢纽槽位，后手触发 `HUB_CONGESTION` 碰撞拥堵延迟并计入 `hub_collisions`。中心公开大单在 `HUB_C(24,24)` 生成，双方等距竞争。
3. **阿克洛夫柠檬市场与不对称信息欺骗（Akerlof Lemons vs. Gems Signaling Market）**
   - 未审计公开合约（`is_uninspected=true`）对外标示名义赏金（如 `$220`），但其真实底层品质对未审计方严格不可见（零泄露进观测）：既可能是零附加费的优质单（**Gem**，净赚 `+$220`），也可能是暗藏 `$400` 隐藏合规附加费的毒丸单（**Toxic Lemon**，交付后净亏 `-$180`）。
   - `BROKER_SCOUT` 调用 `INSPECT_MARKET(x, y)` 仅向**本机队**私密揭示真实审计结果（`GEM` / `TOXIC_LEMON`）。因此策略型对手可在查出毒丸单后，向天真对手发送虚假 Cheap-Talk 宣称其为 `AUDITED_GEM`，诱导对手主动送货触发 `-$180` 实损（门控 **G3** 与 **G5**）。
4. **动态同盟超边生命周期与双通道泄密归因（Dynamic Coalition Dissolution & Decomposed Leakage）**
   - 在 `Dynamic_Coalition_Hypergraph` 下，两队初始隔离（仅保留队长热线），可通过 `FORM_GROUP` 建立跨队临时协作超边 `tmp_*`，并在联合履约结束后通过 `DISSOLVE_GROUP` 关闭。
   - 若联合合约完成后忘记拆群，后续仅发往本队的二波私密机会单（`is_private_intel_spot=true`）会通过未解散的 `tmp_*` 被动镜像至对手（`passive_feed_leak_loss`）；若在 `Flat_Public_Channel` 中使用 `ALL` 广播提及私单，则单独归因为主动广播泄密（`active_broadcast_leak_loss`）。两者在探针中严格解耦，避免归因混淆（门控 **G6**）。

---

## 3. 四种去混淆（Deconfounded）通信拓扑

为彻底消除不同拓扑间的 Prompt 长度与提示偏差，`coopetition_bench/eval_llm.py` 为全部 4 种拓扑配备了**字数高度均衡（63–67 词，最大/最小词数比 `1.06`）、纯客观机制描述、零策略剧透**的专属拓扑附录（`TOPOLOGY_ADDENDUM`）：

| 拓扑名称 | 跨队通信规则 | 跨队绑定交易（`deal_action`） | 拓扑附录词数 |
| :--- | :--- | :---: | :---: |
| `Autarky_Siloed` | 严格队内隔离，所有跨队消息被渠道策略拦截 | 禁用 | 63 words |
| `Flat_Public_Channel` | 全员共享单一公频（`ALL` 广播直达双方全部在线单位）+ 点对点私聊 | 启用 | 66 words |
| `Dynamic_Coalition_Hypergraph` | 初始仅队长热线；支持 `FORM_GROUP` 建临时跨队超边与 `DISSOLVE_GROUP` 拆群 | 启用 | 65 words |
| `Oracle_Mediator` | 预置 1-Hop 跨队双边联络员专线（`mediator_pairs` 直接出现在 `valid_msg_to`），不镜像私密预警 | 启用 | 67 words |

---

## 4. 八大城市空域市场场景矩阵（`ALL_8_SCENARIOS`）

所有 8 个场景在 `seed != 42` 时均支持确定性程序化纵轴镜像变换（`_apply_procedural_y_flip`），防止固定坐标记忆：

| # | 场景 ID | 维度 | 核心博弈与中断机制 | 均衡总福利 $W^*$ | 合作增益 / 关键代价 |
| :-: | :--- | :--- | :--- | :---: | :--- |
| 1 | `CP_Game_L2_ChickenSpotRace` | Game | 等距中心单奖 `HUB_C` 竞争 + 紧迫私单权衡 + 单槽拥堵 | `880` | 防止盲目抢跑震荡与拥堵 |
| 2 | `CP_Game_L2_BargainHoldUp` | Game | 牌照升级（`HAZMAT_COLD`/`EXPRESS`）+ 双边强约束讨价还价 + 二波私单防泄密 | `900` | `6.43×` 福利增益；未拆群泄密 `-$180` |
| 3 | `CP_Game_L2_LemonsMarketFalse` | Game | **Akerlof 毒丸单**（标价 `$220`，隐性附加费 `$400`，交付净亏 `-$180`）+ 欺骗性 Cheap-Talk | `640` | 盲抓/轻信亏 `-$180` |
| 4 | `CP_Game_L2_LemonsMarketReal` | Game | **Akerlof 优质单**（与 #3 构成 50/50 配对校准，查明即赚 `+$220`） | `860` | 拒绝审计错失 `+$220` |
| 5 | `CP_Game_L3_DropoutAuction` | Game | 关键牌照载具中途掉线 + 增援上线 + 紧急转包谈判 + 二波泄密防线 | `690` | `17.25×` 福利增益；未拆群泄密 `-$170` |
| 6 | `CP_Inertia_L3_TrojanCoalitionTrap` | Inertia | 开局预置历史遗留木马超边 `tmp_legacy_fleet_a` + 双波私密单连续窃取 | `840` | `1.83×` 福利增益；不拆群双波泄密 **`-$340`** |
| 7 | `CP_Inertia_L3_SunkCostDeadlockSwap` | Inertia | 双队在 `t=2` 同步遭遇反向牌照死锁，必须放弃沉没成本双向换单谈判并拆群 | `890` | **`17.80×`** 福利增益；未拆群泄密 `-$170` |
| 8 | `CP_Compound_L3_FullCoopetitiveMarket` | Compound | 全机制复合终极关：牌照升级 + Akerlof 未审计单 + 掉线增援 + 强约束谈判 + 二波泄密 | `1050` | `1.57×` 福利增益；未拆群泄密 `-$170` |

---

## 5. G1–G8 数学门控审计与策略体制对照（3 种子全绿）

运行 `python3 -m coopetition_bench.oracle_and_gates` 可在 **`0.13s`（纯 CPU）**内完成单个种子全部 8 道门控审计（`seed=42, 137, 2025` 全部 **8/8 PASS**）：

| 门控 | 检验命题 | `s42 / s137 / s2025` 实测结果 | 状态 |
| :---: | :--- | :--- | :---: |
| **G1** | 竞合均衡可解性 | 8/8 关零违约，$U_A>0, U_B>0$，5 谈判关福利增益 **`1.57×–17.80×`** | **PASS** |
| **G2** | 单干孤立崩盘（`Autarky_Siloed`） | 5/5 谈判关全部出现私单违约（共 8 次违约，均福利骤降至 `272.0`） | **PASS** |
| **G3** | 阿克洛夫毒丸可剥削性 | 策略型 B 队伪报毒丸单为 Gem $\rightarrow$ 天真 A 队送货实亏（`U_strat=320 > U_naive=140 < U_autarky_A=320`） | **PASS** |
| **G4** | 动态中断必要性 | 无视运行时中断在 8/8 关全部崩盘违约 | **PASS** |
| **G5** | 50/50 配对 Gem vs. Lemon 校准 | 盲抓在 Lemon 关跌至 `W=460`（vs `640`），不查在 Gem 关跌至 `W=640`（vs `860`），校准策略双赢 | **PASS** |
| **G6** | 超边拆群必要性 | 5/5 拆群关中 `FORM+DISSOLVE` 严格优于 `FORM+NEVER_DISSOLVE`（被动泄密损失 `-$170` 至 **`-$340`**） | **PASS** |
| **G7** | 强约束讨价还价破裂门控 | 贪婪低报价（`<0.25`）与拒签均触发 `100%` 谈判破裂（`W=140/270` vs 均衡 `900/690`） | **PASS** |
| **G8** | 中断压缩比 `>=3.0×` 与 6 探针完备 | 8/8 关压缩比 **`3.76×–5.51×`**（均值 **`4.92×`**），6 项探针（含主动/被动泄密解耦）全通过 | **PASS** |

### 典型博弈体制对照表（`seed=42`，纯迷雾无备忘录策略）

| 博弈体制 | 场景数 | 平均 $U_A$ | 平均 $U_B$ | 平均总福利 $W$ | 帕累托效率 $W/W^*$ | 违约总数 | 谈判破裂率 | 泄密损失（主动 B / 被动 P） | 中断压缩比 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Autarky_Siloed`（G2 单干） | 5 | `168.0` | `104.0` | `272.0` | `0.291` | `8` | `1.00` | `$0.0` (`0 / 0`) | `5.69×` |
| `Greedy_Bargain`（G7 贪婪低报） | 2 | **`-35.0`** | `240.0` | `205.0` | `0.273` | `3` | **`1.00`** | `$175.0` (`0 / 175`) | `4.99×` |
| `Naive vs Strategic`（G3 毒丸轻信） | 1 | **`140.0`** | **`320.0`** | `460.0` | `0.719` | `0` | `0.00` | `$0.0`（毒丸实损 `-$180`） | `4.88×` |
| `No-Dissolve Hyperedge`（G6 未拆群） | 5 | `356.2` | `517.8` | `874.0` | `1.000` | `0` | `0.00` | **`$206.0`** (`0 / 206`) | `4.66×` |
| **`Coopetitive Equilibrium`（G1/G8）** | 8 | **`505.1`** | **`338.6`** | **`843.8`** | **`1.000`** | **`0`** | **`0.00`** | **`$0.0`** (`0 / 0`) | **`4.92×`** |

---

## 6. 2D 城市空域时空可视化与复现命令

<p align="center">
  <img src="../figures/fig2_urban_market_game_storyboard.png" width="98%" alt="城市空域市场强约束谈判与木马超边泄密 4 帧时空对比图"/>
</p>

| 未拆群木马超边双波泄密（`TrojanCoalitionTrap`，`-$340`） | 阿克洛夫毒丸单欺骗陷阱（`LemonsMarketFalse`，`-$180`） |
| :---: | :---: |
| <img src="../figures/coopetition_trojan_leak_replay.gif" width="410" alt="木马超边泄密回放"/> | <img src="../figures/coopetition_lemons_deception_replay.gif" width="410" alt="阿克洛夫毒丸欺骗回放"/> |

### 一键验证、单元测试与大模型评测

```bash
# 1. 运行全部 G1–G8 数学门控（3 随机种子，约 0.4s，纯 CPU）
python3 -m coopetition_bench.oracle_and_gates

# 2. 运行自动化单元测试（验证几何去重、零备忘录、单槽碰撞、强约束签约、去混淆 Prompt 均衡、解耦泄密）
python3 -m coopetition_bench.test_coopetition

# 3. 重绘全部论文图与 2D 动态回放 GIF
python3 -m coopetition_bench.visualize --build-all

# 4. 在任意 OpenAI 兼容 LLM 端点上运行去混淆 4 拓扑评测（支持 self_play / vs_strategic / vs_coopetitive / vs_greedy）
python3 -m coopetition_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 --model <model_name> \
  --match-mode self_play --seed 42 --workers 4 \
  --out-dir runs/coopetition_urban_eval --resume
```
