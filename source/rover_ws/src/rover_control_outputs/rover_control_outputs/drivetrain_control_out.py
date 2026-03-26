#!/usr/bin/env python3
"""
Drivetrain CAN output node

Subscribes to velocity commands and publishes CANMessage frames for each motor.

Features:
- Motor objects with id, location and current/target speed
- Ramping to target speed with configurable ramp rate (RPM/s)
- Global max RPM cap (default 50 RPM)
- Publishes `rover_utils_interfaces/CANMessage` to `can_tx_message`
"""

import time
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import CANMessage, DrivetrainCmd


# CAN motor command
CMD_SET_SPEED = 0xC1

# Defaults (tunable via parameters)
DEFAULT_MAX_RPM = 50.0
DEFAULT_RAMP_RATE = 20.0  # RPM/s


class Motor:
	"""Represents a motor and helper to build CAN speed messages."""

	def __init__(self, motor_id: int, location: str = ""):
		self.motor_id = int(motor_id)
		self.location = location
		self.current_rpm = 0.0
		self.target_rpm = 0.0

	def make_speed_message(self, rpm: float, extended: bool = False) -> CANMessage:
		"""Create a CANMessage to set motor speed to `rpm`.
	
		The protocol expects the value scaled by 100 (matching the working
		send.py script) and encoded as a 4-byte little-endian signed integer.
		Extended frame format (0xC5 type byte in send.py) is required.
		"""
		# apply same scaling used in the reference script
		speed_int = int(rpm * 100)
		speed_bytes = speed_int.to_bytes(4, byteorder='little', signed=True)

		msg = CANMessage()
		msg.can_id = self.motor_id
		msg.command = CMD_SET_SPEED
		msg.payload = list(speed_bytes)
		msg.timeout_ms = -1
		msg.extended = extended
		return msg


class DrivetrainCANOutNode(Node):
	def __init__(self):
		super().__init__('drivetrain_can_out')

		# parameters
		self.declare_parameter('max_rpm', DEFAULT_MAX_RPM)
		self.max_rpm = float(self.get_parameter('max_rpm').value)

		self.declare_parameter('ramp_rate', DEFAULT_RAMP_RATE)
		self.ramp_rate = float(self.get_parameter('ramp_rate').value)

		# whether to mark outgoing CAN frames as extended (29‑bit) IDs
		# the working demo uses extended frames (0xC5 type byte), so this
		# defaults to True now
		self.declare_parameter('use_extended_ids', False)
		self.use_extended_ids = bool(self.get_parameter('use_extended_ids').value)

		# Motor layout - update IDs to match your hardware############################################## MATCH TO PROPER CAN IDS
		self.motors = [
			Motor(252, 'back_right'),
			Motor(253, 'back_left'),
			Motor(254, 'front_right'),
			Motor(251, 'front_left'),
		]
		#################################################################################################

		# Publishers
		self.can_tx_pub = self.create_publisher(CANMessage, 'can_tx_message', 10)

		# Subscribers
		self.drivetrain_sub = self.create_subscription(DrivetrainCmd, 'drivetrain_cmd', self.drivetrain_cmd_callback, 10)
		self.comms_lost_sub = self.create_subscription(Bool, 'comms_lost_signal', self.comms_lost_callback, 10)

		# Timer for ramping updates (50Hz)
		self.update_timer = self.create_timer(0.02, self.update_speeds_callback)
		self.last_update_time = self.get_clock().now()

		# State
		self.comms_lost = False

		self.get_logger().info(f'Drivetrain CAN Out initialized (max_rpm={self.max_rpm}, ramp_rate={self.ramp_rate} RPM/s)')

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

		left_command = (linear - angular) * self.max_rpm * speed_factor
		right_command = (linear + angular) * self.max_rpm * speed_factor

		mapping = {
			'back_right': right_command,
			'back_left': left_command,
			'front_right': right_command,
			'front_left': left_command,
		}

		for m in self.motors:
			tgt = mapping.get(m.location, 0.0)
			# clamp and set as target
			m.target_rpm = max(-self.max_rpm, min(self.max_rpm, float(tgt)))

	def update_speeds_callback(self):
		"""Update motor speeds by ramping towards targets and publish CAN messages."""
		now = self.get_clock().now()
		dt = (now - self.last_update_time).nanoseconds / 1e9  # seconds
		self.last_update_time = now

		for m in self.motors:
			if abs(m.current_rpm - m.target_rpm) > 0.01:  # small threshold to avoid jitter
				direction = 1.0 if m.target_rpm > m.current_rpm else -1.0
				delta = direction * self.ramp_rate * dt
				new_rpm = m.current_rpm + delta

				# Clamp to target
				if (direction > 0 and new_rpm > m.target_rpm) or (direction < 0 and new_rpm < m.target_rpm):
					new_rpm = m.target_rpm

				m.current_rpm = new_rpm

			# Always publish current speed
			can_msg = m.make_speed_message(m.current_rpm, extended=self.use_extended_ids)
			self.can_tx_pub.publish(can_msg)


def main(args=None):
	rclpy.init(args=args)
	node = DrivetrainCANOutNode()
	try:
		rclpy.spin(node)
	except KeyboardInterrupt:
		pass
	finally:
		node.destroy_node()
		rclpy.shutdown()


if __name__ == '__main__':
	main()

