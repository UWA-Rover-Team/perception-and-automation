#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from rover_utils_interfaces.msg import Heartbeat
import time


class BaseStationHealthMonitor(Node):

    # Configuration
    HEARTBEAT_PERIOD = 0.1  # 2 Hz heartbeat rate
    HEARTBEAT_TIMEOUT = 2.0  # Timeout in seconds
    
    def __init__(self):
        super().__init__('base_station_health_monitor')
        
        # State tracking
        self.sequence_number = 0
        self.rover_alive = False
        self.last_rover_heartbeat_time = self.get_clock().now()
        self.last_sequence_received = -1
        
        # Create publisher for base station heartbeat
        self.heartbeat_pub = self.create_publisher(
            Heartbeat,
            'base_heartbeat',
            10
        )
        
        # Create subscriber for rover heartbeat
        self.rover_heartbeat_sub = self.create_subscription(
            Heartbeat,
            'rover_heartbeat',
            self.rover_heartbeat_callback,
            10
        )
        
        # Timer to publish heartbeats
        self.heartbeat_timer = self.create_timer(
            self.HEARTBEAT_PERIOD,
            self.publish_heartbeat
        )
        
        # Timer to check rover heartbeat timeout
        self.timeout_check_timer = self.create_timer(
            self.HEARTBEAT_PERIOD,
            self.check_rover_timeout
        )
        
        self.get_logger().info(
            f'Base Station Health Monitor initialized '
            f'(heartbeat period: {self.HEARTBEAT_PERIOD}s, '
            f'timeout: {self.HEARTBEAT_TIMEOUT}s)'
        )

    def publish_heartbeat(self):
        msg = Heartbeat()
        msg.sequence_number = self.sequence_number
        msg.timestamp_ms = int(time.time() * 1000)
        msg.alive = True
        msg.source = "base_station"
        
        self.heartbeat_pub.publish(msg)
        self.sequence_number += 1

    def rover_heartbeat_callback(self, msg: Heartbeat):
        self.last_rover_heartbeat_time = self.get_clock().now()
        
        # Detect sequence gaps
        # if msg.sequence_number > self.last_sequence_received:
        #     self.last_sequence_received = msg.sequence_number
        # else:
        #     self.get_logger().warn(
        #         f'Rover heartbeat sequence gap detected: '
        #         f'expected {self.last_sequence_received + 1}, '
        #         f'got {msg.sequence_number}'
        #     )
        
        # Update rover status
        was_alive = self.rover_alive
        self.rover_alive = msg.alive
        
        if not was_alive and self.rover_alive:
            self.get_logger().info('Rover heartbeat RESTORED')
        
        self.get_logger().debug(
            f'Rover heartbeat received (seq: {msg.sequence_number}, '
            f'alive: {msg.alive})'
        )

    def check_rover_timeout(self):
        current_time = self.get_clock().now()
        elapsed = (current_time - self.last_rover_heartbeat_time).nanoseconds / 1e9
        
        if elapsed > self.HEARTBEAT_TIMEOUT:
            if self.rover_alive:
                self.rover_alive = False
                self.get_logger().error(
                    f'Rover heartbeat TIMEOUT (no signal for {elapsed:.2f}s). '
                    f'Rover should enter safe state.'
                )
        elif not self.rover_alive and elapsed < self.HEARTBEAT_TIMEOUT:
            # Recovered from timeout
            self.rover_alive = True
            self.get_logger().info(
                f'Rover heartbeat recovered (signal restored after {elapsed:.2f}s)'
            )


def main(args=None):
    rclpy.init(args=args)
    node = BaseStationHealthMonitor()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
