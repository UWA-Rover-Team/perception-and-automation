"""ROS2 rover node for science control.

Subscribes to `science_cmd` (rover_utils_interfaces/ScienceCmd) and sends commands to Orange Pi API.
"""

import os
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import ScienceCmd


ORANGE_PI_API = os.environ.get('ORANGE_PI_API', 'http://192.168.1.108:8000')


class ScienceControlOutNode(Node):
    def __init__(self):
        super().__init__('science_control_out')

        self.sub = self.create_subscription(ScienceCmd, 'science_cmd', self.on_cmd, 10)
        self.comms_lost_sub = self.create_subscription(Bool, 'comms_lost_signal', self.comms_lost_callback, 10)

        self.comms_lost = False

    def comms_lost_callback(self, msg: Bool):
        self.comms_lost = msg.data
        if self.comms_lost:
            self.get_logger().error('COMMS LOST - stopping science operations')
            # Send stop commands
            self._send_gcode('M84')  # Disable motors or something
        else:
            self.get_logger().info('Comms restored - science resuming')

    def on_cmd(self, msg: ScienceCmd):
        if self.comms_lost:
            return

        # Drill control - assume PWM for drill motor
        if msg.drill_direction != 0:
            duty = 0.5 if msg.drill_direction > 0 else -0.5  # Example duty cycle
            self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': 24, 'duty': duty, 'frequency': 50})
        else:
            self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': 24, 'duty': 0, 'frequency': 50})

        # Servo position - assume PWM for servo
        positions = [0.1, 0.5, 0.9]  # top, mid, bot
        duty = positions[msg.servo_position]
        self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': 25, 'duty': duty, 'frequency': 50})

        # Heater on/off - assume PWM
        duty = 1.0 if msg.heater_on else 0.0
        self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': 26, 'duty': duty, 'frequency': 50})

        # Z-axis - G-code
        z_pos = msg.z_axis_position * 100  # Assume 0-100 mm
        self._send_gcode(f'G0 Z{z_pos}')

    def _send_gcode(self, script: str):
        import requests
        url = f"{ORANGE_PI_API}/gcode/send"
        try:
            r = requests.post(url, json={'script': script}, timeout=5)
            self.get_logger().info(f'gcode sent status={r.status_code}')
        except Exception as e:
            self.get_logger().error(f'gcode send error: {e}')

    def _send_pwm(self, payload: dict):
        import requests
        url = f"{ORANGE_PI_API}/pwm/set"
        try:
            r = requests.post(url, json=payload, timeout=5)
            self.get_logger().info(f'pwm set status={r.status_code}')
        except Exception as e:
            self.get_logger().error(f'pwm set error: {e}')


def main(args=None):
    rclpy.init(args=args)
    node = ScienceControlOutNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
