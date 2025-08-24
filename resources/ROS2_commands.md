# ROS 2 Info
Collection of basic info, if you would like a more detailed overview please refer to the `ROS_PowerPoint.pdf`. This is designed to be more of a reference and won't explain everything in detail. If you need help, please ask around. 

`ctrl+shift+v` opens the preview of this file.

## Using Linux
ROS 2 runs on Linux so there's a few options for this:

1) Use WSL2 *<- Recommended unless you have a spare/old PC to install Linux on*
2) Use a dedicated Linux PC 
3) Create a dual boot
4) Use a VM

## Install ROS 2
Install **ROS 2 Humble** with this installation guide: 
https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html

`humble` is the distro we're using.

## Sourcing ROS 2
ROS has to sourced in every new terminal, if you don't want to keep doing this open `.bashrc` and add to the end:

``` bash
source /opt/ros/humble/setup.bash
```

## Creating a workspace

``` bash
mkdir -p ./<workspace>/src
```

## Creating a package in a workspace
In `src`:

``` bash
ros2 pkg create --build-type ament_python --license Apache-2.0 <package_name>
```

(This is for python packages)

## Adding a new node
A node is just a python script in `<workspace>/<src>/<package_name>/<package_name>`.

Register the entry point in `setup.py`:

```python
entry_points={
        'console_scripts': [
            '<node_name> = <package_name>.<script_name>:main' # Add this line
        ],
    },
```

The node name can be the same as the script name, or `<script_name>_node`

## Always source after building

In `<workspace>`: 

``` bash
colcon build (optional: --packages-select [packages])
```


``` bash
source install/setup.bash
```

## Running a node
In `<workspace>`: 

``` bash
ros2 run <package> <node_name>
```

The node name is what you registered in `setup.py`.

## Launching files
The launch files should be in the package  `launch_bringup ` in a folder called `launch`. You can launch with:

In `<workspace>`: 
``` bash
ros2 launch launch_bringup <launch_file>.py
```

Make sure you have added this to the `setup.py`:

```python
data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/<launch_file>py']) # Add this line
    ],
```

You don't need to register the entry point.

## Installing packages
If you want to install a package, check if it exists:

``` bash
ros2 pkg --help 
ros2 pkg prefix <package_name>
```

You can try to install it with:

``` bash
sudo apt install ros-<distro>-<package_name>
```

(Our distro is `humble`)

## Done!
That's the main commands you need to know.

If you want more info you can see the ROS 2 Humble tutorial: https://docs.ros.org/en/humble/index.html

## Aside: General node structure
This is an example of a node. It uses a custom message called RoverComms and interfaces with the `xd3` joystick.

```python
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Joy
from geometry_msgs.msg import Twist
from urt_interfaces.msg import RoverComms
import json


class JoyProcessorNode(Node):
    def __init__(self):
        super().__init__('joy_processor_node')

        # Subscribers
        self.joy_sub = self.create_subscription(Joy, '/joy', self.joy_callback, 10)
        self.cmd_vel_sub = self.create_subscription(Twist, '/cmd_vel', self.cmd_vel_callback, 10)

        # Publishers
        self.telemetry_pub = self.create_publisher(RoverComms, '/telemetry', 10)

        self.get_logger().info('Joy Processor Node Initialized')

    def joy_callback(self, msg: Joy):
        self.deadman_pressed = (msg.buttons[0] == 1)

        if not(self.deadman_pressed):
            telemetry_msg = RoverComms()
            telemetry_msg.message_type = RoverComms.TELEMETRY
            telemetry_msg.json_data = json.dumps({
                'status':'active',
                'linear_x':self.latest_cmd_vel.linear.x,
                'angular_z':self.latest_cmd_vel.angular.z
            })
            self.telemetry_pub.publish(telemetry_msg)
        
    def cmd_vel_callback(self, msg: Twist):
        self.latest_cmd_vel = msg


def main(args=None):
    rclpy.init(args=args)
    node = JoyProcessorNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
```