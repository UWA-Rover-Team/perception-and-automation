#!/usr/bin/env python3
"""
Subsystem Selector Node

Subscribes to the joystick input (/joy) and publishes subsystem selection state.
Uses joystick buttons to switch between three subsystems: drivetrain, science, and manipulator.
Implements a deadman switch for safety - must be held down for any commands to be forwarded.

Joystick button mapping:
- BUTTON_DEADMAN: Button that must be held to enable commands (default: Start button)
- BUTTON_DRIVETRAIN: Switch to drivetrain subsystem
- BUTTON_SCIENCE: Switch to science subsystem
- BUTTON_MANIPULATOR: Switch to manipulator subsystem
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from rover_utils_interfaces.msg import SubsystemSelectState


class SubsystemSelectorNode(Node):

    # Subsystem constants
    DRIVETRAIN = 0
    SCIENCE = 1
    MANIPULATOR = 2

    # Joystick button mappings (adjust these based on your controller)
    BUTTON_DEADMAN = 0        # Trigger button (must be held for commands to be active)
    BUTTON_DRIVETRAIN = 2     # Set to button 3 
    BUTTON_SCIENCE = 5        # Set to button 6
    BUTTON_MANIPULATOR = 3    # Set to button 4

    def __init__(self):
        super().__init__('subsystem_selector')

        # Current active subsystem (default to drivetrain)
        self.active_subsystem = self.DRIVETRAIN
        self.deadman_active = False
        self.last_joy_msg = None

        # Track previous button states for edge detection (latching)
        self.last_button_states = {}

        # Create subscriber to joystick
        self.joy_subscription = self.create_subscription(
            Joy,
            'joy',
            self.joy_callback,
            10
        )

        # Create publisher for subsystem state
        self.subsystem_pub = self.create_publisher(
            SubsystemSelectState,
            'subsystem_select_state',
            10
        )

        self.get_logger().info(
            f'Subsystem Selector initialized. Active subsystem: {self.get_subsystem_name()}'
        )

        self.get_logger().info(f'Deadman switch button: {self.BUTTON_DEADMAN} (must be held for commands)')

    
    def joy_callback(self, msg: Joy):

        self.last_joy_msg = msg

        # Check deadman switch first
        self.deadman_active = self._is_deadman_pressed(msg)

        # Only process subsystem selection if deadman is active
        if self.deadman_active:
            if len(msg.buttons) > self.BUTTON_DRIVETRAIN:
                if self._is_button_pressed(msg.buttons[self.BUTTON_DRIVETRAIN], self.BUTTON_DRIVETRAIN):
                    if self.active_subsystem != self.DRIVETRAIN:
                        self.active_subsystem = self.DRIVETRAIN
                        self.get_logger().info('Switched to: DRIVETRAIN')
            else:
                self.get_logger().warning('BUTTON_DRIVETRAIN index out of range for joystick buttons')

            if len(msg.buttons) > self.BUTTON_SCIENCE:
                if self._is_button_pressed(msg.buttons[self.BUTTON_SCIENCE], self.BUTTON_SCIENCE):
                    if self.active_subsystem != self.SCIENCE:
                        self.active_subsystem = self.SCIENCE
                        self.get_logger().info('Switched to: SCIENCE')
            else:
                self.get_logger().warning('BUTTON_SCIENCE index out of range for joystick buttons')

            if len(msg.buttons) > self.BUTTON_MANIPULATOR:
                if self._is_button_pressed(msg.buttons[self.BUTTON_MANIPULATOR], self.BUTTON_MANIPULATOR):
                    if self.active_subsystem != self.MANIPULATOR:
                        self.active_subsystem = self.MANIPULATOR
                        self.get_logger().info('Switched to: MANIPULATOR')
            else:
                self.get_logger().warning('BUTTON_MANIPULATOR index out of range for joystick buttons')

        # Update button states for next callback
        self._update_button_states(msg)

        # Create and publish subsystem state message
        state_msg = SubsystemSelectState()
        state_msg.active_subsystem = self.active_subsystem
        state_msg.deadman_active = self.deadman_active
        state_msg.joy_data = msg

        self.subsystem_pub.publish(state_msg)

    def _is_deadman_pressed(self, msg: Joy) -> bool:
        if len(msg.buttons) > self.BUTTON_DEADMAN:
            return bool(msg.buttons[self.BUTTON_DEADMAN])
        return False

    # test this functionality. 
    def _is_button_pressed(self, current_state: int, button_id: int) -> bool:
        """
        Detect rising edge (button press) for latching behavior.
        
        Returns True only on the transition from not-pressed to pressed.
        This allows the button to be released and the state to persist.
        """
        previous_state = self.last_button_states.get(button_id, False)
        
        # Rising edge: previous was 0/False, current is 1/True
        return (not previous_state) and bool(current_state)

    def _update_button_states(self, msg: Joy):
        """Update tracked button states for next edge detection."""
        for button_id in [self.BUTTON_DRIVETRAIN, self.BUTTON_SCIENCE, self.BUTTON_MANIPULATOR]:
            if len(msg.buttons) > button_id:
                self.last_button_states[button_id] = bool(msg.buttons[button_id])
            else:
                self.last_button_states[button_id] = False

    def get_subsystem_name(self) -> str:
        names = ['DRIVETRAIN', 'SCIENCE', 'MANIPULATOR']
        return names[self.active_subsystem] if self.active_subsystem < len(names) else 'UNKNOWN'


def main(args=None):
    rclpy.init(args=args)
    node = SubsystemSelectorNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
