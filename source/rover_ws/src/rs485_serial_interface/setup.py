from setuptools import setup
from glob import glob
import os

package_name = 'rs485_serial_interface'

setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob(os.path.join('launch', '*'))),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    author='agni',
    author_email='agni.gango@gmail.com',
    maintainer='agni',
    maintainer_email='agni.gango@gmail.com',
    description='RS485 serial interface bridge for rover motor communication',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'drivetrain_rs485_out=rs485_serial_interface.drivetrain_control_out:main',
               'rs485_service=rs485_serial_interface.rs485_service_node:main',
        ],
    },
)
