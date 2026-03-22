from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description():

    health_monitor_node = Node(
        package='urt_base_master',
        executable='health_monitor_base',
        name='health_monitor_base',
        output='screen',
        emulate_tty=True
    )

    xd3_joy_node = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                FindPackageShare('teleop_twist_joy'),
                'launch',
                'teleop-launch.py'
            ])
        ),
        launch_arguments={
            'joy_config': 'xd3',
            'publish_rate': '100'  # 10 Hz
            }.items()
    )

    # Subsystem selector node
    subsystem_selector_node = Node(
        package='rover_control_input',
        executable='subsystem_select',
        name='subsystem_select',
        output='screen',
        emulate_tty=True
    )

    # Drivetrain control node
    drivetrain_control_node = Node(
        package='rover_control_input',
        executable='drivetrain_control',
        name='drivetrain_control',
        output='screen',
        emulate_tty=True
    )

    # Science control node
    science_control_node = Node(
        package='rover_control_input',
        executable='science_control',
        name='science_control',
        output='screen',
        emulate_tty=True
    )

    # Manipulator control node
    manipulator_control_node = Node(
        package='rover_control_input',
        executable='manipulator_control',
        name='manipulator_control',
        output='screen',
        emulate_tty=True
    )

    display_node = Node(
        package='urt_base_master',
        executable='display_node',
        name='display_node',
        output='screen',
        emulate_tty=True
    )

    js_guide_node = Node( 
        package='rover_control_input',
        executable='joystick_guide',
        name='joystick_guide',
        output='screen',
        emulate_tty=True
    )

    return LaunchDescription([
        health_monitor_node,
        xd3_joy_node,
        subsystem_selector_node,
        drivetrain_control_node,
        science_control_node,
        manipulator_control_node,
        display_node,
        js_guide_node
    ])