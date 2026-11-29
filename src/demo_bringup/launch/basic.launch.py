# =============================================================================================
# 基础任务 1：basic.launch.py
#   - 同时启动 talker 和 listener；
#   - 用 DeclareLaunchArgument 提供 topic 名（默认 chatter）与 talker 节点名（默认 talker）；
#   - 在 Node action 中用 LaunchConfiguration 读取参数，并用 remappings 重映射 topic。
#
# 补充说明之后的行为：talker 发满 10 条自退，listener 收到第 10 条也自退（方案 A），
# 两个进程都退出后 launch 进入 idle 会自动结束，不需要 Ctrl+C。
#
# 运行： ros2 launch demo_bringup basic.launch.py
# 带参： ros2 launch demo_bringup basic.launch.py topic:=my_chatter talker_name:=talker_A
# =============================================================================================

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # LaunchConfiguration 是“占位符”，真正取值发生在 launch 启动的那一刻，
    # 所以可以在 DeclareLaunchArgument 里给出默认值，也可以由命令行参数覆盖。
    topic = LaunchConfiguration('topic')
    talker_name = LaunchConfiguration('talker_name')

    declared_arguments = [
        DeclareLaunchArgument(
            'topic',
            default_value='chatter',
            description='talker / listener 通信使用的 topic 名（重映射到各自的 chatter）',
        ),
        DeclareLaunchArgument(
            'talker_name',
            default_value='talker',
            description='talker 节点的名字',
        ),
    ]

    talker = Node(
        package='demo_nodes_cpp',
        executable='talker',
        name=talker_name,          # 节点名也可以用 LaunchConfiguration
        output='screen',
        # remappings: (本节点代码里写死的名字, 运行期真正使用的名字)
        remappings=[('chatter', topic)],
    )

    listener = Node(
        package='demo_nodes_cpp',
        executable='listener',
        name='listener',
        output='screen',
        remappings=[('chatter', topic)],
    )

    return LaunchDescription(declared_arguments + [talker, listener])
