import cv2
import rclpy
from rclpy.node import Node
from flask import Flask, render_template, Response
from threading import Thread
from urt_interfaces.msg import RoverComms
import json
import time
import os
from ament_index_python.packages import get_package_share_directory


package_share_dir = get_package_share_directory('camera_stream')
app = Flask(__name__, template_folder=os.path.join(package_share_dir, 'templates'))

class VideoCamera:
    def __init__(self, camera_id, width=640, height=480, fps=15):
        self.video = cv2.VideoCapture(camera_id)
        self.video.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.video.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.video.set(cv2.CAP_PROP_FPS, fps)

    def __del__(self):
        self.video.release()

    def get_frame(self):
        success, image = self.video.read()
        if not success:
            return None
        ret, jpeg = cv2.imencode('.jpg', image)
        return jpeg.tobytes()

@app.route('/')
def index():
    return render_template('index.html')

def gen(camera):
    while True:
        frame = camera.get_frame()
        if frame is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n\r\n')
        time.sleep(1 / camera.video.get(cv2.CAP_PROP_FPS))

@app.route('/video_feed/<int:camera_id>')
def video_feed(camera_id):
     # Set desired resolution and frame rate
    width = 320
    height = 240
    fps = 30
    return Response(gen(VideoCamera(camera_id, width, height, fps)),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

class CameraStreamerNode(Node):
    def __init__(self):
        super().__init__('camera_streamer_node')

        # Topics
        self.state_sub = self.create_subscription(RoverComms, '/state', self.state_callback, 10)
        self.logs_pub = self.create_publisher(RoverComms, '/logs', 10)

        self.camera_ids_start = []  # List of camera IDs to stream
        self.camera_ids_stop = []   # List of camera IDs to stop streaming
        self.flask_threads = {}     # keep track of threads for each camera

        self.available_camera_ids = self.detect_available_cameras()

        for i, camera_id in enumerate(self.available_camera_ids):
            self.start_flask_server(camera_id, port=5000+i)

    def detect_available_cameras(self, max_cameras=10):
        available_cameras = []
        for camera_id in range(max_cameras):
            cap = cv2.VideoCapture(camera_id)
            if cap.isOpened():
                available_cameras.append(camera_id)
                cap.release()
        return available_cameras

    def state_callback(self, msg):
        if msg.message_type != RoverComms.PERCEPTION:
            return
        self.get_logger().info('Received perception message')

        if msg.json_data['verb'] == 'start':
            self.camera_ids_start = msg.json_data['camera_ids']
            for i, camera_id in enumerate(self.camera_ids_start):
                if camera_id not in self.flask_threads or not self.flask_threads[camera_id].is_alive():
                    self.start_flask_server(camera_id, port=5000+i)
        
        if msg.json_data['verb'] == 'stop':
            self.camera_ids_stop = msg.json_data['camera_ids']
            for camera_id in self.camera_ids_stop:
                self.stop_camera_stream(camera_id)
    
    def stop_camera_stream(self, camera_id):
        if camera_id in self.camera_ids_start:
            self.camera_ids_start.remove(camera_id)
            self.get_logger().info(f'Stopped streaming for camera ID: {camera_id}')
            
            # Stop the specific Flask server thread for the camera
            if camera_id in self.flask_threads and self.flask_threads[camera_id].is_alive():
                self.flask_threads[camera_id].join()
                del self.flask_threads[camera_id]
                self.get_logger().info(f'Stopped Flask server for camera ID: {camera_id}')
                self.publish_log()

    def start_flask_server(self, camera_id, port=5000):
        # Start Flask app in a separate thread for each camera
        if camera_id in self.flask_threads and self.flask_threads[camera_id].is_alive():
            return

        if camera_id not in self.available_camera_ids:
            self.available_camera_ids.append(camera_id)

        thread = Thread(target=self.run_flask, args=(port,), daemon=True)
        self.flask_threads[camera_id] = thread
        thread.start()
        self.publish_log()

    def run_flask(self, port):
        app.run(host='0.0.0.0', port=port, debug=False)
        self.get_logger().info(f'Started Flask server on port: {port}')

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
