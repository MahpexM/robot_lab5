#!/usr/bin/env python3
"""
Контроллер светофора
"""

import rospy
from time import time
from std_msgs.msg import Int32, Bool
from blobs_msgs.msg import BlobArray

from controllers.base_controller import BaseController
from utils.blob_utils import is_green_traffic_light


class TrafficController(BaseController):
    """Управление светофором"""
    
    def __init__(self):
        super().__init__()
        
        # Подписки
        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/traffic_state', Int32, self.cb_traffic_state)
        
        # Публикация триггера
        self.pub_traffic_trigger = rospy.Publisher('/traffic_trigger', Bool, queue_size=1)
        
        # Параметры
        self.GREEN_DETECT_TIMEOUT = 5.5
        self.green_detected_time = 0
        self.trigger_sent = False
        
        # Состояния
        self.traffic_state = 0
        self.traffic_completed = False
        
        rospy.loginfo("✅ TrafficController инициализирован")
    
    def cb_traffic_state(self, msg):
        """
        Обработчик состояния светофора
        
        Топик: /traffic_state
        Значения: 0=старт, 2=жёлтый, 3=красный, 4=зелёный
        """
        self.traffic_state = msg.data
        
        if self.traffic_completed:
            self.stop_flag = False
            return
        
        if self.traffic_state in [2, 3]:  # Жёлтый или красный
            self.stop_flag = True
            rospy.loginfo(f"🛑 СТОП! (state={self.traffic_state})")
        elif self.traffic_state in [0, 4]:  # Зелёный
            self.stop_flag = False
            rospy.loginfo(f"🟢 ЕДЕМ! (state={self.traffic_state})")
    
    def cb_blob(self, msg):
        """
        Обработчик blob'ов с камеры
        """
        now = time()
        green = False
        
        for blob in msg.blobs:
            if is_green_traffic_light(blob) and not self.traffic_completed:
                green = True
                self.green_detected_time = now
                rospy.loginfo(f"🟢 GREEN! (x={blob.pose.x}, y={blob.pose.y})")
        
        # Отправка триггера
        if green and not self.trigger_sent and not self.traffic_completed:
            rospy.loginfo("🚦 Отправляю триггер на переключение светофора!")
            self.pub_traffic_trigger.publish(Bool(data=True))
            self.trigger_sent = True
        
        # Сброс триггера
        if self.trigger_sent and (now - self.green_detected_time) > self.GREEN_DETECT_TIMEOUT:
            self.trigger_sent = False
        
        # Отметка о прохождении
        if self.traffic_state == 4 and self.trigger_sent:
            self.traffic_completed = True
            rospy.loginfo("✅ СВЕТОФОР ПРОЙДЕН!")
    
    def is_completed(self):
        """Возвращает статус прохождения светофора"""
        return self.traffic_completed
