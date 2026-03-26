"""
RS485 interface for the vendor custom RS485 V3.x protocol.

Frame format (little-endian payload values):
  [0]  Header:   0xAE (host request) / 0xAC (device reply)
  [1]  Sequence: 0x00-0xFF
  [2]  Address:  0x01-0xFE (0x00 broadcast, 0xFF public)
  [3]  Command:  command byte
  [4]  Length:   payload length (0-248)
  [5..] Payload
  [N-2..N-1] CRC16-MODBUS over bytes [0..N-3], CRC low byte first
"""

from __future__ import annotations

import time
from typing import Any, Optional

import serial


class RS485Interface:
    """Handle RS485 communication for vendor custom protocol."""

    REQUEST_HEADER = 0xAE
    RESPONSE_HEADER = 0xAC

    def __init__(self, port: str = "/dev/ttyACM0", baudrate: int = 115200, timeout: float = 0.0):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial_conn: Optional[serial.Serial] = None
        self._sequence = 0
        self._rx_buffer = bytearray()

    # ===== BASIC SERIAL OPERATIONS =====

    def open_port(self) -> bool:
        try:
            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=self.timeout,
            )
            print(f"✓ RS485 connected to {self.port} @ {self.baudrate}")
            return True
        except serial.SerialException as exc:
            print(f"✗ Failed to open RS485 port: {exc}")
            return False

    def close_port(self) -> None:
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()
            print("✓ RS485 disconnected")

    def is_connected(self) -> bool:
        return self.serial_conn is not None and self.serial_conn.is_open

    def clear_input_buffer(self) -> None:
        if self.is_connected():
            self.serial_conn.reset_input_buffer()
        self._rx_buffer.clear()

    # ===== CRC =====

    @staticmethod
    def crc16_modbus(data: bytes) -> int:
        """CRC16/MODBUS with polynomial 0xA001, init 0xFFFF."""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return crc & 0xFFFF

    # ===== FRAME BUILDING =====

    def _next_sequence(self) -> int:
        value = self._sequence
        self._sequence = (self._sequence + 1) & 0xFF
        return value

    def build_frame(
        self,
        address: int,
        command: int,
        payload: bytes = b"",
        sequence: Optional[int] = None,
        header: int = REQUEST_HEADER,
    ) -> bytes:
        if not (0 <= address <= 0xFF):
            raise ValueError("address must be in 0x00..0xFF")
        if not (0 <= command <= 0xFF):
            raise ValueError("command must be in 0x00..0xFF")
        if len(payload) > 248:
            raise ValueError("payload length must be <= 248 bytes")

        seq = self._next_sequence() if sequence is None else (sequence & 0xFF)

        frame = bytearray([header & 0xFF, seq, address & 0xFF, command & 0xFF, len(payload) & 0xFF])
        frame.extend(payload)

        crc = self.crc16_modbus(bytes(frame))
        frame.append(crc & 0xFF)
        frame.append((crc >> 8) & 0xFF)
        return bytes(frame)

    # ===== SEND / RECEIVE =====

    def send_raw(self, frame: bytes) -> bool:
        if not self.is_connected():
            print("✗ RS485 not connected")
            return False

        try:
            self.serial_conn.write(frame)
            self.serial_conn.flush()
            return True
        except serial.SerialException as exc:
            print(f"✗ RS485 send error: {exc}")
            return False

    def send_command(
        self,
        address: int,
        command: int,
        payload: bytes = b"",
        sequence: Optional[int] = None,
    ) -> Optional[int]:
        frame = self.build_frame(address=address, command=command, payload=payload, sequence=sequence)
        if self.send_raw(frame):
            return frame[1]
        return None

    def receive_frame(
        self,
        timeout: float = 0.2,
        expected_header: Optional[int] = None,
        expected_sequence: Optional[int] = None,
        expected_address: Optional[int] = None,
        expected_command: Optional[int] = None,
    ) -> Optional[dict[str, Any]]:
        """Read a validated frame from serial and apply optional filters."""
        if not self.is_connected():
            return None

        deadline = time.time() + max(timeout, 0.0)

        while True:
            if self.serial_conn.in_waiting > 0:
                self._rx_buffer.extend(self.serial_conn.read(self.serial_conn.in_waiting))

            while len(self._rx_buffer) >= 7:
                header = self._rx_buffer[0]
                if header not in (self.REQUEST_HEADER, self.RESPONSE_HEADER):
                    del self._rx_buffer[0]
                    continue

                data_len = self._rx_buffer[4]
                total_len = 1 + 1 + 1 + 1 + 1 + data_len + 2

                if len(self._rx_buffer) < total_len:
                    break

                frame = bytes(self._rx_buffer[:total_len])
                del self._rx_buffer[:total_len]

                rx_crc = frame[-2] | (frame[-1] << 8)
                calc_crc = self.crc16_modbus(frame[:-2])
                if calc_crc != rx_crc:
                    continue

                parsed = {
                    "header": frame[0],
                    "sequence": frame[1],
                    "address": frame[2],
                    "command": frame[3],
                    "length": frame[4],
                    "payload": frame[5:-2],
                    "raw": frame,
                }

                if expected_header is not None and parsed["header"] != (expected_header & 0xFF):
                    continue
                if expected_sequence is not None and parsed["sequence"] != (expected_sequence & 0xFF):
                    continue
                if expected_address is not None and parsed["address"] != (expected_address & 0xFF):
                    continue
                if expected_command is not None and parsed["command"] != (expected_command & 0xFF):
                    continue

                return parsed

            if timeout <= 0:
                return None
            if time.time() >= deadline:
                return None
            time.sleep(0.002)

    def request(
        self,
        address: int,
        command: int,
        payload: bytes = b"",
        timeout: float = 0.2,
        retries: int = 0,
    ) -> Optional[dict[str, Any]]:
        """Send a command and wait for matching response (same seq/address/command)."""
        for _ in range(max(0, retries) + 1):
            sequence = self.send_command(address=address, command=command, payload=payload)
            if sequence is None:
                return None

            response = self.receive_frame(
                timeout=timeout,
                expected_header=self.RESPONSE_HEADER,
                expected_sequence=sequence,
                expected_address=address,
                expected_command=command,
            )
            if response is not None:
                return response

        return None

    def drain_input(self, timeout: float = 0.0, max_frames: int = 200) -> int:
        """Discard up to max_frames valid frames from RX queue."""
        drained = 0
        while drained < max_frames:
            frame = self.receive_frame(timeout=timeout)
            if frame is None:
                break
            drained += 1
        return drained
