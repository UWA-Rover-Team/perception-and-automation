#!/usr/bin/env python3
"""
Drivetrain RS485 output node

Subscribes to velocity commands and sends speed control commands to motors via RS485.

Features:
- Motor objects with id, location and current/target speed
- Ramping to target speed with configurable ramp rate (RPM/s)
- Global max RPM cap (default 50 RPM)
- Comms loss safety: sends 0 RPM when communication is lost
- Direct RS485 interface (no intermediate ROS2 node)
"""

import time
import struct
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import DrivetrainCmd

from rs485_serial_interface.rs485_interface import RS485Interface


# RS485 commands
CMD_SPEED_CONTROL = 0x21
CMD_DISABLE_OUTPUT = 0x2F
CMD_READ_STATUS = 0x0B

# Defaults (tunable via parameters)
DEFAULT_MAX_RPM = 50.0
DEFAULT_RAMP_RATE = 10.0  # RPM/s
DEFAULT_RS485_PORT = "/dev/ttyACM0"
DEFAULT_RS485_BAUD = 115200


class Motor:
    """Represents a motor and helper to build RS485 speed commands."""

    def __init__(self, motor_id: int, location: str = ""):
        self.motor_id = int(motor_id)
        self.location = location
        self.current_rpm = 0.0
        self.target_rpm = 0.0

    def make_speed_payload(self, rpm: float, accel_rpm_per_sec: float = 0.0) -> bytes:
        """Create RS485 payload for speed control command.

        Protocol uses 0.01 RPM units for speed and 0.01 RPM/s for accel.
        """
        speed_value = int(rpm / 0.01)
        accel_value = max(0, int(accel_rpm_per_sec / 0.01))
        return struct.pack("<iI", speed_value, accel_value)


class DrivetrainRS485OutNode(Node):
    def __init__(self):
        super().__init__('drivetrain_rs485_out')

        # Declare parameters
        self.declare_parameter('max_rpm', DEFAULT_MAX_RPM)
        self.max_rpm = float(self.get_parameter('max_rpm').value)

        self.declare_parameter('ramp_rate', DEFAULT_RAMP_RATE)
        self.ramp_rate = float(self.get_parameter('ramp_rate').value)

        self.declare_parameter('rs485_port', DEFAULT_RS485_PORT)
        self.rs485_port = self.get_parameter('rs485_port').value

        self.declare_parameter('rs485_baud', DEFAULT_RS485_BAUD)
        self.rs485_baud = self.get_parameter('rs485_baud').value

        self.declare_parameter('accel_rpm_per_s', 0.0)
        self.accel_rpm_per_s = float(self.get_parameter('accel_rpm_per_s').value)

        self.declare_parameter('speed_read_timeout', 0.3)
        self.speed_read_timeout = float(self.get_parameter('speed_read_timeout').value)

        # Motor layout - update IDs to match your hardware
        self.motors = [
            Motor(102, 'front_left'),
            Motor(104, 'rear_left'),
            Motor(101, 'front_right'),
            Motor(103, 'rear_right'),
        ]

        # Initialize RS485 interface
        self.rs485 = RS485Interface(port=self.rs485_port, baudrate=self.rs485_baud, timeout=0.0)

        if not self.rs485.open_port():
            self.get_logger().error(f"Failed to open RS485 port: {self.rs485_port}")
            raise RuntimeError("RS485 port initialization failed")

        self.rs485.clear_input_buffer()

        # Subscribers
        self.drivetrain_sub = self.create_subscription(
            DrivetrainCmd, 'drivetrain_cmd', self.drivetrain_cmd_callback, 10
        )
        self.comms_lost_sub = self.create_subscription(
            Bool, 'comms_lost_signal', self.comms_lost_callback, 10
        )

        # Timer for ramping updates (50Hz)
        self.update_timer = self.create_timer(0.02, self.update_speeds_callback)
        self.last_update_time = self.get_clock().now()

        # State
        self.comms_lost = False

        self.get_logger().info(
            f'Drivetrain RS485 Out initialized (max_rpm={self.max_rpm}, '
            f'ramp_rate={self.ramp_rate} RPM/s, port={self.rs485_port})'
        )

    def comms_lost_callback(self, msg: Bool):
        """SAFETY CRITICAL: Ramp all motors to zero speed when comms are lost."""
        self.comms_lost = msg.data
        if self.comms_lost:
            self.get_logger().error('COMMS LOST - ramping all motors to zero')
            for m in self.motors:
                m.target_rpm = 0.0
        else:
            self.get_logger().info('Comms restored - drivetrain resuming normal operation')

    def drivetrain_cmd_callback(self, msg: DrivetrainCmd):
        """Convert incoming DrivetrainCmd to target RPMs for ramping.

        Commands are clamped to `max_rpm` and set as target speeds for gradual ramping.
        """
        if self.comms_lost:
            return  # Ignore commands when comms are lost

        linear = max(-0.7, min(0.7, msg.linear)) / 0.7
        angular = max(-0.4, min(0.4, msg.angular)) / 0.4
        speed_factor = float(msg.speed_factor) if hasattr(msg, 'speed_factor') else 1.0

        left_command = -((linear - angular) * self.max_rpm * speed_factor)
        right_command = (linear + angular) * self.max_rpm * speed_factor

        mapping = {
            'rear_right': right_command,
            'rear_left': left_command,
            'front_right': right_command,
            'front_left': left_command,
        }

        for m in self.motors:
            tgt = mapping.get(m.location, 0.0)
            # clamp and set as target
            m.target_rpm = max(-self.max_rpm, min(self.max_rpm, float(tgt)))

    def update_speeds_callback(self):
        """Update motor speeds by ramping towards targets and send RS485 commands."""
        now = self.get_clock().now()
        dt = (now - self.last_update_time).nanoseconds / 1e9  # seconds
        self.last_update_time = now

        for m in self.motors:
            # Apply ramping
            if abs(m.current_rpm - m.target_rpm) > 0.01:  # small threshold to avoid jitter
                direction = 1.0 if m.target_rpm > m.current_rpm else -1.0
                delta = direction * self.ramp_rate * dt
                new_rpm = m.current_rpm + delta

                # Clamp to target
                if (direction > 0 and new_rpm > m.target_rpm) or (
                    direction < 0 and new_rpm < m.target_rpm
                ):
                    new_rpm = m.target_rpm

                m.current_rpm = new_rpm

            # Send speed command via RS485
            payload = m.make_speed_payload(m.current_rpm, self.accel_rpm_per_s)
            response = self.rs485.request(
                address=m.motor_id,
                command=CMD_SPEED_CONTROL,
                payload=payload,
                timeout=self.speed_read_timeout,
                retries=0,
            )

            if response is None:
                self.get_logger().debug(
                    f"Motor {m.motor_id} ({m.location}) - no response for speed command"
                )

    def destroy_node(self):
        """Cleanup on shutdown."""
        # Stop all motors
        for m in self.motors:
            payload = m.make_speed_payload(0.0, self.accel_rpm_per_s)
            self.rs485.send_command(address=m.motor_id, command=CMD_SPEED_CONTROL, payload=payload)

        time.sleep(0.05)

        # Disable outputs
        for m in self.motors:
            self.rs485.send_command(address=m.motor_id, command=CMD_DISABLE_OUTPUT)

        # Drain any pending responses
        self.rs485.drain_input(timeout=0.0, max_frames=200)

        if self.rs485.is_connected():
            self.rs485.close_port()

        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = DrivetrainRS485OutNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
