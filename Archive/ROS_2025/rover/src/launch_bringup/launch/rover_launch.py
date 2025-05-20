import launch
import launch_ros.actions

# To launch: ros2 launch launch_bringup rover_launch.py


def generate_launch_description():
    return launch.LaunchDescription([
        launch_ros.actions.Node(
            package='drive_controller',
            executable='drive_control',
            name='drive_control'
        ),

        launch_ros.actions.Node(
            package='drive_controller',
            executable='drive_serial',
            name='drive_serial'
        ),

        # launch_ros.actions.Node(
        #     package='drive_controller',
        #     executable='manipulator_controller',
        #     name='manipulator_controller'
        # ),


        # launch_ros.actions.Node(
        #     package='drive_controller',
        #     executable='processing_node',
        #     name='processing_node'
        # ),

        launch_ros.actions.Node(
            package='master',
            executable='main_command_node',
            name='main_command_node'
        )
        
    ])
     