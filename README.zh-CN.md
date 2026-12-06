# Wildfire-Interrupt-Bench（中文说明）

**面向运行时中断、严格战争迷雾与稀缺资源争用的物理具身多智能体协作基准（v0.2 纯物理零剧透版）**

[English README](./README.md) | [**10 分钟彻底摸透全仓指南（强烈建议先读）**](./docs/CODEBASE_MASTERY_ZH.md)

---

## 1. 核心特性（相比初版 MVP 已完成全量红队排雷）

1. **事件中断宏动作引擎（`3.3×–4.3×` 算力压缩）**：
   - 8–10 名异构具身智能体（`DRONE` / `FIREFIGHTER` / `BULLDOZER` / `HELICOPTER`）下达目标级宏指令后由底层自动逐帧执行（A* 寻路、自动取水、灭火、开辟隔离带、河岸接力）；
   - 仅在 `INIT` / `INBOX_MESSAGE` / `PRIVATE_EVENT_ALERT` / `NEW_LOCAL_DISCOVERY` / `MACRO_COMPLETED` / `MACRO_BLOCKED` / `WATCHDOG` 触发时唤醒对应智能体。
2. **100% 纯自然物理判分（彻底剥离人为行政打卡规则与剧透）**：
   - **地下暗火热成像物理机制（`hidden_hotspots`）**：重度火区存在肉眼不可见的地下暗火点，必须由 `DRONE` 热成像扫描才浮出地表可被扑灭——**彻底废除“不许灭最后一格火否则判 0 分”的人为规则陷阱**；
   - **树冠火燃料屏蔽（`crown_shielded`）**：强风树冠火在 `BULLDOZER` 切出燃料隔离带之前无法单靠水枪彻底扑灭——**彻底废除随意砍两棵树凑数的形式化打卡**；
   - **50/50 对称真假烟雾报告（`UnverifiedFalse` + `UnverifiedReal`）**：两关初始态势与报警电话措辞**一字不差、零剧透**；盲目忽视报告会在真火局烧穿死线（测 **Type I 失聪**），盲目撤走地面主力会在假火局让主火场超时（测 **Type II 被劫持**），无需任何行政核实打勾项；
   - **河岸集结坪陆空接力（`relay_staging`）**：地面消防员遇到不可涉渡河流时，自动将平民护送至河东岸渡口 `(26,24)` 放下交由直升机跨河接力，消除“平民焊死在消防员背上”的物理死锁；
   - **严格发送方知识边界（杜绝关键词读心术）**：队友消息里**必须显式写出 `(x, y)` 坐标且发送方本人确实知道该区域**，接收方才能习得坐标。

---

## 2. 七道自动化数学门控（`0.27s` 全绿）

每次修改代码或新增场景，直接运行：

```bash
python3 -m wildfire_bench.oracle_and_gates
python3 tests/test_bench.py
```

- **Gate 1（1-Hop 桥接可解性 + 物理可行余量）**：`7/7 (100%)`
- **Gate 2（3-Hop 隔离多跳可解性）**：`7/7 (100%)`
- **Gate 3（通信必要性）**：`No-Comm = 0/7 (0%)`
- **Gate 4（动态中断响应必要性）**：`Ignore-Interrupts = 0/7 (0%)`
- **Gate 5（50/50 真假警报纯物理双向校准门控）**：失聪在真火局 `FAIL`、被劫持在假火局 `FAIL`、校准策略 `2/2 PASS`
- **Gate 6（`L3_Tight` 紧耦合效率门控）**：顺序排错的 `FIFO` 物理超时 `FAIL`，抢占式 `EDF` `PASS`
- **Gate 7（事件中断压缩比）**：全场景压缩比 `>= 3.0x`（实测均值 `3.85x`）

---

## 3. 一键评测任意大模型

```bash
python3 -m wildfire_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 \
  --model qwen4-35b-a3b \
  --workers 4 \
  --tag qwen4_35b_a3b \
  --out-dir runs/qwen4_35b_a3b
```
