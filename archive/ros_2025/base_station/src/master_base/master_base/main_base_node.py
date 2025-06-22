import rclpy
from rclpy.node import Node
from urt_interfaces.msg import RoverComms
import json


class MasterBaseNode(Node):
    def __init__(self):
        super().__init__('master_base_node')

        self.received_status = None

        self.heartbeat_publisher = self.create_publisher(RoverComms, '/base_pulse', 10)
        self.heartbeat_subscriber = self.create_subscription(RoverComms, '/rover_pulse', self.heartbeat_listener, 10)
        self.status_listener = self.create_subscription(RoverComms, '/status', self.listener_callback, 10)
        
        self.timer = self.create_timer(0.1, self.heartbeat_callback)
        self.heartbeat_received = False
        self.heartbeat_timeout = 5.0 #seconds
        self.last_heartbeat_time = self.get_clock().now()
        self.heartbeat_check_timer = self.create_timer(0.1, self.check_heartbeat)

        self.get_logger().info('Master Base Node Initialized')

    def listener_callback(self, msg):
        self.received_status = msg
        self.process_messages()

    def heartbeat_listener(self, msg):
        if msg.message_type == RoverComms.STATUS:
            self.heartbeat_received = True
            self.last_heartbeat_time = self.get_clock().now()
        self.process_messages()

    def process_messages(self):
        if self.received_status is not None:
            if self.received_status.message_type == RoverComms.HEALTH:
                health_status = json.loads(self.received_udp_message.json_data)
                if health_status["status"] == "critical":
                    self.get_logger().warn("Critical health status received")
    
    def check_heartbeat(self):
        current_time = self.get_clock().now()
        if (current_time - self.last_heartbeat_time).nanoseconds / 1e9 > self.heartbeat_timeout:
            self.heartbeat_received = False
            self.get_logger().warn("Heartbeat timeout")
    
    def heartbeat_callback(self):
        msg = RoverComms()
        msg.message_type = RoverComms.STATUS
        msg.json_data = json.dumps({"status": "active"})
        self.heartbeat_publisher.publish(msg)

def main(args=None):
    rclpy.init(args=args)
    node = MasterBaseNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
