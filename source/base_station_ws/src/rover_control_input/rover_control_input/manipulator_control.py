#!/usr/bin/env python3
"""
Manipulator Control Node

Passes joystick data through when manipulator subsystem is active.
SAFETY: Respects comms_lost_signal from rover health monitor and publishes
neutral joystick command when forwarding is disabled.
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import SubsystemSelectState


class ManipulatorControlNode(Node):
    """Node that forwards manipulator joystick data based on subsystem state."""

    SUBSYSTEM_ID = 2  # MANIPULATOR

    def __init__(self):
        super().__init__('manipulator_control')

        self.declare_parameter('manip_joy_topic', 'manipulator_joy')
        self.declare_parameter('manip_enable_topic', 'manipulator_enabled')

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

        self.manip_joy_pub = self.create_publisher(
            Joy,
            self.get_parameter('manip_joy_topic').get_parameter_value().string_value,
            10
        )

        self.manip_enable_pub = self.create_publisher(
            Bool,
            self.get_parameter('manip_enable_topic').get_parameter_value().string_value,
            10
        )

        self.comms_lost = False  # SAFETY: Comms health flag
        self.forwarding_active = False
        self.last_enable_state = None
        self.get_logger().info('Manipulator Control Node initialized')

    def subsystem_callback(self, msg: SubsystemSelectState):
        """
        Handle subsystem state updates.

        Only processes joystick input when this subsystem is active and comms are OK.
        """
        should_forward = (
            (msg.active_subsystem == self.SUBSYSTEM_ID)
            and msg.deadman_active
            and (not self.comms_lost)
        )

        if should_forward:
            self.manip_joy_pub.publish(msg.joy_data)
            if not self.forwarding_active:
                self.get_logger().info('Manipulator joystick passthrough enabled')
            self.forwarding_active = True
            self._publish_enable_state(True)
            return

        if self.forwarding_active:
            self.manip_joy_pub.publish(self._build_zero_joy(msg.joy_data))
            self.get_logger().info('Manipulator joystick passthrough disabled (sent neutral command)')

        self.forwarding_active = False
        self._publish_enable_state(False)

    def _publish_enable_state(self, enabled: bool):
        if self.last_enable_state is enabled:
            return
        self.manip_enable_pub.publish(Bool(data=enabled))
        self.last_enable_state = enabled

    def _build_zero_joy(self, template: Joy) -> Joy:
        zero = Joy()
        zero.header = template.header
        zero.axes = [0.0 for _ in template.axes]
        zero.buttons = [0 for _ in template.buttons]
        return zero

    def comms_lost_callback(self, msg: Bool):
        """
        SAFETY CRITICAL: Handle comms loss signal from rover health monitor.
        """
        self.comms_lost = msg.data
        if self.comms_lost:
            self.get_logger().error(
                'COMMS LOST DETECTED: manipulator passthrough disabled'
            )
        else:
            self.get_logger().info('Comms restored - manipulator passthrough available')


def main(args=None):
    rclpy.init(args=args)
    node = ManipulatorControlNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
