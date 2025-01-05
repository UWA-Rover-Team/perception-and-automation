import json
from urt_interfaces.msg import RoverComms
import cv2
from threading import Thread
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import rclpy

class CameraStreamNode(Node):
    def __init__(self):
        super().__init__('multicast_stream_node')
        self.bridge = CvBridge()
        self.image_pub = self.create_publisher(Image, "/camera_stream", 10)
        self.cap = cv2.VideoCapture("/dev/video0")

        # Start a separate thread for capturing frames
        self.capture_thread = Thread(target=self.capture_frames)
        self.capture_thread.daemon = True
        self.capture_thread.start()

    def capture_frames(self):
        while rclpy.ok():
            ret, frame = self.cap.read()
            if ret:
                frame = cv2.resize(frame, (320,240))
                image_msg = self.bridge.cv2_to_imgmsg(frame, "bgr8")
                self.image_pub.publish(image_msg)
                self.get_logger().info("Publishing Image")

def main(args=None):
    rclpy.init(args=args)
    node = CameraStreamNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.cap.release()
    rclpy.shutdown()

if __name__ == '__main__':
    main()