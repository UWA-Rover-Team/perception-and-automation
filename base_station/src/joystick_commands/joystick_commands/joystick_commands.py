import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from urt_interfaces.msg import RoverComms
import json

class JoyProcessorNode(Node):
    def __init__(self):
        super().__init__('joy_processor_node')
        self.subscription = self.create_subscription(
            Joy,
            '/joy',
            self.process_joy_data,
            10)
        self.publisher = self.create_publisher(RoverComms, '/assessments', 10)
        self.subscription

    def process_joy_data(self, joy_msg):
        axes = joy_msg.axes
        buttons = joy_msg.buttons
        assessment = RoverComms()

        if buttons[0]:
            # axes[3] ranges from -1 to 1, my speed ranges from 0 to 4096
            speed = (axes[3] + 1) * 2048
            # axes[2] ranges from -1 to 1, my rotation needs to map to clockwise and counter clockwise
            if axes[2] > 0:
                rotation = 1
            else:
                rotation = -1
            # axes[1] ranges from -1 to 1, my x axis needs to map to forward and backward
            if axes[1] > 0:
                x = 1
            else:
                x = -1
            
            assessment.message_type = RoverComms.TELEMETRY
            assessment.json_data = json.dumps(
                {
                    "status": "active",
                    "speed": speed,
                    "rotation": rotation,
                    "x": x
                })
            
            self.publisher.publish(assessment)
        
        else:
            assessment.message_type = RoverComms.TELEMETRY
            assessment.json_data = json.dumps(
                {
                    "status": "inactive"
                })
            
            self.publisher.publish(assessment)
        
        self.publisher.publish(assessment)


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
# 1: trigger
# 2: thumb 
# 3: top panel, bottom left
# 4: top panel, bottom right
# 5: top panel, top left
# 6: top panel, top right
# then 7-12 are in order on the bottom panel


