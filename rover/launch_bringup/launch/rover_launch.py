import launch
import launch_ros.actions

def generate_launch_description():
    return launch.LaunchDescription([
        launch_ros.actions.Node(
            package='camera_stream',
            executable='camera_stream_node',
            name='camera_stream_node'
        ),

        launch_ros.actions.Node(
            package='drive_controller',
            executable='drive_controller',
            name='drive_controller'
        ),
    ])
     