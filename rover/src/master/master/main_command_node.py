import rclpy
from rclpy.node import Node
import json
from urt_interfaces.msg import RoverComms

class MainCommandNode(Node):
    def __init__(self):
        super().__init__('main_command_node')
        
        self.heartbeat_publisher = self.create_publisher(RoverComms, '/rover_pulse', 10)
        self.heartbeat_subscriber = self.create_subscription(RoverComms, '/base_pulse', self.heartbeat_callback, 10)
        self.telemetry_publisher = self.create_publisher(RoverComms, '/telemetry', 10)
        
        self.timer = self.create_timer(1.0, self.timer_callback)
        self.heartbeat_received = False
        self.heartbeat_timeout = 5.0  # seconds
        self.last_heartbeat_time = self.get_clock().now()
        self.heartbeat_check_timer = self.create_timer(1.0, self.check_heartbeat)
    
    def heartbeat_callback(self, msg):
        while rclpy.ok():
            if msg.message_type == RoverComms.STATUS:
                self.last_heartbeat_time = self.get_clock().now()
                self.heartbeat_received = True
            self.process_messages()
    
    def check_heartbeat(self):
        current_time = self.get_clock().now()
        if (current_time - self.last_heartbeat_time).nanoseconds / 1e9 > self.heartbeat_timeout:
            self.heartbeat_received = False
            self.get_logger().warn('Heartbeat not received in time, stopping message processing')

    def process_messages(self):
        if not self.heartbeat_received:
            self.get_logger().warn('No heartbeat, skipping message processing. Stopping Operations')
            stop_msg = RoverComms()
            stop_msg.message_type = RoverComms.TELEMETRY
            stop_msg.json_data = json.dumps({"status": "inactive"})
            self.telemetry_publisher.publish(stop_msg)
            return

    def timer_callback(self):
        heartbeat_message = RoverComms()
        heartbeat_message.message_type = RoverComms.STATUS
        heartbeat_message.json_data = json.dumps({"status": "active"})
        self.heartbeat_publisher.publish(heartbeat_message)

def main(args=None):
    rclpy.init(args=args)
    node = MainCommandNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
