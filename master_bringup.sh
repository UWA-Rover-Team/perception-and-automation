#!/bin/bash

tmux new-session -d -s rover
tmux split-window -h -t rover:0.0
tmux split-window -v -t rover:0.1
tmux split-window -h -t rover:0.2
tmux resize-pane -t rover:0.3 -x 50% 
#tmux send-keys -t rover:0.0 C-z 'ssh uwa-rover@rover.rover'
tmux send-keys -t rover:0.1 C-z 'sshpass -p "urt_2025" ssh localhost' C-m "cd ~/Documents/rover2025/perception-and-automation" C-m
tmux send-keys -t rover:0.0 'cd rover' C-m 'source install/setup.bash' C-m 'ros2 launch launch_bringup rover_launch.py' C-m
tmux send-keys -t rover:0.1 'cd base_station' C-m 'source install/setup.bash' C-m 'ros2 launch launch_bringup base_station_launch.py' C-m
tmux select-pane -t rover:0.0
tmux attach-session -t rover