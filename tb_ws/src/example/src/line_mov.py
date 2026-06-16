#!/usr/bin/env python3
"""
================================================================================
ЛАБОРАТОРНАЯ РАБОТА N 11
"Синтез управляющей модели AGV-робота при движении по заданному полигону"

Модуль: line_mov.py
Описание: Главный управляющий скрипт для прохождения всех миссий:
          1. 🚦 Светофор
          2. 🅿️ Парковка (с поворотом по IMU/одометрии)
          3. 🚇 Туннель

Автор: Студент
Дата: 2026
================================================================================
"""

import rospy
import math
from time import time
from std_msgs.msg import Float64, Int32, Bool
from geometry_msgs.msg import Twist
from blobs_msgs.msg import BlobArray
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan, Imu


class LineController:
    """
    Главный класс управления роботом.
    Объединяет движение по линии, светофор, парковку и туннель.
    """

    def __init__(self):
        """Инициализация узла, подписок, публикаций и параметров"""
        
        rospy.init_node('line_control')
        
        # ============================================================
        # 1. ПУБЛИКАЦИИ
        # ============================================================
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.pub_traffic_trigger = rospy.Publisher('/traffic_trigger', Bool, queue_size=1)
        
        # ============================================================
        # 2. ПОДПИСКИ
        # ============================================================
        rospy.Subscriber('/error_lane', Float64, self.cb_error)
        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/traffic_state', Int32, self.cb_traffic_state)
        rospy.Subscriber('/odom', Odometry, self.cb_odom)
        rospy.Subscriber('/imu', Imu, self.cb_imu)          # <--- IMU ДЛЯ ТОЧНОГО ПОВОРОТА
        rospy.Subscriber('/scan', LaserScan, self.cb_scan)
        
        # ============================================================
        # 3. ПАРАМЕТРЫ ДВИЖЕНИЯ ПО ЛИНИИ (PID)
        # ============================================================
        self.kp = 0.004
        self.ki = 0.000005
        self.integral = 0.0
        
        # ============================================================
        # 4. ПАРАМЕТРЫ СВЕТОФОРА
        # ============================================================
        self.green_detected_time = 0
        self.trigger_sent = False
        self.GREEN_DETECT_TIMEOUT = 0.5
        self.traffic_state = 0
        self.stop_flag = False
        self.traffic_completed = False
        
        # ============================================================
        # 5. ПАРАМЕТРЫ ПАРКОВКИ (С ИСПОЛЬЗОВАНИЕМ IMU)
        # ============================================================
        
        # ---- ВРЕМЕННЫЕ ПАРАМЕТРЫ (только для въезда и выезда) ----
        self.PARKING_ENTER_DURATION = 3.0        # Въезд в парковку
        self.PARKING_PAUSE_DURATION = 1.0        # Пауза между въездом и выездом
        self.PARKING_EXIT_DURATION = 3.0         # Выезд из парковки
        
        # ---- СКОРОСТНЫЕ ПАРАМЕТРЫ ----
        self.PARKING_SPEED_ENTER = 0.12          # Скорость въезда
        self.PARKING_SPEED_EXIT = 0.12           # Скорость выезда
        self.PARKING_ANGULAR_SPEED = 0.5         # Скорость поворота (рад/с)
        
        # ---- ПАРАМЕТРЫ ПОВОРОТА ПО УГЛУ ----
        self.PARKING_TARGET_ANGLE = math.radians(90)  # 90 градусов в радианах
        self.PARKING_ANGLE_TOLERANCE = math.radians(5)  # Допуск 5 градусов
        self.PARKING_DELAY_BEFORE_TURN = 1.5     # Задержка ПЕРЕД поворотом (сек)
        
        # ---- ДАННЫЕ ДЛЯ ПОВОРОТА ----
        self.initial_heading = 0.0               # Начальный угол
        self.current_heading = 0.0               # Текущий угол
        self.turn_started = False                # Начат ли поворот
        self.turn_direction = 1                  # 1 = вправо, -1 = влево
        
        # ---- СОСТОЯНИЯ ПАРКОВКИ ----
        self.parking_started = False
        self.parking_phase = 0                   # 0=задержка, 1=поворот, 2=въезд, 3=пауза, 4=поворот, 5=выезд
        self.parking_time = 0
        self.parking_completed = False
        
        # ============================================================
        # 6. ПАРАМЕТРЫ ТУННЕЛЯ
        # ============================================================
        self.tunnel_mode = False
        self.tunnel_phase = 0
        self.tunnel_time = 0
        self.tunnel_completed = False
        self.WALL_DISTANCE = 0.5
        
        # ============================================================
        # 7. ДАННЫЕ С ДАТЧИКОВ
        # ============================================================
        self.pose_x = 0.0
        self.pose_y = 0.0
        self.pose_theta = 0.0
        
        self.scan_left = 0.0
        self.scan_right = 0.0
        self.scan_front = 0.0
        
        # ============================================================
        # 8. ЗАПУСК
        # ============================================================
        rospy.loginfo("=" * 60)
        rospy.loginfo("🚦 КОНТРОЛЛЕР ЗАПУЩЕН!")
        rospy.loginfo("Миссии: Светофор → Парковка → Туннель")
        rospy.loginfo("=" * 60)
        self.print_parking_params()

    # ================================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ================================================================

    def print_parking_params(self):
        """Выводит текущие настройки парковки"""
        rospy.loginfo("🅿️ НАСТРОЙКИ ПАРКОВКИ:")
        rospy.loginfo(f"   Задержка перед поворотом: {self.PARKING_DELAY_BEFORE_TURN}с")
        rospy.loginfo(f"   Целевой угол: {math.degrees(self.PARKING_TARGET_ANGLE):.1f}°")
        rospy.loginfo(f"   Допуск: {math.degrees(self.PARKING_ANGLE_TOLERANCE):.1f}°")
        rospy.loginfo(f"   Въезд: {self.PARKING_ENTER_DURATION}с")
        rospy.loginfo(f"   Пауза: {self.PARKING_PAUSE_DURATION}с")
        rospy.loginfo(f"   Выезд: {self.PARKING_EXIT_DURATION}с")
        rospy.loginfo("=" * 60)

    def normalize_angle(self, angle):
        """Приводит угол к диапазону [-pi, pi]"""
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle

    def get_angle_delta(self, start, current):
        """Вычисляет разницу между двумя углами с учётом перехода через 0"""
        delta = current - start
        return self.normalize_angle(delta)

    def is_near_sign(self, blob):
        """Проверяет, находится ли знак в непосредственной близости"""
        if blob.pose.x > 200 and blob.pose.x < 450:
            return True
        return False

    # ================================================================
    # ОБРАБОТЧИКИ ПОДПИСОК
    # ================================================================

    def cb_imu(self, msg):
        """
        Обработчик IMU (инерциального датчика).
        Топик: /imu
        Тип: sensor_msgs/Imu
        """
        # Извлекаем угол из кватерниона
        q = msg.orientation
        # Преобразуем кватернион в угол рыскания (yaw)
        # yaw = atan2(2*(q.w*q.z + q.x*q.y), 1 - 2*(q.y*q.y + q.z*q.z))
        self.current_heading = math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )

    def cb_traffic_state(self, msg):
        self.traffic_state = msg.data
        if self.traffic_completed:
            self.stop_flag = False
            return
        if self.traffic_state == 2 or self.traffic_state == 3:
            self.stop_flag = True
            rospy.loginfo(f"🛑 СТОП! (state={self.traffic_state})")
        elif self.traffic_state == 0 or self.traffic_state == 4:
            self.stop_flag = False
            rospy.loginfo(f"🟢 ЕДЕМ! (state={self.traffic_state})")

    def cb_odom(self, msg):
        self.pose_x = msg.pose.pose.position.x
        self.pose_y = msg.pose.pose.position.y

    def cb_blob(self, msg):
        now = time()
        green = False
        
        for blob in msg.blobs:
            if blob.id == 0 and not self.traffic_completed:
                green = True
                self.green_detected_time = now
                rospy.loginfo(f"🟢 GREEN! (x={blob.pose.x}, y={blob.pose.y})")
            
            elif blob.id == 2 and not self.parking_completed:
                if self.is_near_sign(blob):
                    rospy.loginfo(f"🅿️ ЗНАК ПАРКОВКИ РЯДОМ!")
                    if not self.parking_started:
                        rospy.loginfo("🚗 НАЧИНАЮ ПАРКОВКУ!")
                        self.start_parking()
                else:
                    rospy.loginfo(f"🅿️ Знак парковки далеко (x={blob.pose.x})")
            
            elif blob.id == 3 and not self.tunnel_completed:
                if self.is_near_sign(blob):
                    rospy.loginfo(f"🚇 ЗНАК ТУННЕЛЯ РЯДОМ!")
                    if not self.tunnel_mode:
                        rospy.loginfo("🚇 ВЪЕЗД В ТУННЕЛЬ!")
                        self.tunnel_mode = True
                        self.tunnel_phase = 1
                        self.tunnel_time = time()
                else:
                    rospy.loginfo(f"🚇 Знак туннеля далеко (x={blob.pose.x})")
        
        # Триггер для светофора
        if green and not self.trigger_sent and not self.traffic_completed:
            rospy.loginfo("🚦 Отправляю триггер на переключение светофора!")
            self.pub_traffic_trigger.publish(Bool(data=True))
            self.trigger_sent = True
        
        if self.trigger_sent and (now - self.green_detected_time) > self.GREEN_DETECT_TIMEOUT:
            self.trigger_sent = False
        
        if self.traffic_state == 4 and self.trigger_sent:
            self.traffic_completed = True
            rospy.loginfo("✅ СВЕТОФОР ПРОЙДЕН!")

    def cb_scan(self, msg):
        self.scan_front = min(msg.ranges[0:10])
        self.scan_left = min(msg.ranges[80:100])
        self.scan_right = min(msg.ranges[-100:-80])
        
        if self.tunnel_mode and self.tunnel_phase == 2:
            self.do_tunnel()

    # ================================================================
    # ПАРКОВКА (с поворотом по IMU)
    # ================================================================

    def start_parking(self):
        """Запускает парковку"""
        self.parking_started = True
        self.parking_phase = 0          # Фаза 0: задержка перед поворотом
        self.parking_time = time()
        self.turn_started = False
        rospy.loginfo(f"🅿️ ПАРКОВКА: фаза 0 — задержка {self.PARKING_DELAY_BEFORE_TURN}с перед поворотом")

    def do_parking(self):
        """
        Выполняет парковку по фазам.
        
        Фазы:
            0 — задержка перед поворотом
            1 — поворот направо на 90° (по IMU)
            2 — въезд прямо
            3 — пауза
            4 — поворот налево на 90° (по IMU)
            5 — выезд
            6 — завершение
        """
        if not self.parking_started:
            return
        
        velocity = Twist()
        now = time()
        elapsed = now - self.parking_time
        
        # ===== ФАЗА 0: Задержка перед поворотом =====
        if self.parking_phase == 0:
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0
            rospy.loginfo(f"⏳ Задержка... {elapsed:.1f}/{self.PARKING_DELAY_BEFORE_TURN}s")
            
            if elapsed > self.PARKING_DELAY_BEFORE_TURN:
                self.parking_phase = 1
                self.parking_time = now
                self.turn_started = False
                self.turn_direction = -1  # -1 = вправо (отрицательный угол)
                self.initial_heading = self.current_heading
                rospy.loginfo(f"🅿️ ПАРКОВКА: фаза 1 — поворот вправо на {math.degrees(self.PARKING_TARGET_ANGLE):.0f}°")
                rospy.loginfo(f"🎯 Начальный угол: {math.degrees(self.initial_heading):.1f}°")
        
        # ===== ФАЗА 1: Поворот направо (по IMU) =====
        elif self.parking_phase == 1:
            velocity.linear.x = 0.0
            velocity.angular.z = -self.PARKING_ANGULAR_SPEED
            
            # Вычисляем повёрнутый угол
            delta = self.get_angle_delta(self.initial_heading, self.current_heading)
            rospy.loginfo(f"🔄 Поворот вправо: {math.degrees(delta):.1f}° / {math.degrees(self.PARKING_TARGET_ANGLE):.0f}°")
            
            # Проверяем, достигли ли целевого угла
            if abs(delta) >= self.PARKING_TARGET_ANGLE - self.PARKING_ANGLE_TOLERANCE:
                self.parking_phase = 2
                self.parking_time = now
                rospy.loginfo(f"✅ Поворот завершён! Угол: {math.degrees(delta):.1f}°")
                rospy.loginfo("🅿️ ПАРКОВКА: фаза 2 — въезд")
        
        # ===== ФАЗА 2: Въезд =====
        elif self.parking_phase == 2:
            velocity.linear.x = self.PARKING_SPEED_ENTER
            velocity.angular.z = 0.0
            rospy.loginfo(f"➡️ Въезд... {elapsed:.1f}/{self.PARKING_ENTER_DURATION}s")
            
            if elapsed > self.PARKING_ENTER_DURATION:
                self.parking_phase = 3
                self.parking_time = now
                rospy.loginfo("🅿️ ПАРКОВКА: фаза 3 — пауза")
        
        # ===== ФАЗА 3: Пауза =====
        elif self.parking_phase == 3:
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0
            rospy.loginfo(f"⏸️ Пауза... {elapsed:.1f}/{self.PARKING_PAUSE_DURATION}s")
            
            if elapsed > self.PARKING_PAUSE_DURATION:
                self.parking_phase = 4
                self.parking_time = now
                self.turn_started = False
                self.turn_direction = 1   # 1 = влево (положительный угол)
                self.initial_heading = self.current_heading
                rospy.loginfo(f"🅿️ ПАРКОВКА: фаза 4 — поворот налево на {math.degrees(self.PARKING_TARGET_ANGLE):.0f}°")
                rospy.loginfo(f"🎯 Начальный угол: {math.degrees(self.initial_heading):.1f}°")
        
        # ===== ФАЗА 4: Поворот налево (по IMU) =====
        elif self.parking_phase == 4:
            velocity.linear.x = 0.0
            velocity.angular.z = self.PARKING_ANGULAR_SPEED
            
            delta = self.get_angle_delta(self.initial_heading, self.current_heading)
            rospy.loginfo(f"🔄 Поворот налево: {math.degrees(delta):.1f}° / {math.degrees(self.PARKING_TARGET_ANGLE):.0f}°")
            
            if abs(delta) >= self.PARKING_TARGET_ANGLE - self.PARKING_ANGLE_TOLERANCE:
                self.parking_phase = 5
                self.parking_time = now
                rospy.loginfo(f"✅ Поворот завершён! Угол: {math.degrees(delta):.1f}°")
                rospy.loginfo("🅿️ ПАРКОВКА: фаза 5 — выезд")
        
        # ===== ФАЗА 5: Выезд =====
        elif self.parking_phase == 5:
            velocity.linear.x = self.PARKING_SPEED_EXIT
            velocity.angular.z = 0.0
            rospy.loginfo(f"⬅️ Выезд... {elapsed:.1f}/{self.PARKING_EXIT_DURATION}s")
            
            if elapsed > self.PARKING_EXIT_DURATION:
                self.parking_phase = 6
                self.parking_completed = True
                self.parking_started = False
                rospy.loginfo("✅ ПАРКОВКА ЗАВЕРШЕНА!")
                return
        
        # Отправляем команду скорости
        self.pub_vel.publish(velocity)

    # ================================================================
    # ТУННЕЛЬ
    # ================================================================

    def do_tunnel(self):
        """Движение в туннеле по лазеру"""
        velocity = Twist()
        now = time()
        elapsed = now - self.tunnel_time
        
        if self.tunnel_phase == 1:  # Въезд
            velocity.linear.x = 0.15
            velocity.angular.z = 0.0
            rospy.loginfo(f"🚇 Въезд в туннель... {elapsed:.1f}/2.0с")
            
            if elapsed > 2.0:
                self.tunnel_phase = 2
                self.tunnel_time = now
                rospy.loginfo("🚇 ТУННЕЛЬ: движение вдоль стены")
        
        elif self.tunnel_phase == 2:  # Движение
            error = self.WALL_DISTANCE - self.scan_right
            velocity.linear.x = 0.15
            velocity.angular.z = error * 0.5
            
            if self.scan_front < 0.3:
                velocity.linear.x = 0.05
            
            if self.pose_x > 2.0:
                self.tunnel_phase = 3
                self.tunnel_time = now
                rospy.loginfo("🚇 ТУННЕЛЬ: выезд!")
        
        elif self.tunnel_phase == 3:  # Выезд
            velocity.linear.x = 0.15
            velocity.angular.z = 0.0
            rospy.loginfo(f"🚇 Выезд... {elapsed:.1f}/2.0с")
            
            if elapsed > 2.0:
                self.tunnel_mode = False
                self.tunnel_phase = 0
                self.tunnel_completed = True
                rospy.loginfo("✅ ТУННЕЛЬ ПРОЙДЕН!")
                return
        
        self.pub_vel.publish(velocity)

    # ================================================================
    # ДВИЖЕНИЕ ПО ЛИНИИ
    # ================================================================

    def cb_error(self, error):
        """Движение по линии с PID-регулятором"""
        velocity = Twist()
        
        # Приоритеты
        if self.parking_started:
            self.do_parking()
            return
        
        if self.tunnel_mode:
            return
        
        if self.stop_flag:
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0
            self.pub_vel.publish(velocity)
            return
        
        # PID
        proportional = self.kp * error.data
        self.integral += self.ki * error.data
        up = proportional + self.integral
        
        velocity.angular.z = up
        velocity.linear.x = 0.15 - 0.1 * abs(up)
        
        velocity.linear.x = max(0.0, min(0.2, velocity.linear.x))
        velocity.angular.z = max(-1.0, min(1.0, velocity.angular.z))
        
        self.pub_vel.publish(velocity)


# ================================================================
# ТОЧКА ВХОДА
# ================================================================

if __name__ == '__main__':
    try:
        controller = LineController()
        rospy.spin()
    except rospy.ROSInterruptException:
        pass