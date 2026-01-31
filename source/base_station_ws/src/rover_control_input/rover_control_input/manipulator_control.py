#!/usr/bin/env python3
"""
Manipulator Control Node

Subscribes to subsystem_select_state and executes manipulator commands when active.
SAFETY: Respects comms_lost_signal from rover health monitor - stops on comms loss.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import SubsystemSelectState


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

        # SAFETY: Subscribe to comms_lost_signal from rover health monitor
        self.comms_lost_sub = self.create_subscription(
            Bool,
            'comms_lost_signal',
            self.comms_lost_callback,
            10
        )

        # TODO: Create publisher for manipulator commands
        # self.manipulator_pub = self.create_publisher(
        #     <YourManipulatorMsgType>,
        #     'manipulator_cmd',
        #     10
        # )

        self.comms_lost = False  # SAFETY: Comms health flag
        self.get_logger().info('Manipulator Control Node initialized')

    def subsystem_callback(self, msg: SubsystemSelectState):
        """
        Handle subsystem state updates.

        Only processes joystick input when this subsystem is active and comms are OK.
        """
        # SAFETY: Check comms first
        if self.comms_lost:
            self.get_logger().warn(
                'COMMS LOST: Manipulator subsystem ignoring commands'
            )
            return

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

    def comms_lost_callback(self, msg: Bool):
        """
        SAFETY CRITICAL: Handle comms loss signal from rover health monitor.
        """
        self.comms_lost = msg.data
        if self.comms_lost:
            self.get_logger().error(
                'COMMS LOST DETECTED: Manipulator subsystem will enter safe state'
            )
        else:
            self.get_logger().info('Comms restored - Manipulator subsystem resuming normal operation')


def main(args=None):
    rclpy.init(args=args)
    node = ManipulatorControlNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
