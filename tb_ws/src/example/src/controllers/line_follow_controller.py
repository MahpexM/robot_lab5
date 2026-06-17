#!/usr/bin/env python3
"""
line_follow_controller.py — Follow line with PID, respects brake_override.
Includes recovery mode if error_lane messages stop.
"""

import rospy
from std_msgs.msg import Float64, Bool
from geometry_msgs.msg import Twist
from .base_controller import BaseController
from config.robot_config import (
    LINE_FOLLOW_BASE_SPEED,
    LINE_FOLLOW_MAX_SPEED,
    LINE_FOLLOW_SPEED_REDUCTION,
    LINE_FOLLOW_KP,
    LINE_FOLLOW_KI,
    LINE_FOLLOW_KD,
    LINE_FOLLOW_ERROR_TIMEOUT,
)


class LineFollowController(BaseController):
    def __init__(self):
        super().__init__()
        
        self.kp = LINE_FOLLOW_KP
        self.ki = LINE_FOLLOW_KI
        self.kd = LINE_FOLLOW_KD
        
        self.integral = 0.0
        self.prev_error = 0.0
        self.left_bias = 0.0
        self.parking_approach = False
        self.base_speed = LINE_FOLLOW_BASE_SPEED
        self.max_speed = LINE_FOLLOW_MAX_SPEED
        self.speed_reduction = LINE_FOLLOW_SPEED_REDUCTION
        
        self.emergency_stop = False
        self.brake_override = False
        
        # Line recovery
        self.last_error_time = rospy.get_time()
        self.error_timeout = LINE_FOLLOW_ERROR_TIMEOUT
        self.has_error = False  # at least one error received
        
        rospy.Subscriber('/robot/emergency_stop', Bool, self._emergency_callback)
        rospy.Subscriber('/robot/brake_override', Bool, self._brake_override_callback)
        rospy.Subscriber('/error_lane', Float64, self._error_callback)
        
        rospy.loginfo("✅ LineFollowController initialized with recovery mode")

    def _emergency_callback(self, msg):
        self.emergency_stop = msg.data
        if self.emergency_stop:
            rospy.logwarn("🛑 Emergency stop activated")
        else:
            rospy.loginfo("✅ Emergency stop released")
            # Reset integral to avoid windup after stop
            self.integral = 0.0
            self.prev_error = 0.0

    def _brake_override_callback(self, msg):
        self.brake_override = msg.data
        if self.brake_override:
            rospy.logwarn("🔧 Brake override active")
        else:
            rospy.loginfo("✅ Brake override released")
            # Reset integral to avoid windup
            self.integral = 0.0
            self.prev_error = 0.0

    def _error_callback(self, error_msg):
        self.last_error_time = rospy.get_time()
        self.has_error = True
        error = error_msg.data
        # Only process if not emergency or brake override
        if self.emergency_stop or self.brake_override:
            self.stop_robot()
            return
        
        if self.stop_flag:
            self.stop_robot()
            return
        
        # Apply bias
        error_corrected = error - self.left_bias
        
        # PID
        proportional = self.kp * error_corrected
        self.integral += self.ki * error_corrected
        # Anti-windup
        max_integral = 0.5
        if self.integral > max_integral:
            self.integral = max_integral
        elif self.integral < -max_integral:
            self.integral = -max_integral
        
        derivative = self.kd * (error_corrected - self.prev_error)
        self.prev_error = error_corrected
        control = proportional + self.integral + derivative
        
        velocity = Twist()
        velocity.angular.z = control
        # Reduce speed slightly when error is large to stay on line
        speed_factor = 1.0 - 0.1 * min(1.0, abs(error_corrected) / 0.5)
        velocity.linear.x = self.base_speed * speed_factor
        velocity.linear.x = max(0.0, min(self.max_speed, velocity.linear.x))
        self.pub_vel.publish(velocity)

    def run(self):
        # Recovery mode: if no error for a while, try to find line by turning slowly
        if self.has_error and (rospy.get_time() - self.last_error_time > self.error_timeout):
            if not (self.emergency_stop or self.brake_override):
                rospy.logwarn_throttle(1, "🔄 Line lost – searching...")
                # Gently turn to re‑acquire line
                velocity = Twist()
                velocity.linear.x = 0.05
                velocity.angular.z = 0.2  # gentle turn
                self.pub_vel.publish(velocity)
                return
        # If we haven't received any error yet, just wait.
        if not self.has_error:
            rospy.logdebug_throttle(1, "⏳ Waiting for first error_lane message...")
        rospy.sleep(0.01)

    def set_left_bias(self, bias):
        self.left_bias = bias
        if bias > 0:
            rospy.loginfo(f"⬅️ Left bias set to {bias}")

    def enable_parking_approach(self, enable=True):
        self.parking_approach = enable
        if enable:
            self.set_left_bias(0.05)
            rospy.loginfo("🅿️ Parking approach mode enabled (left bias)")
        else:
            self.set_left_bias(0.0)
            rospy.loginfo("🅿️ Parking approach mode disabled")

    def is_near_parking(self):
        return self.parking_approach