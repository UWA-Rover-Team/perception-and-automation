# Drivetrain command message
# Contains velocity commands and drivetrain mode/control parameters

uint8 MODE_NORMAL = 0
uint8 MODE_TRACTION = 1

float32 linear         # linear speed (m/s)
float32 angular        # angular speed (rad/s)
float32 speed_factor   # Speed multiplier (0.0 to 1.0)
uint8 mode             # Driving mode (NORMAL, TRACTION)
