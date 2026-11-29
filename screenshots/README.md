# 运行截图（作业验收用）

作业要求「把最终的终端运行结果截图放入自己的仓库」，这个目录就是放截图的地方。
文件名固定成下面这些，README 里已经按这些名字引用，放进去就自动对应上。

| 文件名 | 对应的验收项 | 复现命令 | 画面里必须能看到 |
|---|---|---|---|
| `01_colcon_build.png` | 三个包编译通过、无警告 | `cd ~/launch_task_ws && colcon build --symlink-install` | `Summary: 3 packages finished`，且没有红色 `warning` / `failed` |
| `02_ros2_pkg_list.png` | 编译成功、路径正确 | `source install/setup.bash && ros2 pkg list \| grep demo` | 三行：`demo_bringup` / `demo_monitor` / `demo_nodes_cpp` |
| `03_basic_launch.png` | 基础任务 1 | `ros2 launch demo_bringup basic.launch.py` | 10 条 `hello 0`～`hello 9`；talker 和 listener 各一条 `process has finished cleanly`；最后 `All processes have finished` |
| `04_chain_launch.png` | 核心任务 2（最重要的一张） | `ros2 launch demo_bringup chain.launch.py` | `事件①` `事件②` `事件③` `事件④` 四条日志齐全；monitor 的 `started` 与 `shutting down gracefully, reason=运行满 15.0 秒…`；最后 `All processes have finished, shutting down`，**中间没有 Ctrl+C** |
| `05_monitor_demo.png` | 验收第 4 条（monitor 写文件） | `ros2 launch demo_bringup monitor_demo.launch.py` | monitor 启动日志；`[monitor] 收到第 1 条消息: 'hello 0'` 一直到第 10 条；`共收到 10 条消息` 的关闭日志 |
| `06_monitor_log.png` | 证明 monitor 真的写了文件 | `cat monitor_log.txt` | 10 行 `[...] [n] hello 0..9`（行号 1–10 都看得清） |
| `07_node_list_namespace.png` | 进阶任务 4 | 终端 A 跑 `ros2 launch demo_bringup chain_ns.launch.py`；终端 B 跑 `ros2 node list` | `/demo/talker`、`/demo/listener`、`/demo/monitor` |

可选的加分截图（做了就一起放，没有也不扣分）：

| 文件名 | 内容 |
|---|---|
| `08_monitor_delay_3s.png` | `ros2 launch demo_bringup chain.launch.py monitor_delay:=3.0`，能看出 listener 退出与 monitor 启动之间空了 3 秒 |
| `09_use_logger_false.png` | `ros2 launch demo_bringup chain.launch.py use_logger:=false`，没有 monitor 日志、约 10 秒就结束 |
| `10_sigint.png` | `ros2 launch demo_bringup monitor_only.launch.py` 然后按 `Ctrl+C`，显示 `reason=收到 SIGINT/SIGTERM…` 且进程正常退出 |

## 截图注意事项

- 终端窗口拉宽、字号调大（`Ctrl` + `+`），保证命令和日志都看得清，不要只截半个窗口。
- 每张图最好连"你敲的命令"一起截进去：先 `clear` 再执行命令，截图时把命令行也框进去。
- `04_chain_launch.png` 一条命令要跑约 24 秒，**一定要等到 `All processes have finished` 再截**，
  否则看不出"自动退出"这一点（这是本次补充说明里的硬要求）。
- 如果嫌 24 秒太长，用 `monitor_lifetime:=5.0` 把演示压到约 14 秒，但要在截图里能看出这个参数，
  且 README 里写明 monitor 默认是 15 秒。
- 用 Ubuntu 自带截图：`Shift` + `PrintScreen` 选区域，保存到 `~/launch_task_ws/screenshots/`。
- 文件名全用英文小写，不要用中文名或空格（避免 GitHub 显示和引用出问题）。
- 不要在截图上 P 图、拼接，老师一眼能看出来。
