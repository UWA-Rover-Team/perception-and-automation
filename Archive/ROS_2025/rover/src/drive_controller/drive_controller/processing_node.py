import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from sensor_msgs.msg import Joy
from urt_interfaces.msg import RoverComms
import serial
import time
import json

# Configuration
serial_port = "/dev/ttyUSB0"
baud_rate = 9600

class ProcessingNode(Node):
    def __init__(self):
        super().__init__('processing_node')

        self.joy_sub = self.create_subscription(Joy, '/joy', self.joy_callback, 20)
        #self.cmd_vel_sub = self.create_subscription(Twist, '/cmd_vel', self.cmd_vel_callback, 10)
        self.manipulator_sub = self.create_subscription(RoverComms, '/processing', self.listener_callback, 10)

        self.processing_active = False
        # self.processing_active = True #debug
        self.last_command_drill_act = None
        self.last_command_drill = None

        # Debounce intervals (in seconds)
        self.debounce_interval = 0.1 
        self.last_action_time = {
            "reset": 0,
            "kettle": 0,
            "servo": 0,
            "drill": 0,
            "actuator_1": 0,
            "actuator_2": 0 #only one being used
        }

        # Parameters
        self.percent = [50, 50, 50]  # 0 = drill, 1 = drill actuator, 2 = kettle actuator 
        self.servo_angle = 90        
        self.kettle_state = False   
        self.step = 10            
        self.servo_step = 2          

        #self.ser = 1 # debug
        self.ser = None

        # Serial connection setup
        try:
            self.ser = serial.Serial(serial_port, baud_rate, timeout=1)
            time.sleep(2)  # Allow time for Arduino to reset
            self.get_logger().info("Serial connection established")
        except serial.SerialException as e:
            self.get_logger().error(f"Serial connection failed: {e}")
            self.ser = None 
    
        self.get_logger().info('Processing Node Initialized')

    def listener_callback(self, msg):
        # Check active    
        msg_data = json.loads(msg.json_data)
        msg_active = msg_data["status"]

        if msg_active == "inactive": 
            # self.get_logger().info("Processing mode inactive")
            self.processing_active = False

            # make sure the drill turns off
            command_drill = f"0:50\n"
            if self.last_command_drill != command_drill:
                self.send_command(command_drill)
                self.last_command_drill = command_drill
        else:
            self.processing_active = True
        
    def joy_callback(self, msg):
        # Check if serial is open
        if not self.ser:
            self.get_logger().warn("Serial connection not established. Skipping joystick commands.")
            return
        
        # Check if processing mode is on
        if not self.processing_active:
            return
        
        # Joystick commands:
        current_time = time.time() # for debounce

        # RESET - button 8
        if msg.buttons[7] == 1:
            if current_time - self.last_action_time["reset"] > self.debounce_interval:
                self.reset_all_pins()
                self.last_action_time["reset"] = current_time

        # KETTLE - button 7
        if msg.buttons[6] == 1:
            if current_time - self.last_action_time["kettle"] > self.debounce_interval:
                self.toggle_kettle()
                self.last_action_time["kettle"] = current_time

        # SERVO - centre stick (left = +1, right = -1, axes button 5)
        if msg.axes[4] < 0:
            if self.servo_angle < 250:
                self.servo_angle += self.servo_step
                self.send_command(f"servo:{self.servo_angle}\n")
        if msg.axes[4] > 0:
            if self.servo_angle > 0:
                self.servo_angle -= self.servo_step
                self.send_command(f"servo:{self.servo_angle}\n")

        # DRILL
        # Percent item 1 (axes 4)
        #     drill_percent = msg.axes[3]  # -1 to +1
        #     self.percent[0] = 50 + (drill_percent * 50)
        #     command_drill = f"0:{self.percent[0]}\n"
        #     if self.last_command_drill != command_drill:
        #         self.send_command(command_drill)
        #         self.last_command_drill = command_drill

        # Set drill to 1% permanentaly
        command_drill = f"0:0.2\n"
        
        if self.last_command_drill != command_drill:
            self.send_command(command_drill)
            self.last_command_drill = command_drill

        # ACTUATOR 1 - drill actuator
        # Percent item 2 (axes 2)
            drill_act_percent = msg.axes[1]  # -1 to +1
            self.percent[1] = 50 + (drill_act_percent * 50)
            command_drill_act = f"1:{self.percent[1]}\n"
            if self.last_command_drill_act != command_drill_act:
                self.send_command(command_drill_act)
                self.last_command_drill_act = command_drill_act

        # ACTUATOR 2
        # Percent item 3 (buttons 6, 4)
        if msg.buttons[5] == 1:
            if current_time - self.last_action_time["actuator_2"] > self.debounce_interval:
                if self.percent[2] < 100:
                    self.percent[2] += self.step
                    self.send_command(f"2:{self.percent[2]}\n")
                self.last_action_time["actuator_2"] = current_time
        if msg.buttons[3] == 1:
            if current_time - self.last_action_time["actuator_2"] > self.debounce_interval:
                if self.percent[2] > 0:
                    self.percent[2] -= self.step
                    self.send_command(f"2:{self.percent[2]}\n")
                self.last_action_time["actuator_2"] = current_time

    def reset_all_pins(self):
        for i in range(len(self.percent)):
            self.percent[i] = 50
            self.send_command(f"{i}:{self.percent[i]}\n")

    def toggle_kettle(self):
        self.kettle_state = not self.kettle_state
        command = "relay:toggle\n"
        self.send_command(command)

    def send_command(self, command):
        """Send a command string to the Arduino."""

        if not self.ser:
            self.get_logger().warn("Serial connection not established. Command not sent.")
            return
        
        # self.get_logger().info(f"Sending command: {command}")

        try:
            self.ser.write((command + "\n").encode())
            self.get_logger().info(f"Sent command to Arduino: {command}")
        except serial.SerialException as e:
            self.get_logger().error(f"Error sending command: {e}")

def main(args=None):
    rclpy.init(args=args)
    processing_node = ProcessingNode()
    rclpy.spin(processing_node)
    processing_node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()