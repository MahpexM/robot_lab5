#!/usr/bin/env python3
"""
position_buffer.py — Кольцевой буфер позиций
Записывает позиции из /odom с интервалом 1 секунда
Хранит последние 5 точек
"""

import rospy
import math
from collections import deque
from nav_msgs.msg import Odometry


class PositionBuffer:
    def __init__(self, buffer_size=5, interval=1.0):
        """
        Args:
            buffer_size: int — максимальное количество точек (по умолчанию 5)
            interval: float — интервал записи в секундах (по умолчанию 1.0)
        """
        self.buffer = deque(maxlen=buffer_size)
        self.interval = interval
        self.last_record = 0.0
        self.current_heading = 0.0
        self.current_x = 0.0
        self.current_y = 0.0
        self.is_initialized = False

        rospy.Subscriber('/odom', Odometry, self._odom_callback)
        rospy.loginfo(f"✅ PositionBuffer initialized (size={buffer_size}, interval={interval}s)")
        return

    def _odom_callback(self, msg):
        """Callback для /odom — записывает позиции с интервалом"""
        now = rospy.get_time()
        
        # Обновляем текущие значения всегда
        pose = msg.pose.pose
        self.current_x = pose.position.x
        self.current_y = pose.position.y
        self.current_heading = self._get_yaw(pose.orientation)
        self.is_initialized = True
        
        # Записываем в буфер только с интервалом
        if now - self.last_record >= self.interval:
            self.buffer.append({
                'x': self.current_x,
                'y': self.current_y,
                'theta': self.current_heading,
                'time': now
            })
            self.last_record = now
            rospy.logdebug(f"📝 Position recorded: ({self.current_x:.2f}, {self.current_y:.2f})")
        return


    def _get_yaw(self, orientation):
        """Извлекает yaw (рысканье) из кватерниона"""
        q = orientation
        return math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )


    def get_recent_path(self):
        """
        Возвращает все точки из буфера в порядке записи
        
        Returns:
            list — список словарей {x, y, theta, time}
        """
        return list(self.buffer)


    def get_last_n_points(self, n):
        """
        Возвращает последние N точек из буфера
        
        Args:
            n: int — количество точек (2, 4 или 5)
            
        Returns:
            list — последние N точек {x, y, theta, time}
        """
        if n <= 0 or n > len(self.buffer):
            rospy.logwarn(f"⚠️ Запрошено {n} точек, доступно {len(self.buffer)}")
            return list(self.buffer)
        
        return list(self.buffer)[-n:]


    def get_point(self, index):
        """
        Возвращает точку по индексу (0 = самая старая)
        
        Args:
            index: int — индекс от 0 до len(buffer)-1
            
        Returns:
            dict — точка {x, y, theta, time} или None
        """
        if not self.buffer or index < 0 or index >= len(self.buffer):
            return None
        return self.buffer[index]


    def get_latest(self):
        """
        Возвращает последнюю записанную точку
        
        Returns:
            dict — последняя точка или None
        """
        if not self.buffer:
            return None
        return self.buffer[-1]


    def get_current_pose(self):
        """
        Возвращает текущую позицию (без записи в буфер)
        
        Returns:
            dict — {x, y, theta} или None
        """
        if not self.is_initialized:
            return None
        return {
            'x': self.current_x,
            'y': self.current_y,
            'theta': self.current_heading
        }


    def clear(self):
        """Очищает буфер"""
        self.buffer.clear()
        rospy.loginfo("🧹 PositionBuffer cleared")
        return


    def size(self):
        """Возвращает текущее количество точек в буфере"""
        return len(self.buffer)


    def is_full(self):
        """Проверяет, заполнен ли буфер"""
        return len(self.buffer) == self.buffer.maxlen
