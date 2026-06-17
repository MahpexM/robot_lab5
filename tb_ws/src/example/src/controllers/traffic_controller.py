#!/usr/bin/env python3
"""
traffic_controller.py — Взаимодействие со светофором (ОДИН РАЗ)
Детектирует светофор, отправляет триггер, ждет GREEN
"""

import rospy
from time import time
from std_msgs.msg import Int32, Bool
from blobs_msgs.msg import BlobArray
from .base_controller import BaseController
from utils.blob_utils import is_green_traffic_light


class TrafficController(BaseController):
    def __init__(self):
        super().__init__()
        
        # Подписки
        rospy.Subscriber('/new_blobs', BlobArray, self._blob_callback)
        rospy.Subscriber('/traffic_state', Int32, self._state_callback)
        
        # Публикация триггера
        self.pub_trigger = rospy.Publisher('/traffic_trigger', Bool, queue_size=1)
        
        # Параметры
        self.GREEN_DETECT_TIMEOUT = 0.5
        
        # Состояние
        self.traffic_state = 0  # 0=GREEN, 1=YELLOW, 2=RED, 3=BLINKING
        self.trigger_sent = False
        self.green_detected = False
        self.green_detected_time = 0
        self.traffic_completed = False
        
        # Флаг для остановки
        self.should_stop = False
        
        rospy.loginfo("✅ TrafficController initialized (ONE TIME ONLY)")

    def _state_callback(self, msg):
        """Callback для /traffic_state — обновляет состояние светофора"""
        self.traffic_state = msg.data
        
        # Логика остановки
        if self.traffic_completed:
            self.stop_flag = False
            return
        
        # RED или YELLOW — остановка
        if self.traffic_state in [1, 2]:  # YELLOW или RED
            self.stop_flag = True
            rospy.loginfo(f"🛑 STOP! (state={self.traffic_state})")
        # GREEN — движение
        elif self.traffic_state == 0:
            self.stop_flag = False
            rospy.loginfo("🟢 GO! (GREEN)")
            self.traffic_completed = True

    def _blob_callback(self, msg):
        """Callback для /new_blobs — детекция зеленого светофора"""
        if self.traffic_completed:
            return
        
        now = time()
        self.green_detected = False
        
        # Ищем зеленый светофор
        for blob in msg.blobs:
            if is_green_traffic_light(blob):
                self.green_detected = True
                self.green_detected_time = now
                rospy.loginfo(f"🟢 GREEN detected! (x={blob.pose.x:.1f}, y={blob.pose.y:.1f})")
                break
        
        # Если зеленый обнаружен и триггер не отправлен
        if self.green_detected and not self.trigger_sent and not self.traffic_completed:
            rospy.loginfo("🚦 Sending trigger to traffic light!")
            self.pub_trigger.publish(Bool(data=True))
            self.trigger_sent = True
        
        # Сброс триггера по таймауту
        if self.trigger_sent and (now - self.green_detected_time) > self.GREEN_DETECT_TIMEOUT:
            self.trigger_sent = False

    def is_green(self):
        """Возвращает True если светофор зеленый"""
        return self.traffic_completed

    def reset(self):
        """Сброс контроллера (для повторного использования)"""
        self.trigger_sent = False
        self.green_detected = False
        self.traffic_completed = False
        self.stop_flag = False
        rospy.loginfo("🔄 TrafficController reset")

    def run(self):
        """Основной цикл (вызывается из FSM)"""
        # Если стоп-флаг активен, останавливаем робота
        if self.stop_flag:
            self.stop_robot()
        rospy.sleep(0.01)
