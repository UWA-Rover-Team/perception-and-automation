# Launch file for rover bringup

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():

    # add two launch arguments
    DeclareLaunchArgument(
        'CAN_COMPORT',
        default_value='/dev/ttyUSB0',
        description='Serial port for CAN interface'
    )

    DeclareLaunchArgument(
        'CAN_BAUD_RATE', 
        default_value='115200',
        description='Baud rate for CAN interface'
    )

    health_monitor_node = Node(
        package='urt_rover_master',
        executable='health_monitor',
        name='health_monitor',
        output='screen',
        emulate_tty=True
    )

    drive_control_node = Node(
        package='rover_control_outputs',
        executable='drivetrain_control_out',
        name='drivetrain_control_out',
        output='screen',
        emulate_tty=True
    )

    can_serial_bridge_launch = Node(
        package='can_serial_interface',
        executable='can_serial_interface',
        name= 'can_serial_interface',
        output='screen',
        parameters=[{
            'comport': LaunchConfiguration('CAN_COMPORT'),
            'baud_rate': LaunchConfiguration('CAN_BAUD_RATE')
        }],
        emulate_tty=True
    )

    return LaunchDescription([
        health_monitor_node,
        drive_control_node,
        # can_serial_bridge_launch
    ])




