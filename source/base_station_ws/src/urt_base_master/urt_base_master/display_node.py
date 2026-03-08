import rclpy
from rclpy.node import Node
from rover_utils_interfaces.msg import DrivetrainCmd, ManipCmd, ScienceCmd, SubsystemSelectState
from std_msgs.msg import Bool
import websocket
import json
import threading
import time

class DisplayNode(Node):
    def __init__(self):
        super().__init__('display_node')
        self.ws = None
        self.connect_websocket()

        # Subscribers
        self.drivetrain_sub = self.create_subscription(
            DrivetrainCmd,
            '/drivetrain_cmd',
            self.drivetrain_callback,
            10)
        self.manip_sub = self.create_subscription(
            ManipCmd,
            '/manipulator_cmd',
            self.manip_callback,
            10)
        self.science_sub = self.create_subscription(
            ScienceCmd,
            '/science_cmd',
            self.science_callback,
            10)
        self.state_sub = self.create_subscription(
            SubsystemSelectState,
            '/subsystem_select_state',
            self.subsystem_status_callback,
            10)
        self.health_sub = self.create_subscription(
            Bool,
            '/health_monitor_status',
            self.health_monitor_callback,
            10)


        # Latest data
        self.drivetrain_data = None
        self.manip_data = None
        self.science_data = None
        self.active_subsystems = None
        self.health_status = None

        # Timer to send data at 2Hz
        self.timer = self.create_timer(0.5, self.send_data)
        self.get_logger().info("Display node has started successfully")

    def connect_websocket(self):
        try:
            self.ws = websocket.WebSocketApp("ws://172.20.10.3:8080",  # Change to actual server URL
                                             on_open=self.on_open,
                                             on_error=self.on_error,
                                             on_close=self.on_close)
            threading.Thread(target=self.ws.run_forever).start()
        except Exception as e:
            self.get_logger().error(f"Failed to connect to websocket: {e}")

    def on_open(self, ws):
        register_msg = {
            "type": "REGISTER",
            "client": "ROVER_LOGS",
            "target": "SERVER"
        }
        ws.send(json.dumps(register_msg))
        self.get_logger().info("Registered to the server")
        self.get_logger().info("It has registered")

    def on_error(self, ws, error):
        self.get_logger().error(f"WebSocket error: {error}")

    def on_close(self, ws, close_status_code, close_msg):
        self.get_logger().info("WebSocket closed")

    def drivetrain_callback(self, msg):
        self.drivetrain_data = {
            "linear": msg.linear,
            "angular": msg.angular,
            "speed_factor": msg.speed_factor,
            "mode": msg.mode
        }

    def manip_callback(self, msg):
        self.manip_data = {
            "joint_name": msg.joint_name,
            "velocity": msg.velocity,
            "gripper_state": msg.gripper_state
        }

    def science_callback(self, msg):
        self.science_data = {
            "drill_direction": msg.drill_direction,
            "servo_position": msg.servo_position,
            "heater_on": msg.heater_on,
            "z_axis_position": msg.z_axis_position
        }

    def subsystem_status_callback(self, msg):
        self.active_subsystems = {
            "active_subsystem": msg.active_subsystem,
            "deadman_active": msg.deadman_active
        }

    def health_monitor_callback(self, msg):
        self.health_status = {
            "comms_ok": msg.data
        }

    def send_data(self):
        if self.ws and self.ws.sock and self.ws.sock.connected:
            # Send drivetrain data
            if self.drivetrain_data:
                packet = {
                    "type": "DATAPACKET",
                    "target": "BASE_STATION",
                    "subsystem": "drivetrain",
                    **self.drivetrain_data
                }
                self.ws.send(json.dumps(packet))
                self.get_logger().debug("Sent drivetrain packet")

            # Send manipulator data
            if self.manip_data:
                packet = {
                    "type": "DATAPACKET",
                    "target": "BASE_STATION",
                    "subsystem": "manipulator",
                    **self.manip_data
                }
                self.ws.send(json.dumps(packet))
                self.get_logger().debug("Sent manipulator packet")

            # Send science data
            if self.science_data:
                packet = {
                    "type": "DATAPACKET",
                    "target": "BASE_STATION",
                    "subsystem": "science",
                    **self.science_data
                }
                self.ws.send(json.dumps(packet))
                self.get_logger().debug("Sent science packet")
            
            if self.health_status:
                packet = {
                    "type": "DATAPACKET",
                    "target": "BASE_STATION",
                    "subsystem": "health_monitor",
                    **self.health_status
                }
                self.ws.send(json.dumps(packet))
                self.get_logger().debug("Sent health monitor packet")
            
            if self.active_subsystems:
                packet = {
                    "type": "DATAPACKET",
                    "target": "BASE_STATION",
                    "subsystem": "subsystem_status",
                    **self.active_subsystems
                }
                self.ws.send(json.dumps(packet))
                self.get_logger().debug("Sent subsystem status packet")

def main(args=None):
    rclpy.init(args=args)
    node = DisplayNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()


