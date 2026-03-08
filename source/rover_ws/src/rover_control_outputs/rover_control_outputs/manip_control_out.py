#!/usr/bin/env python3
"""
Manipulator CAN output node

Subscribes to ``ManipCmd`` messages and republishes corresponding
CAN frames to ``can_tx_message``.  Joint-to-CAN-ID mappings come from
ROS parameters, and brake/speed sequencing is handled locally.

Features:
    * parameterised motor CAN IDs
    * safety behaviour on comms loss (zero + brake)
    * seamless switching between active joints
    * publishes `rover_utils_interfaces/CANMessage` to `can_tx_message`
"""

import rclpy
from typing import Optional
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import CANMessage, ManipCmd


# CAN motor commands
CMD_SET_SPEED = 0xC1
CMD_BRAKE_CONTROL = 0xCE

# Brake states
BRAKE_OPEN = 0x00
BRAKE_CLOSED = 0x01
"""Topic-based manipulator CAN output.

Simplified rewrite per user request: CAN IDs are provided as ROS
parameters with defaults, the node only publishes ``CANMessage``
frames to ``can_tx_message``.  This matches the architecture of
``drivetrain_control_out`` and delegates physical I/O to the
``can_serial_interface`` package.

Behaviour:

  * when comms are lost all joints are commanded zero and brakes are
    closed
  * on a new ``ManipCmd`` the previous joint is stopped & braked, the
    new joint has its brake opened then zeroed, and subsequent velocity
    values stream directly

Implementation is intentionally minimal; joint state is tracked in
plain dictionaries rather than a custom class.
"""


class ManipCANOutNode(Node):
    def __init__(self):
        super().__init__('manip_can_out')

        # parameters -------------------------------------------------
        self.declare_parameter('update_rate', 20.0)  # Hz
        self.update_rate = float(self.get_parameter('update_rate').value)

        # should we send extended 29‑bit frames?
        # the working demo uses extended frames (0xC5 type byte), so this
        # defaults to True now
        self.declare_parameter('use_extended_ids', True)
        self.use_extended_ids = bool(self.get_parameter('use_extended_ids').value)

        # motor CAN IDs may be remapped via parameters; defaults chosen
        # for a simple four‑joint arm.
        self.base_can_id = int(self.declare_parameter('base_can_id', 0x10).value)
        self.shoulder_can_id = int(self.declare_parameter('shoulder_can_id', 0x11).value)
        self.elbow_can_id = int(self.declare_parameter('elbow_can_id', 0x12).value)
        self.wrist_can_id = int(self.declare_parameter('wrist_can_id', 0x13).value)
        self.gripper_can_id = int(self.declare_parameter('gripper_can_id', 0x14).value)

        # mapping structures
        self.joint_motor_ids = {
            0: self.base_can_id,
            1: self.shoulder_can_id,
            2: self.elbow_can_id,
            3: self.wrist_can_id,
            4: self.gripper_can_id,
        }
        self.joint_names = {
            0: 'BASE',
            1: 'SHOULDER',
            2: 'ELBOW',
            3: 'WRIST',
            4: 'GRIPPER',
        }

        # dynamic state
        self.active_joint = None  # type: Optional[int]
        self.comms_lost = False

        # publishers / subscribers ----------------------------------
        self.can_tx_pub = self.create_publisher(CANMessage, 'can_tx_message', 10)
        self.manip_cmd_sub = self.create_subscription(
            ManipCmd, 'manipulator_cmd', self.manip_cmd_callback, 10
        )
        self.comms_lost_sub = self.create_subscription(Bool, 'comms_lost_signal', self.comms_lost_callback, 10)

        self.get_logger().info('Manipulator CAN Out initialized')
        for jid, mid in self.joint_motor_ids.items():
            self.get_logger().info(f'  joint {jid} ({self.joint_names.get(jid)}) -> CAN ID 0x{mid:02X}')

    def comms_lost_callback(self, msg: Bool):
        """SAFETY CRITICAL: Stop all joints and engage brakes when comms are lost."""
        self.comms_lost = msg.data
        if self.comms_lost:
            self.get_logger().error('COMMS LOST - stopping all joints and engaging brakes')
            for mid in self.joint_motor_ids.values():
                # zero speed then close brake
                zero_msg = CANMessage()
                zero_msg.can_id = mid
                zero_msg.command = CMD_SET_SPEED
                zero_msg.payload = self._encode_velocity(0)
                zero_msg.timeout_ms = -1
                self.can_tx_pub.publish(zero_msg)

                brake_msg = CANMessage()
                brake_msg.can_id = mid
                brake_msg.command = CMD_BRAKE_CONTROL
                brake_msg.payload = [BRAKE_CLOSED]
                brake_msg.timeout_ms = -1
                self.can_tx_pub.publish(brake_msg)
            self.active_joint = None
        else:
            self.get_logger().info('Comms restored - manipulator resuming normal operation')

    def manip_cmd_callback(self, msg: ManipCmd):
        """Handle incoming ManipCmd message.
        
        Protocol:
        1. If new joint activated: deactivate old joint, activate new joint
        2. Send velocity command to active joint
        """
        if self.comms_lost:
            return

        joint_id = msg.joint_name
        velocity = msg.velocity

        if joint_id not in self.joint_motor_ids:
            self.get_logger().warn(f'Invalid joint ID in ManipCmd: {joint_id}')
            return

        motor_id = self.joint_motor_ids[joint_id]
        joint_name = self.joint_names.get(joint_id, f'JOINT_{joint_id}')

        # switching logic
        if self.active_joint != joint_id:
            # park previous
            if self.active_joint is not None:
                prev_mid = self.joint_motor_ids[self.active_joint]
                # zero + brake
                self._publish_zero_and_brake(prev_mid)
                self.get_logger().info(
                    f'Deactivated joint {self.active_joint} ('
                    f'{self.joint_names.get(self.active_joint)})'
                )

            # open brake & zero on new joint
            self._publish_open_and_zero(motor_id)
            self.active_joint = joint_id
            self.get_logger().info(f'Activated joint {joint_id} ({joint_name})')

        # send velocity update
        vel_msg = CANMessage()
        vel_msg.can_id = motor_id
        vel_msg.command = CMD_SET_SPEED
        vel_msg.payload = self._encode_velocity(velocity)
        vel_msg.timeout_ms = -1
        vel_msg.extended = self.use_extended_ids
        self.can_tx_pub.publish(vel_msg)
        self.get_logger().debug(f'Joint {joint_name} velocity {velocity}')


    # helper helpers ------------------------------------------------
    def _encode_velocity(self, velocity: int) -> list[int]:
        """Encode velocity for transmission.

        The user’s standalone joystick script multiplies RPM by 100 before
        sending; to remain compatible we apply the same scale factor here.
        ``velocity`` is still interpreted in RPM units by the rest of the
        node.
        """
        speed_int = int(velocity * 100)
        return list(speed_int.to_bytes(4, byteorder='little', signed=True))

    def _publish_zero_and_brake(self, motor_id: int) -> None:
        zero_msg = CANMessage()
        zero_msg.can_id = motor_id
        zero_msg.command = CMD_SET_SPEED
        zero_msg.payload = self._encode_velocity(0)
        zero_msg.timeout_ms = -1
        zero_msg.extended = self.use_extended_ids
        self.can_tx_pub.publish(zero_msg)

        brake_msg = CANMessage()
        brake_msg.can_id = motor_id
        brake_msg.command = CMD_BRAKE_CONTROL
        brake_msg.payload = [BRAKE_CLOSED]
        brake_msg.timeout_ms = -1
        brake_msg.extended = self.use_extended_ids
        self.can_tx_pub.publish(brake_msg)
        self.can_tx_pub.publish(brake_msg)

    def _publish_open_and_zero(self, motor_id: int) -> None:
        brake_msg = CANMessage()
        brake_msg.can_id = motor_id
        brake_msg.command = CMD_BRAKE_CONTROL
        brake_msg.payload = [BRAKE_OPEN]
        brake_msg.timeout_ms = -1
        brake_msg.extended = self.use_extended_ids
        self.can_tx_pub.publish(brake_msg)

        zero_msg = CANMessage()
        zero_msg.can_id = motor_id
        zero_msg.command = CMD_SET_SPEED
        zero_msg.payload = self._encode_velocity(0)
        zero_msg.timeout_ms = -1
        zero_msg.extended = self.use_extended_ids
        self.can_tx_pub.publish(zero_msg)


def main(args=None):
    rclpy.init(args=args)
    node = ManipCANOutNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
