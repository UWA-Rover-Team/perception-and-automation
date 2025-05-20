import rclpy
from rclpy.node import Node
from rclpy.executors import MultiThreadedExecutor
from sensor_msgs.msg import Image
from urt_interfaces.msg import RoverComms
from cv_bridge import CvBridge
from PyQt5.QtWidgets import QApplication, QMainWindow, QPushButton, QGridLayout, QWidget, QLabel, QLineEdit
from PyQt5.QtCore import pyqtSignal, pyqtSlot, Qt, QObject, QTimer
from PyQt5.QtGui import QImage, QPixmap
import cv2, imutils, sys, json
from threading import Thread
from typing import List


class CameraDisplayNode(Node, QObject):
    # Signal is used to call a function in the UI when a frame is emitted
    frame_signal = pyqtSignal(str, QImage) # str = camera_id

    def __init__(self):
        Node.__init__(self, "camera_display_node")
        QObject.__init__(self)
        self._publisher = self.create_publisher(RoverComms, '/camera', 10)
        self.publish_count = 0
        self.max_publish_count = 4
        self.subscribers = {}
        self.br = CvBridge()

        self.get_logger().info("Camera display node started")

    def start_camera(self, camera_ids: List[str]):
        """Function to start the cameras on the rover."""
        if camera_ids and self.publish_count < self.max_publish_count:
            msg = RoverComms()
            msg.message_type = RoverComms.PERCEPTION
            msg.json_data = json.dumps({
                'verb': 'start',
                'camera_ids': camera_ids
            })
            self._publisher.publish(msg)
            self.publish_count += 1
            self.get_logger().info(f'Started cameras with IDs: {", ".join(camera_ids)}')
        self.publish_count = 0

        ## Need to fix this for error checking, make sure the topic is available ?
        for camera_id in camera_ids:
            self.add_camera_subscriber(camera_id)

    def stop_camera(self, camera_ids):
        """Function to stop the cameras on the rover"""
        if camera_ids and self.publish_count < self.max_publish_count:
            msg = RoverComms()
            msg.message_type = RoverComms.PERCEPTION
            msg.json_data = json.dumps({
                'verb': 'stop',
                'camera_ids': camera_ids
            })
            self._publisher.publish(msg)
            self.publish_count += 1
            self.get_logger().info(f'Stopped cameras with IDs: {", ".join(camera_ids)}')
        self.publish_count = 0

        for camera_id in camera_ids:
            self.remove_camera_subscriber(camera_id)

    def listener_callback(self, data, camera_id):
        """Callback function for image data."""
        self.get_logger().info(f"Receiving video frame for camera ID: {camera_id}")
        current_frame = self.br.imgmsg_to_cv2(data)
        qimage = self.cvimage_to_qimage(current_frame)
        # Emit the frame to the signal
        self.frame_signal.emit(camera_id, qimage)

    def cvimage_to_qimage(self, image):
        """Convert openCV image to QImage used for UI labels"""
        image = imutils.resize(image, width = 320)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        image = QImage(image,
                        image.shape[1],
                        image.shape[0],
                        QImage.Format_RGB888)
        return image

    def add_camera_subscriber(self, camera_id):
        """Dynamically create a subscriber for a given camera ID."""
        # This topic should matched what is published from the rover node
        topic = f"/camera_stream/camera_{camera_id}"
        if camera_id not in self.subscribers:
            self.subscribers[camera_id] = self.create_subscription(
                Image,
                topic,
                lambda msg, cid=camera_id: self.listener_callback(msg, cid),
                10
            )
            self.get_logger().info(f"Added subscriber for camera topic: {topic}")

    def remove_camera_subscriber(self, camera_id):
        """Remove a subscriber for a given camera."""
        topic = f"/camera_stream/camera_{camera_id}"
        if camera_id in self.subscribers:
            # Remove the subscription, if there are no subscribers the topic should be removed
            ## Not working?
            self.destroy_subscription(self.subscribers[camera_id])
            del self.subscribers[camera_id]
            self.get_logger().info(f"Removed subscriber for camera topic: {topic}")

        
class MainCameraApp(QMainWindow):
    """Camera app used to display the feed from the cameras and provide basic GUI"""
    def __init__(self, node: CameraDisplayNode):
        super().__init__()
        self.node = node
        self.camera_ids = []
        ## Need to clean up the label dictionaries
        self.labels = {}
        self.indicator_labels = {}
        self.init_ui()
        # When frame is emitted the function will run
        self.node.frame_signal.connect(self.set_image)

    def init_ui(self):
        """Set the layout for the camera app"""
        self.setWindowTitle("Stream Controller")
        self.central_widget = QWidget(self)
        self.layout = QGridLayout(self.central_widget)
        self.setCentralWidget(self.central_widget)

        self.camera_id_input = QLineEdit(self)
        self.camera_id_input.setPlaceholderText("Enter Camera IDs (comma separated)")
        self.layout.addWidget(self.camera_id_input, 0, 0, 1, 2)

        start_button = QPushButton("Start Camera", self)
        start_button.clicked.connect(lambda: self.start_cameras())
        self.layout.addWidget(start_button, 1, 0)
        stop_button = QPushButton("Stop Camera", self)
        stop_button.clicked.connect(lambda: self.stop_cameras())
        self.layout.addWidget(stop_button, 1, 1)

    def start_cameras(self):
        """Start the camera display based on the input"""
        camera_ids = self.camera_id_input.text().split(",")
        camera_ids = [camera_id.strip() for camera_id in camera_ids if camera_id.strip()]
        self.set_camera_labels(camera_ids, False)
        # Send a message to start the cameras to the node
        self.node.start_camera(camera_ids)

    def stop_cameras(self):
        """Stop the camera display based on the input"""
        camera_ids = self.camera_id_input.text().split(",")
        camera_ids = [camera_id.strip() for camera_id in camera_ids if camera_id.strip()]
        self.set_camera_labels(camera_ids, True)
        # Send a message to stop the cameras to the node
        self.node.stop_camera(camera_ids)

    def set_camera_labels(self, camera_ids, remove: bool):
        """Arrange the camera display"""
        current_camera_ids = list(self.labels.keys())
        # Add or remove camera IDs from the labels
        if remove:
            next_camera_ids = [camera_id for camera_id in current_camera_ids if camera_id not in camera_ids]
        else:
            next_camera_ids = sorted(list(set(current_camera_ids + camera_ids)))  # Concatenate the lists properly
        next_camera_ids.sort()

        print(f"Camera IDs to display:{next_camera_ids}")

        # Clear the labels unless they're the same as before
        ## There's probably a more efficient way to do this that doesn't involve removing labels unnecessarily
        if next_camera_ids != current_camera_ids:
            for camera_id in current_camera_ids:
                if camera_id in self.labels:
                    label = self.labels.pop(camera_id)
                    indicator_label = self.indicator_labels.pop(camera_id)
                    self.layout.removeWidget(label)
                    self.layout.removeWidget(indicator_label)
                    label.deleteLater()
                    indicator_label.deleteLater()
            for index, camera_id in enumerate(next_camera_ids):
                row = index // 2
                col = index % 2
                label = QLabel(f"Waiting for Camera {camera_id}...", self)
                label.setAlignment(Qt.AlignCenter)
                label.setMinimumSize(320, 240)
                label.setStyleSheet("background-color: black; color: white; font-weight: bold;") 
                self.layout.addWidget(label,     row + 2, col)
                self.labels[camera_id] = label

                indicator_label = QLabel(f"Camera {camera_id}", self)
                indicator_label.setStyleSheet("background-color: rgba(0, 0, 0, 0.6); color: white; font-weight: bold;")
                indicator_label.setAlignment(Qt.AlignCenter)
                indicator_label.setMinimumSize(120, 20)
                self.layout.addWidget(indicator_label, row + 2, col, Qt.AlignTop | Qt.AlignRight)
                self.indicator_labels[camera_id] = indicator_label

    @pyqtSlot(str, QImage)
    def set_image(self, camera_id, image):
        """Update the QLabel for a specific camera with the latest frame."""
        # Slot is linked the the frame signal
        if camera_id in self.labels:
            label = self.labels[camera_id]
            pixmap = QPixmap.fromImage(image)
            pixmap = pixmap.scaled(label.size(), Qt.KeepAspectRatio)
            label.setPixmap(pixmap)

def main(args=None):
    """Main function to initialize the ROS2 node"""
    # Initialise node
    rclpy.init(args=args)
    camera_display_node = CameraDisplayNode()
    executor = MultiThreadedExecutor()
    executor.add_node(camera_display_node)
    # Execute the node spin on a separate thread to UI
    thread = Thread(target=executor.spin)
    thread.start()
    camera_display_node.get_logger().info("Spinned ROS2 Node . . .")
    # Start the UI
    app = QApplication(sys.argv)
    main_window = MainCameraApp(camera_display_node)
    main_window.show()
    # Exiting:
    try:
        sys.exit(app.exec())
    finally:
        camera_display_node.destroy_node()
        executor.shutdown()

if __name__ == '__main__':
    main()

