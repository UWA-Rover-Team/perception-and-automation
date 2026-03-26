#!/bin/bash

BUIILD=false

while getopts "b" flag; do
    case "${flag}" in
        b)
            BUILD=true
            echo "Verbose mode enabled."
            ;;
        ?)
            echo "Invalid option: -${OPTARG}" >&2
            usage
            ;;
    esac
done

if [ "$BUILD" = true ]; then
  echo "Building the workspace..."
  colcon build
else
  echo "Skipping build step."
fi

source install/setup.bash
ros2 launch urt_rover_master rover_launch_bringup.launch.py