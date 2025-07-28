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

# general or development packages
RUN apt-get update -q && \
    apt-get upgrade -yq && \
    apt-get install -yq --no-install-recommends apt-utils wget curl git build-essential \
    vim sudo lsb-release locales bash-completion x11-apps xauth \
    libserial-dev make g++ doxygen jstest-gtk

RUN apt-get install -y iputils-ping usbutils \
    python3-argcomplete python3-colcon-common-extensions python3-pip python3-rosdep python3-vcstool

RUN rosdep update && \
    echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc 

# ROS 2 packages
RUN apt-get install -y \
    ros-${ROS_DISTRO}-rviz2 \
    ros-${ROS_DISTRO}-sick-scan-xd \
    ros-${ROS_DISTRO}-depthai-ros \
    ros-${ROS_DISTRO}-rtabmap-ros \
    ros-${ROS_DISTRO}-teleop-twist-joy \
    ros-${ROS_DISTRO}-joy-linux 

# graphics driver
RUN apt-get install -y software-properties-common && \
    add-apt-repository ppa:kisak/kisak-mesa

# AriaCoda (pioneer control)
RUN git clone https://github.com/reedhedges/AriaCoda.git
RUN cd AriaCoda && make && make install

RUN apt-get autoremove -y && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# # copy local packages and give ownership to pioneer user
# COPY --chown=pioneer:pioneer --chmod=700 src ${WORKSPACE}/src

COPY src ${WORKSPACE}/src

#RUN cd ${WORKSPACE} && \
#    colcon build

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# # give permission to pioneer user and access to serial ports
# RUN chown -R pioneer ${WORKSPACE}
# RUN gpasswd --add pioneer dialout

# USER pioneer

ENTRYPOINT ["/entrypoint.sh"]

CMD ["/bin/bash"]