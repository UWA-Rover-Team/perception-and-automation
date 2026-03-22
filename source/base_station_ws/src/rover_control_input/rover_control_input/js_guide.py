#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from PIL import Image
import os

from ament_index_python.packages import get_package_share_directory

pkg_share = get_package_share_directory('rover_control_input')
image_path = os.path.join(pkg_share, 'resources', 'images', 'js_guide.png')

# Test if it exists
if not os.path.exists(image_path):
    raise FileNotFoundError(f"Image not found at {image_path}")

class JoystickGuide(Node):
    def __init__(self):
        super().__init__('joystick_guide')

        try:
            img = Image.open(image_path)
            img.show()
            self.get_logger().info("Joystick guide displayed")
        except Exception as e:
            self.get_logger().error(f"Failed to open image: {e}")


def main():
    rclpy.init()
    node = JoystickGuide()

    # Keep node alive briefly so OS viewer launches properly
    rclpy.spin_once(node, timeout_sec=2.0)

    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()