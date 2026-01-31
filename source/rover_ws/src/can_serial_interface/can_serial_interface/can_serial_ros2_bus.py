# can_interface.py
"""
CAN transport (competition-stable version)
- ONE background RX thread (prevents frame loss)
- ALL TX is single-lane via a TX mutex (prevents concurrent write issues)
- NO watchdog thread sending packets (you do heartbeats from your main loop if you want)
- Robust stream parser (AA ... 55), handles back-to-back frames
- Backwards-compatible receive_raw(timeout, expected_motor_id, expected_command)

Default baudrate lowered to 1,000,000 for USB-serial stability.
"""

import time
import threading
from dataclasses import dataclass
from typing import Optional, Dict, Tuple, List
from collections import deque

import serial


class CANError(Exception):
    pass


class CANNotConnected(CANError):
    pass


class CANSerialError(CANError):
    pass


class CANTimeout(CANError):
    pass


@dataclass
class CANFrame:
    can_id: int
    cmd: int
    payload: bytes
    raw: bytes
    ts: float


class CANInterface:
    HEADER = 0xAA
    END = 0x55

    def __init__(self, port="COM6", baudrate=2_000_000, read_chunk=2048):
        self.port = port
        self.baudrate = int(baudrate)
        self.read_chunk = int(read_chunk)

        self.serial_conn: Optional[serial.Serial] = None

        # RX thread only
        self._stop = threading.Event()
        self._rx_thread: Optional[threading.Thread] = None

        # TX must be single-lane
        self._tx_lock = threading.Lock()

        # Parser buffer + frame storage
        self._rxbuf = bytearray()
        self._frames = deque(maxlen=2000)  # for receive_raw scans
        self._latest: Dict[Tuple[int, int], CANFrame] = {}  # for confirmations

        self._lock = threading.Lock()
        self._cv = threading.Condition(self._lock)

        self.debug_rx = False
        self.debug_tx = False

        self.stats = {
            "bytes_rx": 0,
            "frames_ok": 0,
            "frames_bad": 0,
            "tx_errors": 0,
            "rx_errors": 0,
            "timeouts": 0,
            "reopens": 0,
        }

    # ---------------- connection ----------------

    def open_port(self) -> bool:
        try:
            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=0.0,          # non-blocking reads
                write_timeout=0.2,    # fail fast on bad USB state
            )
        except serial.SerialException as e:
            self.serial_conn = None
            print(f"✗ Failed to open {self.port}: {e}")
            return False

        self._stop.clear()
        self._rx_thread = threading.Thread(target=self._rx_loop, daemon=True)
        self._rx_thread.start()
        print(f"✓ Connected {self.port} @ {self.baudrate}")
        return True

    def close_port(self):
        self._stop.set()
        if self._rx_thread and self._rx_thread.is_alive():
            self._rx_thread.join(timeout=0.5)

        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.close()
            except Exception:
                pass

        self.serial_conn = None
        self._rx_thread = None
        self._rxbuf.clear()
        with self._lock:
            self._frames.clear()
            self._latest.clear()
        print("✓ Disconnected")

    def is_connected(self) -> bool:
        return self.serial_conn is not None and self.serial_conn.is_open

    def _require_connected(self):
        if not self.is_connected():
            raise CANNotConnected("CAN adapter not connected")

    def _reopen(self):
        """Fast recovery for USB-serial hiccups."""
        self.stats["reopens"] += 1
        try:
            if self.serial_conn:
                try:
                    self.serial_conn.reset_output_buffer()
                except Exception:
                    pass
                try:
                    self.serial_conn.reset_input_buffer()
                except Exception:
                    pass
                try:
                    self.serial_conn.close()
                except Exception:
                    pass
        finally:
            self.serial_conn = None
            time.sleep(0.05)
            self.open_port()

    # ---------------- framing ----------------

    def build_message(self, can_id: int, command: int, data_bytes: Optional[List[int]] = None) -> bytes:
        if data_bytes is None:
            data_bytes = []

        data_len = 1 + len(data_bytes)  # cmd + payload
        if not (1 <= data_len <= 15):
            raise ValueError("Payload too long for adapter (max 14 bytes)")

        type_byte = (0xC << 4) | (data_len & 0x0F)

        msg = bytearray()
        msg.append(self.HEADER)
        msg.append(type_byte)
        msg.extend(int(can_id).to_bytes(2, "little", signed=False))
        msg.append(int(command) & 0xFF)
        if data_bytes:
            msg.extend(bytes((int(b) & 0xFF) for b in data_bytes))
        msg.append(self.END)
        return bytes(msg)

    # ---------------- TX ----------------

    def send_raw(self, message_bytes: bytes) -> bool:
        self._require_connected()
        with self._tx_lock:
            try:
                if self.debug_tx:
                    print(f"tx(raw): {message_bytes.hex()}")
                self.serial_conn.write(message_bytes)
                self.serial_conn.flush()
                return True
            except serial.SerialTimeoutException as e:
                self.stats["tx_errors"] += 1
                # Attempt recovery; command is not guaranteed sent
                self._reopen()
                raise CANSerialError(f"Serial write timeout (reopened): {e}") from e
            except serial.SerialException as e:
                self.stats["tx_errors"] += 1
                self._reopen()
                raise CANSerialError(f"Serial write failed (reopened): {e}") from e

    def send_command(self, can_id: int, command: int, data_bytes: Optional[List[int]] = None, confirm: bool = False,
                     timeout: float = 0.25) -> bool:
        """
        Best-effort send by default (confirm=False).
        Use confirm=True for important commands.
        """
        msg = self.build_message(can_id, command, data_bytes)
        t0 = time.time()
        self.send_raw(msg)

        if not confirm:
            return True

        try:
            self.wait_for_frame(can_id, command, after_ts=t0, timeout=timeout)
            return True
        except CANTimeout:
            self.stats["timeouts"] += 1
            return False

    def send_with_confirm(self, dev_addr: int, cmd: int, data_bytes: Optional[List[int]] = None,
                          timeout: float = 0.25, retries: int = 1, use_direction_id: bool = True) -> bool:
        """
        Strong confirm:
        - If use_direction_id: TX=(0x100|dev), RX=dev
        - Else: TX=dev, RX=dev
        """
        self._require_connected()
        tx_id = (0x100 | dev_addr) if use_direction_id else dev_addr
        rx_id = dev_addr

        for _ in range(retries + 1):
            t0 = time.time()
            self.send_command(tx_id, cmd, data_bytes, confirm=False)
            try:
                self.wait_for_frame(rx_id, cmd, after_ts=t0, timeout=timeout)
                return True
            except CANTimeout:
                time.sleep(0.01)

        self.stats["timeouts"] += 1
        return False

    # ---------------- RX thread + parser ----------------

    def _rx_loop(self):
        while not self._stop.is_set():
            if not self.is_connected():
                time.sleep(0.01)
                continue

            try:
                n = self.serial_conn.in_waiting
            except Exception:
                n = 0

            if n > 0:
                try:
                    chunk = self.serial_conn.read(min(n, self.read_chunk)) or b""
                except serial.SerialException:
                    self.stats["rx_errors"] += 1
                    chunk = b""

                if chunk:
                    self._rxbuf.extend(chunk)
                    self.stats["bytes_rx"] += len(chunk)

            while True:
                fr = self._try_parse_one()
                if fr is None:
                    break

                with self._cv:
                    self._frames.append(fr)
                    self._latest[(fr.can_id, fr.cmd)] = fr
                    self._cv.notify_all()

                if self.debug_rx:
                    print(f"rx: id=0x{fr.can_id:03X} cmd=0x{fr.cmd:02X} payload={fr.payload.hex()}")

            time.sleep(0.001)

    def _try_parse_one(self) -> Optional[CANFrame]:
        MIN_LEN = 6  # AA + type + id2 + cmd + END

        # resync to header
        while len(self._rxbuf) >= 1 and self._rxbuf[0] != self.HEADER:
            idx = self._rxbuf.find(bytes([self.HEADER]))
            if idx == -1:
                self._rxbuf.clear()
                return None
            del self._rxbuf[:idx]

        if len(self._rxbuf) < MIN_LEN:
            return None

        type_byte = self._rxbuf[1]
        data_len = type_byte & 0x0F
        if data_len < 1:
            self.stats["frames_bad"] += 1
            del self._rxbuf[0:1]
            return None

        frame_len = 1 + 1 + 2 + data_len + 1
        if len(self._rxbuf) < frame_len:
            return None

        raw = bytes(self._rxbuf[:frame_len])
        if raw[-1] != self.END:
            self.stats["frames_bad"] += 1
            del self._rxbuf[0:1]
            return None

        can_id = int.from_bytes(raw[2:4], "little", signed=False)
        cmd = raw[4]
        payload = raw[5:-1] if data_len > 1 else b""

        del self._rxbuf[:frame_len]
        self.stats["frames_ok"] += 1
        return CANFrame(can_id=can_id, cmd=cmd, payload=payload, raw=raw, ts=time.time())

    # ---------------- receive helpers ----------------

    def receive_raw(self, timeout: float = 1.0, expected_motor_id: Optional[int] = None,
                    expected_command: Optional[int] = None, debug: bool = False) -> Optional[bytes]:
        """
        Backwards-compatible receive with filtering.
        """
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._lock:
                if self._frames:
                    # scan for first match
                    for i, fr in enumerate(self._frames):
                        if expected_motor_id is not None and fr.can_id != expected_motor_id:
                            continue
                        if expected_command is not None and fr.cmd != expected_command:
                            continue

                        # remove that frame
                        self._frames.rotate(-i)
                        hit = self._frames.popleft()
                        self._frames.rotate(i)
                        return hit.raw

            time.sleep(0.002)

        if debug:
            print("receive_raw: timeout")
        return None

    def wait_for_frame(self, can_id: int, cmd: int, after_ts: float, timeout: float) -> CANFrame:
        """
        Wait for a frame with matching (can_id, cmd) that arrived after after_ts.
        """
        deadline = time.time() + timeout
        with self._cv:
            while True:
                fr = self._latest.get((can_id, cmd))
                if fr is not None and fr.ts > after_ts:
                    return fr
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise CANTimeout(f"Timeout waiting for id=0x{can_id:03X} cmd=0x{cmd:02X}")
                self._cv.wait(timeout=min(0.01, remaining))