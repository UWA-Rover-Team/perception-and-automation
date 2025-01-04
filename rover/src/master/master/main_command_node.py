import rclpy
from rclpy.node import Node
import socket
import json
import threading
from urt_interfaces.msg import RoverComms

class UDPCommunication:
    def __init__(self, ip, send_port, recv_port):
        self.ip = ip
        self.send_port = send_port
        self.recv_port = recv_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('', self.recv_port))

    def send_message(self, message):
        if isinstance(message, RoverComms):
            message = json.dumps({"message_type": message.message_type, "json_data": message.json_data})
        self.sock.sendto(message.encode(), (self.ip, self.send_port))

    def receive_message(self):
        data, _ = self.sock.recvfrom(1024)
        return data.decode()

class MainCommandNode(Node):
    def __init__(self):
        super().__init__('main_command_node')
        self.udp_comm = UDPCommunication('100.81.13.37', 2399, 2400)
        
        self.subscription = self.create_subscription(
            RoverComms,
            '/logs',
            self.listener_callback,
            10)
        
        self.publisher = self.create_publisher(RoverComms, '/state', 10)
        
        self.timer = self.create_timer(1.0, self.timer_callback)

        self.udp_thread = threading.Thread(target=self.udp_listener)
        self.udp_thread.daemon = True
        self.udp_thread.start()

        self.received_udp_message = None
        self.received_log_message = None
        self.heartbeat_received = False
        self.heartbeat_timeout = 5.0  # seconds
        self.last_heartbeat_time = self.get_clock().now()

        self.heartbeat_check_timer = self.create_timer(1.0, self.check_heartbeat)
        
    def listener_callback(self, msg):
        self.received_log_message = msg
        self.process_messages()
    
    def udp_listener(self):
        while rclpy.ok():
            data = self.udp_comm.receive_message()
            try:
                parsed_data = json.loads(data)
                msg = RoverComms()
                msg.message_type = parsed_data['message_type']
                msg.json_data = parsed_data['json_data']
                self.received_udp_message = msg
                if msg.message_type == RoverComms.STATUS:
                    self.last_heartbeat_time = self.get_clock().now()
                    self.heartbeat_received = True
                self.process_messages()
            except json.JSONDecodeError:
                self.get_logger().error('Failed to decode UDP message')
    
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
            self.publish_state(stop_msg)
            return

        if self.received_log_message is not None:
            if self.received_log_message.message_type == RoverComms.HEALTH:
                health_status = json.loads(self.received_log_message.json_data)
                if 'status' in health_status:
                    if health_status['status'] == 'critical':
                        self.get_logger().warn('Critical health status received')
                        critical_message = RoverComms()
                        critical_message.message_type = RoverComms.HEALTH
                        critical_message.json_data = json.dumps({"status": "critical"})
                        self.udp_comm.send_message(critical_message)

        if self.received_udp_message is not None:
            if self.received_udp_message.message_type == RoverComms.COMMAND:
                self.get_logger().info('Received command message')
                command = json.loads(self.received_udp_message.json_data)
                if command['command'] == 'Stop':
                    self.get_logger().info('Stopping Operations')
                    shutdown_message = RoverComms()
                    shutdown_message.message_type = RoverComms.TELEMETRY
                    shutdown_message.json_data = json.dumps({"status": "inactive"})
                    self.publish_state(shutdown_message)
                if command['command'] == 'Start':
                    self.get_logger().info('Starting Operations')
                    start_message = RoverComms()
                    start_message.message_type = RoverComms.TELEMETRY
                    start_message.json_data = json.dumps({"status": "active"})
                    self.publish_state(start_message)
                if command['command'] == 'Restart Cameras':
                    self.get_logger().info('Restarting Cameras')
                    restart_message = RoverComms()
                    restart_message.message_type = RoverComms.PERCEPTION
                    restart_message.json_data = json.dumps({"status": "restart"})
                    self.publish_state(restart_message)

        if self.received_udp_message.message_type == RoverComms.TELEMETRY:
            msg = json.loads(self.received_udp_message.json_data)
            if msg['status'] == "active":
                self.publish_state(self.received_udp_message)
        
        if self.received_udp_message.message_type == RoverComms.PERCEPTION:
            msg = json.loads(self.received_udp_message.json_data)
            self.publish_state(self.received_udp_message)

    def timer_callback(self):
        heartbeat_message = RoverComms()
        heartbeat_message.message_type = RoverComms.STATUS
        heartbeat_message.json_data = json.dumps({"status": "active"})
        self.udp_comm.send_message(heartbeat_message)
        
    def publish_state(self, state):
        self.publisher.publish(state)

def main(args=None):
    rclpy.init(args=args)
    node = MainCommandNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
