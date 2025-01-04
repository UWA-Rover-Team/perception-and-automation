import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from urt_interfaces.msg import RoverComms
import socket
import json
import threading

class UDPCommunication:
    def __init__(self, ip, send_port, recv_port):
        self.ip = ip
        self.send_port = send_port
        self.recv_port = recv_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('', self.recv_port))

    def send_message(self, message):
        if isinstance(message, RoverComms):
            message = json.dumps(
                {
                    "message_type": message.message_type, 
                    "json_data": message.json_data
                })
        self.sock.sendto(message.encode(), (self.ip, self.send_port))
    
    def receive_message(self):
        data, _ = self.sock.recvfrom(1024)
        return data.decode()

class MasterBaseNode(Node):
    def __init__(self):
        super().__init__('master_base_node')
        self.udp_comm = UDPCommunication('100.81.13.37', 2400, 2399)

        self.subscription = self.create_subscription(
            RoverComms,
            '/assessments',
            self.listener_callback,
            10)
        
        self.timer = self.create_timer(0.1, self.heartbeat_callback)

        self.udp_thread = threading.Thread(target=self.udp_listener)
        self.udp_thread.daemon = True
        self.message_counts = {}
        self.udp_thread.start()

        self.received_udp_message = None
        self.received_assessment = None
        self.heartbeat_received = False
        self.heartbeat_timeout = 5.0 #seconds
        self.last_heartbeat_time = self.get_clock().now()

        self.heartbeat_check_timer = self.create_timer(0.1, self.check_heartbeat)

    def listener_callback(self, msg):
        self.received_assessment = msg
        self.process_messages()

    def udp_listener(self):
        while rclpy.ok():
            udp_message = self.udp_comm.receive_message()
            try:
                parsed_message = json.loads(udp_message)
                msg = RoverComms()
                msg.message_type = parsed_message["message_type"]
                msg.json_data = parsed_message["json_data"]
                self.received_udp_message = msg
                if msg.message_type == RoverComms.STATUS:
                    self.heartbeat_received = True
                    self.last_heartbeat_time = self.get_clock().now()
                self.process_messages()
            except json.JSONDecodeError:
                self.get_logger().error("Error decoding JSON message")

    def process_messages(self):
        if self.received_udp_message is not None:
            if self.received_udp_message.message_type == RoverComms.HEALTH:
                health_status = json.loads(self.received_udp_message.json_data)
                if health_status["status"] == "critical":
                    self.get_logger().warn("Critical health status received")
        
        if self.received_assessment is not None:
            self.send_udp_message(self.received_assessment)
    
    def check_heartbeat(self):
        current_time = self.get_clock().now()
        if (current_time - self.last_heartbeat_time).nanoseconds / 1e9 > self.heartbeat_timeout:
            self.heartbeat_received = False
            self.get_logger().warn("Heartbeat timeout")
    
    def heartbeat_callback(self):
        msg = RoverComms()
        msg.message_type = RoverComms.STATUS
        msg.json_data = json.dumps({"status": "active"})
        self.udp_comm.send_message(msg)
    
    def send_udp_message(self, msg):
        msg_key = (msg.message_type, msg.json_data)
        if msg_key not in self.message_counts:
            self.message_counts = {}
            self.message_counts[msg_key] = 0
        if self.message_counts[msg_key] < 3:
            self.udp_comm.send_message(msg)
            self.message_counts[msg_key] += 1

def main(args=None):
    rclpy.init(args=args)
    node = MasterBaseNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
