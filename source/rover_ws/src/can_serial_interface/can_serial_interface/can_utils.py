"""
CAN Interface Library
Simple interface for sending/receiving CAN messages via USB-to-CAN adapter
"""

import serial
import time
import struct


class CANInterface:
    """Handle all CAN communication"""
    
    def __init__(self, port="COM6", baudrate=2000000):
        """
        Initialize CAN interface
        
        Args:
            port: Serial port (COM3, COM4, etc. on Windows)
            baudrate: Serial speed (default 115200 - DO NOT CHANGE)
        """
        self.port = port
        self.baudrate = baudrate
        self.serial_conn = None
    
    # ===== BASIC SERIAL OPERATIONS =====
    
    def open_port(self):
        """Open the serial connection to USB-to-CAN adapter"""
        try:
            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=1.0
            )
            print(f"✓ Connected to {self.port}")
            return True
        except serial.SerialException as e:
            print(f"✗ Failed to connect: {e}")
            return False
    
    def close_port(self):
        """Close the serial connection"""
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()
            print("✓ Disconnected")
    
    def is_connected(self):
        """Check if connected"""
        
        return self.serial_conn is not None and self.serial_conn.is_open
    
    # ===== CHECKSUM CALCULATION =====
    
    def calculate_checksum(self, message):
        """
        Calculate checksum for CAN message
        
        Args:
            message: List of bytes (as integers)
            
        Returns:
            Checksum byte (0-255)
        """
        # Sum all bytes from position 2 onwards
        checksum = sum(message[2:])
        # Keep only last 8 bits (0-255)
        return checksum & 0xFF
    
    # ===== MESSAGE BUILDING =====
    
    def build_message(self, can_id, command, data_bytes=None, id_endian="little"):
        """
        Build a CAN message
        
        Args:
            can_id: CAN ID (Standard 11-bit: 0x01-0xFF format)
            command: Command byte (0xAE, 0xC1, etc.)
            data_bytes: List of data bytes (optional, 0-7 bytes)
            id_endian: Byte order for CAN ID ("little" or "big")
            
        Returns:
            Complete message as bytes (ready to send)
        """
        if data_bytes is None:
            data_bytes = []
        
        # Count total data bytes (command + data)
        total_data_length = 1 + len(data_bytes)  # +1 for command byte
        
        # Build type byte (0xC = standard frame)
        type_byte = (0xC << 4) | (total_data_length & 0x0F)
        
        # Build message with little-endian CAN ID and 0x55 end flag (NO checksum)
        message = bytes([0xAA])  # Header
        message += bytes([type_byte])  # Type byte
        if id_endian not in ("little", "big"):
            raise ValueError("id_endian must be 'little' or 'big'")

        message += can_id.to_bytes(2, byteorder=id_endian)  # CAN ID
        message += bytes([command])  # Command byte
        
        # Add any additional data bytes
        if data_bytes:
            message += bytes(data_bytes)
        
        # Add end flag (NOT checksum)
        message += bytes([0x55])
        
        return message
    
    # ===== SENDING MESSAGES =====
    
    def send_raw(self, message_bytes):
        """
        Send raw message bytes
        
        Args:
            message_bytes: Message as bytes
            
        Returns:
            True if sent successfully
        """
        if not self.is_connected():
            print("✗ Not connected to adapter")
            return False
        
        try:
            num_sent = self.serial_conn.write(message_bytes)
            self.serial_conn.flush()  # Ensure data is sent immediately
            return True
        except serial.SerialException as e:
            print(f"✗ Error sending: {e}")
            return False

    # ------------------------------------------------------------------
    # convenience helpers matching user example
    def send_can_frame(self, can_id: int, data: bytes):
        """
        Build and send a CAN frame exactly like the standalone script used by
        the user.  Combines the command byte and any payload into a single
        ``data`` argument and prints the raw frame for debugging.

        Args:
            can_id: 11bit CAN identifier
            data: bytes to transmit (first byte typically a command code,
                  remaining bytes payload)

        Returns:
            Number of bytes written, or ``False`` on failure.
        """
        # build type field: nibble high=0xC (standard frame), low=length
        typ = (0xC << 4) | (len(data) & 0x0F)
        frame = bytes([0xAA]) + bytes([typ])
        frame += can_id.to_bytes(2, byteorder='little')
        frame += data
        frame += bytes([0x55])
        print(f"Sent CAN Frame: {frame.hex().upper()}")
        if not self.is_connected():
            print("✗ Not connected to adapter")
            return False
        try:
            return self.serial_conn.write(frame)
        except serial.SerialException as e:
            print(f"✗ Error sending: {e}")
            return False

    def send_command(self, can_id, command, data_bytes=None, id_endian="little"):
        """
        Convenience wrapper for ``send_can_frame`` that accepts a separate
        command byte and optional payload list.  This is the interface used by
        the ROS nodes; the resulting frame is identical to the one produced by
        ``send_can_frame`` when ``data`` is ``bytes([command]) + payload``.

        Args:
            can_id: CAN device ID
            command: Command byte
            data_bytes: List of data bytes (optional)
            id_endian: Byte order for CAN ID ("little" or "big"); ignored here
        """
        # build a single-byte command + optional data payload
        if data_bytes is None:
            data_bytes = []
        payload = bytes([command]) + bytes(data_bytes)
        return self.send_can_frame(can_id, payload)
    
    # ===== RECEIVING MESSAGES =====
    
    def receive_raw(self, timeout=1.0, expected_motor_id=None, expected_command=None, debug=False):
        """Receive a raw message from adapter.
        
        Filters:
          - expected_motor_id: only return frames matching this CAN ID
          - expected_command: only return frames where command byte matches
        Mismatched or malformed frames are discarded and we keep reading until timeout.
        
        Args:
            timeout: How long to wait (seconds)
            expected_motor_id: (optional) CAN device ID to filter by (e.g., 0x02)
            expected_command: (optional) Command byte to match (e.g., 0xAE)
            debug: (optional) Print discard reasons for troubleshooting
            
        Returns:
            Message bytes if received, None if timeout
        """
        if not self.is_connected():
            print("✗ Not connected to adapter")
            return None
        
        start_time = time.time()
        message = bytearray()
        
        while time.time() - start_time < timeout:
            if self.serial_conn.in_waiting > 0:
                byte = self.serial_conn.read(1)
                message.extend(byte)

                # Seek header 0xAA
                if len(message) == 1 and message[0] != 0xAA:
                    message.clear()
                    continue

                # Once we have header and type, we can compute expected length
                if len(message) >= 3 and message[0] == 0xAA:
                    data_length = message[1] & 0x0F  # command byte + payload bytes
                    expected_length = 1 + 1 + 2 + data_length + 1  # AA + type + ID(2) + data_len + 0x55

                    if len(message) >= expected_length:
                        frame = bytes(message[:expected_length])
                        
                        # Validate end flag
                        if frame[-1] != 0x55:
                            if debug:
                                print("receive_raw: discard frame without end flag 0x55")
                            message.clear()
                            continue
                        
                        # If filtering by device ID, check the CAN ID in the frame
                        if expected_motor_id is not None:
                            try:
                                # CAN ID is at bytes 2-3 (little-endian)
                                can_id = int.from_bytes(frame[2:4], byteorder='little')
                                if can_id != expected_motor_id:
                                    # Mismatch: discard this frame and keep reading
                                    if debug:
                                        print(f"receive_raw: discard CAN ID 0x{can_id:02X} (expect 0x{expected_motor_id:02X})")
                                    message.clear()
                                    continue
                            except Exception:
                                # Parse error: discard and keep reading
                                if debug:
                                    print("receive_raw: discard due to CAN ID parse error")
                                message.clear()
                                continue
                        
                        # If filtering by command, check command byte at index 4
                        if expected_command is not None:
                            try:
                                cmd = frame[4]
                                if cmd != expected_command:
                                    if debug:
                                        print(f"receive_raw: discard command 0x{cmd:02X} (expect 0x{expected_command:02X})")
                                    message.clear()
                                    continue
                            except Exception:
                                if debug:
                                    print("receive_raw: discard due to command parse error")
                                message.clear()
                                continue
                        
                        return frame
            else:
                time.sleep(0.01)  # Small delay to avoid busy-waiting
        
        return None

    def receive_auto(self, timeout=1.0, expected_motor_id=None, expected_command=None, debug=False):
        """Receive a message using either the simple or Waveshare framing."""
        if not self.is_connected():
            print("✗ Not connected to adapter")
            return None

        start_time = time.time()

        while time.time() - start_time < timeout:
            if self.serial_conn.in_waiting > 0:
                first = self.serial_conn.read(1)
                if not first or first[0] != 0xAA:
                    continue

                second = self.serial_conn.read(1)
                if not second:
                    continue

                if second[0] == 0x55:
                    # Waveshare AA 55 framing
                    frame = self._receive_waveshare_after_header(debug=debug)
                    if frame is None:
                        continue

                    can_id = frame["can_id"]
                    if expected_motor_id is not None and can_id != expected_motor_id:
                        if debug:
                            print(f"receive_auto: discard CAN ID 0x{can_id:02X} (expect 0x{expected_motor_id:02X})")
                        continue

                    if expected_command is not None:
                        if not frame["data"] or frame["data"][0] != expected_command:
                            if debug:
                                cmd = frame["data"][0] if frame["data"] else None
                                print(f"receive_auto: discard command {cmd}")
                            continue

                    return ("waveshare", frame)

                # Simple AA + type framing
                type_byte = second[0]
                data_length = type_byte & 0x0F
                remaining_len = 2 + data_length + 1  # ID(2) + data + end flag
                rest = self.serial_conn.read(remaining_len)
                if len(rest) < remaining_len:
                    continue

                frame = bytes([0xAA, type_byte]) + rest
                if frame[-1] != 0x55:
                    if debug:
                        print("receive_auto: discard simple frame without end flag 0x55")
                    continue

                if expected_motor_id is not None:
                    can_id = int.from_bytes(frame[2:4], byteorder='little')
                    if can_id != expected_motor_id:
                        if debug:
                            print(f"receive_auto: discard CAN ID 0x{can_id:02X} (expect 0x{expected_motor_id:02X})")
                        continue

                if expected_command is not None:
                    if frame[4] != expected_command:
                        if debug:
                            print(f"receive_auto: discard command 0x{frame[4]:02X} (expect 0x{expected_command:02X})")
                        continue

                return ("simple", frame)

            time.sleep(0.01)

        return None

    def _receive_waveshare_after_header(self, debug=False):
        """Parse Waveshare frame after AA 55 header is consumed."""
        # Control(3) + ID(4) + DLC(1)
        head = self.serial_conn.read(8)
        if len(head) < 8:
            if debug:
                print("_receive_waveshare_after_header: short header")
            return None

        dlc = head[7]
        data = self.serial_conn.read(dlc)
        if len(data) < dlc:
            if debug:
                print("_receive_waveshare_after_header: short data")
            return None

        checksum = self.serial_conn.read(2)
        if len(checksum) < 2:
            if debug:
                print("_receive_waveshare_after_header: short checksum")
            return None

        can_id = int.from_bytes(head[3:7], byteorder="little")
        raw = bytes([0xAA, 0x55]) + head + data + checksum
        return {"can_id": can_id, "data": data, "raw": raw}