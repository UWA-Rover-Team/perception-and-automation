from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    """Generate launch description for subsystem control."""

    return LaunchDescription([
        # Joystick driver (from joy package)
        Node(
            package='joy',
            executable='joy_node',
            name='joy_node',
            parameters=[
                {'dev': '/dev/input/js0'},  # Adjust to your joystick device
                {'deadzone': 0.1},
                {'autorepeat_rate': 50.0},
            ]
        ),

        # Subsystem selector node
        Node(
            package='rover_control_input',
            executable='subsystem_selector',
            name='subsystem_selector',
            output='screen',
        ),

        # Drivetrain control node
        Node(
            package='rover_control_input',
            executable='drivetrain_control',
            name='drivetrain_control',
            output='screen',
        ),

        # Science control node
        Node(
            package='rover_control_input',
            executable='science_control',
            name='science_control',
            output='screen',
        ),

        # Manipulator control node
        Node(
            package='rover_control_input',
            executable='manipulator_control',
            name='manipulator_control',
            output='screen',
        ),
    ])
