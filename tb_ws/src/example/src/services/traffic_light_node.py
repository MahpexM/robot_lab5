#!/usr/bin/env python3
"""
traffic_light_node.py — Светофор работает по своему внутреннему циклу
Никаких триггеров от робота!
"""

import rospy
import time
import threading
from std_msgs.msg import Int32


class TrafficLightNode:
    def __init__(self):
        self.state = 'GREEN'
        self.STATES = {'GREEN': 0, 'YELLOW': 1, 'RED': 2}
        self.pub_state = rospy.Publisher('/traffic_state', Int32, queue_size=10)
        
        # Параметры цикла (реалистичные)
        self.GREEN_DURATION = 5.0
        self.YELLOW_DURATION = 0.5
        self.RED_DURATION = 4.0
        
        self.running = True
        self.thread = threading.Thread(target=self._cycle)
        self.thread.daemon = True
        self.thread.start()
        
        rospy.loginfo("🚦 TrafficLight: started autonomous cycle")
        self._publish_state()

    def _publish_state(self):
        self.pub_state.publish(Int32(data=self.STATES[self.state]))

    def _cycle(self):
        while self.running and not rospy.is_shutdown():
            # GREEN
            self.state = 'GREEN'
            self._publish_state()
            rospy.loginfo("🟢 GREEN")
            time.sleep(self.GREEN_DURATION)
            
            if not self.running:
                break
            
            # YELLOW
            self.state = 'YELLOW'
            self._publish_state()
            rospy.loginfo("🟡 YELLOW")
            time.sleep(self.YELLOW_DURATION)
            
            if not self.running:
                break
            
            # RED
            self.state = 'RED'
            self._publish_state()
            rospy.loginfo("🔴 RED")
            time.sleep(self.RED_DURATION)

    def stop(self):
        self.running = False
