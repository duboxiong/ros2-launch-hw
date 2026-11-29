# =============================================================================================
# 挑战任务 6：bringup_all.launch.py —— 用 IncludeLaunchDescription 复用 basic.launch.py
#
# 设计要点：
#   - basic.launch.py 作为“子 launch”被包含，而不是把 talker / listener 的启动代码再抄一遍，
#     这就是 launch 文件的组合式设计：子 launch 把自己需要的参数（topic、talker_name）
#     通过 launch_arguments 暴露给父 launch，父 launch 只负责拼装。
#   - 父 launch 额外启动 monitor 做旁路记录。
#   - 补充说明之后 talker / listener / monitor 都会自己退出（listener 走方案 A，monitor 走 15 秒条件），
#     理论上 launch 空闲后会自动结束；这里仍然保留一个 exit_after 定时收尾，
#     目的是"无论前面谁卡住，整条 launch 一定在 20 秒内结束"，做演示更可控。
#
# 运行：
#   ros2 launch demo_bringup bringup_all.launch.py
#   ros2 launch demo_bringup bringup_all.launch.py topic:=my_chatter exit_after:=30.0
# =============================================================================================

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    IncludeLaunchDescription,
    LogInfo,
    TimerAction,
)
from launch.events import Shutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    exit_after = LaunchConfiguration('exit_after')
    log_file = LaunchConfiguration('log_file')

    declared_arguments = [
        DeclareLaunchArgument('topic', default_value='chatter',
                              description='转发给 basic.launch.py 的 topic 名'),
        DeclareLaunchArgument('exit_after', default_value='20.0',
                              description='整个 launch 最多运行多少秒就强制结束（保底，不需要 Ctrl+C）'),
        DeclareLaunchArgument('log_file', default_value='monitor_log.txt',
                              description='monitor 写消息的文件'),
    ]

    basic_launch_file = os.path.join(
        get_package_share_directory('demo_bringup'), 'launch', 'basic.launch.py')

    # 子 launch：复用 basic.launch.py，并把自己的参数透传下去
    basic = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(basic_launch_file),
        launch_arguments={
            'topic': topic,
            'talker_name': 'talker_from_bringup',
        }.items(),
    )

    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        output='screen',
        parameters=[{'topic': topic, 'log_file': log_file}],
    )

    auto_exit = TimerAction(
        period=exit_after,
        actions=[
            LogInfo(msg=['[bringup_all] 到达设定时长 ', exit_after,
                         ' 秒，发出 Shutdown 事件结束整个 launch']),
            EmitEvent(event=Shutdown(reason='bringup_all：定时收尾')),
        ],
    )

    return LaunchDescription(
        declared_arguments + [
            LogInfo(msg='[bringup_all] 父 launch 启动：include basic.launch.py + monitor'),
            basic,
            monitor,
            auto_exit,
        ]
    )
