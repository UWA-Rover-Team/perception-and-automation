#!/usr/bin/env python3
"""
CAN serial ROS2 node - simplified from scratch.

Subscribes to can_tx_message (CANMessage) and sends frames via the
USB-to-CAN adapter using the working send.py protocol.

The node maintains an open serial connection to the adapter and
automatically reconnects if disconnected.
"""

import rclpy
from rclpy.node import Node
import time
from rover_utils_interfaces.msg import CANMessage

from can_serial_interface.can_utils import CANInterface


class CANSerialROS2Node(Node):
    def __init__(self):
        super().__init__('can_serial_interface')

        # Parameters
        self.can_port = self.declare_parameter('can_port', '/dev/ttyUSB0').value
        self.can_baudrate = self.declare_parameter('can_baudrate', 2000000).value
        self.can_bus_rate = int(self.declare_parameter('can_bus_rate', 0x03).value)

        # CAN interface
        self.can = CANInterface(port=self.can_port, baudrate=self.can_baudrate)
        self.is_connected = False
        self._connect()

        # ROS subscribers/publishers
        self.can_tx_sub = self.create_subscription(
            CANMessage, 'can_tx_message', self._can_tx_callback, 10
        )

        # Periodically check connection
        self.create_timer(5.0, self._check_connection)

        self.get_logger().info(
            f'CAN Serial ROS2 Node started (port={self.can_port}, baudrate={self.can_baudrate})'
        )

    def _connect(self):
        """Open the serial port and configure adapter"""
        if self.can.open_port():
            self.get_logger().info(f'Connected to {self.can_port}')

            # allow Waveshare adapter to boot
            
            time.sleep(3)

            self.can.set_can_baudrate(self.can_bus_rate)

            self.get_logger().info("CAN adapter configured")
            self.is_connected = True   # <---- important
            
        else:
            self.get_logger().warning(f'Failed to connect to {self.can_port}')
            self.is_connected = False

    def _check_connection(self):
        """Verify adapter is still connected"""
        if not self.is_connected or not self.can.is_connected():
            self.get_logger().warning('CAN adapter disconnected, attempting reconnect...')
            self._connect()

    def _can_tx_callback(self, msg: CANMessage):
        """Send outgoing CAN message"""
        if not self.is_connected:
            self.get_logger().warning(
                f'Dropping TX to 0x{msg.can_id:03X}: adapter not connected'
            )
            return

        # Build payload: command + payload bytes
        data = bytes([msg.command]) + bytes(msg.payload)

        # Get extended flag (default False if not present)
        extended = getattr(msg, 'extended', False)

        self.get_logger().debug(
            f'CAN TX: id=0x{msg.can_id:03X} extended={extended} data={data.hex().upper()}'
        )

        # Send the frame
        try:
            self.can.send_can_frame(msg.can_id, data, extended=extended)
            time.sleep(0.01)  # Small delay to avoid overwhelming the adapter
        except Exception as e:
            self.get_logger().error(f'CAN send failed: {e}')
            self.is_connected = False

    def destroy_node(self):
        """Cleanup on shutdown"""
        self.get_logger().info('Shutting down CAN serial node')
        if self.can.is_connected():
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
