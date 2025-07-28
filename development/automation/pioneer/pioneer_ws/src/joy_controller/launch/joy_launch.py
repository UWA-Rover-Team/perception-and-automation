import os
from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    joy_params= os.path.join(get_package_share_directory('joy_controller'),'config','joystick.yaml')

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
        #remappings=[('/cmd_vel','/cmd_veljoy')],
    )
    
    return LaunchDescription([
        joy,
        teleop,
    ])
