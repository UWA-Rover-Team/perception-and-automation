import rclpy
from rclpy.node import Node
from urt_interfaces.msg import RoverComms
import serial
import time
import threading
import json

class ManipulatorControlNode(Node):
    def __init__(self):
        super().__init__('manipulator_controller')
        self.manipulator_sub = self.create_subscription(RoverComms, '/manipulator', self.listener_callback, 10)
        self.ser = None

        self.last_command = "pos 0 0 1 90 2 0"

        self.get_logger().info(f"Manipulator Controller Node Initialized")

        # Serial connection setup
        try:
            self.ser = serial.Serial("/dev/cu.usbserial-140", 115200, timeout=1)
            time.sleep(2)  # Allow time for the microcontroller to initialize
            self.get_logger().info("Serial connection established")
        except serial.SerialException as e:
            self.get_logger().error(f"Serial connection failed: {e}")
            self.ser = None

        # Start listener thread
        listener_thread = threading.Thread(target=self.listen_for_responses, daemon=True)
        listener_thread.start()

    def listener_callback(self, msg):    
        msg_data = json.loads(msg.json_data)

        msg_active = msg_data["status"]
        if msg_active == "inactive": 
            return

        command = msg_data["data"]  # Extract data from message

        if self.last_command == command:
            return

        self.last_command = command

        self.get_logger().info(f"Received command: {command}")
 
        if self.ser:
            self.send_command(command)

    def send_command(self, command):
        """Send a command string to the simulating Arduino/ESP8266."""
        if self.ser:
            try:
                self.ser.write((command + "\n").encode())
                self.get_logger().info(f"Sent command to Arduino: {command}")
            except serial.SerialException as e:
                self.get_logger().error(f"Error sending command: {e}")

    def listen_for_responses(self):
        """Continuously listen for and print responses from the serial port."""
        while self.ser:
            if self.ser.in_waiting > 0:
                try:
                    response = self.ser.readline().decode().strip()
                    if response:
                        print(f"Arduino: {response}")  # Just prints response to terminal
                except serial.SerialException as e:
                    self.get_logger().error(f"Error reading from serial: {e}")
            time.sleep(0.1)  # Small delay to avoid excessive CPU usage

def main(args=None):
    rclpy.init(args=args)
    manipulator_controller = ManipulatorControlNode()
    rclpy.spin(manipulator_controller)
    manipulator_controller.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
