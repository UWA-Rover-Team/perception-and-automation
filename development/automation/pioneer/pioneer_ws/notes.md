## Notes
These commands have been tested on the pioneer in roblab, running Ubuntu 24 on host

## Docker
Building:
`sudo docker build -t pioneer_urt .`
pioneer_urt is the name of the image

To enter container:
`sudo docker compose run --rm base`
base is the name of the service specified in the compose file (services)

To run in background (don't use this normally if want to run commands in container):
`docker compose up`
`docker compose down`

If you need it:
Remove dangling images (indicated as <none>:<none> though not all these may be dangling):
`docker rmi $(docker images -f "dangling=true" -q)`

For attaching to an already running container:
 - Check the container id: `sudo docker compose ps -a`
 - Attach to it `sudo docker compose attach <id>`

## Using GUI in docker
If you need to run GUI and it's not working (e.g. Authorisation error, can't open display) run this in host:
`xhost +local:docker`

## RVIS
Use: `ros2 run rviz2 rviz2`
If it doesn't open see the above heading.

## Lidar
Package:`ros-humble-sick_scan_xd`
Install: `sudo apt install ros-<distro>-depsick_scan_xd`
Launch lidar with (point cloud stored in /scan):
`ros2 launch sick_scan_xd sick_tim_7xx.launch.py`

## Depth Camera:
The camera is OAK-D-LITE (pretty sure)
It has depth camera + IMU integrated in.

Package: `ros-humble-depthai-ros`

1. Follow this guide for camera itself (basically just step 1) (install on host):
https://docs.luxonis.com/hardware/platform/deploy/usb-deployment-guide/

2. Get the package `depthai-ros`:
https://docs.luxonis.com/software/ros/depthai-ros/
`sudo apt install ros-<distro>-depthai-ros`

**Repo** for ROS 2: https://github.com/luxonis/depthai-ros

To see stereo example in RVIZ use:
`ros2 launch depthai_examples stereo.launch.py`
For stereo + imu: 
`ros2 launch depthai_examples stereo_inertial_node.launch.py`
Camera only:
`ros2 launch depthai_ros_driver camera.launch.py`

Examples: https://github.com/luxonis/depthai-ros/tree/humble/depthai_examples
Launch files: https://github.com/luxonis/depthai-ros/tree/humble/depthai_ros_driver/launch

## Real Time Appearance Based (RTAB) Mapping
RTAB-Map: https://introlab.github.io/rtabmap/
**Repo** for ROS 2: https://github.com/introlab/rtabmap_ros

Demos: https://github.com/introlab/rtabmap_ros/tree/ros2/rtabmap_demos#rtabmap_demos
Examples: https://github.com/introlab/rtabmap_ros/tree/ros2/rtabmap_examples/launch

## AriaCoda 
Aria is needed to interface with the pioneer robots (it is specific to the pioneers)

The AriaNode can be imported from: https://roblab.org/courses/mobrob/project/general/

Joystick configuration (config/joystick.yaml):
 - The config file lets you setup what controller you are using 
 - There are a few inbuilt ones: https://github.com/ros2/teleop_twist_joy/tree/iron/config
    - Run these with: `ros2 launch teleop_twist_joy teleop-launch.py joy_config:='xbox'`
 - We can make our own: 
    - Joy_node: https://docs.ros.org/en/humble/p/joy/
    - Teleop_twist_joy_node: https://docs.ros.org/en/humble/p/teleop_twist_joy/
 - The device ID can be found using:
    - `ros2 run joy joy_enumerate_devices`

You can check what the joystick buttons correspond to by looking at the `/cmd_vel` topic (linear x is forward, and angular z means it's rotating around it's z-axis)

## 3D LiDAR
Hesai: https://github.com/HesaiTechnology/HesaiLidar_ROS_2.0
Build:
`colcon build`
`. install/local_setup.bash`

SLAM: https://github.com/rsasaki0109/lidarslam_ros2
Build: `colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release`
