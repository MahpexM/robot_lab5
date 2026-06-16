#!/usr/bin/env python3
"""
Контроллер парковки
"""

import rospy
import math
from time import time
from blobs_msgs.msg import BlobArray
from sensor_msgs.msg import Imu
from geometry_msgs.msg import Twist

from controllers.base_controller import BaseController
from utils.angle_utils import get_angle_delta, rad_to_deg, deg_to_rad
from utils.blob_utils import is_parking_sign, is_near_sign


class ParkingController(BaseController):
    """Управление парковкой — повороты ТОЛЬКО В ДВИЖЕНИИ!"""

    def __init__(self):
        super().__init__()

        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/imu', Imu, self.cb_imu)

        # ========================================================
        # НАСТРАИВАЕМЫЕ ПАРАМЕТРЫ
        # ========================================================

        self.PARKING_SPEED_FORWARD = 0.12
        self.PARKING_SPEED_BACKWARD = -0.10
        self.PARKING_ANGULAR_SPEED = 0.4

        self.PARKING_DRIVE_STRAIGHT_DURATION = 0.8
        self.PARKING_STOP_DURATION = 3.5

        self.PARKING_TARGET_ANGLE_LEFT = deg_to_rad(-90)    # -90° = ВЛЕВО
        self.PARKING_TARGET_ANGLE_RIGHT = deg_to_rad(90)    # +90° = ВПРАВО
        self.PARKING_ANGLE_TOLERANCE = deg_to_rad(5)

        self.PARKING_TURN_TIMEOUT = 4.0

        # ========================================================
        # ВНУТРЕННИЕ ПЕРЕМЕННЫЕ
        # ========================================================

        self.current_heading = 0.0
        self.initial_heading = 0.0
        self.imu_available = False
        self.last_imu_time = 0

        self.parking_started = False
        self.parking_phase = 0
        self.parking_time = 0
        self.parking_completed = False

        rospy.loginfo("✅ ParkingController инициализирован")
        self.print_params()

    # ============================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ============================================================

    def print_params(self):
        rospy.loginfo("=" * 50)
        rospy.loginfo("🅿️ НАСТРОЙКИ ПАРКОВКИ:")
        rospy.loginfo(f"   Скорость вперёд:        {self.PARKING_SPEED_FORWARD}")
        rospy.loginfo(f"   Скорость назад:         {self.PARKING_SPEED_BACKWARD}")
        rospy.loginfo(f"   Скорость поворота:      {self.PARKING_ANGULAR_SPEED}")
        rospy.loginfo(f"   Движение прямо:         {self.PARKING_DRIVE_STRAIGHT_DURATION}с")
        rospy.loginfo(f"   Остановка:              {self.PARKING_STOP_DURATION}с")
        rospy.loginfo(f"   Угол поворота:          {rad_to_deg(self.PARKING_TARGET_ANGLE_LEFT):.0f}°")
        rospy.loginfo("=" * 50)

    def is_imu_valid(self):
        if not self.imu_available:
            return False
        if time() - self.last_imu_time > 1.0:
            return False
        return True

    def check_turn_complete(self, initial, current, target, tolerance):
        delta = get_angle_delta(initial, current)
        rospy.loginfo(f"   delta: {rad_to_deg(delta):.1f}°, target: {rad_to_deg(target):.0f}°")
        return abs(delta) >= abs(target) - tolerance

    # ============================================================
    # ОБРАБОТЧИКИ ПОДПИСОК
    # ============================================================

    def cb_imu(self, msg):
        q = msg.orientation
        self.current_heading = math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )
        self.imu_available = True
        self.last_imu_time = time()

    def cb_blob(self, msg):
        if self.parking_completed:
            return

        for blob in msg.blobs:
            if is_parking_sign(blob) and is_near_sign(blob):
                rospy.loginfo(f"🅿️ ЗНАК ПАРКОВКИ РЯДОМ!")
                if not self.parking_started:
                    rospy.loginfo("🚗 НАЧИНАЮ ПАРКОВКУ!")
                    self.start_parking()
                break

    # ============================================================
    # ОСНОВНЫЕ МЕТОДЫ
    # ============================================================

    def start_parking(self):
        self.parking_started = True
        self.parking_phase = 1
        self.parking_time = time()
        self.initial_heading = self.current_heading
        rospy.loginfo(f"🅿️ ПАРКОВКА: фаза 1 — движение ВПЕРЁД + поворот ВЛЕВО на -90°")

    def do_parking(self):
        if not self.parking_started:
            return

        now = time()
        elapsed = now - self.parking_time
        velocity = Twist()

        # ============================================================
        # ФАЗА 1: Движение вперёд + поворот ВЛЕВО на -90°
        # velocity.angular.z = ПОЛОЖИТЕЛЬНЫЙ = ВЛЕВО
        # ============================================================
        if self.parking_phase == 1:
            velocity.linear.x = self.PARKING_SPEED_FORWARD
            velocity.angular.z = self.PARKING_ANGULAR_SPEED  # ✅ ВЛЕВО

            if self.is_imu_valid():
                delta = get_angle_delta(self.initial_heading, self.current_heading)
                rospy.loginfo(f"🔄 ВЛЕВО: {rad_to_deg(delta):.1f}° / {rad_to_deg(self.PARKING_TARGET_ANGLE_LEFT):.0f}°")

                if self.check_turn_complete(
                    self.initial_heading,
                    self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT,
                    self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 2
                    self.parking_time = now
                    self.initial_heading = self.current_heading
                    rospy.loginfo(f"✅ Поворот ВЛЕВО завершён! Угол: {rad_to_deg(delta):.1f}°")
                    rospy.loginfo(f"🅿️ ПАРКОВКА: фаза 2 — движение ВПЕРЁД + поворот ВПРАВО на +90°")
            else:
                if elapsed > self.PARKING_TURN_TIMEOUT:
                    self.parking_phase = 2
                    self.parking_time = now
                    self.initial_heading = self.current_heading
                    rospy.logwarn("⚠️ Таймаут поворота (IMU нет)")

        # ============================================================
        # ФАЗА 2: Движение вперёд + поворот ВПРАВО на +90°
        # velocity.angular.z = ОТРИЦАТЕЛЬНЫЙ = ВПРАВО
        # ============================================================
        elif self.parking_phase == 2:
            if elapsed < self.PARKING_DRIVE_STRAIGHT_DURATION:
                velocity.linear.x = self.PARKING_SPEED_FORWARD
                velocity.angular.z = 0.0
                rospy.loginfo(f"➡️ Движение прямо... {elapsed:.1f}/{self.PARKING_DRIVE_STRAIGHT_DURATION}с")
            else:
                velocity.linear.x = self.PARKING_SPEED_FORWARD
                velocity.angular.z = -self.PARKING_ANGULAR_SPEED  # ✅ ВПРАВО

                if self.is_imu_valid():
                    delta = get_angle_delta(self.initial_heading, self.current_heading)
                    rospy.loginfo(f"🔄 ВПРАВО: {rad_to_deg(delta):.1f}° / {rad_to_deg(self.PARKING_TARGET_ANGLE_RIGHT):.0f}°")

                    if self.check_turn_complete(
                        self.initial_heading,
                        self.current_heading,
                        self.PARKING_TARGET_ANGLE_RIGHT,
                        self.PARKING_ANGLE_TOLERANCE
                    ):
                        self.parking_phase = 3
                        self.parking_time = now
                        rospy.loginfo(f"✅ Поворот ВПРАВО завершён! Угол: {rad_to_deg(delta):.1f}°")
                        rospy.loginfo(f"🅿️ ПАРКОВКА: фаза 3 — остановка {self.PARKING_STOP_DURATION}с")
                else:
                    if elapsed > self.PARKING_DRIVE_STRAIGHT_DURATION + self.PARKING_TURN_TIMEOUT:
                        self.parking_phase = 3
                        self.parking_time = now
                        rospy.logwarn("⚠️ Таймаут поворота (IMU нет)")

        # ============================================================
        # ФАЗА 3: Остановка
        # ============================================================
        elif self.parking_phase == 3:
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0
            rospy.loginfo(f"⏸️ Остановка... {elapsed:.1f}/{self.PARKING_STOP_DURATION}с")

            if elapsed > self.PARKING_STOP_DURATION:
                self.parking_phase = 4
                self.parking_time = now
                self.initial_heading = self.current_heading
                rospy.loginfo(f"🅿️ ПАРКОВКА: фаза 4 — движение НАЗАД + поворот ВЛЕВО на -90°")

        # ============================================================
        # ФАЗА 4: Движение НАЗАД + поворот ВЛЕВО на -90°
        # velocity.angular.z = ПОЛОЖИТЕЛЬНЫЙ = ВЛЕВО
        # ============================================================
        elif self.parking_phase == 4:
            velocity.linear.x = self.PARKING_SPEED_BACKWARD
            velocity.angular.z = self.PARKING_ANGULAR_SPEED  # ✅ ВЛЕВО

            if self.is_imu_valid():
                delta = get_angle_delta(self.initial_heading, self.current_heading)
                rospy.loginfo(f"⬅️ НАЗАД + ВЛЕВО: {rad_to_deg(delta):.1f}° / {rad_to_deg(self.PARKING_TARGET_ANGLE_LEFT):.0f}°")

                if self.check_turn_complete(
                    self.initial_heading,
                    self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT,
                    self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 5
                    self.parking_completed = True
                    self.parking_started = False
                    rospy.loginfo(f"✅ Поворот завершён! Угол: {rad_to_deg(delta):.1f}°")
                    rospy.loginfo("✅ ПАРКОВКА ЗАВЕРШЕНА! Возврат к движению по линии")
                    self.stop_robot()
                    return
            else:
                if elapsed > self.PARKING_TURN_TIMEOUT:
                    self.parking_phase = 5
                    self.parking_completed = True
                    self.parking_started = False
                    rospy.logwarn("⚠️ Таймаут поворота (IMU нет)")
                    rospy.loginfo("✅ ПАРКОВКА ЗАВЕРШЕНА!")
                    self.stop_robot()
                    return

        # ============================================================
        # Отправляем команду
        # ============================================================
        self.pub_vel.publish(velocity)

    # ============================================================
    # МЕТОДЫ ДЛЯ ВНЕШНЕГО ИСПОЛЬЗОВАНИЯ
    # ============================================================

    def is_completed(self):
        return self.parking_completed

    def is_active(self):
        return self.parking_started

    def reset(self):
        self.parking_started = False
        self.parking_phase = 0
        self.parking_time = 0
        self.parking_completed = False
        rospy.loginfo("🔄 Состояние парковки сброшено")