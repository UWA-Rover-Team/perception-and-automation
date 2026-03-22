from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'rover_control_input'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'resources', 'images'),
        glob(os.path.join(package_name, 'resources', 'images', '*'))),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='agni',
    maintainer_email='agni.gango@gmail.com',
    description='Joystick-based subsystem selection and control',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'subsystem_select = rover_control_input.subsystem_select:main',
            'drivetrain_control = rover_control_input.drivetrain_control:main',
            'science_control = rover_control_input.science_control:main',
            'manipulator_control = rover_control_input.manipulator_control:main',
            'joystick_guide = rover_control_input.js_guide:main',
        ],
    },
)

