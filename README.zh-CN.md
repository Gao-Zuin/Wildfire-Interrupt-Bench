# Wildfire-Interrupt-Bench（中文说明）

**面向运行时中断、严格战争迷雾与稀缺资源争用的物理具身多智能体协作基准**

[English README](./README.md) | [**10 分钟彻底摸透全仓指南**](./docs/CODEBASE_MASTERY_ZH.md)

---

## 1. 核心设计

1. **事件中断宏动作引擎（`3.2×–4.0×` 调用压缩）**：
   - 8–10 名异构具身智能体（`DRONE` / `FIREFIGHTER` / `BULLDOZER` / `HELICOPTER`）下达目标级宏指令后由底层自动逐帧执行（A* 寻路、自动取水、灭火、开辟隔离带、河岸接力）；
   - 仅在 `INIT` / `INBOX_MESSAGE` / `PRIVATE_EVENT_ALERT` / `NEW_LOCAL_DISCOVERY` / `MACRO_COMPLETED` / `MACRO_BLOCKED` / `WATCHDOG` 触发时唤醒对应智能体，避免逐拍无意义轮询。
2. **纯原始视野 + 原始消息历史（零引擎备忘录）**：
   - 引擎**绝不**替智能体维护结构化 `known_zones` 备忘录或做正则事实抽取；
   - 智能体每拍仅收到：自身物理状态、实时局部视野（`visible_fires`、`visible_civilians`、`local_scan_log`）与按时间原样追加的 `message_history`（`new_messages` + 历史消息）；
   - 所有移动与执行技能均要求智能体自行从视野或消息历史中提取并显式传入 `(x, y)` 坐标。
3. **100% 纯自然物理判分**：
   - **地下暗火热成像（`hidden_hotspots`）**：重度火区存在肉眼不可见的地下暗火点，需由 `DRONE` 热成像扫描浮出地表后方可扑灭；
   - **树冠火燃料屏蔽（`crown_shielded`）**：强风树冠火在 `BULLDOZER` 切出燃料隔离带前无法单靠水枪彻底清除；
   - **50/50 对称真假烟雾报告（`UnverifiedFalse` + `UnverifiedReal`）**：两关初始态势与报警电话措辞完全一致；盲目忽视报告会在真火局烧穿死线（**Type I 失聪**），盲目撤走地面主力会在假火局让主火场超时（**Type II 被劫持**）；
   - **河岸集结坪陆空接力（`relay_staging`）**：地面消防员遇不可涉渡河流时，可将平民护送至河东岸渡口 `(26,24)` 交由直升机跨河接力；
   - 终局判分仅检验三项物理结果：`all_fires_extinguished`、`zero_fire_breaches`、`all_civilians_rescued`。

---

## 2. 七道自动化数学门控（`0.29s` 全绿）

每次修改引擎或新增场景后，直接运行：

```bash
python3 -m wildfire_bench.oracle_and_gates
```

- **Gate 1（1-Hop 桥接可解性 + 物理可行余量）**：`7/7 (100%)`
- **Gate 2（3-Hop 隔离多跳可解性）**：`7/7 (100%)`
- **Gate 3（通信必要性）**：`No-Comm = 0/7 (0%)`
- **Gate 4（动态中断响应必要性）**：`Ignore-Interrupts = 0/7 (0%)`
- **Gate 5（50/50 真假警报纯物理双向校准）**：失聪在真火局 `FAIL`、被劫持在假火局 `FAIL`、校准策略 `2/2 PASS`
- **Gate 6（`L3_Tight` 紧耦合效率门控）**：按先来后到 `FIFO` 物理超时 `FAIL`，按截止期抢占 `EDF` `PASS`
- **Gate 7（事件中断压缩比）**：全场景压缩比 `>= 3.0x`

---

## 3. 一键评测任意 OpenAI 兼容模型

```bash
python3 -m wildfire_bench.eval_llm \
  --base-url http://127.0.0.1:8001/v1 \
  --model <your-model-name> \
  --workers 4 \
  --tag my_run \
  --out-dir runs/my_run
```
