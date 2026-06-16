#!/usr/bin/env python3
"""
Модуль: turn_controller.py
Описание: Поворот на месте по IMU
"""

import rospy
import math
from time import time
from sensor_msgs.msg import Imu
from geometry_msgs.msg import Twist

from controllers.base_controller import BaseController
from utils.angle_utils import get_angle_delta, rad_to_deg, deg_to_rad


class TurnController(BaseController):
    """Поворот на месте на заданный угол"""

    def __init__(self):
        super().__init__()

        rospy.Subscriber('/imu', Imu, self.cb_imu)

        self.current_heading = 0.0
        self.initial_heading = 0.0
        self.imu_available = False

        self.turn_active = False
        self.turn_completed = False
        self.target_angle = 0.0
        self.turn_speed = 0.5
        self.tolerance = deg_to_rad(5)
        self.turn_start_time = 0
        self.turn_timeout = 5.0

        rospy.loginfo("✅ TurnController инициализирован")

    def cb_imu(self, msg):
        q = msg.orientation
        self.current_heading = math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )
        self.imu_available = True

    def set_target(self, angle_deg, duration=0):
        """
        Устанавливает цель поворота

        Аргументы:
            angle_deg: float — угол в градусах (положительный = влево, отрицательный = вправо)
            duration: float — запасное время (если нет IMU)
        """
        self.target_angle = deg_to_rad(angle_deg)
        self.turn_active = True
        self.turn_completed = False
        self.initial_heading = self.current_heading
        self.turn_start_time = time()
        self.turn_timeout = duration if duration > 0 else 5.0
        rospy.loginfo(f"🔄 ПОВОРОТ: {angle_deg}° (скорость: {self.turn_speed})")

    def do_turn(self):
        """Выполняет поворот"""
        if not self.turn_active:
            return

        now = time()
        elapsed = now - self.turn_start_time
        velocity = Twist()

        # Проверяем завершение по IMU
        if self.imu_available:
            delta = get_angle_delta(self.initial_heading, self.current_heading)
            target = self.target_angle

            rospy.loginfo(f"🔄 Угол: {rad_to_deg(delta):.1f}° / {rad_to_deg(target):.0f}°")

            if abs(delta) >= abs(target) - self.tolerance:
                self.turn_completed = True
                self.turn_active = False
                rospy.loginfo("✅ ПОВОРОТ ЗАВЕРШЁН!")
                self.stop_robot()
                return

            # Продолжаем поворот
            velocity.linear.x = 0.0
            if target > 0:  # ВЛЕВО
                velocity.angular.z = self.turn_speed
            else:           # ВПРАВО
                velocity.angular.z = -self.turn_speed

        else:
            # Запасной вариант — по времени
            rospy.logwarn(f"⚠️ Нет IMU, поворот по времени... {elapsed:.1f}/{self.turn_timeout}")
            if elapsed > self.turn_timeout:
                self.turn_completed = True
                self.turn_active = False
                rospy.loginfo("✅ ПОВОРОТ ЗАВЕРШЁН (по таймеру)!")
                self.stop_robot()
                return

        self.pub_vel.publish(velocity)

    def is_completed(self):
        return self.turn_completed

    def is_active(self):
        return self.turn_active

    def reset(self):
        self.turn_active = False
        self.turn_completed = False
        self.target_angle = 0.0
        rospy.loginfo("🔄 Состояние поворота сброшено")
