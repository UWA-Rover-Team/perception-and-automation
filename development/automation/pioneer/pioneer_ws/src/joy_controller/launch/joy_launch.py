import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, ExecuteProcess
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    joy_params= os.path.join(get_package_share_directory('controller'),'config','joystick.yaml')

    joy= Node(
        package="joy",
        executable= "joy_node",
        parameters=[joy_params],
    )

    teleop=Node(
        package="teleop_twist_joy",
        name="teleop_twist_joy_node",
        executable="teleop_node",
        parameters=[joy_params],
        remappings=[('/cmd_vel','/cmd_veljoy')],
    )
    
    return LaunchDescription([
        joy,
        teleop,
    ])
