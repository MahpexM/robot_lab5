#!/usr/bin/env python3
"""
traffic_controller.py — Реагирует на состояние светофора
Никаких триггеров!
"""

import rospy
from std_msgs.msg import Int32
from .base_controller import BaseController


class TrafficController(BaseController):
    def __init__(self):
        super().__init__()
        rospy.Subscriber('/traffic_state', Int32, self._state_callback)
        self.traffic_completed = False
        rospy.loginfo("✅ TrafficController: waiting for traffic light")

    def _state_callback(self, msg):
        state = msg.data
        
        if self.traffic_completed:
            return
        
        if state == 0:  # GREEN
            self.stop_flag = False
            rospy.loginfo("🟢 GREEN → GO")
            self.traffic_completed = True
        elif state == 1:  # YELLOW
            self.stop_flag = True
            rospy.loginfo("🟡 YELLOW → decelerate")
        elif state == 2:  # RED
            self.stop_flag = True
            rospy.loginfo("🔴 RED → STOP")

    def is_green(self):
        return self.traffic_completed

    def run(self):
        if self.stop_flag:
            self.stop_robot()
        rospy.sleep(0.01)
