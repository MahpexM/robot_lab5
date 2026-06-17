#!/usr/bin/env python3
"""
parking_controller.py — 4-фазный S-маневр
Фазы:
  1. ВПЕРЕД + ЛЕВЫЙ поворот (до -90°)
  2. ВПЕРЕД (1 секунда)
  3. ВПЕРЕД + ПРАВЫЙ поворот (до +90°)
  4. СТОП (3.5 секунды)
  5. НАЗАД + ЛЕВЫЙ поворот (до -90° или 1 сек если 0)
"""

import rospy
import math
from time import time
from blobs_msgs.msg import BlobArray
from sensor_msgs.msg import Imu
from geometry_msgs.msg import Twist
from .base_controller import BaseController
from utils.angle_utils import get_angle_delta, rad_to_deg, deg_to_rad, is_angle_reached
from utils.blob_utils import is_parking_sign, is_near_sign


class ParkingController(BaseController):
    def __init__(self):
        super().__init__()
        
        # Параметры из install.sh
        self.PARKING_SPEED_FORWARD = 0.12
        self.PARKING_SPEED_BACKWARD = -0.08
        self.PARKING_ANGULAR_SPEED = 0.4
        self.PARKING_DRIVE_STRAIGHT_DURATION = 1.0  # Фаза 2: 1 секунда
        self.PARKING_STOP_DURATION = 3.5
        self.PARKING_TARGET_ANGLE_LEFT = deg_to_rad(-90)
        self.PARKING_TARGET_ANGLE_RIGHT = deg_to_rad(90)
        self.PARKING_ANGLE_TOLERANCE = deg_to_rad(5)
        self.PARKING_TURN_TIMEOUT = 4.0
        
        # Состояние IMU
        self.current_heading = 0.0
        self.initial_heading = 0.0
        self.imu_available = False
        self.last_imu_time = 0
        
        # Состояние парковки
        self.parking_started = False
        self.parking_phase = 0
        self.parking_time = 0
        self.parking_completed = False
        
        # Подписки
        rospy.Subscriber('/new_blobs', BlobArray, self._blob_callback)
        rospy.Subscriber('/imu', Imu, self._imu_callback)
        
        rospy.loginfo("✅ ParkingController initialized (4-phase S-maneuver)")

    def _imu_callback(self, msg):
        """Callback для /imu — обновляет ориентацию"""
        q = msg.orientation
        self.current_heading = math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )
        self.imu_available = True
        self.last_imu_time = time()

    def _blob_callback(self, msg):
        """Callback для /new_blobs — детекция знака парковки"""
        if self.parking_completed:
            return
        
        for blob in msg.blobs:
            if is_parking_sign(blob) and is_near_sign(blob):
                rospy.loginfo("🅿️ PARKING SIGN DETECTED!")
                if not self.parking_started:
                    rospy.loginfo("🚗 STARTING PARKING (S-maneuver)")
                    self._start_parking()
                break

    def _start_parking(self):
        """Запускает парковочный маневр"""
        self.parking_started = True
        self.parking_phase = 1
        self.parking_time = time()
        self.initial_heading = self.current_heading
        rospy.loginfo("🅿️ PHASE 1: FORWARD + LEFT turn")

    def _check_turn_complete(self, initial, current, target, tolerance):
        """Проверяет, завершен ли поворот"""
        delta = get_angle_delta(initial, current)
        return abs(delta) >= abs(target) - tolerance

    def _is_imu_valid(self):
        """Проверяет валидность данных IMU"""
        if not self.imu_available:
            return False
        if time() - self.last_imu_time > 1.0:
            return False
        return True

    def do_parking(self):
        """Выполняет один шаг парковки (вызывается из run)"""
        if not self.parking_started or self.parking_completed:
            return
        
        now = time()
        elapsed = now - self.parking_time
        velocity = Twist()
        
        # ============================================================
        # ФАЗА 1: ВПЕРЕД + ЛЕВЫЙ поворот (до -90°)
        # ============================================================
        if self.parking_phase == 1:
            velocity.linear.x = self.PARKING_SPEED_FORWARD
            velocity.angular.z = self.PARKING_ANGULAR_SPEED  # ВЛЕВО (положительный)
            
            if self._is_imu_valid():
                delta = get_angle_delta(self.initial_heading, self.current_heading)
                rospy.logdebug(f"🔄 LEFT: {rad_to_deg(delta):.1f}° / {rad_to_deg(self.PARKING_TARGET_ANGLE_LEFT):.0f}°")
                
                if self._check_turn_complete(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 2
                    self.parking_time = now
                    self.initial_heading = self.current_heading
                    rospy.loginfo("✅ LEFT turn complete!")
                    rospy.loginfo("🅿️ PHASE 2: FORWARD straight (1s)")
            else:
                if elapsed > self.PARKING_TURN_TIMEOUT:
                    self.parking_phase = 2
                    self.parking_time = now
                    self.initial_heading = self.current_heading
                    rospy.logwarn("⚠️ Turn timeout (no IMU)")
        
        # ============================================================
        # ФАЗА 2: ВПЕРЕД (1 секунда)
        # ============================================================
        elif self.parking_phase == 2:
            velocity.linear.x = self.PARKING_SPEED_FORWARD
            velocity.angular.z = 0.0
            
            if elapsed > self.PARKING_DRIVE_STRAIGHT_DURATION:
                self.parking_phase = 3
                self.parking_time = now
                self.initial_heading = self.current_heading
                rospy.loginfo("✅ Straight drive complete!")
                rospy.loginfo("🅿️ PHASE 3: FORWARD + RIGHT turn")
        
        # ============================================================
        # ФАЗА 3: ВПЕРЕД + ПРАВЫЙ поворот (до +90°)
        # ============================================================
        elif self.parking_phase == 3:
            velocity.linear.x = self.PARKING_SPEED_FORWARD
            velocity.angular.z = -self.PARKING_ANGULAR_SPEED  # ВПРАВО (отрицательный)
            
            if self._is_imu_valid():
                delta = get_angle_delta(self.initial_heading, self.current_heading)
                rospy.logdebug(f"🔄 RIGHT: {rad_to_deg(delta):.1f}° / {rad_to_deg(self.PARKING_TARGET_ANGLE_RIGHT):.0f}°")
                
                if self._check_turn_complete(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_RIGHT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 4
                    self.parking_time = now
                    rospy.loginfo("✅ RIGHT turn complete!")
                    rospy.loginfo(f"🅿️ PHASE 4: STOP ({self.PARKING_STOP_DURATION}s)")
            else:
                if elapsed > self.PARKING_TURN_TIMEOUT:
                    self.parking_phase = 4
                    self.parking_time = now
                    rospy.logwarn("⚠️ Turn timeout (no IMU)")
        
        # ============================================================
        # ФАЗА 4: СТОП (3.5 секунды)
        # ============================================================
        elif self.parking_phase == 4:
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0
            
            rospy.logdebug(f"⏸️ STOP... {elapsed:.1f}/{self.PARKING_STOP_DURATION}s")
            if elapsed > self.PARKING_STOP_DURATION:
                self.parking_phase = 5
                self.parking_time = now
                self.initial_heading = self.current_heading
                rospy.loginfo("✅ Stop complete!")
                rospy.loginfo("🅿️ PHASE 5: BACKWARD + LEFT turn")
        
        # ============================================================
        # ФАЗА 5: НАЗАД + ЛЕВЫЙ поворот (до -90° или 1 сек)
        # ============================================================
        elif self.parking_phase == 5:
            # Расчет длительности: если (1 - 1) = 0 → 1 секунда
            backward_duration = self.PARKING_DRIVE_STRAIGHT_DURATION - 1.0
            if backward_duration <= 0:
                backward_duration = 1.0  # Используем пару (1, 2) → берем 1
            
            velocity.linear.x = self.PARKING_SPEED_BACKWARD
            velocity.angular.z = self.PARKING_ANGULAR_SPEED  # ВЛЕВО (положительный)
            
            if self._is_imu_valid():
                delta = get_angle_delta(self.initial_heading, self.current_heading)
                rospy.logdebug(f"⬅️ BACKWARD + LEFT: {rad_to_deg(delta):.1f}°")
                
                if self._check_turn_complete(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self._finish_parking()
                elif elapsed > self.PARKING_TURN_TIMEOUT:
                    rospy.logwarn("⚠️ Turn timeout (no IMU)")
                    self._finish_parking()
            else:
                if elapsed > self.PARKING_TURN_TIMEOUT:
                    self._finish_parking()
        
        # Публикуем команду
        self.pub_vel.publish(velocity)

    def _finish_parking(self):
        """Завершает парковку"""
        self.parking_phase = 6
        self.parking_completed = True
        self.parking_started = False
        rospy.loginfo("✅ PARKING COMPLETE!")
        self.stop_robot()

    def is_completed(self):
        """Возвращает True если парковка завершена"""
        return self.parking_completed

    def is_active(self):
        """Возвращает True если парковка активна"""
        return self.parking_started

    def run(self):
        """Основной цикл (вызывается из FSM)"""
        if self.is_active():
            self.do_parking()
        else:
            rospy.sleep(0.01)
