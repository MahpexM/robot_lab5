#!/usr/bin/env python3
"""
core_node_mission.py — External traffic light spawner (MASTER).
Waits for at least one slave (robot) to call the /traffic_master_ready service,
then starts the traffic light cycle with countdown logging.
Uses config for durations.
"""

import rospy
import time
import threading
from geometry_msgs.msg import Pose
from gazebo_msgs.srv import SpawnModel, DeleteModel
from std_msgs.msg import Int32
from std_srvs.srv import Empty, EmptyResponse
from config.robot_config import (
    TRAFFIC_GREEN_DURATION,
    TRAFFIC_YELLOW_DURATION,
    TRAFFIC_RED_DURATION,
    TRAFFIC_CYCLE_OFFSET,
)


class TrafficLightMission:
    def __init__(self):
        rospy.init_node('core_node_mission', anonymous=True)

        # Advertise service for slaves to call when ready
        self.slave_ready = False
        self.srv = rospy.Service('/traffic_master_ready', Empty, self._slave_ready_cb)
        rospy.loginfo("🔌 Master waiting for slave to call /traffic_master_ready...")

        # Wait for Gazebo services
        rospy.wait_for_service('/gazebo/spawn_sdf_model')
        rospy.wait_for_service('/gazebo/delete_model')
        self.spawn = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
        self.delete = rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)

        self.pub = rospy.Publisher('/traffic_state', Int32, queue_size=10)

        # Load models
        base = rospy.get_param('/turtlebot3_gazebo/models_path',
                               '/home/sim/tb_ws/src/turtlebot3_gazebo/models/turtlebot3_autorace')
        with open(base + '/traffic_light_green/model.sdf', 'r') as f:
            self.green_model = f.read()
        with open(base + '/traffic_light_yellow/model.sdf', 'r') as f:
            self.yellow_model = f.read()
        with open(base + '/traffic_light_red/model.sdf', 'r') as f:
            self.red_model = f.read()

        # Fixed pose
        self.pose = Pose()
        self.pose.position.x = -1.44
        self.pose.position.y = -0.47
        self.pose.position.z = 0.05

        # Apply offset if any
        if TRAFFIC_CYCLE_OFFSET > 0:
            rospy.loginfo(f"⏳ Traffic light cycle offset: {TRAFFIC_CYCLE_OFFSET}s")
            time.sleep(TRAFFIC_CYCLE_OFFSET)

        # Wait until at least one slave calls the service
        # The service callback will set self.slave_ready = True
        rospy.loginfo("⏳ Waiting for slave connection...")
        while not self.slave_ready and not rospy.is_shutdown():
            rospy.sleep(0.1)

        rospy.loginfo("✅ Slave connected – starting traffic light cycle.")
        # Start with GREEN
        self._spawn_green()
        rospy.loginfo(f"🟢 SWITCHING TO GREEN (master) – {TRAFFIC_GREEN_DURATION}s")
        self.pub.publish(Int32(data=0))
        # Start the infinite cycle
        self.cycle()

    def _slave_ready_cb(self, req):
        self.slave_ready = True
        rospy.loginfo("📡 Slave ready signal received.")
        return EmptyResponse()

    def _spawn_green(self):
        self.delete('traffic_light_red')
        self.spawn('traffic_light_green', self.green_model, "robotos_name_space", self.pose, "world")

    def _spawn_yellow(self):
        self.delete('traffic_light_green')
        self.spawn('traffic_light_yellow', self.yellow_model, "robotos_name_space", self.pose, "world")

    def _spawn_red(self):
        self.delete('traffic_light_yellow')
        self.spawn('traffic_light_red', self.red_model, "robotos_name_space", self.pose, "world")

    def _countdown(self, duration, color):
        """Log remaining time every second for the given phase."""
        t = duration
        while t > 0 and not rospy.is_shutdown():
            rospy.loginfo(f"{color} remaining: {t:.1f}s")
            time.sleep(1.0)
            t -= 1.0
        rospy.loginfo(f"{color} phase ended")

    def cycle(self):
        while not rospy.is_shutdown():
            # GREEN phase
            rospy.loginfo(f"🟢 SWITCHING TO GREEN (master) – {TRAFFIC_GREEN_DURATION}s")
            self.pub.publish(Int32(data=0))
            self._spawn_green()
            self._countdown(TRAFFIC_GREEN_DURATION, "🟢 GREEN")

            # YELLOW phase
            rospy.loginfo(f"🟡 SWITCHING TO YELLOW (master) – {TRAFFIC_YELLOW_DURATION}s")
            self.pub.publish(Int32(data=1))
            self._spawn_yellow()
            self._countdown(TRAFFIC_YELLOW_DURATION, "🟡 YELLOW")

            # RED phase
            rospy.loginfo(f"🔴 SWITCHING TO RED (master) – {TRAFFIC_RED_DURATION}s")
            self.pub.publish(Int32(data=2))
            self._spawn_red()
            self._countdown(TRAFFIC_RED_DURATION, "🔴 RED")


if __name__ == '__main__':
    try:
        TrafficLightMission()
    except rospy.ROSInterruptException:
        pass