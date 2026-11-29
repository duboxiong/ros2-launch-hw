# =============================================================================================
# 进阶任务 4：chain_ns.launch.py —— 用 GroupAction 把节点压进命名空间 demo，并验证命名空间生效
#
# 与 chain.launch.py 的差别只有两点：
#   1) talker / listener 放在 GroupAction([PushRosNamespace('demo'), ...]) 里；
#   2) 节点里的相对 topic "chatter" 自动解析成 "/demo/chatter"，
#      monitor 因为是被事件链延迟启动的，不能用同一个 GroupAction（同一个 Node action 不能 execute 两次），
#      所以用 namespace='demo' 参数落到同一个命名空间。
# 其余（方案 A 的 listener 自退、monitor 15 秒自退、事件链四条事件）与 chain.launch.py 完全一致。
#
# 运行：
#   ros2 launch demo_bringup chain_ns.launch.py
#   launch 还在跑的时候另开一个终端验证：
#     ros2 node list      # 期望：/demo/talker  /demo/listener  /demo/monitor
#     ros2 topic list     # 期望：/demo/chatter
# =============================================================================================

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    GroupAction,
    LogInfo,
    RegisterEventHandler,
    TimerAction,
)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit, OnProcessStart
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, PushRosNamespace


def generate_launch_description():
    namespace = LaunchConfiguration('namespace')
    use_logger = LaunchConfiguration('use_logger')
    log_file = LaunchConfiguration('log_file')
    monitor_lifetime = LaunchConfiguration('monitor_lifetime')

    declared_arguments = [
        DeclareLaunchArgument('namespace', default_value='demo',
                              description='talker / listener / monitor 所在的命名空间'),
        DeclareLaunchArgument('use_logger', default_value='true',
                              description='是否启动 monitor'),
        DeclareLaunchArgument('log_file', default_value='monitor_log.txt',
                              description='monitor 写消息的文件'),
        DeclareLaunchArgument('monitor_lifetime', default_value='15.0',
                              description='monitor 存活多少秒后自退出'),
    ]

    talker = Node(
        package='demo_nodes_cpp',
        executable='talker',
        name='talker',
        output='screen',
    )

    # 方案 A：listener 自己数满 10 条后退出
    listener = Node(
        package='demo_nodes_cpp',
        executable='listener',
        name='listener',
        output='screen',
    )

    # monitor 由事件链延迟启动，单独用 namespace 参数落到 /demo 下
    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        namespace=namespace,
        output='screen',
        parameters=[{
            'topic': 'chatter',              # 相对名 → /demo/chatter
            'log_file': log_file,
            'lifetime_sec': monitor_lifetime,
        }],
        condition=IfCondition(use_logger),
    )

    # GroupAction + PushRosNamespace：组内节点自动带上 /demo 前缀（进阶任务 4）
    demo_group = GroupAction([
        PushRosNamespace(namespace),
        talker,
        listener,
    ])

    on_talker_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=talker,
            on_exit=[
                LogInfo(msg=['[ns] 事件①：talker 已退出（命名空间 /', namespace, '）']),
                LogInfo(msg='[ns] 事件①：listener 走方案 A 自行退出'),
            ],
        )
    )

    on_listener_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=listener,
            on_exit=[
                LogInfo(msg='[ns] 事件②：listener 已退出，启动 monitor'),
                LogInfo(msg='[ns] use_logger:=false，跳过 monitor，直接结束',
                        condition=UnlessCondition(use_logger)),
                EmitEvent(event=Shutdown(reason='chain_ns：use_logger:=false'),
                          condition=UnlessCondition(use_logger)),
                TimerAction(period=0.0, actions=[monitor],
                            condition=IfCondition(use_logger)),
            ],
        )
    )

    on_monitor_start = RegisterEventHandler(
        OnProcessStart(
            target_action=monitor,
            on_start=[
                LogInfo(msg=['[ns] 事件③：monitor 已启动，运行满 ', monitor_lifetime,
                             ' 秒后自退出']),
            ],
        )
    )

    on_monitor_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=monitor,
            on_exit=[
                LogInfo(msg='[ns] 事件④：monitor 已自行退出，launch 结束'),
                EmitEvent(event=Shutdown(reason='chain_ns：事件链执行完毕')),
            ],
        )
    )

    return LaunchDescription(
        declared_arguments + [
            LogInfo(msg=['[ns] 命名空间演示：节点将出现在 /', namespace, ' 下']),
            demo_group,
            on_talker_exit,
            on_listener_exit,
            on_monitor_start,
            on_monitor_exit,
        ]
    )
