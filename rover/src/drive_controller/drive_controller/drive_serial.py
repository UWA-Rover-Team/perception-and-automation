
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import serial
import time
from threading import Thread
import numpy as np  # Ensures uint8_t handling



# Serial port for ESP32 (Modify as needed)
SERIAL_PORT = "/dev/ttyACM0"  # Check with `ls /dev/ttyUSB*`
BAUD_RATE = 115200  # Match ESP32 baud rate

# Try to open Serial connection

ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
time.sleep(2)  # Wait for connection to stabilize

#for Talon SRX motor driver - 77 is idle, 31-50 is max reverse, 104-122 is max forward, Anything outside this range is off
# Global variables
motorMax = 104
motorMin = 50
num1 = np.uint8(77)  # Enforce uint8_t (C-style)
num2 = np.uint8(77)
running = True

class DriveControlReaderNode(Node):
    def __init__(self):
        super().__init__('drive_control_reader_node')
        self.subscription = self.create_subscription(
            String,
            '/drive_serial',
            self.process_drive_serial,
            10)
        self.get_logger().info("DriveControlReaderNode started")

    def process_drive_serial(self, msg):
        global num1, num2
        try:
            data = msg.data.strip()
            values = data.split(',')
            if len(values) == 2:
                num1 = np.uint8(max(min(int(values[0]), motorMax), motorMin))
                num2 = np.uint8(max(min(int(values[1]), motorMax), motorMin))
                self.get_logger().info(f"Received -> num1: {num1}, num2: {num2}")
        except ValueError:
            self.get_logger().warn(f"Invalid data received: {msg.data}")
        


def send_serial_data():
    """ Continuously send numbers over Serial """
    global num1, num2, running
    while running:
        if ser:
            formatted_data = f"{num1},{num2}\n"  # Format: int,int\n
            ser.write(formatted_data.encode('utf-8'))  # Send as bytes
            print(f"Sent: {formatted_data.strip()}")
        time.sleep(0.2)  # Send every 200ms

def read_serial_data():
    """ Continuously read responses from ESP32 """
    while running:
        if ser and ser.in_waiting > 0:  # Check if data is available
            response = ser.readline().decode('utf-8').strip()
            print(f"ESP32 Response: {response}")
        time.sleep(0.1)  # Avoid high CPU usage

# def adjust_values():
#     """ Continuously adjust values while keys are held down """
#     global num1, num2

#     while running:
#         if keyboard.is_pressed("up"):
#             num1 = np.uint8(min(num1 + 1, motorMax))  # Increase num1 (max 255)
#         if keyboard.is_pressed("down"):
#             num1 = np.uint8(max(num1 - 1, motorMin))  # Decrease num1 (min 0)
#         if keyboard.is_pressed("right"):
#             num2 = np.uint8(min(num2 + 1, motorMax))  # Increase num2 (max 255)
#         if keyboard.is_pressed("left"):
#             num2 = np.uint8(max(num2 - 1, motorMin))  # Decrease num2 (min 0)
#         if keyboard.is_pressed("space"):
#             #space to kill motors
#             num1 = np.uint8(77)
#             num2 = np.uint8(77)

#         print(f"Updated Values -> num1: {num1}, num2: {num2}", end="\r", flush=True)  # Overwrites same line
#         time.sleep(0.05)  # Adjusts speed of change when held

# Start Serial communication threads
Thread(target=send_serial_data, daemon=True).start()
Thread(target=read_serial_data, daemon=True).start()
# Thread(target=adjust_values, daemon=True).start()

# Listen for key events
# keyboard.on_press(handle_key_event)

# print("Use Arrow Keys to Adjust Values (Up/Down = num1, Left/Right = num2). Press Ctrl+C to exit.")

# try:
#     while True:
          
# except KeyboardInterrupt:
#     print("\nExiting program...")
#     running = False
#     if ser:
#         ser.close()


def main(args=None):
    rclpy.init(args=args)
    node = DriveControlReaderNode()
    serial_thread = Thread(target=send_serial_data, daemon=True)
    serial_thread.start()
    global running
    try:
        rclpy.spin(node)
        while True:
            time.sleep(0.1) # Keep the script running
    except KeyboardInterrupt:
        print("Shutting down...")
        running = False
        if ser:
            ser.close()
    finally:
        running = False
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()