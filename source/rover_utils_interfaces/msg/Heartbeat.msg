# Heartbeat message for base station <-> rover communication health monitoring
# Enables both systems to detect communication loss and trigger safety shutdowns

int64 sequence_number    # Monotonically increasing counter for sequence validation
int64 timestamp_ms       # Milliseconds since epoch for latency detection
bool alive              # Health indicator - true if system is operational
string source           # Source identifier: "base_station" or "rover"
