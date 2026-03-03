from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'rover_control_outputs'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py'))
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='agni',
    maintainer_email='agni.gango@gmail.com',
    description='CAN converters for rover subsystems (drivetrain, science, manipulator)',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'drivetrain_control_out=rover_control_outputs.drivetrain_control_out:main',
            'manip_control_out=rover_control_outputs.manip_control_out:main',
            # 'science_control_out=rover_control_outputs.science_control_out:main',
        ],
    },
)
