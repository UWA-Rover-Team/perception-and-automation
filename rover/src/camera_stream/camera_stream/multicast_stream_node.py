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
        self.video = cv2.VideoCapture(self.camera_id)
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

        self.subscription_thread = threading.Thread(target=self.spin)
        self.subscription_thread.start()

    def spin(self):
        rclpy.spin(self)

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
        publisher = self.create_publisher(Image, f'/camera_stream/{camera_id}', 10)
        camera = VideoCamera(camera_id)
        self.camera_publishers[camera_id] = {
            'publisher': publisher,
            'camera': camera,
            'paused': False
        }
        self.start_publishing(camera_id)

    def start_publishing(self, camera_id):
        def publish_frame():
            if not self.camera_publishers[camera_id]['paused']:
                frame = self.camera_publishers[camera_id]['camera'].get_frame()
                if frame is not None:
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    image_msg = self.cv_bridge.cv2_to_imgmsg(rgb_frame, encoding='rgb8')
                    self.camera_publishers[camera_id]['publisher'].publish(image_msg)
                else:
                    self.get_logger().error(f'Failed to read frame from camera ID: {camera_id}')
        
        timer_period = 1.0 / self.camera_publishers[camera_id]['camera'].fps
        self.camera_publishers[camera_id]['timer'] = self.create_timer(timer_period, publish_frame)

    def pause_camera(self, camera_id):
        self.camera_publishers[camera_id]['paused'] = True

    def resume_camera(self, camera_id):
        self.camera_publishers[camera_id]['paused'] = False

def main(args=None):
    rclpy.init(args=args)
    camera_streamer_node = CameraStreamerNode()
    rclpy.spin(camera_streamer_node)
    camera_streamer_node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()