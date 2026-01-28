#!/usr/bin/env python3
"""
Manipulator Control Node

Subscribes to subsystem_select_state and executes manipulator commands when active.
"""

import rclpy
from rclpy.node import Node
from rover_control_input.msg import SubsystemSelectState


class ManipulatorControlNode(Node):
    """Node that handles manipulator control based on subsystem selection."""

    SUBSYSTEM_ID = 2  # MANIPULATOR

    def __init__(self):
        super().__init__('manipulator_control')

        # Subscribe to subsystem state
        self.subsystem_sub = self.create_subscription(
            SubsystemSelectState,
            'subsystem_select_state',
            self.subsystem_callback,
            10
        )

        # TODO: Create publisher for manipulator commands
        # self.manipulator_pub = self.create_publisher(
        #     <YourManipulatorMsgType>,
        #     'manipulator_cmd',
        #     10
        # )

        self.get_logger().info('Manipulator Control Node initialized')

    def subsystem_callback(self, msg: SubsystemSelectState):
        """
        Handle subsystem state updates.

        Only processes joystick input when this subsystem is active.
        """
        # Only process if manipulator is active
        if msg.active_subsystem != self.SUBSYSTEM_ID:
            return

        joy_data = msg.joy_data

        # TODO: Create manipulator command from joystick data
        # cmd_msg = <YourManipulatorMsgType>()
        # cmd_msg.joint1_speed = left_stick_y
        # cmd_msg.joint2_speed = right_stick_y
        # cmd_msg.joint3_speed = left_stick_x
        # cmd_msg.gripper_cmd = rt_trigger
        # self.manipulator_pub.publish(cmd_msg)


def main(args=None):
    rclpy.init(args=args)
    node = ManipulatorControlNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
