# Launch file for rover bringup

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():

    # # add two launch arguments
    # declare_can_port = DeclareLaunchArgument(
    #     'CAN_COMPORT',
    #     default_value='/dev/ttyUSB0',
    #     description='Serial port for CAN interface'
    # )

    # declare_can_baud = DeclareLaunchArgument(
    #     'CAN_BAUD_RATE', 
    #     default_value='2000000',
    #     description='Baud rate for CAN interface'
    # )

    health_monitor_node = Node(
        package='urt_rover_master',
        executable='health_monitor',
        name='health_monitor',
        output='screen',
        emulate_tty=True
    )

    # drive_control_node = Node(
    #     package='rover_control_outputs',
    #     executable='drivetrain_control_out',
    #     name='drivetrain_control_out',
    #     output='screen',
    #     emulate_tty=True
    # )

    drive_control_node = Node(
        package='rs485_serial_interface',
        executable='drivetrain_rs485_out',
        name='drivetrain_control_out',
        output='screen',
        emulate_tty=True,
    )

    manip_control_node = Node(
        package='rover_control_outputs',
        executable='manip_control_out',
        name='manip_control_out',
        output='screen',
        emulate_tty=True
    )

    science_control_out_node = Node(
        package='rover_control_outputs',
        executable='science_control_out',
        name='science_control_out',
        output='screen',
        emulate_tty=True
    )

    # can_serial_bridge_launch = Node(
    #     package='can_serial_interface',
    #     executable='can_serial_ros2_node',
    #     name='can_serial_interface',
    #     output='screen',
    #     parameters=[{
    #         'can_port': LaunchConfiguration('CAN_COMPORT'),
    #         'can_baudrate': LaunchConfiguration('CAN_BAUD_RATE'),
    #     }],
    #     emulate_tty=True,
    # )

    return LaunchDescription([
        # declare_can_port,
        # declare_can_baud,
        health_monitor_node,
        drive_control_node,
        # can_serial_bridge_launch,
        manip_control_node,
        science_control_out_node,
    ])




