#!/bin/bash

# Rover Bringup Script
# Usage: ./bringup.sh [-b]
#   -b : Clear, build, and launch (full rebuild)
#   (no args) : Just source and launch existing build

# Parse arguments
BUILD=false
if [[ "$1" == "-b" ]]; then
    BUILD=true
fi

# Base paths
BASE_STATION_WS="./source/base_station_ws"
ROVER_WS="./source/rover_ws"

# Session name
SESSION="rover_bringup"

# Kill any existing session
tmux kill-session -t $SESSION 2>/dev/null || true

# Create new tmux session
tmux new-session -d -s $SESSION

# Split vertically (creates left and right panes)
tmux split-window -h -t $SESSION

# Split the left pane horizontally (creates top-left and bottom-left)
tmux split-window -v -t $SESSION:0.0

# Now we have three panes:
# Pane 0 (top-left): base_station_ws
# Pane 1 (bottom-left): rover_ws
# Pane 2 (right): unused

# ============================================================
# PANE 0: Base Station (Top-Left)
# ============================================================
tmux send-keys -t $SESSION:0.0 "cd $BASE_STATION_WS" C-m

if [ "$BUILD" = true ]; then
    tmux send-keys -t $SESSION:0.0 "rm -rf build install log" C-m
    tmux send-keys -t $SESSION:0.0 "colcon build" C-m
fi

tmux send-keys -t $SESSION:0.0 "source install/setup.bash" C-m
tmux send-keys -t $SESSION:0.0 "ros2 launch urt_base_master base_station_bringup.launch.py" C-m

# ============================================================
# PANE 1: Rover (Bottom-Left)
# ============================================================
tmux send-keys -t $SESSION:0.1 "cd $ROVER_WS" C-m

if [ "$BUILD" = true ]; then
    tmux send-keys -t $SESSION:0.1 "rm -rf build install log" C-m
    tmux send-keys -t $SESSION:0.1 "colcon build" C-m
fi

tmux send-keys -t $SESSION:0.1 "source install/setup.bash" C-m
tmux send-keys -t $SESSION:0.1 "ros2 launch urt_rover_master rover_launch_bringup.launch.py" C-m

# ============================================================
# PANE 2: CLI Tools (Right)
# ============================================================
tmux send-keys -t $SESSION:0.2 "echo 'Waiting for builds to complete...'" C-m
tmux send-keys -t $SESSION:0.2 "while [[ ! -f $BASE_STATION_WS/install/setup.bash ]] || [[ ! -f $ROVER_WS/install/setup.bash ]]; do sleep 2; done" C-m
tmux send-keys -t $SESSION:0.2 "source $BASE_STATION_WS/install/setup.bash && source $ROVER_WS/install/setup.bash" C-m
tmux send-keys -t $SESSION:0.2 "alias closeall='tmux kill-session -t rover_bringup'" C-m
tmux send-keys -t $SESSION:0.2 "echo 'ROS CLI tools ready - use ros2 topic, ros2 service, etc.'" C-m
tmux send-keys -t $SESSION:0.2 "echo 'Type closeall to close all sessions'" C-m

# Select the right pane and attach
tmux select-pane -t $SESSION:0.2
tmux attach-session -t $SESSION
