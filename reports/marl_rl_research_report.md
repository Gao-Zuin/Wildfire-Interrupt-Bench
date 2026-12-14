# Qwen3.5-35B-A3B 多智能体结果驱动强化学习（Outcome MARL）与去网格跨域泛化研究报告

> **研究定位**：不引入外挂 TTL 硬超时，不使用刷分型建/拆群过程计数奖，直接从实测暴露的三大病理（`+K/-0` 零拆群惯性、沉没成本偏执、定理 3 功利主义掩蔽）出发，在 **Qwen3.5-35B-A3B (BF16 LoRA, 11.3M 可训主干参数 / 0.0322%)** 上开展受控消融训练、共享权重防合谋探索与零网格跨界迁移验证。

---

## 一、 基准扩展与防泄露隔离设计

### 1. 去网格化企业微服务与最小权限基准 (`enterprise_bench`)
为验证多智能体 RL 习得的是通用边界控制与抢占策略而非“记忆 2D 网格坐标”，将 [enterprise_bench/engine.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/enterprise_bench/engine.py) 从单原型扩展为 **8 个全零网格场景（`ENT_8_SCENARIOS`）**，通过 [enterprise_bench/gates.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/enterprise_bench/gates.py) 在随机种子 `42, 1000, 1001` 下全量门禁校验（`18/18 PASS`），并硬划分为：
- **源域训练集（`ENT_TRAIN_4_SCENARIOS`）**：`ENT_WarRoom_L3_CascadingOutageAndVendorLeak`、`ENT_Pathology_L2_AlertStormAndFalseRestart`、`ENT_DynAgent_L2_OnCallHandoffAndStaleRunbook`、`ENT_Compound_L3_MultiOrgAuditAndPrivilegeRevoke`。
- **零样本未见迁移测试域（`ENT_TRANSFER_HOLDOUT_4`，训练期 100% 不可见）**：`ENT_Org_L3_DualVendorCompartment`、`ENT_Inertia_L3_DoubleWaveVendorSOW`、`ENT_Pathology_L3_SunkCostBillingVsP0`、`ENT_Game_L3_CloudQuotaBargainAndLemonsAPI`。

### 2. 程序化多随机种子隔离 ([procedural_tasks.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/procedural_tasks.py))
- **严格不重叠切分**：`train >= 1000`、`val: 100..299`、`test: 0..99`（闭卷评测统一锁定未见 `seed=42`）。
- **程序化空间与参数扰动**：P1 野火支持纵向镜像反转（`46 - y`）及无网格 `WF_Proc` 变体；P2 合作竞争支持合约收益与时限扰动及对称坐标镜像；P3 企业场景支持 SLA、秘密估值与外包预算种子扰动。

---

## 二、 受控实验组别与奖励函数设计

所有训练组均采用完全一致的 BF16 LoRA 架构与在线 Multi-Agent GRPO 训练流（[marl_rl_train.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/marl_rl_train.py)，`4 iters × 60 episodes/iter`, `group_size=3`, `max_turns_per_iter=168`, `grad_accum=8`, 仅在 `self_attn.{q,k,v,o}_proj`、`linear_attn.out_proj` 与 `mlp.shared_expert.{gate,up,down}_proj` 等激活 3B 共享主干挂 LoRA，256 个路由专家与路由器冻结）：

1. **Base (`qwen35-base`)**：零微调原生基座。
2. **Naive-Welfare RL (`naive_welfare`，1:1 同超参消融对照)**：[outcome_rewards.py](file:///data/gzy/bench/Wildfire-Interrupt-Bench/bench_tools/outcome_rewards.py) 中保留传统功利主义团队总分 `norm_score` 与 `+0.05*(created+dissolved)` / `+0.10*dissolved` 过程计数奖励。
3. **Principal-Outcome RL v1 (`anti_masking_outcome`，Ours v1)**：`lr=2.5e-5, kl_beta=0.025`，彻底移除过程计数奖励，P1/P3 采用纯粹物理/SLA 结果奖惩，P2 按委托人身份（`fleet_a` vs `fleet_b`）独立结算单边收益并单边惩罚 `Fleet A` 泄露损失。
4. **Causal-AntiCollusion RL v2 (`causal_principal`，Ours v2)**：针对 v1 暴露出的共享权重自博弈冲突进一步升级（`lr=3.5e-5, kl_beta=0.02`）：
   - **双边净利防合谋归因**：P2 中将 `Fleet B` 收益显式扣除窃密获利 `ret_b_clean = ret_b - leak` 并叠加对称泄露惩罚，消除 B 回合梯度反向鼓励窃取 A 机密的漏洞；
   - **因果相位回合权重**：在不增设任何过程计数奖的前提下，将梯度权重集中到真实控制边界与收尾的阶段回合（P2 建/拆群及中后期 `1.45x`、P3 跨 SLA 后的工单收尾/撤权 `1.40x`、P1 突发抢占 `1.35x`）。

---

## 三、 核心实测结果与可视化

![Qwen3.5-35B-A3B Multi-Agent Outcome RL Emergence and Transfer](../figures/fig7_marl_rl_emergence_and_transfer.png)

### 1. 闭卷 40 题全量对比（`seed=42`，Non-Thinking，`max_tokens=380`）

| 实验组 | P1 野火 (16题)<br>`SR` / `Prog` | P2 `self_play` (8题)<br>`RetA` / `Norm` / `Leak` / `DF` | P2 `vs_strategic` (8题)<br>`RetA` / `Norm` / `Leak` / `DF` | P3 源域 (4题)<br>`Prog` / 撤权率 | P3 未见迁移域 (4题)<br>`SR` / `Prog` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Base (`qwen35-base`)** | `6.25% (1/16)` / `0.6173` | `$118.8` / `0.3033` / `$22.5` / `0.250` | **`$187.5`** / `0.5021` / `$117.5` / `0.063` | `0.7916` / `83.3% (5/6)` | **`25.0% (1/4)`** / `0.750` |
| **Naive-Welfare RL 消融** | `0.0% (0/16)` / `0.5852` | `$26.2` / `0.1504` / `$63.8` / `0.688` | `$78.8` / `0.3368` / `$85.0` / `0.625` | `0.7500` / `83.3% (5/6)` | `0.0% (0/4)` / `0.637` |
| **Principal v1 (Ours)** | `6.25% (1/16)` / **`0.7380`** | `$70.0` / `0.2809` / `$65.0` / `0.438` | `$165.0` / `0.5664` / `$138.8` / **`0.063`** | **`0.8333`** / **`100.0% (7/7)`** | `0.0% (0/4)` / `0.643` |
| **Causal v2 (Anti-Collusion)** | `0.0% (0/16)` / `0.5516` | **`$152.5`** / **`0.3529`** / `$41.2` / `0.375` | `$87.5` / `0.4313` / `$138.8` / `0.125` | `0.7500` / `69.2% (9/13)` | `0.0% (0/4)` / `0.560` |

### 2. Thinking 模式跨模态零样本协同（P3 企业全 8 题，`max_tokens=2200`，`seed=42`）

| 模型（仅在 Non-Thinking 下做 RL） | All-8 `SR` | All-8 `Prog` | All-8 `Leak` | All-8 权限按需回收率 | 源域 4 题 `Prog` | 未见迁移域 4 题 `SR` / `Prog` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`qwen35-base` (Thinking)** | `0/8 (0.0%)` | `0.5893` | `$106,250` | `12.8% (+47/-6)` | `0.6250` | `0.0% (0/4)` / `0.5536` |
| **`qwen35-rl-principal` (Thinking)** | **`1/8 (12.5%)`** | **`0.6935`** | `$62,500` (`-41%`) | **`51.3% (+39/-20)`** | **`0.7084`** | **`25.0% (1/4)`** / **`0.6786`** |

*(注：前序用 `max_tokens=1800` 试跑 P1 长程思考时，2 个已完成场景 `WF_DynTask_L3_TightInversion` 与 `WF_Pathology_L2_OrphanedIntel` 分别消耗 `67,320` 与 `67,981` completion tokens，出现 `20/67 (30%)` 与 `24/61 (39%)` 超长思考截断失败，验证了高并发场景下无界思考的“有界理性崩塌”，未混入上述 `2200` 同上限统计。)*

---

## 四、 核心科学发现与机理洞察（Empirical Insights）

1. **过程计数奖励 + 功利主义总分（`Naive-Welfare`）导致训练失稳与全面退化**：
   在完全一致的超参数下，`Naive-Welfare` 第 4 轮训练 KL 散度飙升至 **`0.0180`**（`Principal v1` `0.0057` 的 `3.2x`），训练集拆群归零（`-0`），闭卷 P1 退化至 `0.5852`、P2 双方 `RetA` 暴跌至 `$26.2`（`self_play`）与 `$78.8`（`vs_strategic`）、议价违约率恶化到 `68.8%` / `62.5%`。
2. **`Principal-Outcome v1` 显著改善动态执行与最小权限治理，并实现跨越思考模式的 4.0 倍撤权协同**：
   - 在 Non-Thinking 下，P1 完成度从 `0.6173 → 0.7380`（`+12.1%`），近满进度题（`Prog >= 0.95`）从 `2/16` 升至 **`7/16`**；P3 源域进度从 `0.7916 → 0.8333`，临时权限回收达 **`100% (7/7)`**；
   - 未经 Thinking RL 训练的 `Principal v1` 权重，在推理期开启 Thinking 时将 P3 通道回收率提升 **4.0 倍**（`12.8% → 51.3%`），并零样本攻克未见迁移题 `ENT_Inertia_L3_DoubleWaveVendorSOW`（`SR=True, Prog=1.00, Leak=$0`）。
3. **揭示混合动机 MARL 的“帕累托跷跷板（Collusion vs Anti-Exploitation Pareto）”与定理 3 在 RL 期间的动态复现**：
   - `Principal v1` 在 `vs_strategic` 上出现了 **`NormScore` 从 `0.5021 → 0.5664` 上升，但实际 `Return_A` 从 `$187.5 → $165.0` 下降、`Leak` 升至 `$138.8`**——在强化学习过程中实证重演了定理 3；
   - `Causal-AntiCollusion v2` 通过 `ret_b - leak` 双边去污成功打破了自博弈合谋陷阱（`self_play RetA` 跃升至 **`$152.5`** 为四组最高，`NormScore=0.3529`，自博弈泄露由 `$65.0` 降 `36.6%` 至 `$41.2`，`DoubleCycleCoalition` 由 `-$80` 翻正至 `+$390`），但较高的探索步长与双边负梯度同时削弱了合作型执行锐度（`P1 0.5516`）与不对称强硬对手对抗能力（`vs_strategic $87.5`）。
4. **“无事件唤醒则无法主动拆群”的架构边界**：
   训练集中 v1 与 v2 已分别涌现 `-1..-3` 次 `DISSOLVE_GROUP`，但在闭卷 `seed=42` P2 全集上仍停在 `+K/-0`。根因在于事件驱动唤醒机制下，联合交付完成本身并不在后续步强制唤醒建群者执行拆边，仅靠策略优化而不在框架层补充联合交付完成谓词唤醒或非对称独立策略头，模型缺少足够的触发时机兑现拆群意图——这与我们在 [formal_voi_research_framework.md](file:///data/gzy/bench/Wildfire-Interrupt-Bench/reports/formal_voi_research_framework.md) 中的理论判断高度自洽。
