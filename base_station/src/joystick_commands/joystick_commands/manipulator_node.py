from ursina import *
import math
import serial
import time

# ros
import rclpy
from rclpy.node import Node
from rclpy.executors import MultiThreadedExecutor
from threading import Thread
from urt_interfaces.msg import RoverComms
import json

L1 = 695.0  # Length from motor 1 (base) to motor 2 (first joint)
L2 = 590.0  # Length from motor 2 to motor 3 (second joint)

# Joint Limits (in radians) for the planar arm joints (existing IK joints)
THETA1_MIN = -math.pi/2  # -90°
THETA1_MAX = math.pi/2   # 90°
THETA2_MIN = -math.pi/2  # -90°
THETA2_MAX = math.pi/2   # 90°

direction_offset = 0

verbose = False # <<< ignore these as they are not for outputting to the rover; just debugging

command = f"pos 0 0 1 90 2 0"
homedAxes = []

# ser = serial.Serial("/dev/cu.usbserial-140", 115200, timeout=1)
# time.sleep(2)  # Allow time for the Arduino/ESP8266 to initialize

# def send_command(command):
#     """Send a command string to the simulating Arduino/ESP8266."""
#     ser.write((command + "\n").encode())
#     print(f"Sent command to Arduino: {command}")
    
# def listen_for_responses():
#     """Continuously listen for and print responses from the serial port."""
#     while True:
#         if ser.in_waiting > 0:
#             response = ser.readline().decode().strip()
#             if response:
#                 print(f"Arduino: {response}")
#         time.sleep(0.1)  # Slight delay to avoid excessive CPU usage

# # Start the listener thread as a daemon so it stops when the main program exits.
# listener_thread = threading.Thread(target=listen_for_responses, daemon=True)
# listener_thread.start()

def home_axis(axis):
    global homedAxes
    if axis not in homedAxes:
        homedAxes.append(axis)
        print('appended to:', homedAxes)

    global command
    command = f'home {axis}'

    time.sleep(2)

# 3D Arm Simulation with Ursina
app = Ursina()

directional_light = DirectionalLight()
directional_light.look_at(Vec3(1, -1, -1))
ambient_light = AmbientLight(color=color.rgba(100, 100, 100, 100))

camera_pivot = Entity(position=(0, 800, 0))
camera_pivot.rotation_x = 30
camera_pivot.rotation_y = 40

camera.parent = camera_pivot
camera.position = (0, 0, -4500)

base = Entity(model=Cylinder(100, start=-.5), color=color.black, scale=(500, 30, 500), position=(0, 0, 0), shadow=True)
pivot_sphere = Entity(
    model='sphere',
    scale=100,               # mini pivot sphere at base centre
    position=base.position,
    color=color.black,
    visible=True
)
yaw_ref = Entity(
    model='cube',
    scale=(1, 1, 1),               # mini pivot sphere at base centre
    position=(0, 0, 0),
    color=color.black,
    visible=True
)

mp_z_plane = Entity(
    model=Mesh(
        vertices=[
            Vec3(1300, -300, -500),  # Bottom-left
            Vec3(1300, 700, -500),   # Top-left
            Vec3(1300, -300, 500),   # Bottom-right
            Vec3(1300, 700, 500)     # Top-right
        ],
        triangles=[
            (0, 1, 2),  # First triangle (front-facing)
            (1, 3, 2)   # Second triangle (ensuring correct order)
        ],
        mode='triangle'
    ),
    color=color.rgba(0, 0, 255, 100),  # Semi-transparent blue
)

# Global joint angles for the planar (IK) joints (in degrees)
base_angle = 0      # For joint1 (planar IK rotation, in the X-Y plane)
joint_2_angle = 0   # For joint2 (first joint of the planar arm)
full_arm_rotation_angle = 0  # Full-arm yaw rotation about the base center; limits: -180° to 180°
tip_angle_offset = 0

# ---------------------------------------------------------------------------
# Create the planar arm segments (existing ones)
arm_1 = Entity(model='cube', scale=(50, L1, 50), parent=yaw_ref, position=(0, L1/2, 0), shadow=True, texture='white_cube', texture_scale=(1, 1))
joint_2 = Entity(model='sphere', color=color.red, scale=100, parent=yaw_ref, position=arm_1.position + Vec3(0, 280, 0), shadow=True)
arm_2 = Entity(model='cube', scale=(50, L2, 50), parent=yaw_ref, position=joint_2.position + Vec3(0, L2/2, 0), shadow=True, texture='white_cube', texture_scale=(1, 1))
tip_obj = Entity(model='sphere', color=color.blue, scale=(10, 10, 10), parent=yaw_ref, position=Vec3(0, L1+L2, 0), shadow=True)

# Create a UI text element at the top left.
tip_text = Text(
    text="Tip Position: (0, 0, 0)",
    position=(-0.78, 0.48),  # Screen-space coordinates: (-0.5, 0.5) is top left
    scale=1.5,
    origin=(-0.5, 0.5),       # Align the text's top left corner with the given position
    color=color.yellow,
)

joint1_text = Text(
    text="Joint 1:  0°",
    parent=pivot_sphere,
    position=Vec3(0, 1, -2),
    scale=20,
    billboard=True,
    color=color.white,
    world_space=True,
)

joint2_text = Text(
    text="Joint 2:  0°",
    parent=joint_2,
    position=Vec3(0, 1, -0.5),
    scale=20,
    billboard=True,
    color=color.white,
    world_space=True,
)

full_arm_text = Text(
    text="Arm Rotation:  0°",
    parent=pivot_sphere,
    position=Vec3(0, -1, -2),  # Positioned slightly below joint1_text.
    scale=20,
    billboard=True,
    color=color.white,
    world_space=True,
)

def apply_shading(entity, color1, color2):
    entity.color = color1
    entity.set_shader_input('color2', color2)

apply_shading(arm_1, color.gray, color.rgb(120, 120, 120))
apply_shading(arm_2, color.gray, color.rgb(120, 120, 120))

def rotate_about(entity, rotation_point, angle):
    """
    Rotate an entity about a given point using a 2D rotation matrix (around the Z-axis).
    (This rotates in the X-Y plane.)
    """
    entity.position -= rotation_point
    new_x = entity.position.x * math.cos(angle) - entity.position.y * math.sin(angle)
    new_y = entity.position.x * math.sin(angle) + entity.position.y * math.cos(angle)
    entity.position = Vec3(new_x, new_y, entity.position.z)
    entity.position += rotation_point
    entity.rotation_z -= math.degrees(angle)  # Update rotation (degrees)
    
def rotate_about_y(entity, pivot, angle):
    """
    Rotate an entity about a given pivot around the vertical (Y) axis.
    This rotates the entity in the X-Z plane, leaving its Y coordinate unchanged.
    """
    offset = entity.position - pivot
    new_x = offset.x * math.cos(angle) - offset.z * math.sin(angle)
    new_z = offset.x * math.sin(angle) + offset.z * math.cos(angle)
    entity.position = Vec3(new_x + pivot.x, entity.position.y, new_z + pivot.z)
    entity.rotation_y -= math.degrees(angle)

def rotate_about_z(entity, pivot, angle):
    """
    Rotate an entity about a given pivot around the vertical (Y) axis.
    This rotates the entity in the Y-Z plane, leaving its X coordinate unchanged.
    """
    offset = entity.position - pivot
    new_y = offset.y * math.cos(angle) - offset.z * math.sin(angle)
    new_z = offset.y * math.sin(angle) + offset.z * math.cos(angle)
    entity.position = Vec3(entity.position.x, new_y + pivot.y, new_z + pivot.z)
    entity.rotation_x += math.degrees(angle)
    
def rotate_about_end(entity, rotation_point, angle):
    """
    Rotate the final section of the arm - sideways in comparison to other joints via using reference positioning
    """
    
    rotate_about_z(entity, Vec3(0, 0, 0), angle)

def rotate_joint(joint_angle, angle, joint_name):
    """
    Rotate the specified joint by 'angle' (in degrees) if within limits.
    This function rotates the associated entities accordingly.
    """
    if abs(joint_angle + angle) <= 90:
        joint_angle += angle
    else:
        return joint_angle, False

    if joint_name == 'joint1':
        # Rotate base arm and connected parts.
        rotate_about(pivot_sphere, base.position, math.radians(-angle))
        rotate_about(yaw_ref, base.position, math.radians(-angle))
    elif joint_name == 'joint2':
        rotate_about(arm_2, joint_2.position, math.radians(-angle))
        
        rotate_about(tip_obj, joint_2.position, math.radians(-angle))
    elif joint_name == 'tip_offset':
        rotate_about(tip_obj, tip_obj.position, math.radians(-angle))
    
    return joint_angle, True

def rotate_full_arm(delta_angle, ignore_tip=False):
    """
    Rotate all arm segments (the entire arm) about the base center along the vertical axis.
    Limits: full_arm_rotation_angle is constrained between -180° and 180°.
    """
    global full_arm_rotation_angle, direction_offset
    new_angle = full_arm_rotation_angle + delta_angle
    if new_angle < -180 or new_angle > 180:
        return False
    # Rotate every entity in the full arm about the base's position using the vertical axis.
    # for entity in full_arm_entities:
        # rotate_about_y(entity, base.position, math.radians(delta_angle))
    rotate_about_y(yaw_ref, base.position, math.radians(delta_angle))
    full_arm_rotation_angle = new_angle
    
    if not ignore_tip:
        rotate_about_y(mp_z_plane, base.position, delta_angle*math.pi/180)
        direction_offset += delta_angle
        
    return True

full_arm_entities = [arm_1, joint_2, arm_2] # arm_4 is relative to joint_4 so not required

base_angle, _ = rotate_joint(base_angle, 90, 'joint1')

def get_angle_color(angle):
    """
    Returns a color that is white when angle is 0° and gradually becomes red as the absolute
    value of the angle approaches 90°.
    """
    if 90 - abs(angle) < 2 or abs(angle) < 2:
        return color.rgb(255, 0, 0)
    else:
        return color.rgb(255, 255, 255)

def get_base_angle_color(angle):
    """
    Returns a color that is white when angle is 0° and gradually becomes red as the absolute
    value of the angle approaches 90°.
    """
    if 180 - abs(angle) < 2:
        return color.rgb(255, 0, 0)
    else:
        return color.rgb(255, 255, 255)

def update():
    """
    Main update function.
    Processes manual joint movements for the IK joints,
    processes full-arm yaw rotation (r/t) and final joint4 rotation (,/.),
    updates UI text, camera zoom, and IK commands.
    """
    global base_angle, joint_2_angle

    if not held_keys['shift']:
        # Manual IK joint movements.
        if held_keys['a']:
            base_angle, valid = rotate_joint(base_angle, -5, 'joint1')
            if not valid:
                base_angle, valid = rotate_joint(base_angle, -0.1, 'joint1')
        if held_keys['d']:
            base_angle, valid = rotate_joint(base_angle, 5, 'joint1')
            if not valid:
                base_angle, valid = rotate_joint(base_angle, 0.1, 'joint1')
        if held_keys['w']:
            joint_2_angle, valid = rotate_joint(joint_2_angle, -5, 'joint2')
            if not valid:
                joint_2_angle, valid = rotate_joint(joint_2_angle, -0.1, 'joint2')
        if held_keys['s']:
            joint_2_angle, valid = rotate_joint(joint_2_angle, 5, 'joint2')
            if not valid:
                joint_2_angle, valid = rotate_joint(joint_2_angle, 0.1, 'joint2')
    else:
        # Camera controls when shift is held.
        if held_keys['a']:
            camera_pivot.rotation_y += 1
        if held_keys['d']:
            camera_pivot.rotation_y -= 1
        if held_keys['w']:
            camera_pivot.rotation_x += 1
        if held_keys['s']:
            camera_pivot.rotation_x -= 1

    # Zoom in/out.
    if held_keys['z']:
        camera.position += Vec3(0, 0, 10)
    if held_keys['x']:
        camera.position -= Vec3(0, 0, 10)

    # Process full-arm yaw rotation using r and t keys (rotating about Y).
    if held_keys['r']:
        rotate_full_arm(5)
    if held_keys['t']:
        rotate_full_arm(-5)

    # Update UI texts for the IK joints.
    joint1_text.text = f"Joint 1:  {base_angle:.1f}°"
    joint1_text.color = get_angle_color(base_angle)
    
    joint2_text.text = f"Joint 2:  {joint_2_angle:.1f}°"
    joint2_text.color = get_angle_color(joint_2_angle)
    
    # Update UI texts for the new joints.
    full_arm_text.text = f"Arm Rotation:  {full_arm_rotation_angle:.1f}°"
    full_arm_text.color = get_base_angle_color(full_arm_rotation_angle)
    
    # Inverse kinematics head joint planar movement.
    if held_keys['up arrow']:
        fail = process_ik_command("up", 0.5)
        if fail:
            process_ik_command("up", 0.005)
    if held_keys['down arrow']:
        fail = process_ik_command("down", 0.5)
        if fail:
            process_ik_command("down", 0.005)
    if held_keys['i']:
        fail = process_ik_command("in", 0.5)
        if fail:
            process_ik_command("in", 0.005)
    if held_keys['o']:
        fail = process_ik_command("out", 0.5)
        if fail:
            process_ik_command("out", 0.005)
    if held_keys['left arrow']:
        fail = process_ik_command("left", 0.5)
        if fail:
            process_ik_command("left", 0.005)
    if held_keys['right arrow']:
        fail = process_ik_command("right", 0.5)
        if fail:
            process_ik_command("right", 0.005)
        
    theta1 = math.radians(base_angle)
    theta2 = math.radians(joint_2_angle)
    current_yaw = math.radians(full_arm_rotation_angle)
    
    currentX, currentY, currentZ, *_ = forward_kinematics(theta1, theta2, current_yaw)
    tip_text.text = f"Tip Position: ({currentX:.1f}, {currentY:.1f}, {currentZ:.1f})"

def forward_kinematics(theta1, theta2, yaw):
    """
    Compute the tip position (x, y, z) given:
      - theta1: angle of the first (planar) joint (radians; 0 means vertical)
      - theta2: angle of the second joint (radians)
      - yaw: full-arm yaw rotation about the vertical (Y) axis (radians)
    """
    # Planar tip (before yaw rotation)
    planar_x = L1 * math.sin(theta1) + L2 * math.sin(theta1 + theta2)
    planar_y = L1 * math.cos(theta1) + L2 * math.cos(theta1 + theta2)
    
    # Apply yaw rotation (rotate around Y axis)
    x = planar_x * math.cos(yaw)
    z = -planar_x * math.sin(yaw)
    y = planar_y
    
    return (x, y, z)

def inverse_kinematics_2d(target):
    """
    Compute the joint angles (theta1, theta2) for a 2D two-link arm
    given a target position in the (x, y) plane.
    The target is provided as a tuple (x, y) in mm.
    
    Returns:
        (theta1, theta2) in radians if the target is reachable;
        otherwise returns None.
    """
    x, y = target
    
    # Compute squared distance from the base to the target.
    r_sq = x**2 + y**2

    # Use the cosine law for theta2.
    cos_angle2 = (r_sq - L1**2 - L2**2) / (2 * L1 * L2)
    # Clamp to avoid numerical issues.
    cos_angle2 = max(min(cos_angle2, 1), -1)
    
    try:
        theta2 = math.acos(cos_angle2)
    except ValueError:
        # The target is unreachable.
        return None
    
    # Compute theta1 using the two-link IK formulas.
    k1 = L1 + L2 * math.cos(theta2)
    k2 = L2 * math.sin(theta2)
    theta1 = math.atan2(x, y) - math.atan2(k2, k1)
    
    return (theta1, theta2)

def process_ik_command(command, value_cm):
    """
    Process an IK command (up, down, in, out) by adjusting the 2D (x, y) tip position.
    
    The function:
      1. Retrieves the current tip position (x, y) via 2D FK.
      2. Applies an offset based on the command. 
         - "up" increases y
         - "down" decreases y
         - "out" increases x
         - "in" decreases x
      3. Uses the new target (x, y) with a 2D IK solver to compute new joint angles.
      4. Updates the global joint angles accordingly.
    
    Parameters:
      command: A string ("up", "down", "in", "out")
      value_cm: The offset in centimeters.
    
    Returns:
      False if the command was processed normally, True if there was an error (or for a very small adjustment).
    """
    global full_arm_rotation_angle, base_angle, joint_2_angle

    # Convert cm to mm (1 cm = 10 mm)
    offset_mm = value_cm * 10

    # Convert current angles (stored in degrees) to radians.
    theta1 = math.radians(base_angle)
    theta2 = math.radians(joint_2_angle)
    current_yaw = math.radians(full_arm_rotation_angle)
    
    # Compute the current 2D tip position.
    current_x, current_y, current_z = forward_kinematics(theta1, theta2, current_yaw)
    
    tip_up = Vec3(0, 1, 0) # make up always global up
    dir_facing_offset_rad = math.radians(direction_offset)
    tip_forward = Vec3(math.cos(dir_facing_offset_rad), 0, -math.sin(dir_facing_offset_rad)) # make forward in desired forward
    
    tip_side = tip_up.cross(tip_forward) # make side in cross of both
    
    currentPosTip = Vec3(current_x, current_y, current_z)
    
    # Adjust the target based on the command.
    if command == "up":
        currentPosTip = currentPosTip + tip_up * offset_mm
    elif command == "down":
        currentPosTip = currentPosTip - tip_up * offset_mm
    elif command == "out":
        currentPosTip = currentPosTip + tip_forward * offset_mm
    elif command == "in":
        currentPosTip = currentPosTip - tip_forward * offset_mm
    elif command == "left":
        currentPosTip = currentPosTip + tip_side * offset_mm
    elif command == "right":
        currentPosTip = currentPosTip - tip_side * offset_mm
    else:
        if verbose: print("Unknown command for IK keyboard input")
        return False
    
    reach_x = sqrt(currentPosTip.x**2 + currentPosTip.z**2)
    
    # Get the new IK solution for the updated 2D target.
    ik_solution = inverse_kinematics_2d((reach_x, currentPosTip.y))
    if ik_solution is None:
        if verbose: print("IK target unreachable with the given arm configuration.")
        return True  # Optionally, indicate failure.
    
    new_theta1, new_theta2 = ik_solution
    # Update the global angles (convert from radians to degrees).
    target_base_angle = math.degrees(new_theta1)
    target_joint_2_angle = math.degrees(new_theta2)
    # desired_yaw = -math.atan(currentPosTip.z / currentPosTip.x)
    desired_yaw = -math.atan2(currentPosTip.z, currentPosTip.x)
    
    if abs(current_yaw - desired_yaw) > math.pi*5/6:
        return False
    
    # Compute the differences from the current joint angles.
    diff1 = target_base_angle  - base_angle
    diff2 = target_joint_2_angle - joint_2_angle

    # Schedule the IK angle update on the main thread.
    delta_yaw = desired_yaw - current_yaw
    
    invoke(apply_ik_angles, diff1, diff2, delta_yaw*180/pi)
    if verbose: print(f"Keyboard IK command '{command}' applied with {value_cm} cm.")
    
    theta1 = math.radians(base_angle)
    theta2 = math.radians(joint_2_angle)
    current_yaw = math.radians(full_arm_rotation_angle)
    
    return False

def process_ik_move(side_diff, vert_diff):
    global full_arm_rotation_angle, base_angle, joint_2_angle

    # Convert current angles (stored in degrees) to radians.
    theta1 = math.radians(base_angle)
    theta2 = math.radians(joint_2_angle)
    current_yaw = math.radians(full_arm_rotation_angle)
    
    # Compute the current 2D tip position.
    current_x, current_y, current_z = forward_kinematics(theta1, theta2, current_yaw)
    
    tip_up = Vec3(0, 1, 0) # make up always global up
    dir_facing_offset_rad = math.radians(direction_offset)
    tip_forward = Vec3(math.cos(dir_facing_offset_rad), 0, -math.sin(dir_facing_offset_rad)) # make forward in desired forward
    
    tip_side = tip_up.cross(tip_forward) # make side in cross of both
    
    currentPosTip = Vec3(current_x, current_y, current_z)
    if verbose: print('current tip pos:', currentPosTip)
    
    currentPosTip = currentPosTip + tip_up * vert_diff * 10
    currentPosTip = currentPosTip + tip_side * side_diff * 10

    if verbose: print('desired tip pos:', currentPosTip)
    
    reach_x = sqrt(currentPosTip.x**2 + currentPosTip.z**2)
    
    # Get the new IK solution for the updated 2D target.
    ik_solution = inverse_kinematics_2d((reach_x, currentPosTip.y))
    if ik_solution is None:
        if verbose: print("IK target unreachable with the given arm configuration.")
        return True  # Optionally, indicate failure.
    
    new_theta1, new_theta2 = ik_solution
    # Update the global angles (convert from radians to degrees).
    target_base_angle = math.degrees(new_theta1)
    target_joint_2_angle = math.degrees(new_theta2)
    # desired_yaw = -math.atan(currentPosTip.z / currentPosTip.x)
    desired_yaw = -math.atan2(currentPosTip.z, currentPosTip.x)
    
    if abs(current_yaw - desired_yaw) > math.pi*5/6:
        return False
    
    # Compute the differences from the current joint angles.
    diff1 = target_base_angle  - base_angle
    diff2 = target_joint_2_angle - joint_2_angle

    # Schedule the IK angle update on the main thread.
    delta_yaw = desired_yaw - current_yaw
    
    invoke(apply_ik_angles, diff1, diff2, delta_yaw*180/pi)
    
    theta1 = math.radians(base_angle)
    theta2 = math.radians(joint_2_angle)
    current_yaw = math.radians(full_arm_rotation_angle)
    
    return False

def apply_ik_angles(diff1, diff2, diffYaw):
    """
    Apply the computed angle differences to update the 3D arm's joints.
    """
    global base_angle, joint_2_angle, tip_angle_offset
    base_angle, _ = rotate_joint(base_angle, diff1, 'joint1')
    joint_2_angle, _ = rotate_joint(joint_2_angle, diff2, 'joint2')
    
    tip_angle_offset, _ = rotate_joint(tip_angle_offset, -(diff1+diff2), 'tip_offset')
    
    rotate_full_arm(diffYaw, ignore_tip=True)
    
    global command
    command = f"pos 0 {full_arm_rotation_angle:.1f} 1 {base_angle:.1f} 2 {tip_angle_offset:.1f}"
    #send_command(command)
    
class Joystick(Entity):
    def __init__(self, radius=0.15, **kwargs):
        """
        Creates a joystick UI element.
          - radius: The maximum drag distance (in UI scale units).
        The joystick consists of a grey background circle and a white knob.
        """
        super().__init__(**kwargs)
        self.parent = camera.ui
        self.radius = radius
        # Grey background circle.
        self.background = Entity(
            parent=self,
            model='circle',
            color=color.gray,
            scale=radius * 2,
            origin=(0,0),
            position=(0,0)
        )
        # White knob that is draggable.
        self.knob = Entity(
            z=-0.01,
            parent=self,
            model='circle',
            color=color.white,
            scale=radius,
            origin=(0,0),
            position=(0,0)
        )
        self.dragging = False

    def input(self, key):
        if key == 'left mouse down':
            # Check if the mouse is within the joystick's area.
            # mouse.position is in UI coordinates (-1 to 1).
            if (mouse.position - self.position).length() < self.radius:
                self.dragging = True
        if key == 'left mouse up':
            self.dragging = False
            self.knob.position = (0, 0)

    def update(self):
        if self.dragging:
            offset = mouse.position - self.position
            if offset.length() > self.radius:
                offset = offset.normalized() * self.radius
            self.knob.position = offset
            
            threshold = 0.015
            sensitivity = 2
            speed = 0.04
            
            if sqrt(offset.y**2 + offset.x**2) > threshold:
                process_ik_move(-(offset.x / self.radius**sensitivity)*speed, (offset.y / self.radius**sensitivity)*speed)

class VerticalJoystick(Entity):
    def __init__(self, height=0.3, **kwargs):
        """
        Creates a vertical joystick UI element in a rounded-ended rectangle style.
          - height: The height of the vertical joystick (in UI scale units).
        The joystick consists of a grey rounded rectangle and a white knob that moves vertically.
        """
        super().__init__(**kwargs)
        self.parent = camera.ui
        self.height = height
        
        # Grey rounded rectangle background.
        self.background = Entity(
            parent=self,
            model='quad',
            color=color.gray,
            scale=(0.1, height),
            origin=(0, 0),
            position=(0, 0),
            texture='white_cube'
        )
        self.background.rounded = 10
        
        # White knob that moves up and down.
        self.knob = Entity(
            z=-0.01,
            parent=self,
            model='circle',
            color=color.white,
            scale=0.05,
            origin=(0, 0),
            position=(0, 0)
        )
        
        self.dragging = False

    def input(self, key):
        if key == 'left mouse down':
            # Check if the mouse is within the joystick's area.
            if abs(mouse.position.x - self.position.x) < 0.1 and (mouse.position.y - self.position.y) < self.height / 2 and (mouse.position.y - self.position.y) > -self.height / 2:
                self.dragging = True
        if key == 'left mouse up':
            self.dragging = False
            self.knob.position = (0, 0)

    def update(self):
        if self.dragging:
            offset = mouse.position - self.position
            if abs(offset.y) > self.height / 2:
                offset.y = self.height / 2 if offset.y > 0 else -self.height / 2
            self.knob.position = (0, offset.y)
            
            
            threshold = 0.015
            sensitivity = 5
            speed = 0.003
        
            if offset.y > threshold:
                process_ik_command("out", abs((offset.y / self.height**sensitivity)*speed))
            elif offset.y < -threshold:
                process_ik_command("in", abs((offset.y / self.height**sensitivity)*speed))

class HorizontalSlider(Entity):
    def __init__(self, width=0.5, **kwargs):
        """
        Creates a horizontal slider UI element.
          - width: The width of the horizontal slider (in UI scale units).
        The slider consists of a grey rectangle and a white knob that moves horizontally.
        """
        super().__init__(**kwargs)
        self.parent = camera.ui
        self.width = width
        
        # Grey rectangular background.
        self.background = Entity(
            parent=self,
            model='quad',
            color=color.gray,
            scale=(width, 0.05),  # thin height for a horizontal slider
            origin=(0, 0),
            position=(0, 0),
            texture='white_cube'
        )
        
        # White knob that moves horizontally.
        self.knob = Entity(
            z=-0.01,
            parent=self,
            model='circle',
            color=color.white,
            scale=0.05,  # Knob size
            origin=(0, 0),
            position=(0, 0)
        )
        
        self.dragging = False

    def input(self, key):
        if key == 'left mouse down':
            # Check if the mouse is within the slider's area.
            if abs(mouse.position.y - self.position.y) < 0.05 and (mouse.position.x - self.position.x) < self.width / 2 and (mouse.position.x - self.position.x) > -self.width / 2:
                self.dragging = True
        if key == 'left mouse up':
            self.dragging = False
            self.knob.position = (0, 0)

    def update(self):
        if self.dragging:
            offset = mouse.position - self.position
            if abs(offset.x) > self.width / 2:
                offset.x = self.width / 2 if offset.x > 0 else -self.width / 2
            self.knob.position = (offset.x, 0)

            threshold = 0.015
            sensitivity = 5
            speed = 0.03
        
            if abs(offset.x) > threshold:
                rotate_full_arm(-(offset.x / self.width**sensitivity)*speed)

class TriangularButton(Button):
    def __init__(self, direction, scale, **kwargs):
        """
        Creates a triangular button that sends an IK command when clicked.
          - direction: One of 'up', 'down', 'left', or 'right'.
        """
        super().__init__(**kwargs)
        self.direction = direction
        if scale == 'big':
            scale_size = 0.13
            self.model = Mesh(vertices=[(-0.5, -0.5, 0), (0.5, -0.5, 0), (0, 0.01, 0)],
                          triangles=[(0, 1, 2)])
            inset = 0.3
            self.amount = 0.5
            text = '+'+str(int(self.amount*10))
        elif scale == 'small':
            scale_size = 0.09
            self.model = Mesh(vertices=[(-0.35, -0.35, 0), (0.35, -0.35, 0), (0, 0.2, 0)],
                          triangles=[(0, 1, 2)])
            inset = 0.15
            self.amount = 0.1
            text = '+'+str(int(self.amount*10))
        elif scale == 'depth':
            scale_size = 0.08
            self.model = Mesh(vertices=[(-0.35, -0.35, 0), (0.35, -0.35, 0), (0, 0.2, 0)],
                          triangles=[(0, 1, 2)])
            inset = 0.15
            self.amount = 0.1
            text = '+1'
        else:
            scale_size = 0.08
            self.model = Mesh(vertices=[(-0.35, -0.35, 0), (0.35, -0.35, 0), (0, 0.2, 0)],
                          triangles=[(0, 1, 2)])
            inset = 0.15
            self.amount = 0.1
            text = ''
        self.texture = 'white_cube'
        self.color = color.azure
        self.scale = (scale_size, scale_size, scale_size)  # Adjust size
        self.collider = 'box'  # Make it clickable

        # Rotate to match the direction
        if direction == 'up' or direction == 'out':
            self.rotation_z = 0
        elif direction == 'down' or direction == 'in':
            self.rotation_z = 180
        elif direction == 'left' or direction == 'rotate_left':
            self.rotation_z = -90
        elif direction == 'right' or direction == 'rotate_right':
            self.rotation_z = 90
        
        if text != '':
            self.text_entity = Text(
                text=text,
                parent=self,  
                position=(0, -inset, -0.01),
                origin=(0, 0),
                scale=10,
                color=color.white
            )
            self.text_entity.rotation_z = -self.rotation_z 


    def on_click(self):
        if '_' in self.direction:
            prefix = self.direction.split('_')[0]
            if prefix == 'rotate':
                if 'left' in self.direction:
                    rotate_full_arm(self.amount)
                else:
                    rotate_full_arm(-self.amount)
        else:
            process_ik_command(self.direction, self.amount)

class RehomeButton(Entity):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.parent = camera.ui
        self.buttons_visible = False

        self.rehome_button = Button(
            text='REHOME',
            parent=self,
            color=color.azure,
            scale=(0.15, 0.05),
            on_click=self.toggle_buttons
        )

        self.axis_buttons = []
        for i, axis in enumerate(['0', '1', '2', 'ALL']):
            if axis == 'ALL':
                scale = (0.12, 0.05)
                added_offset = 0.04
            else:
                scale = (0.05, 0.05)
                added_offset = 0
            btn = Button(
                text=axis,
                parent=self,
                color=color.white,
                text_color=color.black,
                scale=scale,
                position=(0.12+added_offset + i * 0.06, 0),
                enabled=False,
                on_click=Func(self.home_axis, axis)
            )
            self.axis_buttons.append(btn)

    def toggle_buttons(self):
        self.buttons_visible = not self.buttons_visible
        self.rehome_button.text = 'HIDE' if self.buttons_visible else 'REHOME'
        for btn in self.axis_buttons:
            btn.enabled = self.buttons_visible

    def home_axis(self, axis):
        print(f'homing {axis}')
        home_axis(axis)
        self.toggle_buttons()

joystick = Joystick(radius=0.1, position=(-0.55, -0.25))
vertical_joystick = VerticalJoystick(height=0.3, position=(-0.55, 0.2))
horizontal_slider = HorizontalSlider(width=0.5, position=(0, 0.4))

offset = 0.186  # adjust offset as needed
offset2 = 0.225  # adjust offset as needed
up_button = TriangularButton('up', parent=joystick, position=(0, offset), scale='big', color=color.lime)
down_button = TriangularButton('down', parent=joystick, position=(0, -offset), scale='big', color=color.lime)
left_button = TriangularButton('left', parent=joystick, position=(-offset, 0), scale='big', color=color.lime)
right_button = TriangularButton('right', parent=joystick, position=(offset, 0), scale='big', color=color.lime)

up_button_small = TriangularButton('up', parent=joystick, position=(0, offset2), scale='small', color=color.lime)
down_button_small = TriangularButton('down', parent=joystick, position=(0, -offset2), scale='small', color=color.lime)
left_button_small = TriangularButton('left', parent=joystick, position=(-offset2, 0), scale='small', color=color.lime)
right_button_small = TriangularButton('right', parent=joystick, position=(offset2, 0), scale='small', color=color.lime)

horiz_offset = 0.3
left_button = TriangularButton('rotate_left', parent=horizontal_slider, position=(-horiz_offset, 0), scale='smaller', color=color.lime)
right_button = TriangularButton('rotate_right', parent=horizontal_slider, position=(horiz_offset, 0), scale='smaller', color=color.lime)

vert_offset = 0.2
left_button = TriangularButton('out', parent=vertical_joystick, position=(0, vert_offset), scale='depth', color=color.lime)
right_button = TriangularButton('in', parent=vertical_joystick, position=(0, -vert_offset), scale='depth', color=color.lime)

rehome_button = RehomeButton(position=(-0.175, -0.455))

class ManipulatorNode(Node):
    def __init__(self):
        super().__init__('manipulator_node')
        self.publisher_ = self.create_publisher(RoverComms, '/manipulator_commands', 10)
        self.timer = self.create_timer(2, self.publish_message)  # publish every 0.1 seconds

    def publish_message(self):
        msg_command = command # global variable updated by sim app
        manipulator_msg = RoverComms()
        manipulator_msg.message_type = RoverComms.MANIPULATOR
        manipulator_msg.json_data = json.dumps({
            'status':'active',
            'data':msg_command
        })
        self.publisher_.publish(manipulator_msg)
        #self.get_logger().info(f'Published: "{manipulator_msg.json_data}"')

def main(args=None):
    # Ros: (on seperate thread)
    rclpy.init(args=args)
    manipulator_node = ManipulatorNode()
    executor = MultiThreadedExecutor()
    executor.add_node(manipulator_node)
    thread = Thread(target=executor.spin)
    thread.start()
    manipulator_node.get_logger().info("Spinned ROS2 Node . . .")
    # Sim:
    app.run()
    # Exit:
    try:
        pass
    finally:
        manipulator_node.destroy_node()
        executor.shutdown()

if __name__ == '__main__':
    main()



