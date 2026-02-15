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
import math
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import CANMessage, DrivetrainCmd


# CAN motor command
CMD_SET_SPEED = 0xC1

# Defaults (tunable via parameters)
DEFAULT_MAX_RPM = 50.0
DEFAULT_RAMP_RATE_RPM_PER_SEC = 100.0



class Motor:
	"""Represents a single motor with ramping behaviour."""

	def __init__(self, motor_id: int, location: str = ""):
		self.motor_id = int(motor_id)
		self.location = location
		self.current_rpm = 0.0
		self.target_rpm = 0.0

	def set_target(self, rpm: float, max_rpm: float):
		# clamp target
		self.target_rpm = max(-max_rpm, min(max_rpm, float(rpm)))

	def update(self, dt: float, ramp_rate: float) -> bool:
		"""Step current_rpm towards target_rpm by ramp_rate*dt. Return True if changed."""
		if dt <= 0:
			return False

		delta_allowed = ramp_rate * dt
		diff = self.target_rpm - self.current_rpm
		if abs(diff) <= 1e-3:
			return False

		if abs(diff) <= delta_allowed:
			self.current_rpm = self.target_rpm
		else:
			self.current_rpm += math.copysign(delta_allowed, diff)

		return True

	def make_can_message(self) -> CANMessage:
		"""Create a CANMessage to set motor speed to current_rpm."""
		# Motor protocol expects speed as int(rpm*100) signed 4 bytes little-endian
		speed_int = int(self.current_rpm * 100)
		speed_bytes = speed_int.to_bytes(4, byteorder='little', signed=True)

		msg = CANMessage()
		msg.can_id = self.motor_id
		msg.command = CMD_SET_SPEED
		# payload is raw speed bytes (command is set in msg.command)
		msg.payload = list(speed_bytes)
		# No confirmation by default (fire-and-forget). Consumers can set timeout_ms if needed.
		msg.timeout_ms = -1
		return msg


class DrivetrainCANOutNode(Node):
	def __init__(self):
		super().__init__('drivetrain_can_out')

		# parameters
		self.declare_parameter('max_rpm', DEFAULT_MAX_RPM)
		self.declare_parameter('ramp_rate_rpm_per_sec', DEFAULT_RAMP_RATE_RPM_PER_SEC)
		self.declare_parameter('update_rate', 20.0)  # Hz

		self.max_rpm = float(self.get_parameter('max_rpm').value)
		self.ramp_rate = float(self.get_parameter('ramp_rate_rpm_per_sec').value)
		self.update_rate = float(self.get_parameter('update_rate').value)

		# Motor layout - update IDs to match your hardware############################################## MATCH TO PROPER CAN IDS
		self.motors = [
			Motor(51, 'back_right'),
			Motor(52, 'back_left'),
			Motor(53, 'front_right'),
			Motor(54, 'front_left'),
		]
		#################################################################################################

		# Publishers
		self.can_tx_pub = self.create_publisher(CANMessage, 'can_tx_message', 10)

		# Subscribers
		self.drivetrain_sub = self.create_subscription(DrivetrainCmd, 'drivetrain_cmd', self.drivetrain_cmd_callback, 10)
		self.comms_lost_sub = self.create_subscription(Bool, 'comms_lost_signal', self.comms_lost_callback, 10)

		# State
		self.last_time = time.time()
		self.comms_lost = False

		# Timer for periodic updates (ramping + publishing)
		period = 1.0 / max(1.0, self.update_rate)
		self.create_timer(period, self._update_motors)

		self.get_logger().info(f'Drivetrain CAN Out initialized (max_rpm={self.max_rpm}, ramp_rate={self.ramp_rate} RPM/s)')

	def comms_lost_callback(self, msg: Bool):
		"""SAFETY CRITICAL: Stop all motors when comms are lost."""
		self.comms_lost = msg.data
		if self.comms_lost:
			self.get_logger().error('COMMS LOST - stopping all motors immediately')
			for m in self.motors:
				m.set_target(0.0, self.max_rpm)
		else:
			self.get_logger().info('Comms restored - drivetrain resuming normal operation')

	def drivetrain_cmd_callback(self, msg: DrivetrainCmd):
		"""Convert incoming DrivetrainCmd to target RPMs for each motor.

		Mixing used: left = linear - angular, right = linear + angular
		The `speed_factor` field in DrivetrainCmd scales the overall magnitude (0.0-1.0).
		"""
		linear = max(-0.7, min(0.7, msg.linear)) / 0.7 # scale to -1.0 to 1.0, because cmd_vel publishes from -0.7 to 0.7 m/s.
		angular = max(-0.4, min(0.4, msg.angular)) / 0.4
		speed_factor = float(msg.speed_factor) if hasattr(msg, 'speed_factor') else 1.0

		# Simple differential mixing, scaled by speed_factor
		left_command = (linear - angular) * self.max_rpm * speed_factor
		right_command = (linear + angular) * self.max_rpm * speed_factor

		# Assign to motors (assuming motor order: BR, BL, FR, FL)
		# back_right(51) -> right_command
		# back_left(52)  -> left_command
		# front_right(53)-> right_command
		# front_left(54) -> left_command
		mapping = {
			'back_right': right_command,
			'back_left': left_command,
			'front_right': right_command,
			'front_left': left_command,
		}

		for m in self.motors:
			tgt = mapping.get(m.location, 0.0)
			m.set_target(tgt, self.max_rpm)

	def _update_motors(self):
		now = time.time()
		dt = now - self.last_time if self.last_time else 0.0
		self.last_time = now

		for m in self.motors:
			changed = m.update(dt, self.ramp_rate)
			# publish whenever speed changed (or periodically could be added)
			if changed:
				can_msg = m.make_can_message()
				self.can_tx_pub.publish(can_msg)
				self.get_logger().debug(f'Published motor {m.location} (ID {m.motor_id}) RPM={m.current_rpm:.2f}')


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

