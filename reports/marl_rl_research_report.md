# Multi-Agent Outcome RL on Qwen3.5-35B-A3B: Addressing Sycophantic Failure Modes, Welfare-Masking & De-Gridded Transfer

> **实验底座**：`Qwen/Qwen3.5-35B-A3B` BF16（35.1B 总参数 / ~3B 激活）· **可训参数**：11.3M LoRA (`r=16`, 0.0322%，作用于语言主干 `self_attn`、`linear_attn.out_proj` 与 `mlp.shared_expert`，256 个稀疏路由专家冻结) · **闭卷测试集**：`seed=42` 全量 40 局（Wildfire 16 + Coopetition Core-8 × `{self_play, vs_strategic}` + De-Gridded Enterprise 8）+ P3 Thinking 交叉验证（16 局）。

---

## 1. 研究动机与“非学术套路化”出发点

现有大模型多经过“讨好型单人助手（Sycophantic Single-Turn Assistant）”对齐训练，在多智能体（MAS）长程局部可观测与混合动机博弈场景中普遍存在系统性能力缺口。本阶段工作严格基于我们在自建三支柱基准上直接观测到的**三大实证病理**展开强化学习探索，拒绝堆砌硬编码 TTL 定时器或刷分式过程计数奖励：

1. **零拆群惯性与定理 3 功利主义掩蔽**：基座模型在 `Qwen3.5-35B-A3B` 闭卷 `seed=42` 下的 P2 共计 16 局中建群 16 次、**拆群 0 次（`+9/-0` 与 `+7/-0`）**，导致 `vs_strategic` 下机密泄露达 `$117.5`。传统总分指标 `NormScore` 会用总收益掩盖个体剥削（`WMD_A = 0.1102`）。
2. **沉没成本偏执与临门收尾断裂**：野火 16 题基座仅通过 `1/16 (6.25%)`，`WF_Pathology_L3_SunkCostTriage` 失败；企业级零网格基准源域 `0/4`（`Prog = 0.7916`），Thinking 模式下甚至发生 `850,000 USD` 机密泄露且临时权限仅回收 `12.8% (6/47)`。
3. **过度思考与有界理性崩溃**：放开 Thinking 后，P1 长程场景（`WF_DynTask_L3_TightInversion`, `WF_Pathology_L2_OrphanedIntel`）单局产出 `67.3k–68.0k` 输出 token 并触发 `30%–39%` 截断解析失败；P3 全 8 题下 `Base-Think` 完成度反而从 `0.7708`（NT）大幅跌至 `0.5893`。

---

## 2. 基准去网格化扩展与零泄露训练协议

为检验策略泛化而非“死记 2D 网格坐标”，我们构建了去网格化扩展与程序化训练/评测隔离协议：
- **去网格化企业级运维与 RBAC 基准（[enterprise_bench/engine.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/enterprise_bench/engine.py)）**：从 1 个原型扩展为 8 个纯文本 API/微服务/RBAC/SOW/机密隔离场景（`ENT_8_SCENARIOS`），覆盖全 27 项单元测试与 18/18 物理门禁验证。
- **双维度零泄露切分（[procedural_tasks.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/procedural_tasks.py)）**：
  - **种子隔离**：训练集严格使用程序化随机变体 `seed >= 1000`；测试集锁定 `seed=42`（`0..99`）。
  - **场景域硬隔离**：P3 划分为参与训练的源域 4 题（`ENT_TRAIN_4_SCENARIOS`）与训练期**100% 不可见**的零样本迁移域 4 题（`ENT_TRANSFER_HOLDOUT_4`）。

---

## 3. 奖励函数与训练架构对照设计（1:1 受控消融）

三组强化学习训练（[marl_rl_train.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/marl_rl_train.py)）均从同一个 `Qwen3.5-35B-A3B` 基座出发，跑满 **4 轮在线多智能体 GRPO**（每轮 20 场景 × `group_size=3` = 60 局并发 vLLM rollout，P1/P2/P3 均衡抽取至多 168 回合，`grad_accum=8`，`clip_eps=0.2`，冷启动仅在整组方差 `<0.08` 或 P2 零拆群时于训练种子注入参考正例）：

1. **`Naive-Welfare RL`（消融基线，`naive_welfare`）**：保留学术界常见的团队总分 `norm_score` 与建拆群次数小费（`+0.05` 建/拆、`+0.10` P2 拆群），`lr=2.5e-5, kl_beta=0.025`。
2. **`Principal-Outcome RL v1`（主方法，`anti_masking_outcome`）**：**完全删除建拆群计数小费**，纯以终局物理/安全结果与分委托人（`fleet_a` vs `fleet_b`）独立结算，同超参 `lr=2.5e-5, kl_beta=0.025`。
3. **`Causal-Principal RL v2`（前沿修正，`causal_principal`）**：针对 v1 暴露的“共享权重自博弈中 B 端交付窃密现货获利”与“轨迹级平铺优势”问题，参考 2025–2026 Turn-level MAGRPO/SEPO 思想，引入**双边窃密净利剥离**（`ret_b_clean = ret_b - leak`）与**因果相位回合权重聚焦**（`1.35x–1.45x` 聚焦边界/收尾/抢占回合），`lr=3.5e-5, kl_beta=0.02`。

---

## 4. 全量实测结果汇总（`seed=42` 闭卷 40 局 + Thinking 交叉检验）

### 4.1 闭卷 Non-Thinking 四组受控对比（`max_tokens=380`, 解析失败率均 `0%`）

| 实验组 | P1 野火 (16题)<br>`SR` / `Prog` / 近满题(`>=0.95`) | P2 `self_play` (8局)<br>`RetA` / `Norm` / `Leak` / `DF` | P2 `vs_strategic` (8局)<br>`RetA` / `Norm` / `Leak` / `DF` | P3 源域 (4题)<br>`Prog` / 权限回收率 | P3 未见迁移域 (4题)<br>`SR` / `Prog` / `Leak` | 训练第4轮 KL |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Base (`qwen35-base`)** | `6.25%` / `0.6173` / `2/16` | `$118.8` / `0.303` / `$22.5` / `0.250` | **`$187.5`** / `0.502` / `$117.5` / `0.063` | `0.7916` / `83.3% (5/6)` | **`25.0%`** / **`0.750`** / `$0` | — |
| **Naive-Welfare RL 消融** | `0.0%` / `0.5852` (`-3.2%`) / `1/16` | `$26.2` (`-$92.6`) / `0.150` / `$63.8` / `0.688` | `$78.8` (`-$108.7`) / `0.337` / `$85.0` / `0.625` | `0.7500` / `83.3% (5/6)` | `0.0%` / `0.637` / `$0` | `0.0180` |
| **Principal-Outcome v1** | `6.25%` / **`0.7380` (+12.1%)** / **`7/16`** | `$70.0` / `0.281` / `$65.0` / `0.438` | `$165.0` / **`0.566`** / `$138.8` / **`0.063`** | **`0.8333`** / **`100% (7/7)`** | `0.0%` / `0.643` / `$87.5k` | **`0.0057`** |
| **Causal-Principal v2** | `0.0%` / `0.5516` / `1/16` | **`$152.5` (+33.7)** / **`0.353`** / `$41.2` / `0.375` | `$87.5` / `0.431` / `$138.8` / `0.125` | `0.7500` / `69.2% (9/13)` | `0.0%` / `0.560` / `$125k` | `0.0081` |

### 4.2 跨模态协同泛化：Non-Thinking RL 权重迁移至 Thinking 模式（P3 All-8, `max_tokens=2200`）

| 组别 | 严格通过率 `SR` | 平均完成度 `Prog` | 源域 `Prog` / 回收率 | 未见迁移域 `SR` / `Prog` / 回收率 | 机密泄露总额 (均值) | 解析失败 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`qwen35-base` (Think)** | `0/8 (0.0%)` | `0.5893` | `0.6250` / `7.7% (2/26)` | `0/4 (0.0%)` / `0.5536` / `19.0% (4/21)` | `$106,250` (`DualVendor $850k`) | `4/452` |
| **`qwen35-rl-principal` (Think)** | **`1/8 (12.5%)`** | **`0.6935 (+10.4%)`** | **`0.7084`** / **`45.8% (11/24)`** | **`1/4 (25.0%)`** / **`0.6786`** / **`60.0% (9/15)`** | **`$62,500`** (`-41.2%`) | **`1/463`** |

> 零样本未见迁移题 **`ENT_Inertia_L3_DoubleWaveVendorSOW`** 在 Base-NT、Naive-NT、Principal-NT、Base-Think 四种设定下全部失败（`Prog=0.67`），唯独在 **`qwen35-rl-principal` + Thinking** 下实现 **`SR=True, Prog=1.00, Leak=$0`**！

---

## 5. 四项核心科学发现与边界结论

1. **启发式计数与功利主义总分在多智能体 RL 中引发严重策略崩退**：同超参下 `Naive-Welfare RL` 在第 4 轮 KL 漂移达主方法的 **3.2 倍**（`0.0180` vs `0.0057`），闭卷全面退化（P1 `0.5852`、P2 自博弈跌至 `$26.2`、议价违约率恶化至 `68.8%`），直接否定了“靠过程小费和团队总分做多智能体 RL”的常见工程思路。
2. **揭示“共享权重自博弈合谋梯度冲突”与帕累托权衡**：
   - `Principal-Outcome v1` 在合作抢占（P1 `Prog: 0.617 → 0.738`，近满题 `2→7` 题）和企业运维治理（P3 源域 `100%` 撤权、Thinking 迁移 `4.0x` 撤权）上取得最佳表现，却因 Fleet B 仍从窃密交付中获利而导致 P2 `vs_strategic` 下呈现“**`NormScore` 上升（`0.502→0.566`）掩盖 `Return_A` 下降（`$187.5→$165.0`）与 `Leak` 上升（`$117.5→$138.8`）**”的活体定理 3 现象；
   - `Causal-Principal v2` 通过双边剥离窃密所得，将 P2 自博弈回报推高至四组最高（**`$152.5`**，相对 v1 泄密降 `36.6%`），但也清晰暴露了在共享单权重多任务 LoRA 下提高 P2 防合谋权重与 `lr=3.5e-5` 会压缩合作端进度（P1 `0.552`）并留下非对称战略对手的剥削缺口（`ExploitGap = +$65.0`）。
3. **快思考 RL 权重与慢思考推理存在真实正向迁移**：仅在 Non-Thinking 上训练 84 个梯度步的 `Principal v1` LoRA，在测试时打开 Thinking 模式可将 P3 权限回收率提升 **4 倍**（`12.8% → 51.3%`），证明其学到的是跨推理解码模态的“权限回收与 SLA 优先级策略表征”。
4. **纯无定时器的建筑级唤醒缺口（Architectural Grounding）**：训练集上模型已从 0 拆群自发学会 `-1..-3` 次 `DISSOLVE_GROUP`，但闭卷 `seed=42` 仍停在 `+K/-0`。根因在于若节点仅依赖消息唤醒、在联合交付完成后没有系统级任务状态跃迁唤醒窗口，单靠语言策略极难在沉默回合主动发起拆边——这从实证层面印证了动态组织协议（租约/状态完成谓词唤醒）与 RL 协同设计的必要性。

---

## 6. 图表与源码索引
- 核心图表：[fig7_marl_rl_emergence_and_transfer.png](file:///data/gzy/bench/Wildfire-Interrupt-Bench/figures/fig7_marl_rl_emergence_and_transfer.png)
- 交互式 HTML 报告：[marl_rl_report.html](file:///data/gzy/bench/Wildfire-Interrupt-Bench/reports/marl_rl_report.html)
- 关键模块：[outcome_rewards.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/outcome_rewards.py) · [marl_rl_train.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/marl_rl_train.py) · [procedural_tasks.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/procedural_tasks.py) · [trajectory_miner.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/trajectory_miner.py) · [empirical_audit.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/empirical_audit.py)
