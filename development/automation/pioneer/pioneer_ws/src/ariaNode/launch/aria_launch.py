import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():

    robot_port = DeclareLaunchArgument(
        'robot_port',
        default_value='/dev/ttyUSB0'
    )

    aria = Node(
        package='ariaNode',
        executable='ariaNode',
        output='screen',
        arguments=['-rp', LaunchConfiguration('robot_port')]
    )

    return LaunchDescription([
        robot_port,
        aria,
    ])
