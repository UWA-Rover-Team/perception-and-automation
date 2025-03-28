from setuptools import find_packages, setup

package_name = 'drive_controller'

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
            'drive_control = drive_controller.drive_control:main',
            'drive_serial = drive_controller.drive_serial:main',
            'manipulator_controller = drive_controller.manipulator_controller:main',
            'processing_node = drive_controller.processing_node:main',
        ],
    },
)
