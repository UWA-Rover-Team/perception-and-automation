import launch
import launch_ros.actions
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory 
import os

# To launch: ros2 launch launch_bringup base_station_launch.py

def generate_launch_description():
    teleop_twist_joy_launch = os.path.join(
        get_package_share_directory('teleop_twist_joy'),
        'launch',
        'teleop-launch.py'
    )

    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(teleop_twist_joy_launch),
            launch_arguments={'joy_config': 'xd3'}.items()
        ),

        launch_ros.actions.Node(
            package='joystick_commands',
            executable='joystick_commands',
            name='joystick_node'
        ),

        # launch_ros.actions.Node(
        #     package='joystick_commands',
        #     executable='manipulator_node',
        #     name='manipulator_node'
        # ),

        launch_ros.actions.Node(
            package='master_base',
            executable='main_base_node',
            name='main_base_node'
        )
    ])