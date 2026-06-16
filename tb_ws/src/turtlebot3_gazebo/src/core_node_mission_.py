#!/usr/bin/env python3
import rospy
import os
import time
import numpy as np
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Pose
from std_srvs.srv import Empty
from gazebo_msgs.srv import SpawnModel, DeleteModel

class ControlMission():
    def __init__(self):
        self.reset_proxy = rospy.ServiceProxy('/gazebo/reset_simulation', Empty)
        self.sub_odom = rospy.Subscriber('odom', Odometry, self.getOdom, queue_size = 1)
        self.rate = rospy.Rate(5)
        self.initial_pose = Pose()
        self.traffic_state = 0
        self.loadMissionModel()
        self.setTraffic()
        self.controlMission()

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
        model_dir_path = os.path.dirname(os.path.realpath(__file__))
        model_dir_path = model_dir_path.replace('/turtlebot3_gazebo/src',
                                              '/turtlebot3_gazebo/models/turtlebot3_autorace')

        turtlebot_dir_path = os.path.dirname(os.path.realpath(__file__))
        turtlebot_dir_path = turtlebot_dir_path.replace('/turtlebot3_gazebo/src',
                                                '/turtlebot3_gazebo/models/turtlebot3_burger/model.sdf')

        red_light_path = model_dir_path + '/traffic_light_red/model.sdf'
        red_light_model = open(red_light_path,'r')
        self.red_light_model = red_light_model.read()

        yellow_light_path = model_dir_path + '/traffic_light_yellow/model.sdf'
        yellow_light_model = open(yellow_light_path, 'r')
        self.yellow_light_model = yellow_light_model.read()

        green_light_path = model_dir_path + '/traffic_light_green/model.sdf'
        green_light_model = open(green_light_path, 'r')
        self.green_light_model = green_light_model.read()

        parking_model_path = model_dir_path + '/boxx_park/model.sdf'
        parking_model = open(parking_model_path, 'r')
        self.parking_model = parking_model.read()

    def setTraffic(self):
        rospy.wait_for_service('gazebo/spawn_sdf_model')
        spawn_model_prox = rospy.ServiceProxy('gazebo/spawn_sdf_model', SpawnModel)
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
            if self.traffic_state == 1:  # turn on yellow light
                rospy.wait_for_service('gazebo/spawn_sdf_model')
                spawn_model_prox = rospy.ServiceProxy('gazebo/spawn_sdf_model', SpawnModel)
                spawn_model_prox('traffic_light_yellow', self.yellow_light_model, "robotos_name_space", self.initial_pose, "world")
                del_model_prox = rospy.ServiceProxy('gazebo/delete_model', DeleteModel)
                del_model_prox('traffic_light_green')
                self.traffic_state = 2
                self.current_time = time.time()

            elif self.traffic_state == 2:
                if abs(self.current_time - time.time()) > 2:  # turn on red light after 3s.
                    rospy.wait_for_service('gazebo/spawn_sdf_model')
                    spawn_model_prox = rospy.ServiceProxy('gazebo/spawn_sdf_model', SpawnModel)
                    spawn_model_prox('traffic_light_red', self.red_light_model, "robotos_name_space",
                                     self.initial_pose, "world")
                    del_model_prox = rospy.ServiceProxy('gazebo/delete_model', DeleteModel)
                    del_model_prox('traffic_light_yellow')
                    self.traffic_state = 3
                    self.current_time = time.time()

            elif self.traffic_state == 3:
                if abs(self.current_time - time.time()) > 5:  # turn on green light after 5s.
                    rospy.wait_for_service('gazebo/spawn_sdf_model')
                    spawn_model_prox = rospy.ServiceProxy('gazebo/spawn_sdf_model', SpawnModel)
                    spawn_model_prox('traffic_light_green', self.green_light_model, "robotos_name_space",
                                     self.initial_pose, "world")
                    del_model_prox = rospy.ServiceProxy('gazebo/delete_model', DeleteModel)
                    del_model_prox('traffic_light_red')
                    self.traffic_state = 4

            self.rate.sleep()

def main():
    rospy.init_node('mission_control')
    try:
        controlmission = ControlMission()
    except rospy.ROSInterruptException:
        pass

if __name__ == '__main__':
    main()
