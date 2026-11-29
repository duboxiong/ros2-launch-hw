# =============================================================================================
# 辅助文件：monitor_only.launch.py —— 只启动 monitor，用来单独检查它的启动/关闭日志
#
# 用途：
#   1) 验证 monitor 启动日志带 pid；
#   2) 验证 monitor 能捕获 SIGINT：在终端按 Ctrl+C，应看到
#      "[monitor] shutting down gracefully"；
#   3) 配合手动发消息验证写文件：
#      ros2 topic pub -r 1 /chatter std_msgs/msg/String "{data: 'manual hello'}"
#
# 运行：
#   ros2 launch demo_bringup monitor_only.launch.py
#   ros2 launch demo_bringup monitor_only.launch.py topic:=my_chatter log_file:=/tmp/monitor_log.txt
# =============================================================================================

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    log_file = LaunchConfiguration('log_file')

    declared_arguments = [
        DeclareLaunchArgument('topic', default_value='chatter',
                              description='monitor 订阅的 topic 名'),
        DeclareLaunchArgument('log_file', default_value='monitor_log.txt',
                              description='消息写入的文件路径'),
    ]

    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        output='screen',
        parameters=[{'topic': topic, 'log_file': log_file}],
    )

    return LaunchDescription(declared_arguments + [monitor])
