import serial
import time


class CANInterface:

    def __init__(self, port="/dev/ttyUSB0", baudrate=2000000):

        self.port = port
        self.baudrate = baudrate
        self.serial_conn = None


    def open_port(self):

        try:

            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=1.0
            )

            time.sleep(1)

            return True

        except serial.SerialException as e:

            print(f"CAN serial open failed: {e}")

            return False


    def close_port(self):

        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()


    def is_connected(self):

        return self.serial_conn and self.serial_conn.is_open


    def set_can_baudrate(self, rate_code=0x01):
        """
        EXACT config packet used in working send.py
        """

        cmd = [
            0xaa,
            0x55,
            0x12,
            rate_code,
            0x01,
            0,0,0,0,
            0,0,0,0,
            0,
            0,
            0,0,0,0,0
        ]

        checksum = sum(cmd[2:]) & 0xff
        cmd.append(checksum)

        self.serial_conn.write(bytes(cmd))
        self.serial_conn.flush()

        time.sleep(1)


    def send_can_frame(self, can_id: int, data: bytes, extended=True):

        if not self.is_connected():
            return False

        dlc = len(data)

        typ = 0xC0 | dlc

        if extended:
            typ |= 0x20

        frame = bytearray()

        frame.append(0xAA)
        frame.append(typ)

        # IMPORTANT: Waveshare demo uses 2 byte CAN ID
        frame.append(can_id & 0xFF)
        frame.append((can_id >> 8) & 0xFF)
        # frame.extend(can_id.to_bytes(4, byteorder='little'))

        frame.extend(data)

        # demo script always ends packet with 0x55
        frame.append(0x55)

        print("TX:", " ".join(f"{b:02X}" for b in frame))

        try:

            self.serial_conn.write(frame)
            self.serial_conn.flush()

            return len(frame)

        except serial.SerialException:

            return False