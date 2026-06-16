#!/usr/bin/env python3

import rospy
from time import time
from std_msgs.msg import Float64
from geometry_msgs.msg import Twist
from blobs_msgs.msg import BlobArray

class LineController:
    def __init__(self):
        rospy.init_node('line_control')
        
        # Публикация скорости
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        
        # Подписки
        rospy.Subscriber('/error_lane', Float64, self.cb_error)
        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        
        # Параметры PID для линии
        self.kp = 0.004
        self.ki = 0.000005
        self.integral = 0.0
        
        # Параметры светофора
        self.red_time = 0
        self.green_time = 0
        self.STOP_DURATION = 3.0      # Стоим 3 сек после красного
        self.GREEN_TIMEOUT = 0.5      # Зелёный действителен 0.5 сек
        
        # Флаг движения
        self.move_flag = True
        
        rospy.loginfo("🚦 Line control + traffic light started!")

    def cb_blob(self, msg):
        """Обработчик светофора из /new_blobs"""
        now = time()
        green = False
        red = False
        
        for blob in msg.blobs:
            if blob.id == 0:      # ЗЕЛЁНЫЙ
                green = True
                self.green_time = now
                rospy.loginfo(f"🟢 GREEN! (x={blob.pose.x}, y={blob.pose.y})")
                
            elif blob.id == 1:    # КРАСНЫЙ
                red = True
                self.red_time = now
                rospy.loginfo(f"🔴 RED! STOP!")
        
        # ЛОГИКА:
        # 1. Красный был замечен менее 3 сек назад → СТОП
        if self.red_time > 0 and (now - self.red_time) < self.STOP_DURATION:
            self.move_flag = False
            rospy.loginfo(f"⏹️ STOP! (red {now - self.red_time:.1f}s ago)")
            return
        
        # 2. Зелёный был замечен менее 0.5 сек назад → ЕДЕМ
        if self.green_time > 0 and (now - self.green_time) < self.GREEN_TIMEOUT:
            self.move_flag = True
            rospy.loginfo(f"🟢 MOVE! (green {now - self.green_time:.1f}s ago)")
            return
        
        # 3. Ничего не видим → стоим
        self.move_flag = False

    def cb_error(self, error):
        """Движение по линии (PID)"""
        velocity = Twist()
        
        if not self.move_flag:
            # СТОП
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0
            self.pub_vel.publish(velocity)
            return
        
        # Движение по линии
        proportional = self.kp * error.data
        self.integral += self.ki * error.data
        up = proportional + self.integral
        
        velocity.angular.z = up
        velocity.linear.x = 0.15 - 0.1 * abs(up)
        
        # Ограничения
        velocity.linear.x = max(0.0, min(0.2, velocity.linear.x))
        velocity.angular.z = max(-1.0, min(1.0, velocity.angular.z))
        
        self.pub_vel.publish(velocity)

if __name__ == '__main__':
    try:
        controller = LineController()
        rospy.spin()
    except rospy.ROSInterruptException:
        pass
