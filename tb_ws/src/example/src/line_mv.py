#!/usr/bin/env python3
"""
================================================================================
ЛАБОРАТОРНАЯ РАБОТА N 11 (N5)
"Синтез управляющей модели AGV-робота при движении по заданному полигону"

Модуль: line_mv.py
Описание: Главный управляющий скрипт для прохождения всех миссий:
          1. 🚦 Светофор
          2. 🅿️ Парковка
          3. 🚇 Туннель

Автор: Barluka A. B.
Дата: 16.06.2026
================================================================================
"""

import rospy
import sys
import os

# Добавляем текущую папку в PYTHONPATH (чтобы работали импорты)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Импорты — используем относительные импорты
from controllers.base_controller import BaseController
from controllers.line_controller import LineController
from controllers.traffic_controller import TrafficController
from controllers.parking_controller import ParkingController
from controllers.tunnel_controller import TunnelController


class RobotController:
    """
    Главный класс, объединяющий все контроллеры
    """
    
    def __init__(self):
        rospy.init_node('line_control')
        
        # Инициализация всех контроллеров
        self.line = LineController()
        self.traffic = TrafficController()
        self.parking = ParkingController()
        self.tunnel = TunnelController()
        
        rospy.loginfo("=" * 60)
        rospy.loginfo("🚦 ГЛАВНЫЙ КОНТРОЛЛЕР ЗАПУЩЕН!")
        rospy.loginfo("Миссии: Светофор → Парковка → Туннель")
        rospy.loginfo("=" * 60)
        
        # Главный цикл
        self.main_loop()
    
    def main_loop(self):
        """Главный цикл управления приоритетами миссий"""
        rate = rospy.Rate(10)  # 10 Гц
        
        while not rospy.is_shutdown():
            # Приоритеты миссий (от высшего к низшему)
            
            # 1. Парковка — самый высокий приоритет
            if self.parking.is_active():
                self.parking.do_parking()
                rate.sleep()
                continue
            
            # 2. Туннель
            if self.tunnel.is_active():
                # Туннель управляется через cb_scan
                rate.sleep()
                continue
            
            # 3. Светофор
            if self.traffic.stop_flag:
                self.traffic.stop_robot()
                rate.sleep()
                continue
            
            # 4. Движение по линии (по умолчанию)
            # Линия управляется через cb_error
            rate.sleep()


if __name__ == '__main__':
    try:
        controller = RobotController()
    except rospy.ROSInterruptException:
        pass
