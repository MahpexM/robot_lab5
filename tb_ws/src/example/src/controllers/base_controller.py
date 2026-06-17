#!/usr/bin/env python3
"""
base_controller.py — Базовый класс для всех контроллеров
Содержит общие методы: stop_robot, move_forward, turn
"""

import rospy
from geometry_msgs.msg import Twist


class BaseController:
    def __init__(self):
        """Инициализация базового контроллера"""
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.stop_flag = False
        rospy.logdebug("BaseController initialized")
		return


    def stop_robot(self):
        """Полная остановка робота"""
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
        rospy.logdebug("🛑 Robot stopped")
		return


    def move_forward(self, speed=0.15):
        """Движение вперед с заданной скоростью"""
        velocity = Twist()
        velocity.linear.x = speed
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
		return


    def move_backward(self, speed=0.08):
        """Движение назад с заданной скоростью"""
        velocity = Twist()
        velocity.linear.x = -abs(speed)
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
		return


    def turn(self, angular_speed=0.5, direction=1):
        """
        Поворот на месте
        
        Args:
            angular_speed: float — угловая скорость (рад/с)
            direction: int — 1 = влево, -1 = вправо
        """
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = direction * angular_speed
        self.pub_vel.publish(velocity)
		return


    def set_velocity(self, linear, angular):
        """Прямая установка скоростей"""
        velocity = Twist()
        velocity.linear.x = linear
        velocity.angular.z = angular
        self.pub_vel.publish(velocity)
		return


    def is_stopped(self):
        """Возвращает статус остановки"""
        return self.stop_flag
