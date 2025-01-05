import cv2
import rclpy
from rclpy.node import Node
from flask import Flask, render_template, Response
from threading import Thread, Lock
from urt_interfaces.msg import RoverComms
import json
import time
import os
from ament_index_python.packages import get_package_share_directory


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
        ret, jpeg = cv2.imencode('.jpg', image)
        return jpeg.tobytes()

    def release(self):
        if self.video is not None:
            self.video.release()
            self.video = None

class CameraStreamerNode(Node):
    def __init__(self):
        super().__init__('camera_streamer_node')

        self.state_sub = self.create_subscription(RoverComms, '/state', self.state_callback, 10)
        self.logs_pub = self.create_publisher(RoverComms, '/logs', 10)

        self.camera_ids_start = []  # List of camera IDs to stream
        self.camera_ids_stop = []   # List of camera IDs to stop streaming
        self.paused_cameras = []    # List of paused cameras
        self.flask_threads = {}     # keep track of threads for each camera

    def state_callback(self, msg):
        try:
            json_data = json.loads(msg.json_data)
            if msg.message_type != RoverComms.PERCEPTION:
                return
            self.get_logger().info('Received perception message')

            if json_data['verb'] == 'start':
                self.get_logger().info('Received start message')
                self.camera_ids_start = json_data['camera_ids']
                for i, camera_id in enumerate(self.camera_ids_start):
                    if camera_id not in self.flask_threads or not self.flask_threads[camera_id]['thread'].is_alive():
                        self.start_flask_server(camera_id, port=5000+i)
                    else:
                        self.resume_camera(camera_id)
                        self.get_logger().info(f'Resumed streaming for camera ID: {camera_id}')
            
            if json_data['verb'] == 'stop':
                self.get_logger().info('Received stop message')
                self.camera_ids_stop = json_data['camera_ids']
                for camera_id in self.camera_ids_stop:
                    if camera_id in self.flask_threads:
                        self.pause_camera(camera_id)
                        self.get_logger().info(f'Stopped streaming for camera ID: {camera_id}')

        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode perception message: ' + json_data)
    
    def pause_camera(self, camera_id):
        if camera_id in self.flask_threads and camera_id not in self.paused_cameras:
            self.flask_threads[camera_id]['lock'].acquire()
            self.paused_cameras.append(camera_id)
            self.get_logger().info(f'Paused Flask server for camera ID: {camera_id}')
            self.publish_log()

    def resume_camera(self, camera_id):
        if camera_id in self.paused_cameras and camera_id in self.flask_threads:
            self.paused_cameras.remove(camera_id)
            self.flask_threads[camera_id]['lock'].release()
            self.get_logger().info(f'Resumed Flask server for camera ID: {camera_id}')
            self.publish_log()
    
    def start_flask_server(self, camera_id, port=5000):
        if camera_id in self.flask_threads and self.flask_threads[camera_id]['thread'].is_alive():
            self.get_logger().info(f'Flask server for camera ID: {camera_id} is already running')
            return
    
        if camera_id not in self.camera_ids_start:
            self.camera_ids_start.append(camera_id)

        stream_lock = Lock()
        thread = Thread(target=self.run_flask, args=(port, stream_lock), daemon=True)
        self.flask_threads[camera_id] = {'thread': thread, 'lock': stream_lock}
        thread.start()
        self.get_logger().info(f'Started Flask server on port: {port}')
        self.publish_log()

    def run_flask(self, port, lock):
        package_share_dir = get_package_share_directory('camera_stream')
        app = Flask(__name__, template_folder=os.path.join(package_share_dir, 'templates'))

        @app.route('/')
        def index():
            return render_template('index.html')

        def gen(camera):
            while True:
                with lock:
                    frame = camera.get_frame()
                    if frame is not None:
                        yield (b'--frame\r\n'
                            b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n\r\n')
                    fps = camera.video.get(cv2.CAP_PROP_FPS)
                    if fps > 0:
                        time.sleep(1 / fps)
                    else:
                        time.sleep(0.1)

        @app.route('/video_feed/<int:camera_id>')
        def video_feed(camera_id):
            # Set desired resolution and frame rate
            return Response(gen(VideoCamera(camera_id)),
                            mimetype='multipart/x-mixed-replace; boundary=frame')

        app.run(host='0.0.0.0', port=port, debug=False)
        
    def publish_log(self):
        log_msg = RoverComms()
        log_msg.message_type = RoverComms.HEALTH
        log_msg.json_data = json.dumps({
            'origin': 'rover_camera_streamer',
            'camera_ids_on': self.camera_ids_start,
            'camera_ids_off': self.camera_ids_stop,
        })
        self.logs_pub.publish(log_msg)

def main(args=None):
    rclpy.init(args=args)
    node = CameraStreamerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
