#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from rover_utils_interfaces.msg import Heartbeat
from std_msgs.msg import Bool
import time


class RoverHealthMonitor(Node):

    # Configuration
    HEARTBEAT_PERIOD = 0.1  # 10 Hz heartbeat rate
    HEARTBEAT_TIMEOUT = 2.0  # Timeout in seconds - must be > 2x heartbeat period
    
    def __init__(self):
        super().__init__('rover_health_monitor')
        
        # State tracking
        self.sequence_number = 0
        self.base_station_alive = False
        self.comms_lost = False  # Critical flag: True when base station is unreachable
        self.last_base_heartbeat_time = self.get_clock().now()
        self.last_sequence_received = -1
        
        # Create publisher for rover heartbeat
        self.heartbeat_pub = self.create_publisher(
            Heartbeat,
            'rover_heartbeat',
            10
        )
        
        # Create publisher for comms loss signal
        # Other nodes will subscribe to this to know when to stop
        self.comms_lost_pub = self.create_publisher(
            Bool,
            'comms_lost_signal',
            10
        )
        
        # Create subscriber for base station heartbeat
        self.base_heartbeat_sub = self.create_subscription(
            Heartbeat,
            'base_heartbeat',
            self.base_heartbeat_callback,
            10
        )
        
        # Timer to publish heartbeats
        self.heartbeat_timer = self.create_timer(
            self.HEARTBEAT_PERIOD,
            self.publish_heartbeat
        )
        
        # Timer to check base station heartbeat timeout (critical safety check)
        self.timeout_check_timer = self.create_timer(
            self.HEARTBEAT_PERIOD,
            self.check_base_timeout
        )
        
        self.get_logger().info(
            f'Rover Health Monitor initialized '
            f'(heartbeat period: {self.HEARTBEAT_PERIOD}s, '
            f'timeout: {self.HEARTBEAT_TIMEOUT}s)'
        )
        self.get_logger().warning(
            'SAFETY CRITICAL: Rover will enter safe state on base station timeout'
        )

    def publish_heartbeat(self):
        """Publish a heartbeat message at regular intervals."""
        msg = Heartbeat()
        msg.sequence_number = self.sequence_number
        msg.timestamp_ms = int(time.time() * 1000)
        msg.alive = True
        msg.source = "rover"
        
        self.heartbeat_pub.publish(msg)
        self.sequence_number += 1

    def base_heartbeat_callback(self, msg: Heartbeat):
        """Handle incoming heartbeat from base station."""
        self.last_base_heartbeat_time = self.get_clock().now()
        
        # Detect sequence gaps
        # if msg.sequence_number > self.last_sequence_received:
        #     self.last_sequence_received = msg.sequence_number
        # else:
        #     self.get_logger().warn(
        #         f'Base station heartbeat sequence gap detected: '
        #         f'expected {self.last_sequence_received + 1}, '
        #         f'got {msg.sequence_number}'
        #     )
        
        # Update base station status
        was_alive = self.base_station_alive
        self.base_station_alive = msg.alive
        
        if not was_alive and self.base_station_alive:
            self.comms_lost = False
            self.get_logger().info('Base station heartbeat RESTORED - Comms OK')
            # Publish comms OK signal
            signal_msg = Bool()
            signal_msg.data = False
            self.comms_lost_pub.publish(signal_msg)
        
        self.get_logger().debug(
            f'Base station heartbeat received (seq: {msg.sequence_number}, '
            f'alive: {msg.alive})'
        )

    def check_base_timeout(self):
        """
        CRITICAL SAFETY CHECK: Detect base station timeout and trigger safe shutdown.
        
        If base station stops sending heartbeats, the rover must stop ALL operations
        to prevent unsafe behavior from a remotely controlled system.
        """
        current_time = self.get_clock().now()
        elapsed = (current_time - self.last_base_heartbeat_time).nanoseconds / 1e9
        
        if elapsed > self.HEARTBEAT_TIMEOUT:
            if not self.comms_lost:
                # FIRST DETECTION OF COMMS LOSS
                self.comms_lost = True
                self.base_station_alive = False
                
                self.get_logger().error(
                    f'COMMS LOST: Base station heartbeat TIMEOUT '
                    f'(no signal for {elapsed:.2f}s). '
                    f'TRIGGERING SAFE SHUTDOWN OF ALL ROVER SYSTEMS!'
                )
                
                # Publish comms lost signal to trigger safe shutdown
                signal_msg = Bool()
                signal_msg.data = True
                self.comms_lost_pub.publish(signal_msg)
                
                # Log for telemetry/debugging
                self.get_logger().info(
                    'Safe shutdown signal published to all control nodes'
                )
        else:
            # Normal operation - comms are good
                if self.comms_lost:
                # Transient timeout that recovered
                    self.comms_lost = False
                    self.base_station_alive = True
                    self.get_logger().warning(
                        f'Comms timeout resolved after {elapsed:.2f}s - '
                        f'resuming normal operation'
                    )


def main(args=None):
    rclpy.init(args=args)
    node = RoverHealthMonitor()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

