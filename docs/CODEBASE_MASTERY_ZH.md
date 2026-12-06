# 10 分钟彻底摸透全仓指南（给项目负责人读的白话拆解）

这份文档专门帮你把整个 `Wildfire-Interrupt-Bench` 拆到骨头里。全仓一共只有 **5 个核心 Python 文件（约 1,100 行代码）**，没有任何黑盒框架，读完下面这 4 张小图/清单，你对每一处机制都会比任何合作者更清楚。

---

## 1. 全仓只有 5 个文件，各管什么？

1. **`wildfire_bench/topology.py`（~160 行）——“谁能给谁发微信”**
   - 只管通信图，不管物理世界。
   - 三种模式：
     - `Siloed_3Hop`：小队之间完全隔离，只有队长能跟别的队长私聊（队员找外队专家要转 3 手）。
     - `Prewired_Bridge_1Hop`：把稀缺专家（如 `DR1`、`BD1`）同时拉进几个小队群里（1 跳直达）。
     - `Flat_Broadcast`：所有人都在一个大群里全员 `@所有人`。
   - 支持中途新来的增援（`add_member_to_group`）和队长掉线后自动顺位代理队长。

2. **`wildfire_bench/engine.py`（~520 行）——“物理世界怎么转、什么时候喊醒大模型”**
   - **上半截（移动与视野）**：`48×48` 网格，8 方向切比雪夫移动（地面每步 3 格绕河绕火，空中每步 6 格直飞），每个人只能看到自己视野半径（`4~9` 格）内的东西。
   - **中半截（宏动作自动执行 `_execute_unit_macro_tick`）**：
     - 无人机 `INSPECT_ZONE` 飞到火场 3 格内，把地下暗火（`hidden_hotspots`）扫出来变成可见火苗；`VERIFY_REPORT` 飞到可疑烟雾点看是真火还是假警报。
     - 推土机 `CUT_FIREBREAK` 在树冠火（`crown_shielded`）周围砍出 2 格隔离带，解除燃料屏蔽。
     - 消防员 `EXTINGUISH_ZONE` 自动取水灭火；`EVACUATE_ZONE` 背平民去避难所（如果隔着河过不去，会自动背到东岸渡口 `(26,24)` 放下等直升机来接）。
     - 直升机 `AIRLIFT_EVAC` 一次最多拉 5 个人跨河直飞避难所。
   - **下半截（事件中断唤醒 `get_wakeup_units` 与终局判分 `evaluate_contract`）**：
     - 每推进 1 步，只有收到**紧急中断消息（`URGENT_INTERRUPT`）**、**突发传感器警报**、**亲眼发现新目标**、或者**手头宏动作干完/卡住**的智能体才会被加入唤醒名单调大模型；普通 `PASSIVE_FYI` 消息只静默放进收件箱不打断干活。
     - 终局判分只看 **3 条纯物理结果**：① 真火（含暗火）全灭了吗？② 有没有火区烧穿死线？③ 平民全活着送到避难所了吗？**没有任何人为凑数的打勾规则。**

3. **`wildfire_bench/scenarios.py`（~260 行）——“7 道母题是怎么摆盘的”**
   - 每个函数就是一个独立关卡：摆好地形/河道、初始火场、初始分组，再往 `dynamic_events` 列表里塞几个定时触发的动态中断事件（新火 `SPAWN_FIRE`、新平民 `SPAWN_CIVS`、风向树冠火升级 `WIND_SHIFT_ESCALATION`、真/假报警电话 `UNVERIFIED_REPORT`、队友故障 `UNIT_OFFLINE`、冷启动增援 `REINFORCEMENT_JOIN`）。
   - **你后续和合作者扩建场景库，90% 的工作就是在这个文件（或拆成 `scenarios/` 子目录）里写新的关卡生成函数！**

4. **`wildfire_bench/oracle_and_gates.py`（~230 行）——“出完题怎么自动验题防翻车”**
   - 写了一个**不作弊、同样遵守战争迷雾的规则参考策略（Oracle）**，自动跑 7 道门控：
     - Bridge 和 Siloed 都必须 100% 能过（证明题没出死、赶路来得及）；
     - 关掉通信（`No-Comm`）或无视中断（`Ignore-Interrupts`）必须 `0%` 全挂（证明没有白送分）；
     - 真假警报成对检验：装聋不核实必死在真火局，盲目调地面主力必死在假火局；
     - `L3_Tight` 紧死线关：按先来后到（FIFO）飞必超时，按紧急度抢占（EDF）飞才能过。

5. **`wildfire_bench/eval_llm.py`（~160 行）——“怎么把题喂给大模型跑分”**
   - 零剧透的系统提示词 `SYSTEM_PRIMER`（只讲客观物理规律，绝不教模型怎么决策）+ 标准 HTTP 调用任意大模型接口，落盘每局完整轨迹 JSON。

---

## 2. 一局游戏的单步循环到底怎么走的？（5 句话看懂控制流）

在 `eval_llm.py` 的 `while not env.is_done():` 里，每一拍只做 4 步：
1. `woken = env.get_wakeup_units()`：问引擎“这一秒钟哪几个智能体有突发情况需要动脑子？”（其余正在赶路/灭火的人直接跳过，省钱！）。
2. 对每个被喊醒的 `uid`：调 `env.get_agent_observation(uid)` 拿到他自己的实时局部视野与原样保留的 `new_messages` / `message_history`（引擎绝不替他记备忘录）→ 发给大模型 → 拿到 JSON（选什么宏技能 + 显式 `(x, y)` 坐标 + 发不发消息）。
3. `env.assign_macro(...)` & `env.deliver_peer_message(...)`：更新这个人的宏指令；如果他发了消息，按拓扑图原字投递到队友下一拍的 `message_history`。
4. `env.step_world(...)`：所有在线的人往前自动执行 1 拍物理动作 → 火势蔓延 → 检查死线 → 触发到点的动态突发事件 → 进入下一拍！
