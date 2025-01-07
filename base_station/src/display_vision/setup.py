from setuptools import find_packages, setup

package_name = 'display_vision'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='agni',
    maintainer_email='agni.gango@gmail.com',
    description='TODO: Package description',
    license='TODO: License declaration',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'network_stream_controller = display_vision.network_stream_controller:main',
            'multicast_stream_controller = display_vision.multicast_stream_controller:main',
            'camera_display_node = display_vision.camera_display:main'
        ],
    },
)
