cmake_minimum_required(VERSION 3.16)
project(rover_control_input)

# Default to C++14
if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 14)
endif()

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(sensor_msgs REQUIRED)

# Generate custom messages
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/SubsystemSelectState.msg"
  "msg/DrivetrainCmd.msg"
  DEPENDENCIES sensor_msgs
)

# Install Python modules
ament_python_install_package(${PROJECT_NAME})

# Install Python executables
install(PROGRAMS
  rover_control_input/subsystem_select.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
