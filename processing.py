import serial
import time
import keyboard

# Configuration
serial_port = "COM10"  # Replace with the correct port for your Arduino
baud_rate = 9600

# Key bindings
key_bindings = {
    "pin_0_up": "w",     # Increase pin 0
    "pin_0_down": "s",   # Decrease pin 0
    "pin_1_up": "e",     # Increase pin 1
    "pin_1_down": "d",   # Decrease pin 1
    "pin_2_up": "r",     # Increase pin 2
    "pin_2_down": "f",   # Decrease pin 2
    "reset_all": "z",    # Reset all pins to 50%
    "servo_left": "a",   # Move servo left
    "servo_right": "g",  # Move servo right
    "kettle_toggle": "t" # Toggle kettle relay
}

# Parameters
percent = [50, 50, 50]  # Initial percentage for each pin
servo_angle = 90        # Initial angle for the servo
kettle_state = False    # Initial state of the kettle (off)
step = 2                # Increment/Decrement step size for pins
servo_step = 2          # Increment/Decrement step size for the servo

# Instructions
instructions = """
Keyboard Controls:
  Use the following keys to control the pins:
    Pin 0: Increase ({pin_0_up}), Decrease ({pin_0_down})
    Pin 1: Increase ({pin_1_up}), Decrease ({pin_1_down})
    Pin 2: Increase ({pin_2_up}), Decrease ({pin_2_down})
  Press '{reset_all}' to reset all pins to 50%.
  Servo Controls:
    Move Left ({servo_left}), Move Right ({servo_right})
  Kettle Control:
    Toggle Kettle Relay ({kettle_toggle})
  Press 'q' to quit.
""".format(**key_bindings)



def send_command(ser, command):
    ser.write(command.encode('utf-8'))
    time.sleep(0.1)  # Allow time for Arduino to process
    while ser.in_waiting > 0:
        response = ser.readline().decode('utf-8').strip()
        print(response)

def reset_all_pins(ser):
    global percent
    for i in range(len(percent)):
        percent[i] = 50
        send_command(ser, f"{i}:{percent[i]}\n")

def toggle_kettle(ser):
    global kettle_state
    kettle_state = not kettle_state
    command = "relay:toggle\n"
    send_command(ser, command)

def main():
    global servo_angle

    try:
        # Open serial connection
        with serial.Serial(serial_port, baud_rate, timeout=1) as ser:
            print("Connected to Arduino.")
            time.sleep(2)  # Allow time for Arduino to reset

            print(instructions)

            while True:
                if keyboard.is_pressed('q'):
                    print("Exiting...")
                    break

                if keyboard.is_pressed(key_bindings["reset_all"]):
                    reset_all_pins(ser)
                    time.sleep(0.5)  # Prevent rapid reset commands

                if keyboard.is_pressed(key_bindings["kettle_toggle"]):
                    toggle_kettle(ser)
                    time.sleep(0.5)  # Prevent rapid toggle commands

                for i in range(len(percent)):
                    up_key = key_bindings[f"pin_{i}_up"]
                    down_key = key_bindings[f"pin_{i}_down"]

                    if keyboard.is_pressed(up_key):
                        if percent[i] < 100:
                            percent[i] += step
                            send_command(ser, f"{i}:{percent[i]}\n")
                            time.sleep(0.2)  # Prevent rapid changes

                    if keyboard.is_pressed(down_key):
                        if percent[i] > -100:
                            percent[i] -= step
                            send_command(ser, f"{i}:{percent[i]}\n")
                            time.sleep(0.2)  # Prevent rapid changes

                if keyboard.is_pressed(key_bindings["servo_left"]):
                    if servo_angle > 0:
                        servo_angle -= servo_step
                        send_command(ser, f"servo:{servo_angle}\n")
                        time.sleep(0.2)

                if keyboard.is_pressed(key_bindings["servo_right"]):
                    if servo_angle < 250:
                        servo_angle += servo_step
                        send_command(ser, f"servo:{servo_angle}\n")
                        time.sleep(0.2)

    except serial.SerialException as e:
        print(f"Error: {e}")
    except KeyboardInterrupt:
        print("Exiting...")

if __name__ == "__main__":
    main()
