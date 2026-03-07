#!/usr/bin/env python3
"""
ROS2 integration test for drivetrain control.

Tests the drivetrain_control_out node by:
1. Publishing DrivetrainCmd messages
2. Subscribing to the can_tx_message topic to capture what gets sent
3. Printing the CAN frames in a human-readable format

USAGE:
  cd ~/Documents/rover2026/perception-and-automation/source/rover_ws
  colcon build
  source install/setup.bash
  
  # In one terminal, run the drivetrain node:
  ros2 run rover_control_outputs drivetrain_control_out
  
  # In another terminal, run this test:
  python3 src/test_drivetrain_integration.py
"""

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rover_utils_interfaces.msg import CANMessage, DrivetrainCmd
import time


class DrivetrainTestNode(Node):
    """Test node that publishes drivetrain commands and captures CAN output."""
    
    def __init__(self):
        super().__init__('drivetrain_test')
        
        # Publisher for drivetrain commands
        self.drivetrain_pub = self.create_publisher(
            DrivetrainCmd, 'drivetrain_cmd', 10
        )
        
        # Subscriber for CAN output
        self.can_messages = []
        self.can_sub = self.create_subscription(
            CANMessage, 'can_tx_message', self.can_callback, 10
        )
        
        self.get_logger().info('Drivetrain test node started')
    
    def can_callback(self, msg: CANMessage):
        """Capture CAN messages."""
        self.can_messages.append(msg)
        motor_name = {
            0xFB: 'Front Left',
            0xFC: 'Front Right', 
            0xFD: 'Back Left',
            0xFE: 'Back Right',
            251: 'Front Left (251)',
            252: 'Front Right (252)',
            253: 'Back Left (253)',
            254: 'Back Right (254)',
        }.get(msg.can_id, f'Unknown (0x{msg.can_id:02X})')
        
        payload_hex = ' '.join(f'{b:02X}' for b in msg.payload)
        frame_type = 'Extended' if msg.extended else 'Standard'
        
        self.get_logger().info(
            f"CAN TX [{frame_type}]: ID=0x{msg.can_id:02X} ({motor_name}) "
            f"CMD=0x{msg.command:02X} DATA=[{payload_hex}]"
        )
    
    def test_forward_motion(self):
        """Test forward motion."""
        self.get_logger().info("\n" + "="*70)
        self.get_logger().info("TEST 1: Forward Motion (linear=0.7)")
        self.get_logger().info("="*70)
        
        cmd = DrivetrainCmd()
        cmd.linear = 0.7  # Max forward
        cmd.angular = 0.0  # No rotation
        cmd.speed_factor = 1.0
        
        self.can_messages.clear()
        self.drivetrain_pub.publish(cmd)
        time.sleep(0.5)  # Wait for messages
        
        if self.can_messages:
            self.get_logger().info(f"Received {len(self.can_messages)} CAN messages")
        else:
            self.get_logger().warning("No CAN messages received!")
    
    def test_reverse_motion(self):
        """Test reverse motion."""
        self.get_logger().info("\n" + "="*70)
        self.get_logger().info("TEST 2: Reverse Motion (linear=-0.7)")
        self.get_logger().info("="*70)
        
        cmd = DrivetrainCmd()
        cmd.linear = -0.7  # Max reverse
        cmd.angular = 0.0
        cmd.speed_factor = 1.0
        
        self.can_messages.clear()
        self.drivetrain_pub.publish(cmd)
        time.sleep(0.5)
        
        if self.can_messages:
            self.get_logger().info(f"Received {len(self.can_messages)} CAN messages")
    
    def test_left_turn(self):
        """Test left turn."""
        self.get_logger().info("\n" + "="*70)
        self.get_logger().info("TEST 3: Left Turn (angular=0.4)")
        self.get_logger().info("="*70)
        
        cmd = DrivetrainCmd()
        cmd.linear = 0.0
        cmd.angular = 0.4  # Max left
        cmd.speed_factor = 1.0
        
        self.can_messages.clear()
        self.drivetrain_pub.publish(cmd)
        time.sleep(0.5)
        
        if self.can_messages:
            self.get_logger().info(f"Received {len(self.can_messages)} CAN messages")
    
    def test_diagonal_forward_left(self):
        """Test diagonal motion (forward-left)."""
        self.get_logger().info("\n" + "="*70)
        self.get_logger().info("TEST 4: Diagonal Forward-Left (linear=0.35, angular=0.2)")
        self.get_logger().info("="*70)
        
        cmd = DrivetrainCmd()
        cmd.linear = 0.35
        cmd.angular = 0.2
        cmd.speed_factor = 1.0
        
        self.can_messages.clear()
        self.drivetrain_pub.publish(cmd)
        time.sleep(0.5)
        
        if self.can_messages:
            self.get_logger().info(f"Received {len(self.can_messages)} CAN messages")
            self.print_frame_details()
    
    def test_stop(self):
        """Test stop (all zeros)."""
        self.get_logger().info("\n" + "="*70)
        self.get_logger().info("TEST 5: Stop Command (all zeros)")
        self.get_logger().info("="*70)
        
        cmd = DrivetrainCmd()
        cmd.linear = 0.0
        cmd.angular = 0.0
        cmd.speed_factor = 1.0
        
        self.can_messages.clear()
        self.drivetrain_pub.publish(cmd)
        time.sleep(0.5)
        
        if self.can_messages:
            self.get_logger().info(f"Received {len(self.can_messages)} CAN messages")
            self.print_frame_details()
    
    def print_frame_details(self):
        """Print detailed frame information for the last few messages."""
        if not self.can_messages:
            return
        
        self.get_logger().info("\nFrame Details:")
        for i, msg in enumerate(self.can_messages[:4]):
            payload_hex = ' '.join(f'{b:02X}' for b in msg.payload)
            # Decode speed value (little-endian signed int)
            if len(msg.payload) >= 4:
                speed_int = int.from_bytes(msg.payload[:4], byteorder='little', signed=True)
                speed_rpm = speed_int / 100.0
                self.get_logger().info(
                    f"  [{i}] CAN_ID=0x{msg.can_id:02X} "
                    f"CMD=0x{msg.command:02X} "
                    f"SPEED={speed_rpm:+6.1f} RPM "
                    f"DATA=[{payload_hex}] "
                    f"EXTENDED={msg.extended}"
                )


def main(args=None):
    rclpy.init(args=args)
    node = DrivetrainTestNode()
    
    try:
        # Give the node time to connect
        time.sleep(1)
        
        # Run all tests
        node.test_forward_motion()
        time.sleep(0.2)
        
        node.test_reverse_motion()
        time.sleep(0.2)
        
        node.test_left_turn()
        time.sleep(0.2)
        
        node.test_diagonal_forward_left()
        time.sleep(0.2)
        
        node.test_stop()
        
        node.get_logger().info("\n" + "="*70)
        node.get_logger().info("All tests completed!")
        node.get_logger().info("="*70)
        
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
