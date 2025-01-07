
# Packages/libraries: 
import rclpy # ROS2 Client Library (Python)
from rclpy.node import Node # Node class to inherit from
from sensor_msgs.msg import Image # Image message type
from cv_bridge import CvBridge # ROS2 Package to convert between ROS and OpenCV images
import cv2 # OpenCV library

class CameraStreamNode(Node):
    """
        Create CameraStreamNode class which is a subclass of Node
    """

    def __init__(self):
        """
        Class constructor to set up the node
        """

        # Initiate Node's class constructor with a name
        super().__init__("camera_stream_node")

        # Create a publisher that publishes Images to 'video_frames' topic
        self.publisher_ = self.create_publisher(Image, 'video_frames', 10)

        # Create timer with how often messages are published
        timer_period = 0.1 # Seconds
        self.timer = self.create_timer(timer_period, self.timer_callback)

        # Create video capture object  (0 is the default webcam argument)
        self.cap = cv2.VideoCapture(0) 
        if not self.cap.isOpened():
            self.get_logger().error("Failed to open camera.")
            return

        # Use to convert between ROS and OpenCV images
        self.br = CvBridge()  

    def timer_callback(self):
        """
        Callback function. Called every 0.1 seconds
        """        
        # Capture frame (returns True/False and frame)
        ret, frame = self.cap.read()

        if ret:
            #'cv2_to_imgmsg' method converts from OpenCV to Ros2 image message
            self.publisher_.publish(self.br.cv2_to_imgmsg(frame))
            if not self.cap.isOpened():
                self.get_logger().error("Failed to open camera.")
            self.get_logger().info('Publishing video frame')
        else:
            self.get_logger().warning('No frame captured')

def main(args=None):
    # Initialize rclpy library
    rclpy.init(args=args)
    # Create  node
    camera_stream_node = CameraStreamNode()
    # Spin the node to call callback function
    rclpy.spin(camera_stream_node)
    # Destroy node explicitly
    camera_stream_node.destroy_node()
    # Shutdown the Ros Client Library
    rclpy.shutdown()

if __name__ == '__main__':
    main()