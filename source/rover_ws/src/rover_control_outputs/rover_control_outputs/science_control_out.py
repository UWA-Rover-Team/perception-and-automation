"""ROS2 rover node for science control.

Subscribes to `science_cmd` (rover_utils_interfaces/ScienceCmd) and sends commands to Orange Pi API.
"""

import os
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from rover_utils_interfaces.msg import ScienceCmd
import requests

ORANGE_PI_API = os.environ.get('ORANGE_PI_API', 'http://192.168.1.108:8000')

"""
G = Group {(A=0), (B=1), (C=2), (D=3), (E = 4), (F = 5), (G = 6), (H=7), (I = 8)}
X = Number
pin = (G * 32) + X 
"""
PC6 = (2 * 32) + 6
PC8 = (2 * 32) + 8
PC15 = (2 * 32) + 15

# https://docs.mainsail.xyz/mainsailos/supported-sbcs/orange-pi-zero-3/

class ScienceControlOutNode(Node):
    def __init__(self):
        super().__init__('science_control_out')

        self.sub = self.create_subscription(ScienceCmd, 'science_cmd', self.on_cmd, 10)
        self.comms_lost_sub = self.create_subscription(Bool, 'comms_lost_signal', self.comms_lost_callback, 10)

        self.comms_lost = False
        self.z_homed = False  # Track if Z-axis has been homed

    def comms_lost_callback(self, msg: Bool):
        self.comms_lost = msg.data

        if self.comms_lost:
            self.get_logger().error('COMMS LOST - stopping science operations')
            # Stop drill motor
            self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': PC15, 'duty': 0, 'frequency': 50})
            # Turn off heater
            self._send_gcode('M140 S0')
            # Stop servos (set to neutral or off)
            self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': PC6, 'duty': 0, 'frequency': 50})
            self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': PC8, 'duty': 0, 'frequency': 50})

        else:
            self.get_logger().info('Comms restored - science resuming')

    def on_cmd(self, msg: ScienceCmd):
        if self.comms_lost:
            return

        # Drill control - PWM for drill motor
        if msg.drill_direction != 0:
            duty = 0.5 if msg.drill_direction > 0 else -0.5  # Example duty cycle
            self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': PC15, 'duty': duty, 'frequency': 50})
        else:
            self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': PC15, 'duty': 0, 'frequency': 50})

        # Servo position - PWM for two mirrored servos (0 to 2 range)
        servo1_duty = [0.0, 1.0, 2.0][msg.servo_position]  # Top:0, Mid:1, Bot:2
        servo2_duty = [2.0, 1.0, 0.0][msg.servo_position]  # Mirrored: Top:2, Mid:1, Bot:0

        self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': PC6, 'duty': servo1_duty, 'frequency': 50})
        self._send_pwm({'chip_name': 'gpiochip0', 'line_offset': PC8, 'duty': servo2_duty, 'frequency': 50})  # Assuming pin PC8 for second servo

        # Heater on/off - G-code for Klipper heat bed
        if msg.heater_on:
            self._send_gcode('M140 S150')  # Set bed temperature to 150°C
        else:
            self._send_gcode('M140 S0')    # Turn off bed heater

        # Z-axis - Home first if not homed, then move (0 to 230 mm)
        z_pos = msg.z_axis_position * 230

        if not self.z_homed:
            self._send_gcode('G28 Z')  # Home Z-axis
            self.z_homed = True

        self._send_gcode(f'G0 Z{z_pos}')

    def _send_gcode(self, script: str):
        url = f"{ORANGE_PI_API}/gcode/send"

        try:
            r = requests.post(url, json={'script': script}, timeout=5)
            self.get_logger().info(f'gcode sent status={r.status_code}')

        except Exception as e:
            self.get_logger().error(f'gcode send error: {e}')

    def _send_pwm(self, payload: dict):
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
