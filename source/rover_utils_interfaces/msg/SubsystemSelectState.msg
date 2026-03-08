# Subsystem selection state with joystick data
uint8 DRIVETRAIN = 0
uint8 SCIENCE = 1
uint8 MANIPULATOR = 2

uint8 active_subsystem          # Currently active subsystem (0=drivetrain, 1=science, 2=manipulator)
bool deadman_active             # True if deadman switch is pressed, false otherwise
sensor_msgs/Joy joy_data        # Full joystick data

