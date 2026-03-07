# Generic CAN message for sending/receiving frames over CAN bus
# Allows any ROS2 node to construct and send CAN messages without knowing
# about the low-level serial protocol

uint32 can_id      # CAN ID (11-bit or 29-bit)
bool extended      # true = 29-bit (extended) frame, false = 11-bit standard frame
uint8 command      # Command byte
uint8[] payload    # Optional payload data (max 14 bytes for this adapter)
int32 timeout_ms   # Response timeout for confirmation (-1 = no confirmation)
