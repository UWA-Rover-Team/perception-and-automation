cmake_minimum_required(VERSION 3.16)
project(rover_utils_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/DrivetrainCmd.msg"
  "msg/SubsystemSelectState.msg"
  "msg/Heartbeat.msg"
  "msg/CANMessage.msg"
  "msg/ManipCmd.msg"
  "msg/ScienceCmd.msg"
  "srv/RS485Command.srv"
  "srv/RS485Response.srv"
  DEPENDENCIES sensor_msgs std_msgs geometry_msgs
)


ament_export_dependencies(rosidl_default_runtime)

ament_package()


