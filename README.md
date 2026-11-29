# ROS2 Humble Launch 事件联动作业

**姓名**：____________　**学号**：____________　**班级**：____________

> 仓库根目录 = 工作空间根目录（`src/` 就在根下），clone 下来直接
> `colcon build --symlink-install` 就能编译。提交 GitHub 前的自检表见 [SUBMIT.md](SUBMIT.md)。

三个功能包，同属一个工作空间 `~/launch_task_ws/src`：

| 功能包 | 构建类型 | 职责 |
|---|---|---|
| `demo_nodes_cpp` | `ament_cmake` (rclcpp) | `talker`（1 Hz 发 `hello 0..9`，发满 10 条自退，exit code 0）、`listener`（打印消息，数满 10 条后自退 —— 方案 A） |
| `demo_monitor` | `ament_cmake` (rclcpp) | `monitor`（启动打印带 pid 的醒目日志、订阅 topic 追加写文件、**运行满 15 秒自退出**、捕获 SIGINT 打印关闭日志后主动退出） |
| `demo_bringup` | `ament_cmake`（纯 launch 包） | 不放节点代码，只放 `launch/` 下的 6 个 launch 文件 |

```
launch_task_ws/
├── src/
│   ├── demo_nodes_cpp/
│   │   ├── CMakeLists.txt
│   │   ├── package.xml
│   │   └── src/{talker.cpp, listener.cpp}
│   ├── demo_monitor/
│   │   ├── CMakeLists.txt
│   │   ├── package.xml
│   │   ├── config/monitor_params.yaml
│   │   └── src/monitor.cpp
│   └── demo_bringup/
│       ├── CMakeLists.txt
│       ├── package.xml
│       └── launch/
│           ├── basic.launch.py         # 基础任务 1
│           ├── chain.launch.py         # 核心任务 2（事件链）
│           ├── chain_ns.launch.py      # 进阶任务 4（命名空间）
│           ├── bringup_all.launch.py   # 挑战任务 6（include 复用）
│           ├── monitor_demo.launch.py  # 验收第 4 条：monitor 写文件
│           └── monitor_only.launch.py  # 辅助：单独观察 monitor 的 SIGINT 行为
├── docs/07_launch事件机制_vs_生命周期节点.md   # 挑战任务 7
├── screenshots/                              # 运行截图（01_colcon_build.png … 07_node_list_namespace.png）
│   └── README.md                             # 每张图对应哪个验收项、怎么拍
├── .gitignore                                # 排除 build/ install/ log/
├── SUBMIT.md                                 # 提交自检清单 + 给老师的消息模板
└── README.md
```

---

## 0. 与《补充说明》的对齐（先看这一节）

| 补充说明的要求 | 本仓库的做法 | 在哪看 |
|---|---|---|
| monitor 必须能自行退出，二选一 | **选条件（1）：启动后运行满 15 秒自动 `rclcpp::shutdown()` 并 return 0**。参数 `lifetime_sec`，默认 `15.0`，可命令行改 | `monitor.cpp`、§4.1 |
| 关闭 listener 允许 A/B/C 三选一 | **用方案 A**：listener 自己数收到的消息，满 `exit_after_msgs`（默认 10）后主动退出，退出码 0 | `listener.cpp`、§4.2 |
| monitor 收不到消息的时序问题 | 写文件验证搬到新文件 `monitor_demo.launch.py`（talker + monitor 同时跑）；`chain` 只验证 monitor 的启动/关闭日志与事件链 | `monitor_demo.launch.py`、§7 |
| SIGINT 后必须真的退出 | 打印 `[monitor] shutting down gracefully ...` → 关文件 → `rclcpp::shutdown()` → `return 0`，`OnProcessExit` 必然触发 | `monitor.cpp` 的 `main()` |

**为什么 monitor 只能选条件（1）15 秒、不能用条件（2）"收满 5 条"：**
补充说明第 3 条已经点明，`chain` 里 monitor 是在 talker 退出之后才启动的，此时 topic 上没有发布者，
monitor 一条消息都收不到。若用"收满 5 条退出"，`chain` 里的 monitor 会永远不退，
`OnProcessExit(monitor)` 永不触发，整条事件链就挂住了。所以"运行满 15 秒"这条在本作业里是唯一可行的。

---

## 1. 环境与编译

Ubuntu 22.04 + ROS2 Humble（`ros-humble-desktop` 已包含 `rclcpp`、`launch`、`launch_ros`）。

```bash
mkdir -p ~/launch_task_ws/src
cd ~/launch_task_ws/src
git clone <你的仓库地址> .        # 或者直接把 src/ 下的三个包拷进来

cd ~/launch_task_ws
rosdep install --from-paths src --ignore-src -y --rosdistro humble
colcon build --symlink-install
source install/setup.bash
```

代码按 `-Wall -Wextra -Wpedantic` 编写，三个可执行文件不产生告警。

---

## 2. 基础任务：`basic.launch.py`

```bash
ros2 launch demo_bringup basic.launch.py
ros2 launch demo_bringup basic.launch.py topic:=my_chatter talker_name:=talker_A
```

要点：
- `DeclareLaunchArgument` 声明 `topic`（默认 `chatter`）与 `talker_name`（默认 `talker`）；
- `Node` 里用 `LaunchConfiguration` 读参数，并用 `remappings=[('chatter', topic)]` 把代码里写死的
  `chatter` 重映射成运行时传入的名字；
- 约 10 秒后 talker（发满 10 条）与 listener（收满 10 条，方案 A）先后自己退出，
  两个进程都没了之后 launch 进入 idle，**自动结束，不需要 Ctrl+C**。

---

## 3. 核心任务：`chain.launch.py`

```bash
ros2 launch demo_bringup chain.launch.py
```

### 3.1 事件链时序（默认参数，全程约 24 秒）

| 时刻 | 发生了什么 | 由谁触发 |
|---|---|---|
| ≈0 s | `talker` + `listener` 启动 | — |
| ≈9 s | `talker` 发满 10 条后退出（exit code 0） | 自身逻辑 |
| ≈9 s | `listener` 收到第 10 条后退出（exit code 0） | 方案 A，自身计数 |
| ≈9 s | 打印“事件①”，`monitor` 在 `monitor_delay` 秒后启动 | `OnProcessExit(talker)` / `OnProcessExit(listener)` |
| ≈9 s | `monitor` 打印 `[monitor] started, pid=...`，之后静默 | `OnProcessStart(monitor)` → 事件③ |
| ≈24 s | `monitor` 运行满 15 秒，打印 `shutting down gracefully, reason=运行满 15.0 秒…` 并退出 | 自身 15 秒条件 |
| ≈24 s | 打印“事件④”，`EmitEvent(Shutdown())`，整个 launch 结束 | `OnProcessExit(monitor)` |

> 注意：`monitor_log.txt` 在 `chain` 里**大概率是空的**（或只有上一轮留下的内容），这是补充说明里
> 明确认可的现象 —— monitor 启动时发布者已经不在了。写文件功能请在 `monitor_demo.launch.py` 里验证（§7）。

### 3.2 关闭 listener 为什么用方案 A

补充说明允许三选一，我们选 A，理由是确定性和可移植性：

| 方案 | 做法 | 评价 |
|---|---|---|
| **A（本仓库采用）** | listener 自己数消息，满 10 条 `return 0` | 不依赖外部工具、不依赖进程名，行为完全确定；缺点是 listener 有"自我意识"，不是被 launch 关掉的 |
| B | `OnProcessExit(talker)` → `TimerAction` + `ExecuteProcess(cmd=['pkill','-INT','listener'])` | 是 workaround：`pkill -x listener` 依赖进程名唯一，同一台机器上跑第二个 listener 就会误杀；`pkill` 找不到进程时返回 1，launch 日志会多一条错误 |
| C | `OnProcessExit(talker)` 触发自定义事件，节点侧订阅话题/服务后自己退出 | 语义最干净，但要再加一套控制话题，对本题属于过度设计 |

补充一点（老师原话说"ROS2 launch 没有直接关闭单个 Node action 的 API"）：
launch 确实没有"关闭某个 Node action"的 API，但对**进程**有定向事件
`launch.events.process.ShutdownProcess` / `SignalProcess`，由 `ExecuteLocal` 内部注册的 handler 处理
（`execute_local.py` 里能看到 `matcher=lambda event: is_a_subclass(event, ShutdownProcess)`）。
也就是说 `EmitEvent(ShutdownProcess(process_matcher=matches_action(listener)))` 在技术上可以只关掉一个进程。
本作业按补充说明采用方案 A，但把这个 API 记在这里，作为"如果一定要由 launch 关进程"的备选。

### 3.3 关键实现点

```python
# 事件①：talker 退出（listener 不需要 launch 干预，它自己会退）
RegisterEventHandler(OnProcessExit(target_action=talker, on_exit=[
    LogInfo(msg='[chain] 事件①：talker 已退出（exit code 0）'),
    LogInfo(msg='[chain] 事件①：listener 采用方案 A（自己数满 10 条后自退），launch 不做任何关闭动作'),
]))

# 事件②：listener 退出 → 延时启动 monitor
RegisterEventHandler(OnProcessExit(target_action=listener, on_exit=[
    LogInfo(msg='[chain] 事件②：listener 已退出（exit code 0）'),
    TimerAction(period=monitor_delay, actions=[monitor]),
]))

# 事件④：monitor 自退出 → 关整个 launch
RegisterEventHandler(OnProcessExit(target_action=monitor, on_exit=[
    LogInfo(msg='[chain] 事件④：monitor 已自行退出，发出 Shutdown 事件，launch 自动结束'),
    EmitEvent(event=Shutdown(reason='chain.launch.py：事件链全部执行完毕')),
]))
```

### 3.4 预期终端输出（示意，pid / 时间戳不同）

```
[INFO] [chain-1]: process started with pid [21001]
[INFO] [chain-2]: process started with pid [21003]
[chain-2] [INFO] [...] [listener]: [listener] 已启动，收到 10 条消息后自行退出（方案 A）
[chain-2] [INFO] [...] [listener]: I heard: 'hello 0'  (1/10)
...
[chain-1] [INFO] [...] [talker]: Publishing: 'hello 9'  (10/10)
[chain-2] [INFO] [...] [listener]: I heard: 'hello 9'  (10/10)
[chain-2] [INFO] [...] [listener]: [listener] 已收到 10 条消息，达到退出条件，主动退出（exit code 0）
[chain-1] [INFO] [...] [talker]: [talker] 已发满给定条数，主动退出（exit code 0）
[chain-1] [INFO] [...] [talker]: process has finished cleanly [pid 21001]
[chain-2] [INFO] [...] [listener]: process has finished cleanly [pid 21003]
[launch.user]: [chain] 事件①：talker 已退出（exit code 0）
[launch.user]: [chain] 事件②：listener 已退出（exit code 0）
[launch.user]: [chain] 事件②：monitor 将在 0.0 秒后启动
[chain-3]: process started with pid [21120]
[chain-3] [WARN] [...] [monitor]: ==================== [monitor] started, pid=21120, topic='chatter', log_file='monitor_log.txt', 自退出条件: 运行满 15.0 秒 ====================
[launch.user]: [chain] 事件③：monitor 已启动（启动日志见上）
[launch.user]: [chain] 事件③：monitor 会在运行满 15.0 秒后自行退出，随后触发事件④
（静默 15 秒）
[chain-3] [WARN] [...] [monitor]: ==================== [monitor] shutting down gracefully, reason=运行满 15.0 秒，触发自退出条件（1）, 共收到 0 条消息, 日志文件 'monitor_log.txt' ====================
[chain-3] [INFO] [...] [monitor]: process has finished cleanly [pid 21120]
[launch.user]: [chain] 事件④：monitor 已自行退出，发出 Shutdown 事件，launch 自动结束
[INFO] [launch]: All processes have finished, shutting down.
```

演示时嫌 15 秒太长，可以 `monitor_lifetime:=5.0` 把整条链压到约 14 秒。

---

## 4. 进阶任务

### 4.1 任务 3：`TimerAction` 延 3 秒启动 monitor

```bash
ros2 launch demo_bringup chain.launch.py monitor_delay:=3.0
```

`monitor_delay` 默认 `0.0`，设为 `3.0` 后能看到 listener 退出与 monitor 启动之间空 3 秒：

```
[chain] 事件②：listener 已退出（exit code 0）
[chain] 事件②：monitor 将在 3.0 秒后启动
（此处静默 3 秒）
[chain-3]: process started with pid [...]
```

### 4.2 任务 4：`GroupAction` 命名空间

```bash
ros2 launch demo_bringup chain_ns.launch.py
# launch 还在运行时，另开一个终端：
ros2 node list     # /demo/talker  /demo/listener  /demo/monitor
ros2 topic list    # /demo/chatter
```

`talker` / `listener` 放在 `GroupAction([PushRosNamespace('demo'), ...])` 里；
`monitor` 是被事件链延迟启动的，同一个 `Node` action 不能被 execute 两次，
所以它不在 GroupAction 里，而是用 `namespace='demo'` 参数落到同一命名空间
（相对 topic `chatter` 依然解析成 `/demo/chatter`）。

### 4.3 任务 5：`use_logger` 布尔参数 + `IfCondition`

```bash
ros2 launch demo_bringup chain.launch.py use_logger:=true     # monitor 启动 → 15 秒后自退 → 事件④ → 结束
ros2 launch demo_bringup chain.launch.py use_logger:=false    # 跳过 monitor，listener 一退出就直接收尾
```

| | `use_logger:=true` | `use_logger:=false` |
|---|---|---|
| monitor 进程 | 启动，打印启动/关闭日志 | 完全不启动 |
| 结束方式 | `OnProcessExit(monitor)` → `Shutdown()` | `OnProcessExit(listener)` 里用 `UnlessCondition` 直接 `Shutdown()` |
| 总时长 | ≈24 s | ≈10 s |

实现上 `monitor` 的 `Node` 带 `IfCondition(use_logger)`；`use_logger=false` 时没人再触发 `Shutdown`，
所以事件②里额外挂了 `UnlessCondition(use_logger)` 的 `LogInfo` + `EmitEvent(Shutdown())`。

---

## 5. 挑战任务 6：`IncludeLaunchDescription` 复用

```bash
ros2 launch demo_bringup bringup_all.launch.py
ros2 launch demo_bringup bringup_all.launch.py topic:=my_chatter exit_after:=30.0
```

父 launch 不重复写 `talker`/`listener`，而是把 `basic.launch.py` 当子 launch 包含进来，并透传参数：

```python
basic = IncludeLaunchDescription(
    PythonLaunchDescriptionSource(
        os.path.join(get_package_share_directory('demo_bringup'), 'launch', 'basic.launch.py')),
    launch_arguments={'topic': topic, 'talker_name': 'talker_from_bringup'}.items(),
)
```

体会到的组合式设计：子 launch 通过 `DeclareLaunchArgument` 把"参数面"暴露出来，父 launch 只负责传参和拼装
（这里额外加了 `monitor`），子 launch 本身不用改。父 launch 另有一个 `exit_after`（默认 20 秒）保底定时收尾，
保证演示时一定在 20 秒内结束。

## 6. 挑战任务 7：调研说明

见 [`docs/07_launch事件机制_vs_生命周期节点.md`](docs/07_launch事件机制_vs_生命周期节点.md)（一段话结论 + 对比表 + 答辩版）。

---

## 7. 验收第 4 条：`monitor_demo.launch.py` 验证 monitor 写文件

```bash
ros2 launch demo_bringup monitor_demo.launch.py
cat monitor_log.txt
```

这个 launch 里 `talker` 和 `monitor` 是**同时**启动的（约 15 秒结束，不需要 Ctrl+C）：

```
[chain-1] [INFO] [...] [talker]: Publishing: 'hello 0'  (1/10)
[chain-2] [WARN] [...] [monitor]: ==================== [monitor] started, pid=..., topic='chatter', ...
[chain-2] [INFO] [...] [monitor]: [monitor] 收到第 1 条消息: 'hello 0'
...
[chain-2] [INFO] [...] [monitor]: [monitor] 收到第 10 条消息: 'hello 9'
[chain-1] [INFO] [...] [talker]: process has finished cleanly
（monitor 等到第 15 秒）
[chain-2] [WARN] [...] [monitor]: ==================== [monitor] shutting down gracefully, reason=运行满 15.0 秒，触发自退出条件（1）, 共收到 10 条消息 ...
```

`cat monitor_log.txt`：

```
[1764xxxxx.123] [1] hello 0
[1764xxxxx.223] [2] hello 1
...
[1764xxxxx.112] [10] hello 9
```

格式：`[ROS 时间戳] [第几条] 消息内容`。每写一条都 `std::endl` 落盘，被 SIGINT 杀掉也不丢数据；
文件以 `app` 模式打开，多次运行是追加的，想清空就 `rm monitor_log.txt`。也可以指定路径：

```bash
ros2 launch demo_bringup monitor_demo.launch.py log_file:=/tmp/monitor_log.txt
```

> 顺带一提：`monitor_only.launch.py` 只启动 monitor，用来单独验证 SIGINT ——
> 跑起来按 `Ctrl+C`，应看到 `shutting down gracefully, reason=收到 SIGINT/SIGTERM…`，然后进程正常退出。

---

## 8. 设计说明（三个容易被追问的点）

1. **`monitor` 为什么要覆盖 rclcpp 的 SIGINT 处理函数**
   `rclcpp::init()` 默认装了自己的 SIGINT/SIGTERM 处理函数，收到信号直接 shutdown，业务代码来不及打印日志。
   作业要求"关闭时打印日志 + 要真的退出"，所以 `init()` 之后用 `sigaction()` 覆盖成"只置
   `volatile sig_atomic_t` 标志"的版本，由主循环收尾：打印关闭日志 → 关文件 → `rclcpp::shutdown()` → `return 0`。
   信号处理函数里只置标志，不调用日志/文件 IO/加锁（这些不是异步信号安全的）。

2. **自退出为什么用"手写 spin 循环"而不是 `rclcpp::spin()`**
   `rclcpp::spin()` 会一直阻塞到 context 被关闭，没有"到点了就自己收尾"的地方。
   `monitor` 和 `listener` 都改成 `while (rclcpp::ok() && !退出条件) { spin_some(); 睡 20~50 ms; }`，
   循环退出后先打日志、关文件，再 `shutdown()`，顺序可控、日志一定打得出来。
   1 Hz 的数据量下，这个循环带来的延迟完全无所谓。

3. **QoS 为什么用 `KeepLast(10) + TRANSIENT_LOCAL`**
   `talker` 与 `monitor` 收发端都用这个 QoS，是为 `monitor_demo.launch.py` 这种"monitor 比 talker 晚一点启动"
   的场景准备的：DDS 会把最近 10 条样本留在 publisher 侧，迟加入的订阅者能补收。
   但要注意它的边界：**publisher 进程退出后样本随之销毁**，所以 `chain` 里后启动的 monitor 依然收不到 ——
   这也是补充说明把"写文件验证"挪出 chain 的根本原因。

4. **`talker` 为什么先等订阅者再发**
   DDS 发现有延迟，若 `talker` 启动即发，第一条消息常在 `listener` 匹配完成前丢掉，导致"只看到 9 条"。
   `talker` 用 `get_subscription_count()` 最多等 5 s，保证 10 条都被收到；超时则打印警告照常发布。

---

## 9. 验收对照

| 任务书验收项 | 怎么演示 |
|---|---|
| 三个包 `colcon build` 全部通过、无警告 | `colcon build --symlink-install` |
| `basic.launch.py` | 10 条 `hello 0..9`，talker/listener 先后自退，launch 自动结束 |
| `chain.launch.py` 全流程自动跑完并自动退出 | 四条事件依次出现，约 24 秒后 `All processes have finished, shutting down.`，全程无 `Ctrl+C` |
| monitor 启动/关闭日志 | `chain` 里 `[monitor] started, pid=...` 与 `shutting down gracefully, reason=运行满 15.0 秒…` |
| monitor 确实收到了消息（验收第 4 条） | `monitor_demo.launch.py` + `cat monitor_log.txt`（10 行） |
| 进阶任务 | `monitor_delay:=3.0`、`chain_ns.launch.py` + `ros2 node list`、`use_logger:=true/false` |

**需要你自己补的截图**（我这边是 Windows，没有 ROS2 环境，只能保证代码正确性，跑不出真实界面）。
按 [screenshots/README.md](screenshots/README.md) 的文件名和拍摄要求，把下面 7 张图放进 `screenshots/`：

| 文件名 | 画面里必须能看到 |
|---|---|
| `01_colcon_build.png` | `colcon build` 结果：`Summary: 3 packages finished`，无 warning/failed |
| `02_ros2_pkg_list.png` | `ros2 pkg list \| grep demo` 输出三个包名 |
| `03_basic_launch.png` | 10 条 `hello 0..9`，两个 `process has finished cleanly` |
| `04_chain_launch.png` | 四条事件 `事件①…事件④` + monitor 的 started / shutting down + `All processes have finished`（中间没有 Ctrl+C） |
| `05_monitor_demo.png` | `monitor_demo.launch.py`：monitor 启动日志 + 收到第 1..10 条 + `共收到 10 条消息` 关闭日志 |
| `06_monitor_log.png` | `cat monitor_log.txt` 的 10 行 `hello 0..9` |
| `07_node_list_namespace.png` | `ros2 node list` 显示 `/demo/talker`、`/demo/listener`、`/demo/monitor` |

---

## 10. 已验证 / 未验证

**已验证**（在没有 ROS2 的 Windows 机器上做的静态验证）：
- 3 个 C++ 文件用"按 Humble 真实 API 写的最小桩头文件"做了 `-Wall -Wextra -Wpedantic -fsyntax-only` 编译，
  零告警、零报错（`printf` 格式串类型也检查了）；
- 6 个 launch 文件在"按 Humble 真实签名写的桩模块"下真实执行了 `generate_launch_description()`，
  导入路径、关键字参数名、条件表达式，以及"同一个 Node action 是否被重复使用"都检查过。

**未验证**（需要在 Ubuntu + ROS2 Humble 上跑）：
- 真实编译（`rclcpp` 头文件、`colcon`）、DDS 发现时序、`SIGINT` 实际行为、整条事件链的实际时序。

## 11. 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| `chain` 卡在 monitor 之后不退 | monitor 的 `lifetime_sec` 太大（默认 15 s，属正常）；或 monitor 没编译进新代码。可 `monitor_lifetime:=5.0` 缩短观察 |
| 启动报 `InvalidParameterTypeException` / `expected [double] got [integer]` | `monitor_lifetime:=5` 被 YAML 当成整数 | 写成小数：`monitor_lifetime:=5.0`（代码里已兜底：会回退 15.0 并打告警） |
| `chain` 里 `monitor_log.txt` 是空的 | **正常现象**，见补充说明第 3 条：monitor 启动时发布者已退出。写文件请用 `monitor_demo.launch.py` |
| `basic` 只打印 9 条 `I heard` | talker 没等到订阅者。确认用的是本仓库的 talker（带 `get_subscription_count()` 等待） |
| `listener` 永远不退出 | 被传了 `exit_after_msgs:=0`（参数 0 表示永不退出，用于复现原任务书行为） |
| 日志里出现 `process has died ... exit code -2` | 进程被信号杀死。正常路径都是 exit code 0；出现 -2 说明是被 SIGINT 直接带走的（例如 `pkill` 方案或 Ctrl+C） |
| `ros2 node list` 看不到 `/demo/*` | 运行的是 `chain.launch.py` 而不是 `chain_ns.launch.py` |

## 12. 提交到 GitHub

```bash
cd ~/launch_task_ws
git status                                    # 确认没有 build/ install/ log/
git add .
git commit -m "feat: ROS2 launch 事件联动作业（三个功能包 + 6 个 launch 文件 + 截图）"
git push
```

完整流程（建仓、SSH / PAT 配置、截图入库、换目录重新 clone 验证、常见报错）见
[SUBMIT.md](SUBMIT.md)。提交前请逐项打勾那份自检表。

---

## 勘误（实测补充）

- ROS2 Humble 的 `ros2 launch` 在所有进程退出后**不会**打印
  `All processes have finished, shutting down.`，而是最后一条日志之后直接回到 shell 提示符。
  判断"自动结束"的依据是：出现 `事件④：monitor 已自行退出…`、回到提示符、且全程没有 Ctrl+C。
- `colcon build` 出现的 `packages are already built in one or more underlay workspaces:
  'demo_nodes_cpp' is in /opt/ros/humble` 属正常：任务书指定的包名与 ROS2 官方 demo 包同名，
  加 `--allow-overriding demo_nodes_cpp` 即可消除（编译截图即用了该参数，故零警告）。
