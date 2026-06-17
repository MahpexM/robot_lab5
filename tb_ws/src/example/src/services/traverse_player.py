#!/usr/bin/env python3
"""
traverse_player.py — Движение по прямой с интерполяцией
Использует N точек из PositionBuffer (2, 4 или 5)
Строит прямую линию между первой и последней точкой
Фиксирует массив при создании (НЕ обновляется)
"""

import rospy
import math
from geometry_msgs.msg import Twist
from utils.angle_utils import normalize_angle


class TraversePlayer:
    def __init__(self, speed=0.15, kp_angular=0.8):
        """
        Args:
            speed: float — линейная скорость (м/с)
            kp_angular: float — коэффициент пропорциональности для угла
        """
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.speed = speed
        self.kp_angular = kp_angular
        
        # Фиксированный массив точек (устанавливается при вызове start)
        self.fixed_points = None
        self.is_active = False
        self.interpolation_steps = 20
        self.current_step = 0
        self.target_angle = 0.0
        
        rospy.loginfo(f"✅ TraversePlayer initialized (speed={speed}, kp={kp_angular})")

    def start(self, points, num_steps=20):
        """
        Запускает движение по интерполяции
        
        Args:
            points: list — список точек из PositionBuffer
            num_steps: int — количество шагов интерполяции
        
        Returns:
            bool — True если успешно запущен
        """
        if not points or len(points) < 2:
            rospy.logwarn("⚠️ Недостаточно точек для интерполяции")
            return False
        
        # ФИКСИРУЕМ массив точек (НЕ ОБНОВЛЯЕТСЯ)
        self.fixed_points = list(points)
        self.interpolation_steps = max(2, num_steps)
        self.current_step = 0
        self.is_active = True
        
        # Вычисляем целевую ориентацию (по первой и последней точке)
        first = self.fixed_points[0]
        last = self.fixed_points[-1]
        dx = last['x'] - first['x']
        dy = last['y'] - first['y']
        self.target_angle = math.atan2(dy, dx)
        
        rospy.loginfo(f"🚀 TraversePlayer started with {len(points)} points, target_angle={math.degrees(self.target_angle):.1f}°")
        rospy.loginfo(f"📌 Points FIXED (will not update): {len(points)} points")
        
        return True

    def step(self, current_theta):
        """
        Выполняет один шаг интерполяции
        
        Args:
            current_theta: float — текущая ориентация робота (рад)
            
        Returns:
            bool — True если движение завершено
        """
        if not self.is_active:
            return True
        
        if self.current_step >= self.interpolation_steps:
            self._stop()
            rospy.loginfo("✅ TraversePlayer: interpolation complete")
            return True
        
        # Вычисляем целевые координаты на шаге
        t = self.current_step / self.interpolation_steps
        first = self.fixed_points[0]
        last = self.fixed_points[-1]
        
        target_x = first['x'] + t * (last['x'] - first['x'])
        target_y = first['y'] + t * (last['y'] - first['y'])
        
        # Управление по углу
        error = normalize_angle(self.target_angle - current_theta)
        
        twist = Twist()
        twist.linear.x = self.speed
        twist.angular.z = self.kp_angular * error
        
        # Ограничение угловой скорости
        max_angular = 1.0
        if abs(twist.angular.z) > max_angular:
            twist.angular.z = max_angular if twist.angular.z > 0 else -max_angular
        
        self.pub_vel.publish(twist)
        
        rospy.logdebug(f"🔄 Step {self.current_step}/{self.interpolation_steps}, target_angle={math.degrees(self.target_angle):.1f}°, error={math.degrees(error):.1f}°")
        
        self.current_step += 1
        return False

    def _stop(self):
        """Останавливает робота и завершает режим"""
        twist = Twist()
        twist.linear.x = 0.0
        twist.angular.z = 0.0
        self.pub_vel.publish(twist)
        self.is_active = False

    def stop(self):
        """Принудительная остановка"""
        self._stop()
        rospy.loginfo("⏹️ TraversePlayer stopped")

    def is_running(self):
        """Возвращает True если активен"""
        return self.is_active

    def get_progress(self):
        """
        Возвращает прогресс интерполяции
        
        Returns:
            float — прогресс от 0.0 до 1.0
        """
        if self.interpolation_steps == 0:
            return 0.0
        return self.current_step / self.interpolation_steps
