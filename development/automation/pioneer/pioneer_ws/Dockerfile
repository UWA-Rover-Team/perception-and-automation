# ref1: https://aleksandarhaber.com/how-to-create-and-run-ros2-packages-in-docker-containers-from-scratch/
# ref2: https://automaticaddison.com/the-complete-guide-to-docker-for-ros-2-jazzy-projects/#Write_a_Dockerfile_From_Scratch

ARG ROS_DISTRO=humble

FROM osrf/ros:${ROS_DISTRO}-desktop

ENV ROS_DISTRO=${ROS_DISTRO}
ENV WORKSPACE=pioneer_ws

SHELL ["/bin/bash", "-c"]

WORKDIR /app

# RUN useradd -ms /bin/bash pioneer

USER root

# Install development tools and libraries
RUN apt-get update -q && \
    apt-get upgrade -yq && \
    apt-get install -yq --no-install-recommends apt-utils wget curl git build-essential \
    vim sudo lsb-release locales bash-completion \
    x11-apps xauth libserial-dev make g++ doxygen jstest-gtk libboost-all-dev libyaml-cpp-dev \
    net-tools iproute2 -y

# Install python tools and other utilities
RUN apt-get install -y iputils-ping usbutils \
    python3-argcomplete python3-colcon-common-extensions python3-pip python3-rosdep python3-vcstool

# Update rosdep for managing dependencies
RUN rosdep update && \
    echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc 

# Install ROS 2 packages
RUN apt-get install -y \
    ros-${ROS_DISTRO}-rviz2 \
    ros-${ROS_DISTRO}-sick-scan-xd \
    ros-${ROS_DISTRO}-depthai-ros \
    ros-${ROS_DISTRO}-rtabmap-ros \
    ros-${ROS_DISTRO}-teleop-twist-joy \
    ros-${ROS_DISTRO}-joy-linux 

# Install graphics driver for openGL support
RUN apt-get install -y software-properties-common && \
    add-apt-repository ppa:kisak/kisak-mesa

# Install AriaCoda (for Pioneer control)
RUN git clone https://github.com/reedhedges/AriaCoda.git
RUN cd AriaCoda && make && make install

# Remove cache to reduce image size
RUN apt-get autoremove -y && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# # copy local packages and give ownership to pioneer user
# COPY --chown=pioneer:pioneer --chmod=700 src ${WORKSPACE}/src

# Create workspace and copy existing sources
RUN mkdir -p ${WORKSPACE}/src
COPY src ${WORKSPACE}/src

# Clone external repositories
RUN cd ${WORKSPACE}/src && \
    git clone --recurse-submodules https://github.com/HesaiTechnology/HesaiLidar_ROS_2.0.git && \
    git clone --recursive https://github.com/rsasaki0109/lidarslam_ros2

# Install dependencies using rosdep
RUN rosdep install --from-paths ${WORKSPACE}/src --ignore-src -r -y

# Build the workspace
RUN /bin/bash -c "source /opt/ros/${ROS_DISTRO}/setup.bash && cd ${WORKSPACE} && colcon build"

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# # give permission to pioneer user and access to serial ports
# RUN chown -R pioneer ${WORKSPACE}
# RUN gpasswd --add pioneer dialout

# USER pioneer

ENTRYPOINT ["/entrypoint.sh"]

CMD ["/bin/bash"]