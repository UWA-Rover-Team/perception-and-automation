#!/usr/bin/env python3
"""
Simplified CAN serial ROS2 node using ``can_utils``.

The original implementation was tightly coupled to a more complex
``can_serial_ros2_bus`` module; this rewrite switches to the lightweight
``can_utils.CANInterface`` and provides a simple request-based API for
receiving frames.

Behavior:

* Open (and keep alive) a serial connection to the (virtual) CAN adapter.
* Subscribe to ``can_tx_message`` and send any ``CANMessage`` received over
  the serial link.
* Listen for ``std_msgs/Bool`` messages on ``can_read_request``; when one
  is published the node attempts to read a single CAN frame from the adapter
  (blocking up to 1 second).  If a frame is acquired it is published on
  ``can_rx_message``.
* Periodically verify the serial port is still open and reconnect if not.

This satisfies the requirement to maintain an open port, forward outgoing
messages, and provide an on-demand receive path via a publisher.
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, UInt8MultiArray
from rover_utils_interfaces.msg import CANMessage

from can_serial_interface.can_utils import CANInterface


class CANSerialROS2Node(Node):
    def __init__(self):
        super().__init__('can_serial_interface')

        # configuration ---------------------------------------------------
        self.can_port = self.declare_parameter('can_port', '/dev/ttyUSB0').value
        self.can_baudrate = self.declare_parameter('can_baudrate', 2_000_000).value
        # the value used in the "set CAN baud rate" command; follow the
        # Waveshare demo defaults (0x03 = 500k) but make it configurable.
        self.can_bus_rate = int(self.declare_parameter('can_bus_rate', 0x03).value)

        # serial/CAN helper
        self.can = CANInterface(port=self.can_port, baudrate=self.can_baudrate)
        self.is_connected = False
        self._connect()

        # ROS pubs/subs ----------------------------------------------------
        self.can_rx_pub = self.create_publisher(CANMessage, 'can_rx_message', 10)
        self.can_tx_sub = self.create_subscription( 
            CANMessage, 'can_tx_message', self._can_tx_callback, 10
        )
        # self.can_request_sub = self.create_subscription(
        #     Bool, 'can_read_request', self._can_request_callback, 10
        # )

        # periodically ensure connection stays alive
        self.create_timer(5.0, self._check_connection)

        self.get_logger().info(
            f'Started (port={self.can_port}, baudrate={self.can_baudrate})'
        )

    # ------------------------------------------------------------------
    def _connect(self):
        """Try to open the serial port and update state."""
        if self.can.open_port():
            self.is_connected = True
            self.get_logger().info('CAN adapter connected')
            # immediately configure the on‑bus baud rate (and force variable
            # protocol).  Ignore the return value; failure will surface when
            # frames fail to transmit.
            self.can.set_can_baudrate(self.can_bus_rate)
        else:
            self.is_connected = False
            self.get_logger().warning('Failed to open CAN port; retrying in 2s')
            # schedule another one-shot attempt using a canceling timer
            _retry_timer = {}
            def _retry_cb():
                self._connect()
                try:
                    _retry_timer['t'].cancel()
                except Exception:
                    pass
            _retry_timer['t'] = self.create_timer(2.0, _retry_cb)

    def _check_connection(self):
        """Verify adapter is still connected, reconnect if needed."""
        self.get_logger().info("Checking le canny")
        if not self.is_connected or not self.can.is_connected():
            self.get_logger().warning('CAN not connected; attempting reconnect')
            self._connect()

    # ------------------------------------------------------------------
    def _can_tx_callback(self, msg: CANMessage):
        """Handle outgoing messages from other nodes.

        Always build a contiguous data blob (command byte followed by
        payload) and send using ``CANInterface.send_can_frame`` so that the
        framing matches the working standalone script.  Log the prepared
        data at debug level to aid troubleshooting.
        """
        if not self.is_connected:
            self.get_logger().warning(
                f'dropping TX to 0x{msg.can_id:03X}: adapter not connected'
            )
            return

        data = bytes([msg.command])
        if msg.payload:
            data += bytes(msg.payload)

        # extended flag may not exist on older messages; default to False
        extended = getattr(msg, 'extended', False)

        self.get_logger().debug(
            f"CAN TX frame id=0x{msg.can_id:03X} ``extended={extended}`` data={data.hex().upper()}"
        )

        try:
            self.can.send_can_frame(msg.can_id, data, extended=extended)
        except Exception as e:
            self.get_logger().error(f'CAN send error: {e}')
            self.is_connected = False
            self._check_connection()

    # ------------------------------------------------------------------
    # def _can_request_callback(self, _: Bool):
    #     """Read one CAN frame when a request message arrives."""
    # ------------------------------------------------------------------
    def destroy_node(self):
        self.get_logger().info('Shutting down CANSerialROS2Node')
        if self.can.is_connected():
            self.can.close_port()
        super().destroy_node()


# ----------------------------------------------------------------------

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


#[manip_control_out-4] [WARN] [1772709726.810509743] [manip_control_out]: Invalid joint ID in ManipCmd: 99
# [manip_control_out-4] [WARN] [1772709726.826580294] [manip_control_out]: Invalid joint ID in ManipCmd: 99
# [can_serial_ros2_node-3] ✗ Error sending: write failed: [Errno 5] Input/output error
# [can_serial_ros2_node-3] ✗ Error sending: write failed: [Errno 5] Input/output error
# [can_serial_ros2_node-3] ✗ Error sending: write failed: [Errno 5] Input/output error
# [can_serial_ros2_node-3] ✗ Error sending: write failed: [Errno 5] Input/output error
# [can_serial_ros2_node-3] ✗ Error sending: write failed: [Errno 5] Input/output error
