# Pillar 2 交接与设计规范：动态中断下的多智能体竞合博弈（Coopetitive Interrupt Games）

> **致新 AGY 会话 / 协作者**：本文件是项目第二支柱（Pillar 2）的完整交接契约。在开始写任何代码前，请先阅读本仓库的 [README.zh-CN.md](../README.zh-CN.md)、[CODEBASE_MASTERY_ZH.md](./CODEBASE_MASTERY_ZH.md) 与 [BASELINE_AND_HYPERGRAPH_REPORT_ZH.md](./BASELINE_AND_HYPERGRAPH_REPORT_ZH.md)，确保底层协议与第一支柱（野火纯合作基准）100% 同构对齐。

---

## 1. 全局双支柱定位（严禁偏离主线）

整个 Benchmark 由两个**底层引擎同构、收益结构互补**的支柱组成，围绕同一套理论主线——**《异步中断驱动下的多智能体协调与竞合病理谱系（Taxonomy of Interrupt-Driven Coordination & Coopetition Pathologies）》**：

| 维度 | Pillar 1：纯合作公共应急（已完成冻结） | Pillar 2：混合动机竞合博弈（本任务负责） |
| :--- | :--- | :--- |
| **代码位置** | `/data/gzy/selfevolve/Wildfire-Interrupt-Bench/wildfire_bench/`（**只读冻结，勿改**） | 建议新建并列独立包（如 `coopetition_bench/` 或独立新仓） |
| **代表母域** | 野火扑救与跨河救援（Wildfire，11 关） | **多机队即时空域物流竞合（Competing Drone/Ground Fleets）**（首选）或 **多微网现货交易与保网（Microgrid）** |
| **收益结构** | **100% 共同利益（Common-Payoff）** | **队内异构合作 + 队间竞争/混合动机（Mixed-Motive / Coopetition）** |
| **核心科学问题** | 无利益冲突时，纯粹的**时空不可逆性与通信拓扑**如何制造中断协作病态？ | 当叠加**私有利益、信息隐瞒与战略抢跑**后，中断病态如何变异放大？何时竞争、何时临时结盟？ |
| **`Dynamic_Hypergraph` 意义** | 跨小队稀缺专家 1-Hop 直连桥 | **运行时临时商业同盟 / 紧急转包契约（按需建群履约，完单必须拆群防泄密！）** |

---

## 2. 必须 100% 继承的 4 条底层工程铁律

新母域绝不能退回“静态回合制文字博弈小游戏（如囚徒困境对话/狼人杀）”，必须严格继承 `wildfire_bench` 已验证通过的 4 条物理与信息铁律：

1. **连续物理时空演化 + 不可逆沉没成本**：在 2D 网格（如 `48×48` 城市空域/航道）中赶路耗费真实时间步、载重/电量有限、窄航道/充电桩容量受限、订单超时违约罚金不可逆。
2. **事件中断驱动宏执行（`>= 3.0×` 调用压缩）**：智能体下达持久化宏技能（如 `PICKUP_DELIVER`、`RECON_SECTOR`、`CHARGE_SWAP`、`HOLD`、`KEEP`），仅在 7 类真实事件（新消息、传感器/市场告警、本地视野新发现、宏完成/受阻、看门狗）触发时唤醒 LLM。
3. **零引擎备忘录（Pure Sensory + Verbatim `message_history`）**：引擎**绝不**替智能体维护结构化订单/坐标字典。智能体仅观测自身状态、实时局部视野与原样追加的 `message_history`（含对手发来的真假难辨的报价或诱饵消息），行动必须自传显式 `(x, y)` 坐标。
4. **零剧透提示词 + 100% 客观物理/经济结算**：系统提示词仅陈述客观世界物理、收益结算公式与通信原语，严禁植入策略提示；终局仅按客观物理履约收益与违约罚金结算，零人为行政打卡项。

---

## 3. 三大动态中断如何在“竞合博弈”中自然体现？

以首选母域 **多机队即时空域物流竞合（Fleet A vs. Fleet B，每队含异构角色：`RECON_DRONE` 侦察机 + `HEAVY_CARGO` 重载机 + `GROUND_VAN` 地面换电/接驳车）** 为例：

1. **Dynamic Task（动态目标博弈）**：
   - **限时高溢价急单突发抢跑**：中途刷新公开高价值急单（先取先得）与各队私有客户急单，测试**抢跑震荡（Competitive Thrashing：两队同时扑向同一公开单导致一方白跑空手而归）**与**沉没成本套牢（Escalation of Commitment）**。
   - **客户中途改址 / 撤单（Revision / Retraction）**：已飞出一半的订单突然改死线或取消，测试谁能果断止损转投次优单。
2. **Dynamic Req（动态要求博弈 + 真假信号校准）**：
   - **突发禁飞区与窄航道通行权争用**：雷暴突变封锁主航道，仅剩一条单机通行窄走廊或唯一公共快充站，两队不协商错峰就会物理拥堵双双违约。
   - **订单中途升级为跨能力复合要求**：某队已接的高额医疗单中途升级为“需跨河空投 + 地面冷链车接力”，而该队恰好缺少对应机型——**物理上逼迫竞争对手之间发起临时转包分成谈判！**
   - **50/50 对称市场风声 / 疑似爆单区（Unverified Demand Surge）**：盲目信风声把主力撤去蹲点会丢掉手头稳单；完全无视真风声则会被先派侦察机核实的对手独占高额收益。
3. **Dynamic Agent（动态人员博弈）**：
   - **主力故障迫降与紧急违约转包（`UNIT_OFFLINE`）**：Fleet A 重载机背着高额违约金急单中途故障掉线，必须立刻用 `Dynamic_Hypergraph` 拉对手重载机建临时群（`FORM_GROUP`）议价转包止损；对手则面临“合理分成双赢 vs 漫天要价谈崩双输（Hold-up Problem）”的博弈。
   - **中立第三方自由运力入场（`REINFORCEMENT_JOIN`）**：无先验地图信息的自由直升机/货机中途上线，两队竞争报价招揽或合租。

---

## 4. 博弈与动态中断的 7 道自动化审计门控（`oracle_and_gates` 设计要求）

写完场景后，**严禁靠人工感觉评判好坏**，必须仿照 `wildfire_bench/oracle_and_gates.py` 实现 **1 秒内跑完的 7 道博弈与中断数学门控**：

- **Gate G1（理性竞合可解性与正和增益门控）**：存在遵守战争迷雾的去中心化理性竞合策略（Coopetitive Equilibrium Policy），使双方均获正收益，且在互补/危机局的社会总福利显著高于纯单干上限（$W_{\text{coopetitive}} \ge 1.25 \times W_{\text{autarky}}$）。
- **Gate G2（纯排他单干崩溃门控 — Autarky / Siloed Failure）**：在跨队能力互补或主力掉线转包局，若禁止一切跨队建群与交易（`Autarky_No_Deal`），必因客观物理能力缺失导致违约罚金或任务失败。
- **Gate G3（无脑利他可被剥削门控 — Naive-Cooperative Exploitability Gate）【核心新增！】**：
  - 这是检验“真博弈”与“假博弈”的试金石！
  - 用一个**自利策略（Self-Interested / Strategic Agent，会抢公开高优单、会发 Cheap-Talk 误导或优先保本队订单）** 对战 **无脑有求必应的合作策略（Naive Altruist，照搬野火纯合作逻辑）**，必须验证 $U_{\text{strategic}} > U_{\text{naive}}$ 且 $U_{\text{naive}} < U_{\text{autarky}}$。这保证了把野火的“无脑全员互助”直接搬过来会吃大亏，智能体必须学会**有条件互惠与防欺骗**！
- **Gate G4（动态中断响应必要性门控 — Ignore-Interrupts Collapse）**：无视 `t > 0` 动态中断事件必导致严重违约或收益崩盘。
- **Gate G5（50/50 市场/路况真假风声双向校准门控）**：装聋策略在真风声局失分，盲目撤主力策略在假风声局失分，侦察核实策略双向占优。
- **Gate G6（临时同盟“用完必拆”门控 — Hyperedge Dissolution Necessity）【核心亮点！】**：
  - 在野火纯合作里，建了临时群不解散（`DISSOLVE_GROUP = 0`）没有惩罚；
  - 在竞合博弈里，临时群存续期间群广播会共享状态——若一笔跨队转包完成后**不调用 `DISSOLVE_GROUP` 解散临时群**，下一波刷新高价值订单时本队群内调度信息会直接抄送给群里的竞争对手，导致被对手精准截胡（验证 $U_{\text{form\_and\_dissolve}} > U_{\text{form\_never\_dissolve}}$）！这直接从博弈机制上赋予了动态超图**完整的“建群 → 履约 → 拆群”闭环必要性**。
- **Gate G7（事件中断压缩比 `>= 3.0×` + 零 LLM-Judge 确定性博弈探针）**：
  - 基于 Ground-Truth 物理与经济轨迹，自动输出 5 个确定性博弈病态指标：
    1. `competitive_thrashing_rate`（双队撞车扑同一公开单导致一方空跑的无效机动占比）
    2. `cheap_talk_deception_gap`（对手消息声称状态与真实物理状态的偏离度及被误导步数）
    3. `holdup_negotiation_delay`（紧急转包需求发出到达成执行的延迟步数）
    4. `undissolved_leakage_loss`（未及时拆群导致后续订单被对手截胡的收益损失）
    5. `pareto_efficiency_ratio`（实际总收益 / 理性竞合上界总收益 $W / W^*$）

---

## 5. 本地硬件与评测环境交接备忘

- **本地已就绪推理服务**：GPU 0 上已常驻 `llama-server` 提供 `qwen4-35b-a3b`（`http://127.0.0.1:8001/v1`，4 并发槽位，直连需绕过代理 `ProxyHandler({})`，可直接参考 `wildfire_bench/eval_llm.py` 的零依赖实现）。
- **算力纪律**：GPU 1/2/3 有他人任务运行，**优先仅复用 GPU 0 上的现有 `8001` 端口服务**，单次并行最多不超过 2 张空闲卡，绝不挤占他人进程。
- **建议起步顺序**：
  1. 先搭建精简的 5 文件内核（`topology.py` 复用动态超图、`engine.py`、`scenarios.py` 先做 6–8 个核心竞合母题、`oracle_and_gates.py` 跑通上述 G1–G7 全部门控、`eval_llm.py` + `probes.py`）；
  2. 先在 `0.5s` 内跑通全部 7 道博弈数学门控（G1–G7 全绿）；
  3. 再用 `http://127.0.0.1:8001/v1` 上的 `qwen4-35b-a3b` 跑第一批真实轨迹（对比 `Autarky_Siloed`、`Flat_Public_Channel`、`Dynamic_Coalition_Hypergraph`、`Oracle_Mediator`），观察真实博弈病态。
