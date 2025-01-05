import rclpy
from rclpy.node import Node
from urt_interfaces.msg import RoverComms
import subprocess
import json
import yaml


RIGHT_DRIVER_ID = 0 #assign properly
LEFT_DRIVER_ID = 1  #assign properly

class DriveControllerNode(Node):
    def __init__(self):
        super().__init__('drive_controller_node')

        self.state_sub = self.create_subscription(RoverComms, '/telemetry', self.state_callback, 10)
        self.logs_pub = self.create_publisher(RoverComms, '/status', 10)

        self.speed = 0
        self.rotation = 0
        self.x = 0

    def state_callback(self, msg):
        if msg.message_type != RoverComms.TELEMETRY:
            return
        try:
            json_data = json.loads(msg.json_data)

            if json_data['status'] == 'active':
                self.get_logger().info('Received active message')
                self.speed = json_data['speed']
                self.rotation = json_data['rotation']
                self.x = json_data['x']
                self.drive(self.speed, self.rotation, self.x)
            else:
                self.get_logger().info('Received inactive message')
                self.stop()
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode telemetry message: ' + msg.json_data)

    def drive(self, speed, rotation, x):

        actual_speed = int(speed * x * 2048 / 100)

        try:
            if x != 0:
                self.jrk2cmd('--target', RIGHT_DRIVER_ID, '--speed', 2048 + actual_speed)
                self.jrk2cmd('--target', LEFT_DRIVER_ID, '--speed', 2048 + actual_speed)
            elif rotation != 0:
                # rotation
                rotation_speed = int(speed * abs(rotation) * 2048 / 100)
                if rotation > 0:
                    # right
                    self.jrk2cmd('--target', RIGHT_DRIVER_ID, '--speed', 2048 - rotation_speed)
                    self.jrk2cmd('--target', LEFT_DRIVER_ID, '--speed', 2048 + rotation_speed)
                else:
                    # left
                    self.jrk2cmd('--target', RIGHT_DRIVER_ID, '--speed', 2048 + rotation_speed)
                    self.jrk2cmd('--target', LEFT_DRIVER_ID, '--speed', 2048 - rotation_speed)
            else:
                # stop
                self.jrk2cmd('--target', RIGHT_DRIVER_ID, '--speed', 2048)
                self.jrk2cmd('--target', LEFT_DRIVER_ID, '--speed', 2048)
                
        except subprocess.CalledProcessError as e:
            self.get_logger().error('Failed to drive: ' + e.output)
    
    def stop(self):
        self.jrk2cmd('--target', RIGHT_DRIVER_ID, '--speed', 2048)
        self.jrk2cmd('--target', LEFT_DRIVER_ID, '--speed', 2048)

    def jrk2cmd(*args):
        print(['jrk2cmd'] + list(args))
        # return subprocess.check_output(['jrk2cmd'] + list(args))

def main(args=None):
    rclpy.init(args=args)
    node = DriveControllerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
