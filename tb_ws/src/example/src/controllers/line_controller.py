#!/usr/bin/env python3
"""
Контроллер движения по линии (PID)
"""

import rospy
from std_msgs.msg import Float64
from geometry_msgs.msg import Twist

from controllers.base_controller import BaseController


class LineController(BaseController):
    """Управление движением по линии с PID-регулятором"""
    
    def __init__(self):
        super().__init__()
        
        # Подписка на ошибку линии
        rospy.Subscriber('/error_lane', Float64, self.cb_error)
        
        # PID-параметры
        self.kp = 0.004          # Пропорциональный коэффициент
        self.ki = 0.000005       # Интегральный коэффициент
        self.integral = 0.0      # Накопленная ошибка
        
        self.max_linear_speed = 0.2
        self.min_linear_speed = 0.0
        self.base_linear_speed = 0.15
        
        rospy.loginfo("✅ LineController инициализирован")
    
    def cb_error(self, error):
        """
        Обработчик ошибки линии
        
        Топик: /error_lane
        Тип: Float64
        """
        # Если движение запрещено — стоим
        if self.stop_flag:
            self.stop_robot()
            return
        
        # PID-регулятор
        proportional = self.kp * error.data
        self.integral += self.ki * error.data
        control = proportional + self.integral
        
        # Расчёт скоростей
        velocity = Twist()
        velocity.angular.z = control
        velocity.linear.x = self.base_linear_speed - 0.1 * abs(control)
        
        # Ограничения
        velocity.linear.x = max(self.min_linear_speed, min(self.max_linear_speed, velocity.linear.x))
        velocity.angular.z = max(-1.0, min(1.0, velocity.angular.z))
        
        # Отправка команды
        self.pub_vel.publish(velocity)