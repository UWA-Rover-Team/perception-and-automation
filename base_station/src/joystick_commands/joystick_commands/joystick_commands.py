import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from urt_interfaces.msg import RoverComms
import json


class JoyProcessorNode(Node):
    def __init__(self):
        super().__init__('joy_processor_node')

        # Subscribers
        self.joy_sub = self.create_subscription(Joy, '/joy', self.joy_callback, 10)
        self.cmd_vel_sub = self.create_subscription(Twist, '/cmd_vel', self.cmd_vel_callback, 10)
        self.manipulator_sub = self.create_subscription(RoverComms, '/manipulator_commands', self.manipulator_callback, 10)

        # Publishers
        self.telemetry_pub = self.create_publisher(RoverComms, '/telemetry', 10)
        self.manipulator_pub = self.create_publisher(RoverComms, '/manipulator', 10)
        self.processing_pub = self.create_publisher(RoverComms, '/processing', 10)

        # State variables
        self.deadman_pressed = False
        self.mode = None  # Modes: 'telemetry', 'processing', 'manipulator'
        self.latest_cmd_vel = None
        self.latest_manipulator_cmd = None

        self.get_logger().info('Joy Processor Node Initialized')

    def joy_callback(self, msg: Joy):
        # Check if the deadman switch (button 0) is pressed
        self.deadman_pressed = msg.buttons[0] == 1

        if not self.deadman_pressed:
            # Publish inactive messages if deadman switch is not pressed
            self.publish_inactive()
            return

        # Store the previous mode
        previous_mode = self.mode

        # Determine mode based on buttons
        if msg.buttons[8] == 1:
            self.mode = 'telemetry'
        elif msg.buttons[10] == 1:
            self.mode = 'processing'
        elif msg.buttons[11] == 1:
            self.mode = 'manipulator'

        # Log the mode change if it has changed
        if self.mode != previous_mode:
            self.get_logger().info(f"Mode changed to: {self.mode}")

        # Publish based on the current mode
        self.publish_based_on_mode()

    def cmd_vel_callback(self, msg: Twist):
        self.latest_cmd_vel = msg

    def manipulator_callback(self, msg: RoverComms):
        self.latest_manipulator_cmd = msg

    def publish_inactive(self, exclude=None):
        inactive_msg = RoverComms()
        inactive_msg.json_data = json.dumps({'status': "inactive"})

        if exclude != 'telemetry':
            inactive_msg.message_type = RoverComms.TELEMETRY
            self.telemetry_pub.publish(inactive_msg)

        if exclude != 'manipulator':
            inactive_msg.message_type = RoverComms.MANIPULATOR
            self.manipulator_pub.publish(inactive_msg)

        if exclude != 'processing':
            inactive_msg.message_type = RoverComms.PROCESSING
            self.processing_pub.publish(inactive_msg)

    def publish_based_on_mode(self):
        if self.mode == 'telemetry' and self.latest_cmd_vel:
            telemetry_msg = RoverComms()
            telemetry_msg.message_type = RoverComms.TELEMETRY
            telemetry_msg.json_data = json.dumps({
                'status':'active',
                'linear_x':self.latest_cmd_vel.linear.x,
                'angular_z':self.latest_cmd_vel.angular.z
            })
            self.telemetry_pub.publish(telemetry_msg)

            # Publish inactive messages to other topics
            self.publish_inactive(exclude='telemetry')

        elif self.mode == 'processing':
            # Placeholder for processing mode
            processing_msg = RoverComms()
            processing_msg.message_type = RoverComms.PROCESSING
            processing_msg.json_data = json.dumps({
                'status':'active',
            })
            self.processing_pub.publish(processing_msg)

            # Publish inactive messages to other topics
            self.publish_inactive(exclude='processing')

        elif self.mode == 'manipulator' and self.latest_manipulator_cmd:
            # Construct and publish manipulator message            
            manipulator_msg = RoverComms()
            manipulator_msg.message_type = RoverComms.MANIPULATOR
            manipulator_msg = self.latest_manipulator_cmd
            self.manipulator_pub.publish(manipulator_msg)

            # Publish inactive messages to other topics
            self.publish_inactive(exclude='manipulator')

def main(args=None):
    rclpy.init(args=args)
    node = JoyProcessorNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

##axes
# i1: y axis left right
# i2: x axis forward backward
# i3: rotation on z axis
# i4: speed
# i5: center button left(+) right(-)
# i6: center button up(+) down(-)

##buttons
# 0: trigger
# 1: thumb 
# 2: top panel, bottom left
# 3: top panel, bottom right
# 4: top panel, top left
# 5: top panel, top right
# then 6-11 are in order on the bottom panel