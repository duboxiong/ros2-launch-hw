# 挑战任务 7：launch 的事件机制 vs. ros2 lifecycle（生命周期节点）

**一段话结论：**

launch 的事件机制和 lifecycle 节点都能“管理节点状态”，但管理的是两个不同层次的东西。
launch 的事件机制是**进程级、外部编排**：它站在 launch 服务（`launch` / `launch_ros`）的位置，
通过事件总线观察每个子进程的 `ProcessStarted` / `ProcessExited` / `ProcessIO` 事件，
再用 `EventHandler` 决定“接下来启动谁、关掉谁、打印什么、什么时候整体 `Shutdown`”。
它看到的是“进程还活着吗、退出码是多少、往 stdout 打了什么”，**看不到节点内部的业务状态**
（有没有 configure 完、有没有话题订阅成功、参数是否就绪），也不需要改动节点代码，
一个 launch 文件就能跨界编排多个包、多个进程，代价是控制粒度粗（只能启动 / 杀进程 / 结束整个 launch）、
状态不可查询、也无法让节点“半启动”。
lifecycle 节点则是**节点级、内部状态机**：状态机（`unconfigured → inactive → active → finalized`，
以及 `configure` / `activate` / `deactivate` / `cleanup` / `shutdown` 转换）实现在节点自己内部
（`rclcpp_lifecycle` / `rclpy_lifecycle`），外部通过标准的 `change_state`、`get_state` 服务驱动和查询，
状态语义明确、可等待、可回退：只有进入 `active` 才真正发布数据、占用硬件资源，`inactive` 时保留配置但不工作，
所以能做到“先配置好所有节点、最后一起激活”“切换参数时平滑重启”“单个节点故障时降级而不整体崩”。launch 侧
也有对应的 `LifecycleNode` action、`launch_ros.events.lifecycle.ChangeState` / `StateTransition` 事件和
`OnStateTransition` 处理器，于是两者可以配合使用：**launch 事件负责进程的生杀与编排，lifecycle 负责节点内部状态的
受控迁移**——这也是实际项目里最常见的组合（launch 里先 `include` 一个 lifecycle manager，绑定好各节点，
再用 `EmitEvent(ChangeState(...))` 加上 `OnStateTransition` 串起“configure 全部 → 统一 activate”的确定性启动流程）。

## 对比表

| 维度 | launch 事件机制 | lifecycle 节点 |
|---|---|---|
| 控制粒度 | 进程（可执行文件） | 节点内部状态 |
| 状态模型 | 无显式状态，只有“运行中 / 已退出（退出码）” | 显式状态机：`unconfigured / inactive / active / finalized` + 8 种转换 |
| 谁在观察 | launch 服务（外部），`OnProcessStart/Exit/IO` | 节点自身（内部），`on_configure/on_activate/...` 回调 |
| 对外接口 | Python `EventHandler` 订阅 launch 事件总线 | ROS 服务 `change_state`、`get_state`、参数服务；事件 `ChangeState` |
| 状态可查询 | 不可（只能看进程是否存活、退出码） | 可查询、可等待（`OnStateTransition`） |
| 能否“半启动” | 不能，进程要么跑要么不跑 | 能，`inactive` 时已加载配置但不对外工作 |
| 是否需要改节点代码 | 不需要，任何可执行文件都能被编排 | 需要，节点必须基于 lifecycle 框架实现 |
| 典型用途 | 启动顺序、依赖回收、失败重启、整体优雅停机 | 硬件/驱动初始化、传感器标定、平滑参数切换、安全降级 |
| 进程崩溃时 | 立刻收到 `OnProcessExit`，可触发重启/收尾 | 状态机本身感知不到（进程已死），需要 launch 或 lifecycle manager 兜底 |
| 组合方式 | `OnProcessExit` → 下一步 or `Shutdown()` | launch 中 `LifecycleNode` + `EmitEvent(ChangeState(...))` + `OnStateTransition` |

## 一句话答辩版

> launch 的事件机制是“进程级的、由外向内”的编排，只能看到进程存活 / 退出码并做启动、杀进程、整体停机；
> lifecycle 是“节点级的、由内向外”的状态机，状态可查询、可等待，能让节点处于“已配置但不工作”的中间态。
> 两者不是替代关系：一个管进程的生杀与顺序，一个管节点内部资源的受控启停，实际项目里常一起用。
