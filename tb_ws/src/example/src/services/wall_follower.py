#!/usr/bin/env python3
"""
wall_follower.py — Следование вдоль левой стены
Использует данные /scan для контроля дистанции
"""

import rospy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan


class WallFollower:
    def __init__(self, target_distance=0.5, kp=0.8, speed=0.15):
        """
        Args:
            target_distance: float — целевое расстояние до стены (м)
            kp: float — коэффициент пропорциональности
            speed: float — линейная скорость (м/с)
        """
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.target_distance = target_distance
        self.kp = kp
        self.speed = speed
        
        self.is_active = False
        self.left_distance = 2.0
        self.right_distance = 2.0
        self.front_distance = 3.0
        
        rospy.Subscriber('/scan', LaserScan, self._scan_callback)
        rospy.loginfo(f"✅ WallFollower initialized (target={target_distance}m, kp={kp})")

    def _scan_callback(self, msg):
        """Callback для /scan — обновляет расстояния до стен"""
        if not self.is_active:
            return
        
        # Левая стена (индексы 80-100, примерно -90°)
        left_indices = slice(80, 100)
        left_ranges = msg.ranges[left_indices]
        left_ranges = [r for r in left_ranges if r > 0.1 and r < 10.0]
        if left_ranges:
            self.left_distance = min(left_ranges)
        
        # Правая стена (индексы -100 до -80, примерно +90°)
        right_indices = slice(-100, -80) if len(msg.ranges) >= 100 else slice(0, 20)
        right_ranges = msg.ranges[right_indices]
        right_ranges = [r for r in right_ranges if r > 0.1 and r < 10.0]
        if right_ranges:
            self.right_distance = min(right_ranges)
        
        # Передняя стена (индексы 0-10, примерно 0°)
        front_ranges = msg.ranges[0:10]
        front_ranges = [r for r in front_ranges if r > 0.1 and r < 10.0]
        if front_ranges:
            self.front_distance = min(front_ranges)

    def start(self):
        """Запускает режим следования вдоль стены"""
        self.is_active = True
        rospy.loginfo("🚀 WallFollower started")

    def stop(self):
        """Останавливает режим следования"""
        self.is_active = False
        twist = Twist()
        twist.linear.x = 0.0
        twist.angular.z = 0.0
        self.pub_vel.publish(twist)
        rospy.loginfo("⏹️ WallFollower stopped")

    def step(self):
        """
        Выполняет один шаг следования вдоль стены
        
        Returns:
            bool — True если нужно продолжать, False если препятствие
        """
        if not self.is_active:
            return False
        
        twist = Twist()
        
        # Проверка препятствия спереди
        if self.front_distance < 0.3:
            rospy.logwarn("⚠️ Obstacle detected! Stopping.")
            self.stop()
            return False
        
        # Ошибка по дистанции до левой стены
        error = self.target_distance - self.left_distance
        
        # Управление
        twist.linear.x = self.speed
        
        # Если слишком близко к левой стене — поворачиваем вправо
        # Если слишком далеко — поворачиваем влево
        twist.angular.z = self.kp * error
        
        # Ограничение угловой скорости
        max_angular = 0.8
        if abs(twist.angular.z) > max_angular:
            twist.angular.z = max_angular if twist.angular.z > 0 else -max_angular
        
        self.pub_vel.publish(twist)
        
        rospy.logdebug(f"🧱 Wall follow: left={self.left_distance:.2f}m, right={self.right_distance:.2f}m, front={self.front_distance:.2f}m")
        
        return True

    def get_distances(self):
        """
        Возвращает текущие расстояния до стен
        
        Returns:
            dict — {left, right, front}
        """
        return {
            'left': self.left_distance,
            'right': self.right_distance,
            'front': self.front_distance
        }

    def is_near_wall(self, distance=1.0):
        """
        Проверяет, находится ли робот на указанном расстоянии от левой стены
        
        Args:
            distance: float — порог расстояния (м)
            
        Returns:
            bool — True если расстояние до левой стены < порога
        """
        return self.left_distance < distance

    def is_exit_detected(self, threshold=1.5):
        """
        Проверяет, выехал ли робот из тоннеля
        (стена исчезла с обеих сторон)
        
        Args:
            threshold: float — порог расстояния (м)
            
        Returns:
            bool — True если выход обнаружен
        """
        return self.left_distance > threshold and self.right_distance > threshold
