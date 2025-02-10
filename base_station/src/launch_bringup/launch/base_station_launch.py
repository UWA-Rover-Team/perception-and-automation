import launch
import launch_ros.actions

def generate_launch_description():
    return launch.LaunchDescription([
        launch_ros.actions.Node(
            package='display_vision',
            executable='camera_display_node',
            name='camera_display_node'
        ),

        launch_ros.actions.Node(
            package='joystick_commands',
            executable='joystick_commands',
            name='joystick_node'
        ),

        launch_ros.actions.Node(
            package='teleop_twist_joy',
            executable='teleop_node',
            name='teleop_node',
            parameters=[
            {"joy_config": "xd3"}
            ]  
        ),
    ])