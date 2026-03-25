#!/usr/bin/env python3
"""
RS485 Service Node

Central ROS2 service that manages RS485 communication for all subsystems.
Provides services for sending RS485 commands and handles the serial port.

Services:
- /rs485/send_command (RS485Command) -> RS485Response
- /rs485/send_request (RS485Command) -> RS485Response
"""

import rclpy
from rclpy.node import Node

from rs485_serial_interface.rs485_interface import RS485Interface
from rover_utils_interfaces.srv import RS485Command, RS485Response


RECONNECT_PERIOD_SEC = 1.0


class RS485ServiceNode(Node):
    """Central RS485 communication service for all rover subsystems."""

    def __init__(self):
        super().__init__('rs485_service')

        # Declare parameters
        self.declare_parameter('port', '/dev/ttyUSB0')
        self.declare_parameter('baudrate', 115200)

        self.port = self.get_parameter('port').value
        self.baudrate = self.get_parameter('baudrate').value

        self.rs485 = RS485Interface(port=self.port, baudrate=self.baudrate, timeout=0.0)
        self._port_available_logged = False

        # Create services
        self.send_command_srv = self.create_service(
            RS485Command,
            'rs485/send_command',
            self.send_command_callback
        )

        self.send_request_srv = self.create_service(
            RS485Command,
            'rs485/send_request',
            self.send_request_callback
        )

        self.reconnect_timer = self.create_timer(RECONNECT_PERIOD_SEC, self._retry_connection)
        self._retry_connection()

        self.get_logger().info(
            f'RS485 Service started (port={self.port}, baudrate={self.baudrate})'
        )

    def _connect_if_needed(self) -> bool:
        """Try to connect to the configured RS485 port if not already connected."""
        if self.rs485.is_connected():
            return True

        if self.rs485.open_port():
            self.rs485.clear_input_buffer()
            self._port_available_logged = False
            self.get_logger().info(
                f'RS485 port connected: {self.port} @ {self.baudrate} baud'
            )
            return True

        if not self._port_available_logged:
            self.get_logger().warn(
                f'RS485 port {self.port} not available yet; waiting for it to appear'
            )
            self._port_available_logged = True
        return False

    def _retry_connection(self):
        """Background reconnect loop to keep looking for the serial device."""
        self._connect_if_needed()

    def _ensure_connected(self) -> bool:
        """Ensure the serial port is connected before attempting a request."""
        if self._connect_if_needed():
            return True
        return False

    def _handle_disconnect(self, message: str):
        """Close the port after an I/O failure and resume reconnect attempts."""
        if self.rs485.is_connected():
            self.rs485.close_port()
        self.get_logger().error(message)
        self._port_available_logged = False

    def send_command_callback(self, request, response):
        """Handle send_command service calls (fire-and-forget)."""
        if not self._ensure_connected():
            response.success = False
            response.message = f"RS485 port {self.port} is not available"
            return response

        try:
            sequence = self.rs485.send_command(
                address=request.address,
                command=request.command,
                payload=bytes(request.payload)
            )

            if sequence is not None:
                response.success = True
                response.sequence = sequence
                response.message = f"Command sent (seq: {sequence})"
            else:
                response.success = False
                response.message = "Failed to send command"

        except Exception as e:
            self._handle_disconnect(f"RS485 send_command error: {e}")
            response.success = False
            response.message = f"Error: {str(e)}"

        return response

    def send_request_callback(self, request, response):
        """Handle send_request service calls (with response)."""
        if not self._ensure_connected():
            response.success = False
            response.message = f"RS485 port {self.port} is not available"
            return response

        try:
            rs485_response = self.rs485.request(
                address=request.address,
                command=request.command,
                payload=bytes(request.payload),
                timeout=request.timeout_sec,
                retries=request.retries
            )

            if rs485_response is not None:
                response.success = True
                response.header = rs485_response['header']
                response.sequence = rs485_response['sequence']
                response.address = rs485_response['address']
                response.command = rs485_response['command']
                response.length = rs485_response['length']
                response.payload = list(rs485_response['payload'])
                response.message = "Request successful"
            else:
                response.success = False
                response.message = "No response received"

        except Exception as e:
            self._handle_disconnect(f"RS485 send_request error: {e}")
            response.success = False
            response.message = f"Error: {str(e)}"

        return response

    def destroy_node(self):
        """Cleanup on shutdown."""
        if self.rs485.is_connected():
            self.rs485.close_port()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = RS485ServiceNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
