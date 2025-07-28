import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    rtab = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('launch_bringup'),
                'launch',
                'rtab_launch.py'
            )
        )
    )

    aria = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('ariaNode'),
                'launch',
                'aria_launch.py'
            )
        )
    )

    joy = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('joy_controller'),
                'launch',
                'joy_launch.py'
            )
        )
    )

    return LaunchDescription([
        rtab,
        aria,
        joy
    ])
