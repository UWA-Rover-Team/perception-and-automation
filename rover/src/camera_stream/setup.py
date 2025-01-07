from setuptools import setup
import os

package_name = 'camera_stream'

setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Include templates directory
        (os.path.join('share', package_name, 'templates'), ['templates/index.html']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='your_name',
    maintainer_email='your_email@example.com',
    description='Description of your package',
    license='License declaration',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'network_streamer_node = camera_stream.network_stream_node:main',
            'multicast_streamer_node = camera_stream.multicast_stream_node:main',
            'test_camera_stream_node = camera_stream.test_camera_stream:main'
        ],
    },
)
