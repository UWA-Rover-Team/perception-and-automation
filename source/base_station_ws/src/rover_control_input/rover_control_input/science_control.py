#!/usr/bin/env python3
"""
Science Control Node

Subscribes to subsystem_select_state and executes science subsystem commands when active.
SAFETY: Respects comms_lost_signal from rover health monitor - stops on comms loss.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import SubsystemSelectState, ScienceCmd
import tkinter as tk
from tkinter import ttk
import threading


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

        # SAFETY: Subscribe to comms_lost_signal from rover health monitor
        self.comms_lost_sub = self.create_subscription(
            Bool,
            'comms_lost_signal',
            self.comms_lost_callback,
            10
        )

        # Publisher for science commands
        self.science_pub = self.create_publisher(
            ScienceCmd,
            'science_cmd',
            10
        )

        self.comms_lost = False  # SAFETY: Comms health flag
        self.active = False  # Subsystem active flag

        # GUI variables
        self.drill_direction = 0  # -1 reverse, 0 stop, 1 forward
        self.servo_position = 0  # 0 top, 1 mid, 2 bot
        self.heater_on = False
        self.z_axis_position = 0.0

        self.get_logger().info('Science Control Node initialized')

    def subsystem_callback(self, msg: SubsystemSelectState):
        """
        Handle subsystem state updates.
        """
        # SAFETY: Check comms first
        if self.comms_lost:
            self.get_logger().warning(
                'COMMS LOST: Science subsystem ignoring commands'
            )
            self.active = False
            return

        # Set active flag
        self.active = (msg.active_subsystem == self.SUBSYSTEM_ID)

    def comms_lost_callback(self, msg: Bool):
        """
        SAFETY CRITICAL: Handle comms loss signal from rover health monitor.
        """
        self.comms_lost = msg.data
        if self.comms_lost:
            self.get_logger().critical(
                'COMMS LOST DETECTED: Science subsystem will enter safe state'
            )
            self.active = False
        else:
            self.get_logger().info('Comms restored - Science subsystem resuming normal operation')

    def publish_cmd(self):
        if self.active and not self.comms_lost:
            cmd_msg = ScienceCmd()
            cmd_msg.drill_direction = self.drill_direction
            cmd_msg.servo_position = self.servo_position
            cmd_msg.heater_on = self.heater_on
            cmd_msg.z_axis_position = self.z_axis_position
            self.science_pub.publish(cmd_msg)
            self.get_logger().info(f'Published science cmd: drill={self.drill_direction}, servo={self.servo_position}, heater={self.heater_on}, z={self.z_axis_position}')


def create_gui(node):
    root = tk.Tk()
    root.title("Science Control")

    # Drill control
    drill_frame = ttk.LabelFrame(root, text="Drill")
    drill_frame.pack(pady=10, padx=10, fill="x")

    def set_drill(direction):
        node.drill_direction = direction
        node.publish_cmd()

    ttk.Button(drill_frame, text="Reverse", command=lambda: set_drill(-1)).pack(side=tk.LEFT, padx=5)
    ttk.Button(drill_frame, text="Stop", command=lambda: set_drill(0)).pack(side=tk.LEFT, padx=5)
    ttk.Button(drill_frame, text="Forward", command=lambda: set_drill(1)).pack(side=tk.LEFT, padx=5)

    # Servo control
    servo_frame = ttk.LabelFrame(root, text="Servo Position")
    servo_frame.pack(pady=10, padx=10, fill="x")

    def set_servo(pos):
        node.servo_position = pos
        node.publish_cmd()

    ttk.Button(servo_frame, text="Top", command=lambda: set_servo(0)).pack(side=tk.LEFT, padx=5)
    ttk.Button(servo_frame, text="Mid", command=lambda: set_servo(1)).pack(side=tk.LEFT, padx=5)
    ttk.Button(servo_frame, text="Bot", command=lambda: set_servo(2)).pack(side=tk.LEFT, padx=5)

    # Heater control
    heater_frame = ttk.LabelFrame(root, text="Heater")
    heater_frame.pack(pady=10, padx=10, fill="x")

    def toggle_heater():
        node.heater_on = not node.heater_on
        heater_btn.config(text="On" if node.heater_on else "Off")
        node.publish_cmd()

    heater_btn = ttk.Button(heater_frame, text="Off", command=toggle_heater)
    heater_btn.pack(pady=5)

    # Z-axis slider
    z_frame = ttk.LabelFrame(root, text="Z-Axis Position")
    z_frame.pack(pady=10, padx=10, fill="x")

    def set_z(val):
        node.z_axis_position = float(val)
        node.publish_cmd()

    z_slider = ttk.Scale(z_frame, from_=0.0, to=1.0, orient=tk.HORIZONTAL, command=set_z)
    z_slider.pack(fill="x", padx=5, pady=5)

    root.mainloop()


def main(args=None):
    rclpy.init(args=args)
    node = ScienceControlNode()

    # Run GUI in a separate thread
    gui_thread = threading.Thread(target=create_gui, args=(node,))
    gui_thread.start()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
        gui_thread.join()


if __name__ == '__main__':
    main()
