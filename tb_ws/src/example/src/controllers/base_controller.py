#!/usr/bin/env python3
"""
Базовый контроллер с общими методами
"""

import rospy
from geometry_msgs.msg import Twist


class BaseController:
    """Базовый класс для всех контроллеров"""
    
    def __init__(self):
        # Публикация скорости (общая для всех)
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        
        # Общие параметры
        self.stop_flag = False
        
    def stop_robot(self):
        """Останавливает робота"""
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
        rospy.loginfo("🛑 Робот остановлен")
    
    def move_forward(self, speed=0.15):
        """Двигает робота вперёд"""
        velocity = Twist()
        velocity.linear.x = speed
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
    
    def turn(self, angular_speed=0.5, direction=1):
        """
        Поворачивает робота
        
        Аргументы:
            angular_speed: float — скорость поворота (рад/с)
            direction: int — 1 = влево, -1 = вправо
        """
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = direction * angular_speed
        self.pub_vel.publish(velocity)
