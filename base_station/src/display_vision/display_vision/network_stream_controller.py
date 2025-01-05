import rclpy
from rclpy.node import Node
from urt_interfaces.msg import RoverComms
from PyQt5 import QtWidgets
import sys
import json


class StreamControllerNode(Node):
    def __init__(self):
        super().__init__('stream_controller')
        self.publisher_ = self.create_publisher(RoverComms, '/assessments', 10)
        self.publish_count = 0
        self.max_publish_count = 3
        self.init_ui()

    def init_ui(self):
        app = QtWidgets.QApplication(sys.argv)
        window = QtWidgets.QWidget()
        window.setWindowTitle('Stream Controller')
        layout = QtWidgets.QVBoxLayout()

        self.camera_id_input = QtWidgets.QLineEdit()
        self.camera_id_input.setPlaceholderText('Enter Camera IDs (comma separated)')
        layout.addWidget(self.camera_id_input)

        start_button = QtWidgets.QPushButton('Start Camera')
        start_button.clicked.connect(self.start_camera)
        layout.addWidget(start_button)

        stop_button = QtWidgets.QPushButton('Stop Camera')
        stop_button.clicked.connect(self.stop_camera)
        layout.addWidget(stop_button)

        window.setLayout(layout)
        window.show()
        sys.exit(app.exec_())

    def start_camera(self):
        camera_ids = self.camera_id_input.text().split(',')
        camera_ids = [camera_id.strip() for camera_id in camera_ids if camera_id.strip()]
        if camera_ids and self.publish_count < self.max_publish_count:
            msg = RoverComms()
            msg.message_type = RoverComms.PERCEPTION
            msg.json_data = json.dumps({
                'verb': 'start',
                'camera_ids': camera_ids
            })
            self.publisher_.publish(msg)
            self.publish_count += 1
            self.get_logger().info(f'Started cameras with IDs: {", ".join(camera_ids)}')
        self.reset_publish_count()

    def stop_camera(self):
        camera_ids = self.camera_id_input.text().split(',')
        camera_ids = [camera_id.strip() for camera_id in camera_ids if camera_id.strip()]
        if camera_ids and self.publish_count < self.max_publish_count:
            msg = RoverComms()
            msg.message_type = RoverComms.PERCEPTION
            msg.json_data = json.dumps({
                'verb': 'stop',
                'camera_ids': camera_ids
            })
            self.publisher_.publish(msg)
            self.publish_count += 1
            self.get_logger().info(f'Stopped cameras with IDs: {", ".join(camera_ids)}')
        self.reset_publish_count()

    def reset_publish_count(self):
        self.publish_count = 0

def main(args=None):
    rclpy.init(args=args)
    stream_controller_node = StreamControllerNode()
    rclpy.spin(stream_controller_node)
    stream_controller_node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()