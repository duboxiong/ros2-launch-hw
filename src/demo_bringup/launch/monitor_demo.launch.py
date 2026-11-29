# =============================================================================================
# 验收第 4 条（按补充说明调整后）：monitor_demo.launch.py —— 专门验证 monitor 的"写文件"功能
#
# 为什么单独做这个 launch：
#   补充说明第 3 条指出，chain 里 monitor 是在 talker 退出后才启动的，此时 topic 上没有发布者，
#   monitor_log.txt 可能是空的。所以验收改成"在单独 launch 里验证 monitor 写文件"：
#   这里让 talker 和 monitor **同时**跑，talker 发 10 条（约 9 秒），monitor 全部收下写进文件，
#   然后 monitor 在运行满 15 秒时自退出，launch 结束。
#
# 预期：
#   - 终端里能看到 10 条 "[monitor] 收到第 N 条消息: 'hello N-1'"；
#   - monitor_log.txt 有 10 行；
#   - 全程不需要 Ctrl+C（两个进程都自己退出，launch 进入 idle 后自行结束）。
#
# 运行：
#   ros2 launch demo_bringup monitor_demo.launch.py
#   cat monitor_log.txt
#   ros2 launch demo_bringup monitor_demo.launch.py log_file:=/tmp/monitor_log.txt
# =============================================================================================

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    log_file = LaunchConfiguration('log_file')
    monitor_lifetime = LaunchConfiguration('monitor_lifetime')

    declared_arguments = [
        DeclareLaunchArgument('topic', default_value='chatter',
                              description='talker / monitor 通信使用的 topic 名'),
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
            'lifetime_sec': monitor_lifetime,
        }],
    )

    return LaunchDescription(
        declared_arguments + [
            LogInfo(msg='[monitor_demo] talker + monitor 同时启动：验证 monitor 的写文件功能'),
            talker,
            monitor,
        ]
    )
