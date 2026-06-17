#!/usr/bin/env python3
import rospy
import time
from geometry_msgs.msg import Pose
from gazebo_msgs.srv import SpawnModel, DeleteModel
from std_msgs.msg import Int32
from config.robot_config import (
    TRAFFIC_GREEN_DURATION,
    TRAFFIC_YELLOW_DURATION,
    TRAFFIC_RED_DURATION,
)

class TrafficLightMission:
    def __init__(self):
        rospy.init_node('core_node_mission', anonymous=True)
        self.pub = rospy.Publisher('/traffic_state', Int32, queue_size=10)
        self.spawn = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
        self.delete = rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)

        base = rospy.get_param('/turtlebot3_gazebo/models_path',
                               '/home/sim/tb_ws/src/turtlebot3_gazebo/models/turtlebot3_autorace')
        with open(base + '/traffic_light_green/model.sdf', 'r') as f: self.green_model = f.read()
        with open(base + '/traffic_light_yellow/model.sdf', 'r') as f: self.yellow_model = f.read()
        with open(base + '/traffic_light_red/model.sdf', 'r') as f: self.red_model = f.read()

        self.pose = Pose()
        self.pose.position.x = -1.44
        self.pose.position.y = -0.47
        self.pose.position.z = 0.05

        rospy.wait_for_service('/gazebo/spawn_sdf_model')
        self._spawn_green()
        rospy.loginfo("🟢 SWITCHING TO GREEN (external)")
        self.pub.publish(Int32(data=0))
        self.rate = rospy.Rate(10)
        self.cycle()

    def _spawn_green(self):
        self.delete('traffic_light_red')
        self.spawn('traffic_light_green', self.green_model, "robotos_name_space", self.pose, "world")

    def _spawn_yellow(self):
        self.delete('traffic_light_green')
        self.spawn('traffic_light_yellow', self.yellow_model, "robotos_name_space", self.pose, "world")

    def _spawn_red(self):
        self.delete('traffic_light_yellow')
        self.spawn('traffic_light_red', self.red_model, "robotos_name_space", self.pose, "world")

    def cycle(self):
        while not rospy.is_shutdown():
            # GREEN phase
            rospy.loginfo(f"🟢 SWITCHING TO GREEN (external) – {TRAFFIC_GREEN_DURATION}s")
            self.pub.publish(Int32(data=0))
            self._spawn_green()
            self._countdown(TRAFFIC_GREEN_DURATION, "GREEN")

            # YELLOW phase
            rospy.loginfo(f"🟡 SWITCHING TO YELLOW (external) – {TRAFFIC_YELLOW_DURATION}s")
            self.pub.publish(Int32(data=1))
            self._spawn_yellow()
            self._countdown(TRAFFIC_YELLOW_DURATION, "YELLOW")

            # RED phase
            rospy.loginfo(f"🔴 SWITCHING TO RED (external) – {TRAFFIC_RED_DURATION}s")
            self.pub.publish(Int32(data=2))
            self._spawn_red()
            self._countdown(TRAFFIC_RED_DURATION, "RED")

    def _countdown(self, duration, color):
        t = duration
        while t > 0 and not rospy.is_shutdown():
            rospy.loginfo(f"{color} remaining: {t:.1f}s")
            time.sleep(1.0)
            t -= 1.0
        rospy.loginfo(f"{color} phase ended")

if __name__ == '__main__':
    try:
        TrafficLightMission()
    except rospy.ROSInterruptException:
        pass