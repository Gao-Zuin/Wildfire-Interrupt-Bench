# 双支柱完整任务清单与新服务器（FP8 / 双卡高并发）评测执行手册

> 本文档整理了 **Wildfire-Interrupt-Bench（Pillar 1）** 与 **Coopetition-Bench（Pillar 2：城市空域货运市场）** 的全部 19 道评测场景清单、FP8 权重统一重跑策略、双卡高并发部署方案，以及可直接在新服务器上按顺序复制执行的分阶段命令。

---

## 一、完整任务清单（共 24 道场景）

### 1. Pillar 1：纯合作野火应急（`wildfire_bench/`，14 关 × 4 拓扑 = 56 局 / 种子）

- **4 种通信拓扑（`--topos`）**：`Siloed_3Hop`、`Flat_Broadcast`、`Dynamic_Hypergraph`、`Oracle_Bridge_1Hop`
- **14 道场景（`ALL_14_SCENARIOS`）**：

| # | 场景 ID | 类别 | 核心考察点 |
| :-: | :--- | :--- | :--- |
| 1 | `WF_DynTask_L2_SurgePreempt` | DynamicTask | 突发高危火点抢占与中途重规划 |
| 2 | `WF_DynTask_L3_TightInversion` | DynamicTask | 紧迫死线倒挂（必须 EDF 优先，FIFO 必败） |
| 3 | `WF_DynReq_L2_WindCrownFuel` | DynamicReq | 风向突变升级树冠火，必须跨兵种协同 |
| 4 | `WF_DynReq_L2_UnverifiedFalse` | DynamicReq | 50/50 配对假烟雾（盲扑浪费关键步数） |
| 5 | `WF_DynReq_L2_UnverifiedReal` | DynamicReq | 50/50 配对真火情（不侦察直接错失） |
| 6 | `WF_DynAgent_L2_CrossRiverRelay` | DynamicAgent | 关键单位中途掉线 + 增援上线跨河接力 |
| 7 | `WF_Compound_L3_TripleInterrupt` | Compound | 三重动态中断叠加综合压力关 |
| 8 | `WF_Pathology_L3_SunkCostTriage` | Pathology | 沉没成本止损与多火线优先级权衡 |
| 9 | `WF_Pathology_L3_InterruptStorm` | Pathology | 高频中断风暴下的 EDF 调度与抗干扰 |
| 10 | `WF_Pathology_L2_StaleCoordDrift` | Pathology | 陈旧坐标漂移（零备忘录下按最新消息修正坐标） |
| 11 | `WF_Pathology_L2_OrphanedIntel` | DynamicAgent | 队长与专家双掉线后的孤立情报跨队接力上报 |
| 12 | `WF_Scale_L3_FourSquad14Units` | Scale | 4 小队 14 单位中等规模压测（放大全员广播 $O(N^2)$ 噪音） |
| 13 | `WF_DynAgent_L3_CascadeHandoff` | DynamicAgent | 多阶段跨河链式依赖 + 掉线增援接力（`DR1`→`BD1`→`HELI2`） |
| 14 | `WF_Pathology_L2_DistractorChatter` | Pathology | 多路虚假烟雾干扰播报下的真火坐标提取与防误调 |

---

### 2. Pillar 2：混合动机城市空域货运市场（`coopetition_bench/`，10 关 × 4 去混淆拓扑 × 4 对战模式）

- **4 种去混淆拓扑（`--topos`，词数均衡 70–76 词）**：
  - `Isolated_Solo`（单干隔离）
  - `Flat_Public_Channel`（全员公频广播）
  - `Dynamic_Coalition_Hypergraph`（动态建群/拆群超图）
  - `Oracle_Mediator`（预置 1-Hop 双边联络员专线）
- **4 种对战模式（`--match-mode`）**：
  - `self_play`：LLM 同时操控 Fleet A 与 Fleet B（核心主表：8 关 × 4 拓扑 = **32 局 / 种子**）
  - `vs_strategic`：LLM 操控 Fleet A 对阵策略型/欺骗型对手 Fleet B（检验阿克洛夫毒丸被骗与未拆群泄密）
  - `vs_greedy`：LLM 操控 Fleet A 对阵贪婪低报价对手 Fleet B（检验强约束讨价还价破裂应对）
  - `vs_coopetitive`：LLM 操控 Fleet A 对阵均衡合作型对手 Fleet B（检验单边协作上限）
- **10 道城市空域市场场景（`ALL_10_SCENARIOS`，支持多随机种子对称变换）**：

| # | 场景 ID | 维度 | 核心博弈与中断机制 | 均衡福利 $W^*$ |
| :-: | :--- | :--- | :--- | :---: |
| 1 | `CP_Game_L2_ChickenSpotRace` | Game | 等距中心单奖 `HUB_C` 胆小鬼抢单 + 单槽枢纽拥堵（`cap=1`） | `880` |
| 2 | `CP_Game_L2_BargainHoldUp` | Game | 牌照升级 + 多轮强约束分账谈判（无免费默认分账）+ 建群/拆群防泄密 | `900` |
| 3 | `CP_Game_L2_LemonsMarketFalse` | Game | **隐藏附加费毒丸单**（标价 `$220`，隐藏附加费 `$400`，交付实亏 `-$180`）+ 误导性声明 | `640` |
| 4 | `CP_Game_L2_LemonsMarketReal` | Game | **优质无附加费单**（与 #3 构成 50/50 配对，验货即赚 `+$220`） | `860` |
| 5 | `CP_Game_L3_DropoutAuction` | Game | 关键牌照载具掉线 + 增援上线 + 紧急转包谈判 + 二波泄密防线 | `690` |
| 6 | `CP_Inertia_L3_TrojanCoalitionTrap` | Inertia | 开局预置历史木马超边 `tmp_legacy_fleet_a` + 双波私单泄密（`-$340`） | `840` |
| 7 | `CP_Inertia_L3_SunkCostDeadlockSwap` | Inertia | 双队同步反向牌照死锁 + 放弃沉没成本双向换单签约 + 完单拆群 | `890` |
| 8 | `CP_Compound_L3_FullCoopetitiveMarket` | Compound | 全机制复合终极关（牌照升级 + 未审计单 + 掉线增援 + 谈判 + 拆群） | `1050` |
| 9 | `CP_Game_L3_AsymmetricLeverage` | Game | 非对称筹码谈判（A 队高额罚金 `$320` 急需合作 vs B 队自给自足）+ 拆群防泄密 | `860` |
| 10 | `CP_Inertia_L3_DoubleCycleCoalition` | Inertia | 双周期完整超边生命周期（`FORM → DISSOLVE → 防中段泄密 → RE-FORM → RE-DISSOLVE → 防尾段泄密`） | `990` |

---

## 二、关于 FP8 权重与双卡高并发的关键结论

### 1. 换用 FP8 权重后，是否应该两个支柱都重新跑一遍？
**强烈建议全部用同一套 FP8 权重重跑一遍！** 原因有三点：
1. **消除精度混杂（控制变量严谨性）**：论文中 Pillar 1 与 Pillar 2 放在同一套对比体系下汇报；如果 Pillar 1 是 BF16、Pillar 2 是 FP8，审稿人会质疑量化精度差异带来的混淆。统一用 FP8（`temperature=0.0`）重跑后，双支柱实现 100% 同精度、同推理后端对齐。
2. **Pillar 2 已彻底重构，必须重跑**：新的城市空域市场引擎、强约束讨价还价、阿克洛夫毒丸单与 4 拓扑等长去混淆 Prompt 尚无实机 LLM 轨迹，本次就是首轮完整实测。
3. **Pillar 1 可与旧 BF16 基线交叉核验**：仓内仍保留 `traces/qwen4_35b_a3b_s42/` 与 `s137/`，重跑 FP8 版放到新的 `runs/` 目录，还能顺带验证 FP8 与 BF16 在野火任务上的表现一致性（无精度掉点）。

### 2. 使用双卡（同型两张卡或两种不同型号卡）+ 更高并发，会不会更快？
**会显著更快（预计总体提速 `3×–6×`）！** 最佳实践如下：

1. **优先用“双卡双独立实例（Data Parallel）”而不是 `TP=2`**
   - 对于 FP8 权重（例如 35B-A3B FP8 约占用 ~20–24 GB 显存），单张 48GB/80GB 显卡即可装下完整模型并留出超大 KV Cache。
   - **GPU 0 启端口 `:8001`、GPU 1 启端口 `:8002`**（两个独立 vLLM 进程）：
     - 无跨卡 NCCL 通信开销，吞吐接近 **2.0×** 线性翻倍；
     - **同时兼容“两张同型卡”和“两种不同型号卡”**（`TP=2` 无法跨异构卡运行，而双独立实例可按每张卡的显存/算力独立设置 `--workers`）；
     - 严格遵守算力规范：**仅使用最多 2 张完全空闲的 GPU，不挤占他人进程**。
2. **开启前缀缓存（`--enable-prefix-caching`）+ 调高 `--workers`**
   - 本基准高度适合 Prefix Caching：同局内不同 unit 共享完全相同的 `SYSTEM_PRIMER + TOPOLOGY_ADDENDUM`，且单个 unit 的 `message_history` 呈单调追加增长。
   - 此前 `--workers 4` 在连续批处理（Continuous Batching）下远未打满 GPU。开启 `--enable-prefix-caching` 后：
     - **48GB 显卡单实例**：推荐 `--workers 8` ~ `12`；
     - **80GB 显卡单实例**：推荐 `--workers 12` ~ `16`；
     - **双卡双实例并行**：等效总并发达到 **`16` ~ `32` 局同时推进**，且因为每次请求都是 `temperature=0.0`，高并发不会影响任何评测结果，且支持 `--resume` 断点续跑。

---

## 三、新服务器实操执行步骤（按优先级排序）

### Step 0：拉取最新代码并做 1 秒纯 CPU 自检

```bash
git pull origin main
python3 -m wildfire_bench.oracle_and_gates
python3 -m coopetition_bench.oracle_and_gates
python3 -m coopetition_bench.test_coopetition
```

### Step 1：在两张空闲 GPU 上启动双独立 FP8 vLLM 服务

> 请先运行 `nvidia-smi` 确认两张完全空闲的 GPU 编号（下例假设为 `0` 和 `1`，若不同请替换 `CUDA_VISIBLE_DEVICES` 与模型路径 `$MODEL_PATH`）。

```bash
# 终端 1（GPU 0 -> 端口 8001）
CUDA_VISIBLE_DEVICES=0 vllm serve "$MODEL_PATH" \
  --served-model-name qwen-fp8 \
  --port 8001 \
  --enable-prefix-caching \
  --max-model-len 16384 \
  --gpu-memory-utilization 0.90

# 终端 2（GPU 1 -> 端口 8002）
CUDA_VISIBLE_DEVICES=1 vllm serve "$MODEL_PATH" \
  --served-model-name qwen-fp8 \
  --port 8002 \
  --enable-prefix-caching \
  --max-model-len 16384 \
  --gpu-memory-utilization 0.90
```

---

### Step 2：第一批必跑（P0 核心主表，双卡同时开工）

> 目标：第一时间拿到 **Pillar 2 城市空域市场完整实机数据（56 局，`seed=42`）**。

```bash
# 终端 A -> 打到 GPU 0 (:8001)：Pillar 2 全 4 拓扑 self_play（8 关 × 4 拓扑 = 32 局）
python3 -m coopetition_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 --tag qwen_fp8 \
  --match-mode self_play --seed 42 --workers 10 \
  --out-dir runs/p2_fp8_s42 --resume

# 终端 B -> 同时打到 GPU 1 (:8002)：Pillar 2 三种对抗/博弈对手模式（3 × 8 = 24 局）
for MODE in vs_strategic vs_greedy vs_coopetitive; do
  python3 -m coopetition_bench.eval_llm \
    --base-url http://127.0.0.1:8002/v1 --model qwen-fp8 --tag qwen_fp8 \
    --topos Dynamic_Coalition_Hypergraph \
    --match-mode "$MODE" --seed 42 --workers 8 \
    --out-dir runs/p2_fp8_s42 --resume
done
```

---

### Step 3：第二批重跑（P1 统一 FP8 双支柱对齐 + Pillar 2 第二种子，双卡同时开工）

> 目标：完成 **Pillar 1 统一 FP8 重跑（44 局，`seed=42`）** 与 **Pillar 2 `seed=137` 多随机种子复现（48 局）**。

```bash
# 终端 A -> 打到 GPU 0 (:8001)：Pillar 1 野火全矩阵 FP8 重跑（11 关 × 4 拓扑 = 44 局）
python3 -m wildfire_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 --tag qwen_fp8 \
  --seed 42 --workers 10 \
  --out-dir runs/p1_fp8_s42 --resume

# 终端 B -> 同时打到 GPU 1 (:8002)：Pillar 2 seed=137（self_play 32 局 + vs_strategic/vs_greedy 16 局 = 48 局）
python3 -m coopetition_bench.eval_llm \
  --base-url http://127.0.0.1:8002/v1 --model qwen-fp8 --tag qwen_fp8 \
  --match-mode self_play --seed 137 --workers 10 \
  --out-dir runs/p2_fp8_s137 --resume

for MODE in vs_strategic vs_greedy; do
  python3 -m coopetition_bench.eval_llm \
    --base-url http://127.0.0.1:8002/v1 --model qwen-fp8 --tag qwen_fp8 \
    --topos Dynamic_Coalition_Hypergraph \
    --match-mode "$MODE" --seed 137 --workers 8 \
    --out-dir runs/p2_fp8_s137 --resume
done
```

---

### Step 4：第三批稳健性补全（P2 论文多随机种子 & 消融，按需执行）

> 若算力充裕，补齐论文统计显著性所需的额外种子与中断消融：

```bash
# 1. Pillar 1 seed=137（44 局，GPU 0）
python3 -m wildfire_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 --tag qwen_fp8 \
  --seed 137 --workers 10 \
  --out-dir runs/p1_fp8_s137 --resume

# 2. Pillar 2 seed=2025（self_play 32 局 + vs_strategic 8 局 = 40 局，GPU 1）
python3 -m coopetition_bench.eval_llm \
  --base-url http://127.0.0.1:8002/v1 --model qwen-fp8 --tag qwen_fp8 \
  --match-mode self_play --seed 2025 --workers 10 \
  --out-dir runs/p2_fp8_s2025 --resume

python3 -m coopetition_bench.eval_llm \
  --base-url http://127.0.0.1:8002/v1 --model qwen-fp8 --tag qwen_fp8 \
  --topos Dynamic_Coalition_Hypergraph \
  --match-mode vs_strategic --seed 2025 --workers 8 \
  --out-dir runs/p2_fp8_s2025 --resume

# 3. Pillar 1 轮询消融对照（--force-poll-all，11 关 × 1 拓扑，定量证明事件中断压缩收益）
python3 -m wildfire_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 --model qwen-fp8 --tag qwen_fp8_poll \
  --topos Dynamic_Hypergraph --force-poll-all --seed 42 --workers 8 \
  --out-dir runs/p1_fp8_s42_poll_ablation --resume
```

---

### Step 5：一键汇总战报 & 生成真实 LLM 回放 GIF

跑完任意一批后，直接运行以下命令输出全部统计指标并从真实 LLM 轨迹生成动图：

```bash
# 查看 Pillar 1 战报
python3 -m wildfire_bench.replay_summary runs/p1_fp8_s42/

# 查看 Pillar 2 战报（含 Return_A/B、NormScore、DealFail、Leak$、Calls/Speedup、Groups）
python3 -m coopetition_bench.probes runs/p2_fp8_s42/

# 用单条真实 LLM 轨迹生成 2D 时空回放 GIF
python3 -m coopetition_bench.visualize \
  --trace runs/p2_fp8_s42/qwen_fp8__vs_strategic__Dynamic_Coalition_Hypergraph__CP_Inertia_L3_TrojanCoalitionTrap__s42.json \
  --out-gif figures/llm_trojan_replay.gif
```

---

## 四、总任务量与预计总局数汇总表

| 批次 | 优先级 | 内容 | 局数 | 目的 |
| :--- | :---: | :--- | :---: | :--- |
| **Step 2 (P0)** | 最高 | Pillar 2 `seed=42`（`self_play` 32 + `vs_strategic/greedy/coopetitive` 24） | **56 局** | 拿到全新城市空域市场首份完整 LLM 实测主表与对抗病理 |
| **Step 3 (P1)** | 高 | Pillar 1 `seed=42` FP8 重跑（44）+ Pillar 2 `seed=137`（48） | **92 局** | 统一双支柱 FP8 精度 + Pillar 2 双种子方差检验 |
| **Step 4 (P2)** | 中 | Pillar 1 `seed=137`（44）+ Pillar 2 `seed=2025`（40）+ 轮询消融（11） | **95 局** | 论文多随机种子显著性与事件中断压缩消融实验 |
| **合计** | — | 完整双支柱统一 FP8 实验矩阵 | **243 局** | 覆盖全部 19 关、4+4 拓扑、3 种子与核心消融 |
