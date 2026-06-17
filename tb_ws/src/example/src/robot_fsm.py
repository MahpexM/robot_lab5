#!/usr/bin/env python3
"""
robot_fsm.py — Конечный автомат (ядро системы)
"""

import rospy
from controllers.line_follow_controller import LineFollowController
from controllers.traffic_controller import TrafficController
from controllers.parking_controller import ParkingController
from controllers.tunnel_controller import TunnelController
from services.traffic_light_node import TrafficLightNode


class RobotFSM:
    def __init__(self):
        rospy.init_node('robot_fsm')
        
        self.line_follow = LineFollowController()
        self.traffic = TrafficController()
        self.parking = ParkingController()
        self.tunnel = TunnelController()
        self.traffic_light = TrafficLightNode()
        
        self.STATES = {
            'LINE_FOLLOW': 0,
            'TRAFFIC': 1,
            'PARKING': 2,
            'TUNNEL': 3,
            'DONE': 4
        }
        
        self.current_state = self.STATES['LINE_FOLLOW']
        self.traffic_count = 0
        self.MAX_TRAFFIC = 1
        self.mission_complete = False
        self.rate = rospy.Rate(10)
        
        rospy.loginfo("🚦 RobotFSM initialized")

    def run(self):
        while not rospy.is_shutdown() and not self.mission_complete:
            
            if self.current_state == self.STATES['LINE_FOLLOW']:
                self.line_follow.run()
                
                # ПРЯМОЕ ИСПОЛЬЗОВАНИЕ МЕТОДОВ КОНТРОЛЛЕРОВ
                if self.traffic_count == 0 and self.traffic.is_detected():
                    rospy.loginfo("➡️ TRAFFIC detected")
                    self.current_state = self.STATES['TRAFFIC']
                
                elif self.traffic_count > 0 and self.parking.is_detected():
                    rospy.loginfo("➡️ PARKING sign detected")
                    self.current_state = self.STATES['PARKING']
                
                elif self.tunnel.is_detected():
                    rospy.loginfo("➡️ TUNNEL sign detected")
                    self.current_state = self.STATES['TUNNEL']
            
            elif self.current_state == self.STATES['TRAFFIC']:
                self.traffic.run()
                if self.traffic.is_green():
                    rospy.loginfo("🟢 GREEN! Moving on...")
                    self.traffic_count += 1
                    self.current_state = self.STATES['LINE_FOLLOW']
            
            elif self.current_state == self.STATES['PARKING']:
                self.parking.run()
                if self.parking.is_completed():
                    rospy.loginfo("✅ PARKING complete")
                    self.current_state = self.STATES['LINE_FOLLOW']
            
            elif self.current_state == self.STATES['TUNNEL']:
                self.tunnel.run()
                if self.tunnel.is_completed():
                    rospy.loginfo("✅ TUNNEL complete")
                    self.current_state = self.STATES['DONE']
            
            elif self.current_state == self.STATES['DONE']:
                rospy.loginfo("🏁 MISSION COMPLETE")
                self.line_follow.stop_robot()
                self.traffic_light.start_blinking()
                self.mission_complete = True
            
            self.rate.sleep()


if __name__ == '__main__':
    try:
        fsm = RobotFSM()
        fsm.run()
    except rospy.ROSInterruptException:
        pass
