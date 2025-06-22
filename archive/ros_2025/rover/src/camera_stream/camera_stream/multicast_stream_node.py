import cv2
import json
import threading
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
from rclpy.node import Node
import rclpy
from urt_interfaces.msg import RoverComms

class VideoCamera:
    def __init__(self, camera_id, width=320, height=240, fps=30):
        self.camera_id = camera_id
        self.width = width
        self.height = height
        self.fps = fps
        self.video = None
        self.initialize_camera()
    
    def initialize_camera(self):
        device_path = f"/dev/video{self.camera_id}"
        self.video = cv2.VideoCapture(device_path)
        if not self.video.isOpened():
            raise ValueError(f"Error opening video stream or file for device: {device_path}")
        self.video.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.video.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.video.set(cv2.CAP_PROP_FPS, self.fps)

    def __del__(self):
        self.release()

    def get_frame(self):
        success, image = self.video.read()
        if not success:
            return None
        return image

    def release(self):
        if self.video is not None:
            self.video.release()
            self.video = None

class CameraStreamerNode(Node):
    def __init__(self):
        super().__init__('camera_streamer_node')

        self.state_sub = self.create_subscription(RoverComms, '/camera', self.state_callback, 10)

        self.camera_ids_start = []  # List of camera IDs to stream
        self.camera_ids_stop = []   # List of camera IDs to stop streaming
        self.paused_cameras = []    # List of paused cameras
        self.camera_publishers = {} # Dictionary to keep track of publishers for each camera
        self.cv_bridge = CvBridge()

    def state_callback(self, msg):
        try:
            json_data = json.loads(msg.json_data)
            if msg.message_type != RoverComms.PERCEPTION:
                return
            self.get_logger().info('Received perception message')

            if json_data['verb'] == 'start':
                self.get_logger().info('Received start message')
                self.camera_ids_start = json_data['camera_ids']
                for camera_id in self.camera_ids_start:
                    if camera_id not in self.camera_publishers:
                        self.start_camera_publisher(camera_id)
                    else:
                        self.resume_camera(camera_id)
                        self.get_logger().info(f'Resumed streaming for camera ID: {camera_id}')
            
            if json_data['verb'] == 'stop':
                self.get_logger().info('Received stop message')
                self.camera_ids_stop = json_data['camera_ids']
                for camera_id in self.camera_ids_stop:
                    if camera_id in self.camera_publishers:
                        self.pause_camera(camera_id)
                        self.get_logger().info(f'Stopped streaming for camera ID: {camera_id}')

        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode perception message: ' + json_data)
    
    def start_camera_publisher(self, camera_id):
        self.get_logger().info(f'Starting publisher for camera ID: {camera_id}')
        camera = VideoCamera(camera_id)
        self.camera_publishers[camera_id] = {
            'camera': camera,
            'publisher': self.create_publisher(Image, f'/camera_stream/camera_{camera_id}', 10),
            'paused': False
        }

        # Start threads for capturing and publishing video feed
        capture_thread = threading.Thread(target=self.capture_video, args=(camera,))
        publish_thread = threading.Thread(target=self.publish_video, args=(camera_id, camera))
        capture_thread.start()
        publish_thread.start()

    def capture_video(self, camera):
        while True:
            frame = camera.get_frame()
            if frame is not None:
                camera.frame = frame
    
    def publish_video(self, camera_id, camera):
        publisher = self.camera_publishers[camera_id]['publisher']
        while True:
            if hasattr(camera, 'frame') and not self.camera_publishers[camera_id]['paused']:
                image_msg = self.cv_bridge.cv2_to_imgmsg(camera.frame, encoding='bgr8')
                publisher.publish(image_msg)

    def pause_camera(self, camera_id):
        self.get_logger().info(f'Pausing camera ID: {camera_id}')
        self.camera_publishers[camera_id]['paused'] = True

    def resume_camera(self, camera_id):
        self.get_logger().info(f'Resuming camera ID: {camera_id}')
        self.camera_publishers[camera_id]['paused'] = False

def main(args=None):
    rclpy.init(args=args)
    camera_streamer_node = CameraStreamerNode()
    rclpy.spin(camera_streamer_node)
    camera_streamer_node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()