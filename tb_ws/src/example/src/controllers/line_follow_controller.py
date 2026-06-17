#!/usr/bin/env python3
"""
line_follow_controller.py — Следование по линии с PID-регулятором
Поддерживает левый bias при приближении к парковке
"""

import rospy
from std_msgs.msg import Float64
from geometry_msgs.msg import Twist
from .base_controller import BaseController


class LineFollowController(BaseController):
    def __init__(self):
        super().__init__()
        
        # PID параметры
        self.kp = 0.004
        self.ki = 0.000005
        self.kd = 0.0
        
        # Переменные PID
        self.integral = 0.0
        self.prev_error = 0.0
        
        # Bias (смещение влево при парковке)
        self.left_bias = 0.0
        self.parking_approach = False
        
        # Скорость
        self.base_speed = 0.1
        
        # Подписка на ошибку линии
        rospy.Subscriber('/error_lane', Float64, self._error_callback)
        
        rospy.loginfo("✅ LineFollowController initialized")

    def _error_callback(self, error_msg):
        """Callback для /error_lane — PID-регулятор"""
        if self.stop_flag:
            self.stop_robot()
            return
        
        error = error_msg.data
        
        # Применяем левый bias если активен
        error_corrected = error - self.left_bias
        
        # PID расчет
        proportional = self.kp * error_corrected
        self.integral += self.ki * error_corrected
        
        # Анти-виндап (ограничение интеграла)
        max_integral = 0.5
        if self.integral > max_integral:
            self.integral = max_integral
        elif self.integral < -max_integral:
            self.integral = -max_integral
        
        derivative = self.kd * (error_corrected - self.prev_error)
        self.prev_error = error_corrected
        
        control = proportional + self.integral + derivative
        
        # Отправка команды
        velocity = Twist()
        velocity.angular.z = control
        velocity.linear.x = self.base_speed - 0.1 * abs(control)
        velocity.linear.x = max(0.0, min(0.2, velocity.linear.x))
        
        self.pub_vel.publish(velocity)

    def set_left_bias(self, bias):
        """
        Устанавливает смещение влево (для парковки)
        
        Args:
            bias: float — величина смещения (0.0 = нет смещения)
        """
        self.left_bias = bias
        if bias > 0:
            rospy.loginfo(f"⬅️ Left bias set to {bias}")

    def enable_parking_approach(self, enable=True):
        """
        Включает/выключает режим приближения к парковке
        """
        self.parking_approach = enable
        if enable:
            self.set_left_bias(0.05)  # Смещение влево
            rospy.loginfo("🅿️ Parking approach mode enabled (left bias)")
        else:
            self.set_left_bias(0.0)
            rospy.loginfo("🅿️ Parking approach mode disabled")

    def is_near_parking(self):
        """Возвращает True если активен режим парковки"""
        return self.parking_approach

    def run(self):
        """Основной цикл (вызывается из FSM)"""
        rospy.sleep(0.01)  # Небольшая задержка
