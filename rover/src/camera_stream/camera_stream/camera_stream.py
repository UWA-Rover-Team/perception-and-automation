import rclpy, cv2, json
from rclpy.node import Node
from cv_bridge import CvBridge
from threading import Thread, Lock
from sensor_msgs.msg import Image
from urt_interfaces.msg import RoverComms

class Camera(Thread):
    def __init__(self, camera_id, publisher):
        super().__init__()
        self.camera_id = camera_id
        self.device_path = f"/dev/video{self.camera_id}"
        self.publisher = publisher
        self.video = None
        self.cv_bridge = CvBridge()
        self.running = False  # Flag to track thread status
        self.lock = Lock()

    def run(self):
        with self.lock():
            self.video = cv2.VideoCapture(self.device_path) ## check Seg Fault issue

        if not self.video.isOpened():
            print(f"Error opening video stream for device: {self.device_path}")
            return

        print(f"Camera {self.device_path} successfully opened.")
        self.running = True

        self.video.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        self.video.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
        self.video.set(cv2.CAP_PROP_FPS, 20)

        while self.video.isOpened() and self.running:
            success, frame = self.video.read()
            if success:
                image = self.cv_bridge.cv2_to_imgmsg(frame, encoding='bgr8')
                self.publisher.publish(image)

        print(f"Camera {self.device_path} stream stopped.")

    def stop(self):
        with self.lock:
            self.running = False
            if self.video is not None:
                self.video.release()
                print(f"Closing video stream for device: {self.device_path}")


class CameraStreamNode(Node):
    def __init__(self):
        super().__init__("camera_stream_node")
        self.state_subscriber = self.create_subscription(RoverComms, "/camera", self.state_callback, 10)
        self.camera_publishers = {}
        self.lock = Lock()

    def state_callback(self, msg):
        """Callback function to handle the camera start/stop commands."""
        try:
            json_data = json.loads(msg.json_data)
            
            if msg.message_type != RoverComms.PERCEPTION:
                return

            self.get_logger().info("Received perception message")

            camera_ids = json_data["camera_ids"]
            if json_data["verb"] == "start":
                for camera_id in camera_ids:
                    if camera_id not in self.camera_publishers:
                        self.add_camera_publisher(camera_id)
                    else:
                        self.open_camera(self.camera_publishers[camera_id]["camera"])
            elif json_data["verb"] == "stop":
                for camera_id in camera_ids:
                    if camera_id in self.camera_publishers:
                        self.close_camera(self.camera_publishers[camera_id]["camera"])

        except json.JSONDecodeError:
            self.get_logger().error(f"Failed to decode perception message: {json_data}")

    def add_camera_publisher(self, camera_id):
        """Creates a publisher and starts a camera thread."""
        publisher = self.create_publisher(Image, f"/camera_stream/camera_{camera_id}", 10)
        camera = Camera(camera_id, publisher)

        self.camera_publishers[camera_id] = {
            "camera": camera,
            "publisher": publisher
        }

        self.get_logger().info(f"Starting publisher for device: {camera.device_path}")
        camera.start()  # Start the camera thread

    def open_camera(self, camera):
        """Starts a camera thread when a publisher already exists but the camera is stopped."""
        if camera.running:
            self.get_logger().info(f"Camera {camera.device_path} is already running.")
            return

        # Create a new camera thread if the previous one was stopped
        new_camera = Camera(camera.camera_id, camera.publisher)
        new_camera.start()

        # Update the dictionary to point to the new camera thread
        self.camera_publishers[camera.camera_id]["camera"] = new_camera
        self.get_logger().info(f"Running device: {new_camera.device_path}")

    def close_camera(self, camera):
        """Stops the camera thread if it is running."""
        with self.lock:
            if camera.running:
                camera.stop()
                camera.join()  # Wait for the thread to finish
                self.get_logger().info(f"Pausing device: {camera.device_path}")
            else:
                self.get_logger().info(f"Camera {camera.device_path} is not running.")

def main(args=None):
    """Main function to initialize the ROS2 node"""
    rclpy.init(args=args)
    camera_stream_node = CameraStreamNode()
    rclpy.spin(camera_stream_node)
    camera_stream_node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()