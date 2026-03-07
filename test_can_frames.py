#!/usr/bin/env python3
"""
Test script to verify CAN frame generation without hardware.

Mocks the serial connection and prints the bytes that would be sent
to the Waveshare adapter, so you can verify the framing is correct.

USAGE:
  cd ~/Documents/rover2026/perception-and-automation/source/rover_ws
  colcon build
  source install/setup.bash
  python3 ../../test_can_frames.py
"""

import sys
import os

# Try to import from ROS2 workspace first, fall back to source tree
try:
    from can_serial_interface.can_utils import CANInterface
except ImportError:
    # Add source tree path
    repo_root = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(repo_root, 'source/rover_ws/src/can_serial_interface'))
    from can_serial_interface.can_utils import CANInterface


def mock_serial_interface():
    """Create a mock serial interface that captures output."""
    class MockSerial:
        def __init__(self):
            self.is_open = True
            self.written_data = []
        
        def write(self, data):
            self.written_data.append(data)
            print(f"  → {data.hex().upper()}")
            return len(data)
        
        def flush(self):
            pass
    
    return MockSerial()


def test_standard_frame():
    """Test standard (11-bit) frame."""
    print("\n" + "="*70)
    print("TEST 1: Standard Frame (11-bit ID)")
    print("="*70)
    
    ci = CANInterface(port='/dev/ttyUSB0', baudrate=2_000_000)
    ci.serial_conn = mock_serial_interface()
    
    print("Sending CAN ID 0xFB, command 0xC1, speed data [0x25, 0x00, 0x00, 0x00]")
    print("(This is a motor speed command, 37.5 RPM)")
    ci.send_can_frame(0xFB, bytes([0xC1, 0x25, 0x00, 0x00, 0x00]), extended=False)
    
    print("\nExpected: AA C5 FB 00 C1 25 00 00 00")
    print("  AA = header")
    print("  C5 = type byte (0xC << 4 | 5 bytes of data)")
    print("  FB 00 = CAN ID 0xFB in little-endian (2 bytes)")
    print("  C1 = command (set speed)")
    print("  25 00 00 00 = speed value (little-endian signed int)")


def test_extended_frame():
    """Test extended (29-bit) frame."""
    print("\n" + "="*70)
    print("TEST 2: Extended Frame (29-bit ID)")
    print("="*70)
    
    ci = CANInterface(port='/dev/ttyUSB0', baudrate=2_000_000)
    ci.serial_conn = mock_serial_interface()
    
    print("Sending CAN ID 0x12345678, command 0xC1, speed data [0x01, 0x02, 0x03, 0x04]")
    ci.send_can_frame(0x12345678, bytes([0xC1, 0x01, 0x02, 0x03, 0x04]), extended=True)
    
    print("\nExpected: AA E5 78 56 34 12 C1 01 02 03 04")
    print("  AA = header")
    print("  E5 = type byte (0xC << 4 | 0x20 extended bit | 5 bytes)")
    print("  78 56 34 12 = CAN ID 0x12345678 in little-endian (4 bytes)")
    print("  C1 01 02 03 04 = command + payload")


def test_adapter_config():
    """Test adapter configuration packet."""
    print("\n" + "="*70)
    print("TEST 3: Adapter Configuration (Set CAN Baud Rate)")
    print("="*70)
    
    ci = CANInterface(port='/dev/ttyUSB0', baudrate=2_000_000)
    ci.serial_conn = mock_serial_interface()
    
    print("Configuring adapter for 500 kbps, extended frames, normal mode")
    ci.set_can_baudrate(rate_code=0x03, extended_frame=True, can_mode=0x00)
    
    print("\nExpected: AA 55 12 03 02 00 00 00 00 00 00 00 00 00 00 00 00 00 00 XX")
    print("  AA 55 = Waveshare header for configuration")
    print("  12 = variable protocol type")
    print("  03 = 500 kbps baud rate")
    print("  02 = extended frame type")
    print("  [00 00 00 00] = filter IDs")
    print("  [00 00 00 00] = mask IDs")
    print("  00 = CAN mode (normal)")
    print("  00 = auto-resend")
    print("  [00 00 00 00 00] = spare bytes")
    print("  XX = checksum")


def test_brake_control():
    """Test brake control command."""
    print("\n" + "="*70)
    print("TEST 4: Brake Control Command")
    print("="*70)
    
    ci = CANInterface(port='/dev/ttyUSB0', baudrate=2_000_000)
    ci.serial_conn = mock_serial_interface()
    
    print("Sending brake CLOSE on CAN ID 0x12 (extended frame)")
    ci.send_can_frame(0x12, bytes([0xCE, 0x01]), extended=True)
    
    print("\nExpected: AA E2 12 00 00 00 CE 01")
    print("  AA = header")
    print("  E2 = type byte (0xC << 4 | 0x20 extended | 2 bytes)")
    print("  12 00 00 00 = CAN ID 0x12 in little-endian (4 bytes)")
    print("  CE = brake control command")
    print("  01 = brake CLOSED")


def test_all_motor_ids():
    """Test frames for all rover motors."""
    print("\n" + "="*70)
    print("TEST 5: All Rover Motor IDs (Extended Frames)")
    print("="*70)
    
    ci = CANInterface(port='/dev/ttyUSB0', baudrate=2_000_000)
    ci.serial_conn = mock_serial_interface()
    
    motors = [
        (0xFB, "Front Left"),
        (0xFC, "Front Right"),
        (0xFD, "Back Left"),
        (0xFE, "Back Right"),
    ]
    
    for motor_id, location in motors:
        print(f"\n{location} (ID 0x{motor_id:02X}) - Speed 50 RPM:")
        # 50 RPM * 100 = 5000 = 0x1388 (little-endian: 88 13 00 00)
        speed_bytes = (5000).to_bytes(4, byteorder='little', signed=True)
        ci.send_can_frame(motor_id, bytes([0xC1]) + speed_bytes, extended=True)


if __name__ == '__main__':
    print("\n" + "#"*70)
    print("# CAN Frame Generation Test (No Hardware Required)")
    print("#"*70)
    
    test_standard_frame()
    test_extended_frame()
    test_adapter_config()
    test_brake_control()
    test_all_motor_ids()
    
    print("\n" + "="*70)
    print("All tests completed!")
    print("="*70)
    print("\nThese are the exact bytes that would be sent to /dev/ttyUSB0")
    print("when the ROS nodes run with extended frames enabled.")
    print("Compare with strace output to verify correctness.\n")
