#!/usr/bin/env python3
"""
Science Control Node

Subscribes to subsystem_select_state and executes science subsystem commands when active.
"""

import rclpy
from rclpy.node import Node
from rover_control_input.msg import SubsystemSelectState


class ScienceControlNode(Node):
    """Node that handles science subsystem control based on subsystem selection."""

    SUBSYSTEM_ID = 1  # SCIENCE

    def __init__(self):
        super().__init__('science_control')

        # Subscribe to subsystem state
        self.subsystem_sub = self.create_subscription(
            SubsystemSelectState,
            'subsystem_select_state',
            self.subsystem_callback,
            10
        )

        # TODO: Create publisher for science commands
        # self.science_pub = self.create_publisher(
        #     <YourScienceMsgType>,
        #     'science_cmd',
        #     10
        # )

        self.get_logger().info('Science Control Node initialized')

    def subsystem_callback(self, msg: SubsystemSelectState):
        """
        Handle subsystem state updates.

        Only processes joystick input when this subsystem is active.
        """
        # Only process if science is active
        if msg.active_subsystem != self.SUBSYSTEM_ID:
            return

        joy_data = msg.joy_data


        # TODO: Create science command from joystick data
        # cmd_msg = <YourScienceMsgType>()
        # cmd_msg.param1 = left_stick_y
        # cmd_msg.param2 = right_stick_y
        # self.science_pub.publish(cmd_msg)


def main(args=None):
    rclpy.init(args=args)
    node = ScienceControlNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
