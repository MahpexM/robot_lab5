#!/usr/bin/env python3
import rospy
import os
import time
import numpy as np
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Pose
from std_srvs.srv import Empty
from gazebo_msgs.srv import SpawnModel, DeleteModel
from std_msgs.msg import Int32, Bool

class ControlMission():
    def __init__(self):
        rospy.init_node('core_node_mission', anonymous=True)
        
        self.reset_proxy = rospy.ServiceProxy('/gazebo/reset_simulation', Empty)
        self.sub_odom = rospy.Subscriber('/odom', Odometry, self.getOdom, queue_size=1)
        self.sub_trigger = rospy.Subscriber('/traffic_trigger', Bool, self.cb_traffic_trigger, queue_size=1)
        self.pub_traffic_state = rospy.Publisher('/traffic_state', Int32, queue_size=1)
        
        self.rate = rospy.Rate(5)
        self.initial_pose = Pose()
        self.traffic_state = 0
        self.trigger_received = False
        self.current_time = time.time()
        
        self.loadMissionModel()
        self.setTraffic()
        self.controlMission()

    def cb_traffic_trigger(self, msg):
        if msg.data and not self.trigger_received:
            self.trigger_received = True
            rospy.loginfo("🚦 ТРИГГЕР ПОЛУЧЕН! Начинаю переключение...")
            if self.traffic_state == 0 or self.traffic_state == 4:
                self.traffic_state = 1

    def getOdom(self, msg):
        pose_x = msg.pose.pose.position.x
        pose_y = msg.pose.pose.position.y
        if abs(pose_x + 1.226) < 0.02 and abs(pose_y) < 0.02 and self.traffic_state == 0:
            self.traffic_state = 1

        elif abs(pose_x + 1.75) < 0.15 and abs(pose_y - 1.45) < 0.02 and self.traffic_state == 4:
            self.traffic_state = 5

        elif abs(pose_x + 1.75) < 0.15 and pose_y < 1 and self.traffic_state == 6:
            self.traffic_state = 7
            self.current_time = time.time()

    def loadMissionModel(self):
        # Ищем правильный путь
        base_path = rospy.get_param('/turtlebot3_gazebo/models_path', '/home/sim/tb_ws/src/turtlebot3_gazebo/models/turtlebot3_autorace')
        
        red_light_path = base_path + '/traffic_light_red/model.sdf'
        with open(red_light_path, 'r') as f:
            self.red_light_model = f.read()

        yellow_light_path = base_path + '/traffic_light_yellow/model.sdf'
        with open(yellow_light_path, 'r') as f:
            self.yellow_light_model = f.read()

        green_light_path = base_path + '/traffic_light_green/model.sdf'
        with open(green_light_path, 'r') as f:
            self.green_light_model = f.read()

        parking_path = base_path + '/boxx_park/model.sdf'
        with open(parking_path, 'r') as f:
            self.parking_model = f.read()

    def setTraffic(self):
        rospy.wait_for_service('/gazebo/spawn_sdf_model')
        spawn_model_prox = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
        
        self.initial_pose.position.x = -1.44
        self.initial_pose.position.y = -0.47
        self.initial_pose.position.z = 0.05
        
        spawn_model_prox('traffic_light_green', self.green_light_model, "robotos_name_space", self.initial_pose, "world")
        
        parking_pose = Pose()
        parking_stop = np.random.rand()
        parking_pose.position.x = -0.03 if parking_stop < 0.5 else -0.4
        parking_pose.position.y = 0.173
        parking_pose.position.z = 0.03
        parking_pose.orientation.x = 0
        parking_pose.orientation.y = 0
        parking_pose.orientation.z = 0
        parking_pose.orientation.w = 1
        spawn_model_prox('praking_turtlebot3', self.parking_model, "robotos_name_space", parking_pose, "world")

    def controlMission(self):
        while not rospy.is_shutdown():
            if self.traffic_state == 1:
                rospy.wait_for_service('/gazebo/spawn_sdf_model')
                spawn_model_prox = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
                spawn_model_prox('traffic_light_yellow', self.yellow_light_model, "robotos_name_space", self.initial_pose, "world")
                del_model_prox = rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)
                del_model_prox('traffic_light_green')
                self.traffic_state = 2
                self.current_time = time.time()
                self.pub_traffic_state.publish(Int32(data=2))
                rospy.loginfo("🟡 ЖЁЛТЫЙ!")

            elif self.traffic_state == 2:
                if abs(self.current_time - time.time()) > 0.5:
                    rospy.wait_for_service('/gazebo/spawn_sdf_model')
                    spawn_model_prox = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
                    spawn_model_prox('traffic_light_red', self.red_light_model, "robotos_name_space", self.initial_pose, "world")
                    del_model_prox = rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)
                    del_model_prox('traffic_light_yellow')
                    self.traffic_state = 3
                    self.current_time = time.time()
                    self.pub_traffic_state.publish(Int32(data=3))
                    rospy.loginfo("🔴 КРАСНЫЙ!")

            elif self.traffic_state == 3:
                if abs(self.current_time - time.time()) > 3.0:
                    rospy.wait_for_service('/gazebo/spawn_sdf_model')
                    spawn_model_prox = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
                    spawn_model_prox('traffic_light_green', self.green_light_model, "robotos_name_space", self.initial_pose, "world")
                    del_model_prox = rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)
                    del_model_prox('traffic_light_red')
                    self.traffic_state = 4
                    self.trigger_received = False
                    self.pub_traffic_state.publish(Int32(data=4))
                    rospy.loginfo("🟢 ЗЕЛЁНЫЙ!")

            self.rate.sleep()


if __name__ == '__main__':
    try:
        ControlMission()
    except rospy.ROSInterruptException:
        pass