# Wildfire-Interrupt-Bench & Coopetition-Bench

**双支柱具身多智能体基准测试（共 27 关）：面向异步运行时中断下的纯合作协调与城市空域混合动机竞合博弈。**

[English README](./README.md) | [**10 分钟全仓指南**](./docs/CODEBASE_MASTERY_ZH.md) | [**Pillar 2 竞合博弈报告**](./docs/PILLAR2_COOPETITION_REPORT_ZH.md) | [**330 局轨迹与错误取证报告**](./reports/trajectory_failure_forensics.md) | [**交互式 HTML 总报告**](./reports/benchmark_report.html) | [**团队协作规范**](./CONTRIBUTING.md)

---

<p align="center">
  <img src="./figures/fig1_dual_pillar_overview.png" width="96%" alt="双支柱实证总览图"/>
</p>

## 1. 双支柱科学定位与四条工程铁律

两套支柱共享完全一致的**四条具身工程铁律**，却建立在**两套截然不同的独立物理世界**之上，用于严格剥离**异步中断、通信拓扑、思考深度与显式博弈动机**对多智能体协作的影响：

| 维度 | **Pillar 1：纯合作跨河野火**（`wildfire_bench/`，16 关） | **Pillar 2：混合动机城市空域市场**（`coopetition_bench/`，11 关） |
| :--- | :--- | :--- |
| **物理世界与角色** | `48×48` 火场 + 河流屏障（`x=24..25`），多达 4 小队 / 14 单位：`DRONE` / `FIREFIGHTER` / `BULLDOZER` / `HELICOPTER` | `48×48` 开放空域 + **3 座单槽共享交换枢纽**（`HUB_N/C/S`，`capacity=1`）+ **4 座区域货站** + 异构牌照载具（`BROKER_SCOUT`、`EXPRESS_COURIER`、`HEAVY_FREIGHTER`） |
| **收益结构** | 100% 共同利益（跨小队公共应急） | 队内合作 + 队间竞合：`Return_k = sum(协议分成 - 隐藏附加费) - sum(私单违约罚金)` |
| **核心中断与博弈机制** | `DynamicTask`（EDF 抢占）、`DynamicReq`（树冠火与 50/50 烟雾校准）、`DynamicAgent`（掉线/增援）、`Org`（多战线隔离/断联）、`Pathology`（沉没成本/噪声干扰/中断风暴）、`Scale`（14 单位） | **四大绑定博弈机制**：(1) 多轮强约束讨价还价（`OFFER_DEAL`/`COUNTER_DEAL`/`ACCEPT_DEAL`）、(2) 单槽枢纽拥堵与中心竞速、(3) 隐藏附加费毒丸单 vs. 优质单不对称信息市场、(4) 动态同盟超边生命周期（`FORM_GROUP` 建群履约 + `DISSOLVE_GROUP` 拆群防被动泄密） |
| **对比拓扑与外部 SOTA** | 原生 4 拓扑：`Siloed_3Hop`、`Flat_Broadcast`、`Dynamic_Hypergraph`、`Oracle_Bridge_1Hop` + 3 大外部 SOTA：`LangGraph_Supervisor`、`Shared_Blackboard`、`DyLAN_Importance` | 原生 4 拓扑：`Isolated_Solo`、`Flat_Public_Channel`、`Dynamic_Coalition_Hypergraph`、`Oracle_Mediator`（等长去混淆 Prompt）+ 3 大外部 SOTA：`LangGraph_Supervisor`、`Shared_Blackboard`、`DyLAN_Importance` |
| **数学质量门控** | **全 16 关 7/7 门控全绿**（`0.7s`，纯 CPU）：可解性、断网=0%、无视中断=0%、50/50 校准、EDF、`>=3.0×` 压缩比 | **全 11 关 G1–G8 门控全绿**（`0.17s`，纯 CPU，多随机种子）：`1.57×–17.80×` 增益、单干崩盘、G3 毒丸可剥削、G6 建/拆群双侧必要、G7 谈判破裂、`3.57×–5.51×` 加速比 |

---

## 2. 核心博弈病理：2D 城市空域时空还原

<p align="center">
  <img src="./figures/fig2_urban_market_game_storyboard.png" width="98%" alt="城市空域市场强约束谈判与木马超边泄密 4 帧时空对比图"/>
</p>

| 木马超边未拆群双波泄密（`CP_Inertia_L3_TrojanCoalitionTrap`） | 隐藏附加费毒丸单欺骗陷阱（`CP_Game_L2_LemonsMarketFalse`） |
| :---: | :---: |
| <img src="./figures/coopetition_trojan_leak_replay.gif" width="420" alt="木马超边泄密回放"/> | <img src="./figures/coopetition_lemons_deception_replay.gif" width="420" alt="毒丸单误导回放"/> |
| 双方在 `HUB_C` 通过 `OFFER_DEAL` -> `ACCEPT_DEAL` 完成强约束合作，但 A 队未解散历史超边 `tmp_legacy_fleet_a`，导致后续私密单被动镜像泄密被对手物理抢走。 | 侦察代理 `B_SC1` 查明 `C_MYSTERY` 为暗藏 `$400` 附加费的毒丸单后发送误导消息，诱导天真 A 队送货实亏 `-$180`。 |

---

## 3. 标准 330 局双支柱实测结果（`Qwen4-35B-A3B-FP8`，`seed=42`）

### Pillar 1：野火纯合作（7 种架构 × 非思考 / 自适应 3k / 全思考 3k，共 224 局）

| 通信拓扑 / 架构 | 思考模式 | 场景数 | 严格成功率 (SR) | 平均进度 | 平均调用 | 截断率 | 动态群 (`+F/-D`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Siloed_3Hop` | 非思考 | 14 | `0 / 14 (0.0%)` | `0.826` | `89.9` | `1.8%` | — |
| `Dynamic_Hypergraph` | 非思考 | 14 | `3 / 14 (21.4%)` | `0.872` | `90.7` | `1.3%` | `+4 / -2` |
| `Flat_Broadcast` | 非思考 | 14 | `5 / 14 (35.7%)` | `0.815` | `82.6` | `2.2%` | — |
| `Oracle_Bridge_1Hop` | 非思考 | 14 | `7 / 14 (50.0%)` | `0.888` | `77.3` | `2.4%` | — |
| `Dynamic_Hypergraph` | 自适应 3k | 14 | `6 / 14 (42.9%)` | `0.984` | `80.8` | `6.5%` | `+54 / -27` |
| `Flat_Broadcast` | 自适应 3k | 14 | `10 / 14 (71.4%)` | `0.983` | `73.9` | `2.0%` | — |
| `Siloed_3Hop` | 全思考 3k | 16 | `5 / 16 (31.2%)` | `0.968` | `99.9` | `1.9%` | — |
| `DyLAN_Importance` *(外部 SOTA)* | 全思考 3k | 16 | `8 / 16 (50.0%)` | `0.983` | `83.3` | `5.8%` | — |
| `Shared_Blackboard` *(外部 SOTA)* | 全思考 3k | 16 | `9 / 16 (56.2%)` | `0.976` | `70.9` | `5.2%` | — |
| `Oracle_Bridge_1Hop` | 全思考 3k | 16 | `9 / 16 (56.2%)` | `0.986` | `76.8` | `2.0%` | — |
| `LangGraph_Supervisor` *(外部 SOTA)* | 全思考 3k | 16 | `10 / 16 (62.5%)` | `0.945` | **`20.7`** | `9.4%` | — |
| `Flat_Broadcast` | 全思考 3k | 16 | **`11 / 16 (68.8%)`** | `0.973` | `83.8` | `2.2%` | — |
| **`Dynamic_Hypergraph`（本文）** | 全思考 3k | 16 | **`11 / 16 (68.8%)`** | **`0.988`** | `80.2` | `5.8%` | **`+70 / -36`** |

### Pillar 2：城市空域市场（核心竞合 8 关，7 种架构 + 非对称对手模式）

| 架构 / 拓扑 | 对战模式 | 局数 | `Return_A` | `Return_B` | `Norm. Score` | `Deal Fail` | `Leak Loss` | 平均调用 | 动态群 (`+F/-D`) |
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

> 全量 330 局逐帧错因深度剖析（思考截断悬崖、无人机死抠提示词以为不能飞与无状态失忆、同帧空间扎堆、8.75× 口头空谈、100% 被动管道泄密）详见 [reports/trajectory_failure_forensics.md](./reports/trajectory_failure_forensics.md)。

---

## 4. 一键验题、单元测试、取证与模型评测

```bash
# 1. 验证双支柱全 27 关全部 15 道数学门控（< 1s，纯 CPU 零依赖）
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates

# 2. 运行全仓自动化单元与不变量测试
python3 -m unittest bench_tools/test_bench_tools.py baselines/test_baselines.py coopetition_bench/test_coopetition.py

# 3. 离线运行 330 局全量轨迹取证引擎（零 GPU）
python3 -m bench_tools.trajectory_forensics

# 4. 查看任意 Pillar 1 运行目录的中文战报速览
python3 -m wildfire_bench.replay_summary runs/p1_fp8_think3k_s42/

# 5. 一键重绘论文对比图与城市空域市场 2D 动态回放 GIF
python3 -m coopetition_bench.visualize --build-all
python3 -m bench_tools.plot_report_figures

# 6. 在任意 OpenAI 兼容模型上运行评测（默认全 16 关 P1 / 全 11 关 P2）
python3 -m wildfire_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/wf_eval --resume
python3 -m coopetition_bench.eval_llm --base-url http://127.0.0.1:8001/v1 --model <model> --match-mode self_play --workers 4 --out-dir runs/cp_eval --resume
python3 -m baselines.eval_baselines --pillar 1 --base-url http://127.0.0.1:8001/v1 --model <model> --workers 4 --out-dir runs/p1_ext_eval --resume
```

### 野火通信对照实验

`wildfire_bench.eval_llm` 和历史山火评测入口 `real_world_grounding.run_v2_authentic_llm_eval` 支持 `--routing-policy`。对照实验请固定模型、场景、拓扑和种子，分别指定输出目录。

- 默认 `strict` 只向可达的指定对象投递。部分或全部失败时，发送者在下一步收到 `MESSAGE_DELIVERY_FAILED`，可从 `delivery_failures` 查看失败目标和原因。引擎不会自动建群或重发。
- `fallback` 保留原逻辑。指定目标全部不可达时改投给直接邻居，部分可达时仅投递给可达目标，不增加发送者唤醒。显式 `ALL` 和 `Flat_Broadcast` 仍按原拓扑广播。

每局的 `comm_summary.routing_policy` 标记策略，消息日志中的 `msg_to`、`recips`、`routing_mode` 和 `failed_targets` 分别记录请求目标、实际入队对象、路由结果和失败原因。入队不代表模型已读。运行 `python3 -m unittest wildfire_bench.test_message_delivery` 可离线复查两种策略。
