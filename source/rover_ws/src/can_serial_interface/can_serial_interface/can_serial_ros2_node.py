#!/usr/bin/env python3
"""
CAN Serial ROS2 Node

This node provides a bridge between ROS2 subsystem control nodes and the CAN bus
via a serial-connected CAN adapter. It:

- Subscribes to CAN message topics from other nodes (e.g., drivetrain_cmd, science_cmd)
- Sends these messages out over the CAN serial line
- Receives frames from the CAN line and publishes them as ROS2 messages
- Handles connection management and provides diagnostics

Architecture:
- Subsystem nodes (drivetrain, science, manipulator) subscribe to DrivetrainCmd/ScienceCmd/etc
- They construct these high-level messages
- Each subsystem node (or a converter node) publishes CANMessage to can_tx_*  topics
- This node subscribes to those topics and sends them over the serial line
- Received CAN frames are published to can_rx_* topics for other nodes to process

This keeps CAN protocol handling separate from subsystem control logic.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import UInt8MultiArray
import threading
import time

from rover_utils_interfaces.msg import CANMessage
from can_serial_ros2_bus import CANInterface, CANFrame, CANError, CANNotConnected, CANSerialError, CANTimeout


class CANSerialROS2Node(Node):
    """ROS2 node that wraps CANInterface for rover subsystem communication."""

    def __init__(self):
        super().__init__('can_serial_interface')

        # Get parameters
        self.can_port = self.declare_parameter('can_port', '/dev/ttyUSB0').value
        #############################################################################
        self.can_baudrate = self.declare_parameter('can_baudrate', 2_000_000).value
        self.debug_rx = self.declare_parameter('debug_rx', False).value
        self.debug_tx = self.declare_parameter('debug_tx', False).value

        # Initialize CAN interface
        self.can = CANInterface(
            port=self.can_port,
            baudrate=self.can_baudrate,
            read_chunk=2048
        )
        self.can.debug_rx = self.debug_rx
        self.can.debug_tx = self.debug_tx

        # Publishers - for received CAN messages
        self.can_rx_pub = self.create_publisher(
            CANMessage,
            'can_rx_message',
            10
        )

        # Subscribers - for transmitted CAN messages from subsystem nodes
        # These are generic - any node can publish CANMessage to send over the bus
        self.can_tx_sub = self.create_subscription(
            CANMessage,
            'can_tx_message',
            self._can_tx_callback,
            10
        )

        # RX thread for publishing received frames
        self._rx_publish_thread = None
        self._stop_rx_thread = threading.Event()

        # Track published frames to avoid duplicates
        self._published_frames = {}

        # Connection state
        self.is_connected = False
        self.connection_attempts = 0
        self.max_connection_attempts = 5

        # Statistics timer
        self.stats_timer = self.create_timer(5.0, self._publish_stats)

        self.get_logger().info(
            f'CAN Serial ROS2 Node initialized (port={self.can_port}, '
            f'baudrate={self.can_baudrate})'
        )

        # Try to connect
        self._connect()

    def _connect(self):
        """Attempt to connect to CAN adapter."""
        try:
            if self.can.open_port():
                self.is_connected = True
                self.connection_attempts = 0
                self.get_logger().info('✓ CAN adapter connected')

                # Start RX publishing thread
                if self._rx_publish_thread is None or not self._rx_publish_thread.is_alive():
                    self._stop_rx_thread.clear()
                    self._rx_publish_thread = threading.Thread(
                        target=self._rx_publish_loop,
                        daemon=True
                    )
                    self._rx_publish_thread.start()
            else:
                self.connection_attempts += 1
                self.is_connected = False
                self.get_logger().warn(
                    f'Failed to open CAN port ({self.connection_attempts}/'
                    f'{self.max_connection_attempts}). Retrying...'
                )
                # Retry in a moment
                self.create_timer(2.0, self._connect, oneshot=True)

        except Exception as e:
            self.get_logger().error(f'Connection error: {e}')
            self.is_connected = False

    def _can_tx_callback(self, msg: CANMessage):
        """Handle outgoing CAN message from subsystem nodes."""
        if not self.is_connected:
            self.get_logger().warn(f'CAN not connected - dropping message to ID 0x{msg.can_id:03X}')
            return

        try:
            # Convert payload array to list for CANInterface
            payload = list(msg.payload) if msg.payload else []

            if msg.timeout_ms < 0:
                # No confirmation needed - fire and forget
                self.can.send_command(
                    msg.can_id,
                    msg.command,
                    payload,
                    confirm=False
                )
            else:
                # Send with confirmation
                timeout_sec = max(0.01, msg.timeout_ms / 1000.0)
                success = self.can.send_command(
                    msg.can_id,
                    msg.command,
                    payload,
                    confirm=True,
                    timeout=timeout_sec
                )
                if not success:
                    self.get_logger().warn(
                        f'CAN message to ID 0x{msg.can_id:03X} cmd 0x{msg.command:02X} '
                        f'did not receive confirmation'
                    )
        except CANNotConnected:
            self.get_logger().error('CAN adapter disconnected')
            self.is_connected = False
            self._connect()
        except CANTimeout:
            # Device on the line didn't respond - likely a device fault, not a connection issue
            self.get_logger().warn(
                f'CAN message to ID 0x{msg.can_id:03X} cmd 0x{msg.command:02X} '
                f'timed out - device may be unresponsive'
            )
        except CANSerialError as e:
            # Serial communication failure - connection issue
            self.get_logger().error(f'CAN serial error: {e} - reconnecting...')
            self.is_connected = False
            self._connect()
        except CANError as e:
            # Other CAN errors (e.g., payload validation)
            self.get_logger().warn(f'CAN error: {e}')

    def _rx_publish_loop(self):
        """Background thread that polls for received CAN frames and publishes them."""
        while not self._stop_rx_thread.is_set():
            if not self.is_connected:
                time.sleep(0.1)
                continue

            try:
                # The CAN interface is already collecting frames in its RX thread
                # We publish new frames as ROS messages
                with self._can._cv:
                    if self._can._latest:
                        # Publish newly received frames (not duplicates)
                        for (can_id, cmd), frame in list(self._can._latest.items()):
                            frame_key = (can_id, cmd, frame.ts)
                            
                            # Only publish if we haven't published this frame yet
                            if frame_key not in self._published_frames:
                                ros_msg = CANMessage()
                                ros_msg.can_id = can_id
                                ros_msg.command = cmd
                                ros_msg.payload = UInt8MultiArray(data=list(frame.payload))
                                ros_msg.timeout_ms = -1  # Received frame, no timeout
                                self.can_rx_pub.publish(ros_msg)
                                
                                self._published_frames[frame_key] = True
                                
                                # Clean up old entries to avoid memory leak
                                # Keep only the last 100 frames
                                if len(self._published_frames) > 100:
                                    # Remove oldest entries
                                    for old_key in list(self._published_frames.keys())[:-50]:
                                        del self._published_frames[old_key]

                time.sleep(0.01)

            except Exception as e:
                self.get_logger().error(f'RX publish loop error: {e}')
                time.sleep(0.1)

    def _publish_stats(self):
        """Periodically publish CAN statistics for monitoring."""
        if not self.is_connected:
            self.get_logger().warn('CAN adapter disconnected - attempting reconnection...')
            self._connect()
            return

        stats = self.can.stats
        self.get_logger().info(
            f'CAN Stats - RX: {stats["bytes_rx"]} bytes, '
            f'{stats["frames_ok"]} frames OK, {stats["frames_bad"]} bad | '
            f'TX: {stats["tx_errors"]} errors | '
            f'Timeouts: {stats["timeouts"]} | Reopens: {stats["reopens"]}'
        )

    def destroy_node(self):
        """Clean shutdown."""
        self.get_logger().info('Shutting down CAN Serial ROS2 Node')
        self._stop_rx_thread.set()
        if self._rx_publish_thread and self._rx_publish_thread.is_alive():
            self._rx_publish_thread.join(timeout=1.0)
        self.can.close_port()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = CANSerialROS2Node()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
