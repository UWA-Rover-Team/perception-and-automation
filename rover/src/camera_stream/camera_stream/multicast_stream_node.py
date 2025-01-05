import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import json
from urt_interfaces.msg import RoverComms
import cv2


class CameraStreamNode(Node):
    def __init__(self):
        super().__init__('multicast_stream_node')
        self.bridge = CvBridge()
        # self.camera_sub = self.create_subscription(Image, '/camera', self.camera_callback, 10)
        # self.camera_publishers = {}
        # self.paused_cameras = set()

        self.timer = self.create_timer(0.1, self.timer_callback)
        self.image_pub = self.create_publisher(Image, "/camera_stream", 10)
        
        self.cap = cv2.VideoCapture("/dev/video0")


    def timer_callback(self):
        ret, frame = self.cap.read()
        if ret:
            image_msg = self.bridge.cv2_to_imgmsg(frame, "bgr8")
            self.image_pub.publish(image_msg)
        self.get_logger().info("Publishing Image")

    # def camera_callback(self, msg):
    #     #if msg.message_type != RoverComms.PERCEPTION:
    #     #    return
        
    #     # Check for control commands in the message
    #     if hasattr(msg, 'json_data'):
    #         assessment = json.loads(msg.json_data)
    #         camera_ids = assessment['camera_ids']
    #         action = assessment['verb']

    #     for camera_id in camera_ids:
    #         if action == 'pause':
    #             self.pause_camera(camera_id)
    #         elif action == 'resume':
    #             self.resume_camera(camera_id)
    #         elif action == 'stop':
    #             self.stop_camera(camera_id)

    #         if camera_id in self.paused_cameras:
    #             return

    #         if camera_id not in self.publishers:
    #             self.camera_publishers[camera_id] = self.create_publisher(Image, f'/camera_stream/{camera_id}', 10)

    #         cv_image = self.bridge.imgmsg_to_cv2(msg, "bgr8")

    #         image_msg = self.bridge.cv2_to_imgmsg(cv_image, "bgr8")
    #         self.publishers[camera_id].publish(image_msg)

    # def pause_camera(self, camera_id):
    #     self.paused_cameras.add(camera_id)
    #     self.get_logger().info(f'Paused camera {camera_id}')

    # def resume_camera(self, camera_id):
    #     self.paused_cameras.discard(camera_id)
    #     self.get_logger().info(f'Resumed camera {camera_id}')

    # def stop_camera(self, camera_id):
    #     if camera_id in self.publishers:
    #         del self.publishers[camera_id]
    #     self.paused_cameras.discard(camera_id)
    #     self.get_logger().info(f'Stopped camera {camera_id}')

def main(args=None):
    rclpy.init(args=args)
    node = CameraStreamNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()