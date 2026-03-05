#!/usr/bin/env python3
"""
Manipulator Control Node

Subscribes to subsystem_select_state and executes manipulator commands when active.
SAFETY: Respects comms_lost_signal from rover health monitor - stops on comms loss.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import SubsystemSelectState, ManipCmd


class ManipulatorControlNode(Node):
    """Node that handles manipulator control based on subsystem selection."""

    SUBSYSTEM_ID = 2  # MANIPULATOR

    def __init__(self):
        super().__init__('manipulator_control')

        # a parameter for max joint velocity, default 5
        self.declare_parameter('max_joint_velocity', 5)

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
        self.manipulator_pub = self.create_publisher(
            ManipCmd,
            'manipulator_cmd',
            10
        )

        self.comms_lost = False  # SAFETY: Comms health flag
        self.get_logger().info('Manipulator Control Node initialized')

    def subsystem_callback(self, msg: SubsystemSelectState):
        """
        Handle subsystem state updates.

        Only processes joystick input when this subsystem is active and comms are OK.
        """
        # SAFETY: Check comms first
        if self.comms_lost:
            self.get_logger().warning(
                'COMMS LOST: Manipulator subsystem ignoring commands'
            )
            return

        # Only process if manipulator is active
        if msg.active_subsystem != self.SUBSYSTEM_ID:
            return

        joy_data = msg.joy_data

        # Check for active joint and latch: 
        active_joint = ManipCmd.DEFAULT
        if joy_data.buttons[11]:  # Button 12
            active_joint = ManipCmd.BASE
        elif joy_data.buttons[10]:  # Button 11
            active_joint = ManipCmd.SHOULDER
        elif joy_data.buttons[9]:  # Button 10
            active_joint = ManipCmd.ELBOW
        elif joy_data.buttons[8]:  # Button 9
            active_joint = ManipCmd.WRIST
        elif joy_data.buttons[7]:  # Button 8
            active_joint = ManipCmd.YAW    
        elif joy_data.buttons[6]:  # Button 7 
            active_joint = ManipCmd.ROLL
        

        # map -1 to 1, to 0 to 100 ints. 
        gripper_state = int((joy_data.axes[3] + 1) / 2 * 100)

        # map -1 to 1, to -5 to 5 ints.
        joint_vel = int(joy_data.axes[0] * self.get_parameter('max_joint_velocity').get_parameter_value().integer_value)

        cmd_msg = ManipCmd()
        cmd_msg.joint_name = active_joint
        cmd_msg.velocity= joint_vel
        cmd_msg.gripper_state = gripper_state
        self.manipulator_pub.publish(cmd_msg)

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
