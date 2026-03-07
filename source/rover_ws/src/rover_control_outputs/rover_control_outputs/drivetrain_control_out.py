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


class Motor:
	"""Represents a motor and helper to build CAN speed messages."""

	def __init__(self, motor_id: int, location: str = ""):
		self.motor_id = int(motor_id)
		self.location = location

	def make_speed_message(self, rpm: float, extended: bool = False) -> CANMessage:
		"""Create a CANMessage to set motor speed to `rpm`.
	
		The protocol expects the value scaled by 100 (matching the user’s
		standalone joystick script) and encoded as a 4-byte little-endian
		signed integer.  ``extended`` controls whether the resulting message
		is flagged as an extended (29‑bit) frame; the CAN ID itself is always
		a simple integer, the wire format is handled by the bridge node.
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

		# whether to mark outgoing CAN frames as extended (29‑bit) IDs
		# some motor controllers only listen on extended frames; the demo
		# Waveshare script used extended messages, which is why the rover
		# wasn't moving with the previous implementation.
		self.declare_parameter('use_extended_ids', False)
		self.use_extended_ids = bool(self.get_parameter('use_extended_ids').value)

		# Motor layout - update IDs to match your hardware############################################## MATCH TO PROPER CAN IDS
		self.motors = [
			Motor(254, 'back_right'),
			Motor(253, 'back_left'),
			Motor(252, 'front_right'),
			Motor(251, 'front_left'),
		]
		#################################################################################################

		# Publishers
		self.can_tx_pub = self.create_publisher(CANMessage, 'can_tx_message', 10)

		# Subscribers
		self.drivetrain_sub = self.create_subscription(DrivetrainCmd, 'drivetrain_cmd', self.drivetrain_cmd_callback, 10)
		self.comms_lost_sub = self.create_subscription(Bool, 'comms_lost_signal', self.comms_lost_callback, 10)

		# State
		self.comms_lost = False

		self.get_logger().info(f'Drivetrain CAN Out initialized (max_rpm={self.max_rpm})')

	def comms_lost_callback(self, msg: Bool):
		"""SAFETY CRITICAL: Stop all motors when comms are lost by publishing zero speeds."""
		self.comms_lost = msg.data
		if self.comms_lost:
			self.get_logger().error('COMMS LOST - stopping all motors immediately')
			for m in self.motors:
				can_msg = m.make_speed_message(0.0)
				self.can_tx_pub.publish(can_msg)
		else:
			self.get_logger().info('Comms restored - drivetrain resuming normal operation')

	def drivetrain_cmd_callback(self, msg: DrivetrainCmd):
		"""Convert incoming DrivetrainCmd to immediate RPM CAN messages.

		This removes ramping: commands are clamped to `max_rpm` and sent
		immediately as CAN set-speed frames.
		"""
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
			# clamp and publish immediately
			clamped = max(-self.max_rpm, min(self.max_rpm, float(tgt)))
			can_msg = m.make_speed_message(clamped, extended=self.use_extended_ids)
			self.can_tx_pub.publish(can_msg)

		# ramping removed; immediate publish on command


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

