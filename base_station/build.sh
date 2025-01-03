#!/bin/bash


rm -rf install/ build/ log/

colcon build

source install/setup.bash

echo "Workspace cleaned, built, and sourced successfully."rover/build.sh