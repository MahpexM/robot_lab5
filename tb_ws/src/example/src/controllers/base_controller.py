#!/usr/bin/env python3
"""
base_controller.py — Базовый класс для всех контроллеров
"""

import rospy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan


class BaseController:
    def __init__(self):
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.stop_flag = False
        self.obstacle_stop_distance = 0.2  # meters

        # Subscribe to scan for obstacle detection
        self.front_distance = 3.0
        rospy.Subscriber('/scan', LaserScan, self._scan_callback)

        rospy.logdebug("BaseController initialized")

    def _scan_callback(self, msg):
        """Update front distance from laser scan"""
        front_ranges = msg.ranges[0:30] + msg.ranges[-30:]
        front_ranges = [r for r in front_ranges if 0.1 < r < 10.0]
        if front_ranges:
            self.front_distance = min(front_ranges)

    def check_obstacle(self):
        """Stop if obstacle closer than threshold"""
        if self.front_distance < self.obstacle_stop_distance:
            if not self.stop_flag:
                rospy.logwarn(f"🛑 Obstacle at {self.front_distance:.2f}m, stopping!")
            self.stop_robot()
            return True
        return False

    def stop_robot(self):
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
        self.stop_flag = True
        rospy.logdebug("🛑 Robot stopped")

    def move_forward(self, speed=0.15):
        if self.check_obstacle():
            return
        velocity = Twist()
        velocity.linear.x = speed
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
        self.stop_flag = False

    def move_backward(self, speed=0.08):
        velocity = Twist()
        velocity.linear.x = -abs(speed)
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
        self.stop_flag = False

    def turn(self, angular_speed=0.5, direction=1):
        if self.check_obstacle():
            return
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = direction * angular_speed
        self.pub_vel.publish(velocity)
        self.stop_flag = False

    def set_velocity(self, linear, angular):
        if self.check_obstacle():
            return
        velocity = Twist()
        velocity.linear.x = linear
        velocity.angular.z = angular
        self.pub_vel.publish(velocity)
        self.stop_flag = False

    def is_stopped(self):
        return self.stop_flag