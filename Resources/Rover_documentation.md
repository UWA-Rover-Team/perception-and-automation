## Rover Documentation
This file contains general information about the software structure for our rover codebase.

We're using python, but you can also write ROS 2 nodes in C++. Nodes written in different languages can still talk to eachother, but keep to python since this what others are likely to know/use.

## Workspaces
There are two ROS 2 workspaces `Rover` (e.g., mapping joystick commands to motor control, controlling actuators) and `Base_station` (e.g., UI, getting joystick commands)

There is a non-ROS 2 workspace for `Comms` and mixed workspace for `Development` which can include things like Arduino scripts or anything else.

## Node structure
Publisher-subscriber model should be fine for most applications, but consider whether services and actions work better for the application.

Parameters should be configured in launch files.

**Please include comments at the start of your scripts and throughout.**

The general structure of a ROS 2 script/node: 

- Get parameter values (e.g., default, from external source)
- Configure (e.g., establish connections)
- Set up ROS interfaces: 
    - Topics, services, actions, subscriptions.
    - Each of these supplied a callback function registered by ROS.
- Functions
    - Callbacks and helper functions 

## Using GUI
Firstly, if you plan to create a GUI, please encapsulate your program in a class.

At least for now the best way I know to run a GUI from a ROS node is to spin the node on a seperate thread:

```python
import rclpy
from rclpy.node import Node
from rclpy.executors import MultiThreadedExecutor
from threading import Thread

# [...]

def main(args=None):
    # Ros: (on seperate thread)
    rclpy.init(args=args)
    <node_var> = <node_function>()
    executor = MultiThreadedExecutor()
    executor.add_node(<node_var>)
    thread = Thread(target=executor.spin)
    thread.start()
    
    # GUI app: 
    app.run()

    # Exit:
    <node_var>.destroy_node()
    executor.shutdown()
```
