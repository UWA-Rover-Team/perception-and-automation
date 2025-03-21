import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from urt_interfaces.msg import RoverComms
import json
import time

class JoyProcessorNode(Node):
    def __init__(self):
        super().__init__('joy_processor_node')
        self.subscription = self.create_subscription(
            RoverComms,
            '/telemetry',
            self.process_joy_data,
            10)

        self.publisher = self.create_publisher(String, '/drive_serial', 10)

        self.previous_motor1 = 77
        self.previous_motor2 = 77
        self.max_delta = 20  # Maximum change allowed per second
        self.last_update_time = time.time()

        self.get_logger().info("Joystick node started")

    def ramp_motor(self, target, previous):
        current_time = time.time()
        time_diff = current_time - self.last_update_time
        max_change = self.max_delta * time_diff

        if abs(target - previous) > max_change:
            if target > previous:
                return previous + max_change
            else:
                return previous - max_change
        else:
            return target

    def publish_message(self, motor_right, motor_left):

        json_data = json.dumps(
            {
                "status": "active",
                "mot_R": motor_right,
                "mot_L": motor_left
            })
        json_msg = String()
        json_msg.data = json_data
        self.publisher.publish(json_msg)


    def process_joy_data(self, msg):
        linear_x = 0
        angular_z = 0

        if msg.message_type != RoverComms.TELEMETRY:
            return
        
        data = json.loads(msg.json_data)
        if data['status'] != 'inactive':
            linear_x = data['linear_x']
            angular_z = data['angular_z']

        # mapp inputs
        # x: -0.7 to 0.7
        x_extreme =  0.7
        # z: -0.4 to 0.4
        z__extreme = 0.4

        # have ramping funtion

        # Imidiatly send idle commands if no action taken
        if (-0.2 <= angular_z <= 0.2 and -0.2 <= linear_x <= 0.2):
            msg = String()
            msg.data = "77,77\n"
            self.publisher.publish(msg)

        else:
            # motors: 104 to 50 ,   77 is stop
            forward = 0
            if (linear_x > 0):
                forward = 77 + (linear_x * (27/x_extreme))# forward 77 to 104
            else:
                forward = 77 + (linear_x * (27/x_extreme)) # reverse 77 to 50
            print(forward)
            # Add the skid steer turn
            # issue is on spot turning 0 forward cmd_vel
            # case 1 arc vs on spot 
            
            angular = angular_z # 77 + (angular_z * (27/z__extreme)) # 50 to 77 to 104
            angular *= -27 # scale
            print(angular)

            # Combine the forward and angular


            target_motor1 = max(min(forward + angular, 104), 50)
            target_motor2 = max(min(forward - angular, 104), 50)
            
            # flip motor direction
            target_motor1 = 77-(target_motor1-77)

            # Apply ramping function
            self.previous_motor1 = self.ramp_motor(target_motor1, self.previous_motor1)
            self.previous_motor2 = self.ramp_motor(target_motor2, self.previous_motor2)
            self.last_update_time = time.time()

            self.get_logger().info(f"Motors: {self.previous_motor1}, {self.previous_motor2}")

            msg = String()
            msg.data = f"{int(self.previous_motor1)},{int(self.previous_motor2)}\n"
            self.publisher.publish(msg)

    

def main(args=None):
    rclpy.init(args=args)
    node = JoyProcessorNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
