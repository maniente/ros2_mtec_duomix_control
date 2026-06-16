from setuptools import setup

package_name = 'mtec_duomix_control'

setup(
    name=package_name,
    version='1.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='maniente',
    maintainer_email='maniente@todo.todo',
    description='ROS 2 control package for m-tec duo-mix 3DCP+ pump using OPC-UA',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'duomix_node = mtec_duomix_control.duomix_node:main',
            'duomix_teleop = mtec_duomix_control.duomix_teleop:main',
        ],
    },
)
