# =============================================================================================
# 核心任务 2：chain.launch.py —— 事件联动（自动跑完并自动退出，中途不需要 Ctrl+C）
#
# 本文件已按老师《关于 monitor 节点与 chain 事件链的补充说明》调整，三处对齐：
#   ① monitor 自行退出 —— 选条件（1）"运行满 15 秒"（monitor_lifetime，默认 15.0）；
#   ② 关闭 listener  —— 用【方案 A】listener 自己数满 10 条消息后退出，launch 不干预；
#   ③ monitor 写文件 —— 搬出 chain，改在 monitor_demo.launch.py 里验证；
#      chain 只验证"monitor 的启动/关闭日志 + 事件链本身"。
#
# 事件链时序（默认参数）：
#   t≈0 s    talker + listener 启动；talker 以 1 Hz 发 "hello 0..9"
#   t≈9 s    talker 发满 10 条自己退出（exit code 0）；listener 收到第 10 条后同样自退（方案 A）
#            └─ OnProcessExit(talker) → LogInfo（事件①）
#   t≈9 s    listener 退出（exit code 0）
#            └─ OnProcessExit(listener) → LogInfo + TimerAction(monitor_delay) → 启动 monitor（事件②）
#   t≈9 s    monitor 启动，打印带 pid 的启动日志，之后静默等到第 15 秒
#            └─ OnProcessStart(monitor) → LogInfo（事件③）
#   t≈24 s   monitor 运行满 15 秒，主动 rclcpp::shutdown() 退出（exit code 0），
#            退出前打印 "[monitor] shutting down gracefully, reason=运行满 15.0 秒…"
#            └─ OnProcessExit(monitor) → LogInfo + EmitEvent(Shutdown())（事件④）→ 整个 launch 结束
#
# 运行：
#   ros2 launch demo_bringup chain.launch.py
#   ros2 launch demo_bringup chain.launch.py monitor_delay:=3.0     # 进阶任务 3：延时 3 s 启动
#   ros2 launch demo_bringup chain.launch.py monitor_lifetime:=5.0  # 让 monitor 5 秒就退，缩短演示
#   ros2 launch demo_bringup chain.launch.py use_logger:=false      # 进阶任务 5：跳过 monitor
# =============================================================================================

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    LogInfo,
    RegisterEventHandler,
    TimerAction,
)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit, OnProcessStart
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    talker_name = LaunchConfiguration('talker_name')
    use_logger = LaunchConfiguration('use_logger')
    monitor_delay = LaunchConfiguration('monitor_delay')
    monitor_lifetime = LaunchConfiguration('monitor_lifetime')
    log_file = LaunchConfiguration('log_file')

    declared_arguments = [
        DeclareLaunchArgument('topic', default_value='chatter',
                              description='talker / listener / monitor 通信使用的 topic 名'),
        DeclareLaunchArgument('talker_name', default_value='talker',
                              description='talker 节点名'),
        DeclareLaunchArgument('use_logger', default_value='true',
                              description='是否启动 monitor（进阶任务 5 的布尔开关）'),
        DeclareLaunchArgument('monitor_delay', default_value='0.0',
                              description='listener 退出后延时多少秒启动 monitor（进阶任务 3）'),
        DeclareLaunchArgument('monitor_lifetime', default_value='15.0',
                              description='monitor 存活多少秒后自退出（补充说明的自退出条件 1）'),
        DeclareLaunchArgument('log_file', default_value='monitor_log.txt',
                              description='monitor 写消息的文件（相对 launch 的工作目录）'),
    ]

    talker = Node(
        package='demo_nodes_cpp',
        executable='talker',
        name=talker_name,
        output='screen',
        remappings=[('chatter', topic)],
    )

    # 方案 A：listener 自身计数到 10 条后退出（不需要 launch 来关它）
    listener = Node(
        package='demo_nodes_cpp',
        executable='listener',
        name='listener',
        output='screen',
        remappings=[('chatter', topic)],
    )

    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        output='screen',
        parameters=[{
            'topic': topic,
            'log_file': log_file,
            'lifetime_sec': monitor_lifetime,   # 自退出条件（1）：运行满这么多秒
        }],
        condition=IfCondition(use_logger),
    )

    # ---- 事件①：talker 退出 → 打日志（listener 不需要 launch 去关它）----
    on_talker_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=talker,
            on_exit=[
                LogInfo(msg='[chain] 事件①：talker 已退出（exit code 0）'),
                LogInfo(msg='[chain] 事件①：listener 采用方案 A（自己数满 10 条后自退），'
                            'launch 不做任何关闭动作'),
            ],
        )
    )

    # ---- 事件②：listener 退出 → （可选延时）启动 monitor；use_logger:=false 时直接收尾 ----
    on_listener_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=listener,
            on_exit=[
                LogInfo(msg='[chain] 事件②：listener 已退出（exit code 0）'),
                LogInfo(
                    msg='[chain] use_logger:=false，跳过 monitor，直接结束整个 launch',
                    condition=UnlessCondition(use_logger),
                ),
                EmitEvent(
                    event=Shutdown(reason='use_logger:=false，事件链在 listener 退出后结束'),
                    condition=UnlessCondition(use_logger),
                ),
                LogInfo(
                    msg=['[chain] 事件②：monitor 将在 ', monitor_delay, ' 秒后启动'],
                    condition=IfCondition(use_logger),
                ),
                TimerAction(
                    period=monitor_delay,
                    actions=[monitor],
                    condition=IfCondition(use_logger),
                ),
            ],
        )
    )

    # ---- 事件③：monitor 启动 → 打日志（它的退出由自己的 15 秒条件负责）----
    on_monitor_start = RegisterEventHandler(
        OnProcessStart(
            target_action=monitor,
            on_start=[
                LogInfo(msg='[chain] 事件③：monitor 已启动（启动日志见上）'),
                LogInfo(msg=['[chain] 事件③：monitor 会在运行满 ', monitor_lifetime,
                             ' 秒后自行退出，随后触发事件④'],
                        condition=IfCondition(use_logger)),
            ],
        )
    )

    # ---- 事件④：monitor 自退出 → 打日志 + 关整个 launch ----
    on_monitor_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=monitor,
            on_exit=[
                LogInfo(msg='[chain] 事件④：monitor 已自行退出，发出 Shutdown 事件，launch 自动结束'),
                EmitEvent(event=Shutdown(reason='chain.launch.py：事件链全部执行完毕')),
            ],
        )
    )

    return LaunchDescription(
        declared_arguments + [
            LogInfo(msg='[chain] 启动事件链：talker → listener → monitor → Shutdown'),
            talker,
            listener,
            on_talker_exit,
            on_listener_exit,
            on_monitor_start,
            on_monitor_exit,
        ]
    )
