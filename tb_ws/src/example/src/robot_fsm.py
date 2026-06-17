#!/usr/bin/env python3
"""
robot_fsm.py — Конечный автомат (ядро системы)
Hardcoded mission route.
"""

import rospy
from controllers.line_follow_controller import LineFollowController
from controllers.traffic_controller import TrafficController
from controllers.parking_controller import ParkingController
from controllers.tunnel_controller import TunnelController


class RobotFSM:
    def __init__(self):
        rospy.init_node('robot_fsm')
        
        self.line_follow = LineFollowController()
        self.traffic = TrafficController()
        self.parking = ParkingController()
        self.tunnel = TunnelController()
        
        # ===== HARDCODED MISSION PLAN =====
        self.mission_plan = [
            "traffic",
            "parking",
            "tunnel",
            "done"
        ]
        self.plan_index = 0
        # =================================

        self.STATES = {
            'LINE_FOLLOW': 0,
            'TRAFFIC': 1,
            'PARKING': 2,
            'TUNNEL': 3,
            'DONE': 4
        }
        
        self.current_state = self.STATES['LINE_FOLLOW']
        self.traffic_count = 0
        self.parking_completed = False
        self.mission_complete = False
        self.rate = rospy.Rate(10)
        
        rospy.loginfo("🚦 RobotFSM initialized with hardcoded route")
        rospy.loginfo(f"📋 Plan: {self.mission_plan}")

    def _get_next_step(self):
        if self.plan_index < len(self.mission_plan):
            return self.mission_plan[self.plan_index]
        return None

    def _advance_plan(self):
        self.plan_index += 1
        rospy.loginfo(f"📋 Plan advanced to index {self.plan_index}")

    def run(self):
        while not rospy.is_shutdown() and not self.mission_complete:
            
            if self.current_state == self.STATES['LINE_FOLLOW']:
                self.line_follow.run()
                
                next_step = self._get_next_step()
                if next_step is None:
                    rospy.loginfo("🏁 Plan complete – mission done")
                    self.current_state = self.STATES['DONE']
                    continue

                rospy.loginfo_throttle(2, f"📋 Next step: {next_step}")

                # ----- TRAFFIC -----
                if next_step == "traffic" and self.traffic_count == 0:
                    if self.traffic.is_detected():
                        rospy.loginfo("➡️ Starting TRAFFIC step")
                        self.current_state = self.STATES['TRAFFIC']
                    else:
                        rospy.logdebug_throttle(1, "⏳ Waiting for traffic light detection...")
                
                # ----- PARKING -----
                elif next_step == "parking" and self.traffic_count > 0 and not self.parking_completed:
                    if self.parking.is_detected():
                        rospy.loginfo("➡️ Starting PARKING step")
                        self.current_state = self.STATES['PARKING']
                    else:
                        rospy.logdebug_throttle(1, "⏳ Waiting for parking sign detection...")
                
                # ----- TUNNEL -----
                elif next_step == "tunnel" and self.parking_completed:
                    if self.tunnel.is_detected():
                        rospy.loginfo("➡️ Starting TUNNEL step")
                        self.current_state = self.STATES['TUNNEL']
                    else:
                        rospy.logdebug_throttle(1, "⏳ Waiting for tunnel sign detection...")
                
                elif next_step == "done":
                    rospy.loginfo("🏁 Plan says DONE")
                    self.current_state = self.STATES['DONE']
                    self._advance_plan()
                else:
                    rospy.logdebug_throttle(1, f"⏳ Waiting for condition for: {next_step}")
            
            # ----- TRAFFIC state -----
            elif self.current_state == self.STATES['TRAFFIC']:
                self.traffic.run()
                if self.traffic.is_green():
                    rospy.loginfo("🟢 GREEN! Moving on...")
                    self.traffic_count += 1
                    self._advance_plan()
                    self.current_state = self.STATES['LINE_FOLLOW']
            
            # ----- PARKING state -----
            elif self.current_state == self.STATES['PARKING']:
                self.parking.run()
                if self.parking.is_completed():
                    rospy.loginfo("✅ PARKING complete")
                    self.parking_completed = True
                    self._advance_plan()
                    self.current_state = self.STATES['LINE_FOLLOW']
            
            # ----- TUNNEL state -----
            elif self.current_state == self.STATES['TUNNEL']:
                self.tunnel.run()
                if self.tunnel.is_completed():
                    rospy.loginfo("✅ TUNNEL complete")
                    self._advance_plan()
                    self.current_state = self.STATES['LINE_FOLLOW']
            
            # ----- DONE state -----
            elif self.current_state == self.STATES['DONE']:
                rospy.loginfo("🏁 MISSION COMPLETE")
                self.line_follow.stop_robot()
                self.mission_complete = True
            
            self.rate.sleep()


if __name__ == '__main__':
    try:
        fsm = RobotFSM()
        fsm.run()
    except rospy.ROSInterruptException:
        pass