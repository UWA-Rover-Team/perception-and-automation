#!/usr/bin/env python3
"""
Drivetrain Control Node

Subscribes to cmd_vel and subsystem state, creates custom DrivetrainCmd messages
with velocity data and mode/speed control parameters.
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import SubsystemSelectState, DrivetrainCmd


class DrivetrainControlNode(Node):

    SUBSYSTEM_ID = 0  # DRIVETRAIN

    # Mode constants
    MODE_NORMAL = 0
    MODE_TRACTION = 1

    # Button mappings
    BUTTON_TRACTION = 2       # BUTTON FOR TRACTION MODE (TODO)
    BUTTON_SPEED_DIAL = 3    # AXIS FOR SPEED DIAL (TODO)

    def __init__(self):
        super().__init__('drivetrain_control')

        # Subscribe to subsystem state (for button access and subsystem filtering)
        self.subsystem_sub = self.create_subscription(
            SubsystemSelectState,
            'subsystem_select_state',
            self.subsystem_callback,
            10
        )

        # Subscribe to cmd_vel for velocity commands
        self.cmd_vel_sub = self.create_subscription(
            Twist,
            'cmd_vel',
            self.cmd_vel_callback,
            10
        )

        # SAFETY: Subscribe to comms_lost_signal from rover health monitor
        # When comms are lost, the rover must stop immediately
        self.comms_lost_sub = self.create_subscription(
            Bool,
            'comms_lost_signal',
            self.comms_lost_callback,
            10
        )

        # Create publisher for custom drivetrain commands
        self.drivetrain_pub = self.create_publisher(
            DrivetrainCmd,
            'drivetrain_cmd',
            10
        )

        # Store latest joystick data for button access
        self.latest_joy_buttons = []
        self.latest_joy_axes = []
        self.is_drivetrain_active = False
        self.deadman_active = False
        self.current_mode = self.MODE_NORMAL
        self.speed_factor = 0.5 # Default speed factor
        self.comms_lost = False  # SAFETY: Comms health flag

        self.get_logger().info('Drivetrain Control Node initialized')


    def subsystem_callback(self, msg: SubsystemSelectState):
    
        # Only process if drivetrain is active
        if msg.active_subsystem != self.SUBSYSTEM_ID:
            self.is_drivetrain_active = False
            self.deadman_active = False
            return

        self.is_drivetrain_active = True
        self.deadman_active = msg.deadman_active

        self.latest_joy_buttons = msg.joy_data.buttons
        self.latest_joy_axes = msg.joy_data.axes

        # Update mode based on button presses
        self._update_mode()

        # Update speed factor from trigger axes (if available)
        self._update_speed_factor()

    def _update_mode(self):
        if len(self.latest_joy_buttons) > self.BUTTON_TRACTION and self.latest_joy_buttons[self.BUTTON_TRACTION]:
            self.current_mode = self.MODE_TRACTION
        else:
            self.current_mode = self.MODE_NORMAL

    def _update_speed_factor(self):
        if len(self.latest_joy_axes) > self.BUTTON_SPEED_DIAL:
            dial_value = self.latest_joy_axes[self.BUTTON_SPEED_DIAL]
            self.speed_factor = (dial_value + 1) / 2  # Map from [-1, 1] to [0, 1]
        else:
            self.speed_factor = 0.5  # Default speed factor
        

    def comms_lost_callback(self, msg: Bool):
        self.comms_lost = msg.data
        if self.comms_lost:
            self.get_logger().error(
                'COMMS LOST DETECTED: Drivetrain will enter safe state'
            )
        else:
            self.get_logger().info('Comms restored - Drivetrain resuming normal operation')

    def cmd_vel_callback(self, msg: Twist):
        if self.comms_lost:
            self.get_logger().warn(
                'COMMS LOST: Drivetrain ignoring commands - publishing zero velocity'
            )
            # Publish zero velocity to stop the rover
            cmd = DrivetrainCmd()
            cmd.linear = 0.0
            cmd.angular = 0.0
            cmd.speed_factor = 0.0
            cmd.mode = self.MODE_NORMAL
            self.drivetrain_pub.publish(cmd)
            return

        # Check deadman switch FIRST - do not forward any commands without it
        if not self.deadman_active:
            # Publish zero velocity to stop the rover
            cmd = DrivetrainCmd()
            cmd.linear = 0.0
            cmd.angular = 0.0
            cmd.speed_factor = 0.0
            cmd.mode = self.MODE_NORMAL
            self.drivetrain_pub.publish(cmd)
            return

        # Only forward commands if drivetrain is active
        if not self.is_drivetrain_active:
            # send zero velocity to stop the rover
            cmd = DrivetrainCmd()
            cmd.linear = 0.0
            cmd.angular = 0.0
            cmd.speed_factor = 0.0
            cmd.mode = self.MODE_NORMAL
            self.drivetrain_pub.publish(cmd)
            return

        # Create custom drivetrain command
        cmd = DrivetrainCmd()
        cmd.linear = msg.linear.x
        cmd.angular = msg.angular.z
        cmd.speed_factor = self.speed_factor
        cmd.mode = self.current_mode

        # Publish to drivetrain hardware
        self.drivetrain_pub.publish(cmd)

        # Debug logging
        self.get_logger().debug(
            f'Drivetrain - Linear: ({cmd.linear:.2f}), '
            f'Angular: ({cmd.angular:.2f}), Mode: {self._get_mode_name()}, Speed: {cmd.speed_factor:.2f}'
        )

    def _get_mode_name(self) -> str:
        modes = {self.MODE_NORMAL: 'NORMAL', self.MODE_TRACTION: 'TRACTION'}
        return modes.get(self.current_mode, 'UNKNOWN')
    

def main(args=None):
    rclpy.init(args=args)
    node = DrivetrainControlNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
