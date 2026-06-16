# tunnel_controller.py — ПОЛНОСТЬЮ ИСПРАВЛЕННЫЙ

#!/usr/bin/env python3
"""
Модуль: tunnel_controller.py
Описание: Управление туннелем с возвратом на линию
"""

import rospy
import math
from time import time
from blobs_msgs.msg import BlobArray
from sensor_msgs.msg import LaserScan, Imu
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist

from controllers.base_controller import BaseController
from utils.blob_utils import is_tunnel_sign, is_near_sign
from utils.angle_utils import deg_to_rad, get_angle_delta, rad_to_deg


class TunnelController(BaseController):
    def __init__(self):
        super().__init__()

        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/scan', LaserScan, self.cb_scan)
        rospy.Subscriber('/odom', Odometry, self.cb_odom)
        rospy.Subscriber('/imu', Imu, self.cb_imu)

        # ===== НАСТРОЙКИ =====
        self.WALL_FRONT_THRESHOLD = 0.8
        self.WALL_DISTANCE = 0.5
        self.TUNNEL_SPEED = 0.15
        self.TUNNEL_TURN_SPEED = 0.4

        # ВОЗВРАТ НА ЛИНИЮ
        self.RETURN_DRIVE = 2.5
        self.RETURN_ANGLE = deg_to_rad(45)

        # ===== ПЕРЕМЕННЫЕ =====
        self.scan_front = 0.0
        self.scan_right = 0.0
        self.pose_x = 0.0
        self.current_heading = 0.0
        self.initial_heading = 0.0
        self.imu_available = False

        self.tunnel_mode = False
        self.tunnel_phase = 0
        self.tunnel_time = 0
        self.tunnel_completed = False

        rospy.loginfo("✅ TunnelController (возврат на линию)")

    def cb_imu(self, msg):
        q = msg.orientation
        self.current_heading = math.atan2(2*(q.w*q.z + q.x*q.y), 1 - 2*(q.y*q.y + q.z*q.z))
        self.imu_available = True

    def cb_odom(self, msg):
        self.pose_x = msg.pose.pose.position.x

    def cb_scan(self, msg):
        self.scan_front = min(msg.ranges[0:10])
        self.scan_right = min(msg.ranges[-100:-80])
        if self.tunnel_mode:
            self.do_tunnel()

    def cb_blob(self, msg):
        if self.tunnel_completed:
            return
        for blob in msg.blobs:
            if is_tunnel_sign(blob) and is_near_sign(blob):
                if not self.tunnel_mode:
                    rospy.loginfo("🚇 ВЪЕЗД В ТУННЕЛЬ!")
                    self.start_tunnel()
                break

    def start_tunnel(self):
        self.tunnel_mode = True
        self.tunnel_phase = 1
        self.tunnel_time = time()

    def check_turn(self, initial, current, target, tol):
        return abs(get_angle_delta(initial, current)) >= abs(target) - tol

    def do_tunnel(self):
        now = time()
        elapsed = now - self.tunnel_time
        velocity = Twist()

        # ФАЗА 1: ПРЯМО ДО СТЕНЫ
        if self.tunnel_phase == 1:
            velocity.linear.x = self.TUNNEL_SPEED
            velocity.angular.z = 0.0
            if self.scan_front < self.WALL_FRONT_THRESHOLD:
                self.tunnel_phase = 2
                self.tunnel_time = now
                rospy.loginfo("🚇 ПОВОРОТ ВПРАВО")

        # ФАЗА 2: ПОВОРОТ ВПРАВО
        elif self.tunnel_phase == 2:
            velocity.linear.x = self.TUNNEL_SPEED * 0.8
            velocity.angular.z = -self.TUNNEL_TURN_SPEED
            if elapsed > 2.5:
                self.tunnel_phase = 3
                self.tunnel_time = now
                rospy.loginfo("🚇 ДВИЖЕНИЕ ВДОЛЬ СТЕНЫ")

        # ФАЗА 3: ВДОЛЬ СТЕНЫ
        elif self.tunnel_phase == 3:
            error = self.WALL_DISTANCE - self.scan_right
            velocity.linear.x = self.TUNNEL_SPEED
            velocity.angular.z = error * 0.5
            if self.pose_x > 2.0:
                self.tunnel_phase = 4
                self.tunnel_time = now
                self.initial_heading = self.current_heading
                rospy.loginfo("🚇 ВЫЕЗД ИЗ ТУННЕЛЯ")

        # ФАЗА 4: ВЫЕЗД + ВОЗВРАТ НА ЛИНИЮ
        elif self.tunnel_phase == 4:
            if elapsed < self.RETURN_DRIVE:
                velocity.linear.x = self.TUNNEL_SPEED
                velocity.angular.z = 0.0
                rospy.loginfo(f"🚇 ПРЯМО {elapsed:.1f}/{self.RETURN_DRIVE}")
            else:
                velocity.linear.x = self.TUNNEL_SPEED * 0.8
                velocity.angular.z = -self.TUNNEL_TURN_SPEED * 0.7
                rospy.loginfo(f"🔄 ВОЗВРАТ НА ЛИНИЮ {elapsed:.1f}с")

                if self.imu_available:
                    delta = get_angle_delta(self.initial_heading, self.current_heading)
                    if abs(delta) >= abs(self.RETURN_ANGLE) - deg_to_rad(5):
                        self.tunnel_phase = 5
                        self.tunnel_completed = True
                        self.tunnel_mode = False
                        rospy.loginfo("✅ ТУННЕЛЬ ПРОЙДЕН! ВОЗВРАТ НА ЛИНИЮ!")
                        self.stop_robot()
                        return
                else:
                    if elapsed > self.RETURN_DRIVE + 3.0:
                        self.tunnel_phase = 5
                        self.tunnel_completed = True
                        self.tunnel_mode = False
                        rospy.loginfo("✅ ТУННЕЛЬ ПРОЙДЕН!")
                        self.stop_robot()
                        return

        self.pub_vel.publish(velocity)

    def is_completed(self):
        return self.tunnel_completed

    def is_active(self):
        return self.tunnel_mode

    def reset(self):
        self.tunnel_mode = False
        self.tunnel_phase = 0
        self.tunnel_completed = False

'''#!/usr/bin/env python3
"""
Модуль: tunnel_controller.py
Описание: Управление движением в туннеле

Логика:
    1 — Въезд (ЕДЕМ ПРЯМО, НЕ ПОВОРАЧИВАЕМ!)
    2 — Движение вдоль стены (ТОЛЬКО ВНУТРИ ТУННЕЛЯ)
    3 — Выезд (ЕДЕМ ПРЯМО)
"""

import rospy
from time import time
from blobs_msgs.msg import BlobArray
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist

from controllers.base_controller import BaseController
from utils.blob_utils import is_tunnel_sign, is_near_sign


class TunnelController(BaseController):
    """Управление движением в туннеле — сохраняем направление до въезда!"""

    def __init__(self):
        super().__init__()

        # ========================================================
        # 1. ПОДПИСКИ
        # ========================================================
        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/scan', LaserScan, self.cb_scan)
        rospy.Subscriber('/odom', Odometry, self.cb_odom)

        # ========================================================
        # 2. НАСТРАИВАЕМЫЕ ПАРАМЕТРЫ
        # ========================================================

        self.TUNNEL_ENTER_DURATION = 3.0      # Время въезда (ЕДЕМ ПРЯМО!)
        self.TUNNEL_EXIT_DURATION = 2.0       # Время выезда

        self.WALL_DISTANCE = 0.5
        self.WALL_SIDE = 'right'
        self.TUNNEL_ANGULAR_GAIN = 0.5
        self.TUNNEL_SPEED = 0.15

        self.TUNNEL_EXIT_X = 2.0              # Координата выезда

        # ========================================================
        # 3. ВНУТРЕННИЕ ПЕРЕМЕННЫЕ
        # ========================================================

        self.scan_right = 0.0
        self.scan_front = 0.0
        self.pose_x = 0.0

        self.tunnel_mode = False
        self.tunnel_phase = 0          # 0=неактивен, 1=въезд, 2=движение, 3=выезд
        self.tunnel_time = 0
        self.tunnel_completed = False

        rospy.loginfo("✅ TunnelController инициализирован")

    # ============================================================
    # ОБРАБОТЧИКИ ПОДПИСОК
    # ============================================================

    def cb_odom(self, msg):
        self.pose_x = msg.pose.pose.position.x

    def cb_scan(self, msg):
        self.scan_front = min(msg.ranges[0:10])
        self.scan_right = min(msg.ranges[-100:-80])

        if self.tunnel_mode and self.tunnel_phase == 2:
            self.do_tunnel()

    def cb_blob(self, msg):
        if self.tunnel_completed:
            return

        for blob in msg.blobs:
            if is_tunnel_sign(blob) and is_near_sign(blob):
                rospy.loginfo(f"🚇 ЗНАК ТУННЕЛЯ РЯДОМ!")
                if not self.tunnel_mode:
                    rospy.loginfo("🚇 ВЪЕЗД В ТУННЕЛЬ! ЕДЕМ ПРЯМО!")
                    self.start_tunnel()
                break

    # ============================================================
    # ОСНОВНЫЕ МЕТОДЫ
    # ============================================================

    def start_tunnel(self):
        self.tunnel_mode = True
        self.tunnel_phase = 1
        self.tunnel_time = time()
        rospy.loginfo(f"🚇 ФАЗА 1: ВЪЕЗД — ЕДЕМ ПРЯМО {self.TUNNEL_ENTER_DURATION}с")

    def do_tunnel(self):
        now = time()
        elapsed = now - self.tunnel_time
        velocity = Twist()

        # ============================================================
        # ФАЗА 1: Въезд
        # ============================================================

        if self.tunnel_phase == 1:
            if elapsed < self.TUNNEL_DRIVE_STRAIGHT:
                velocity.linear.x = self.TUNNEL_SPEED
                velocity.angular.z = 0.0
                rospy.loginfo(f"🚇 ПРЯМО... {elapsed:.1f}/{self.TUNNEL_DRIVE_STRAIGHT}с")
            else:
                velocity.linear.x = self.TUNNEL_SPEED
                velocity.angular.z = -self.TUNNEL_TURN_SPEED  # ВПРАВО!
                rospy.loginfo(f"🚇 ПОВОРОТ ВПРАВО! angular.z = {velocity.angular.z:.2f} ... {elapsed:.1f}/{self.TUNNEL_ENTER_DURATION}с")

            if elapsed > self.TUNNEL_ENTER_DURATION:
                self.tunnel_phase = 2
                self.tunnel_time = now
                rospy.loginfo("🚇 ФАЗА 2: движение вдоль стены")

        # ============================================================
        # ФАЗА 2: Движение вдоль стены (ТОЛЬКО ВНУТРИ ТУННЕЛЯ)
        # ============================================================
        elif self.tunnel_phase == 2:
            error = self.WALL_DISTANCE - self.scan_right
            velocity.linear.x = self.TUNNEL_SPEED
            velocity.angular.z = error * self.TUNNEL_ANGULAR_GAIN

            rospy.loginfo(f"🚇 Стена: {self.scan_right:.2f}м | error: {error:.2f}")

            if self.scan_front < 0.3:
                velocity.linear.x = 0.05

            if self.pose_x > self.TUNNEL_EXIT_X:
                self.tunnel_phase = 3
                self.tunnel_time = now
                rospy.loginfo("🚇 ФАЗА 3: ВЫЕЗД!")

        # ============================================================
        # ФАЗА 3: Выезд
        # ============================================================
        elif self.tunnel_phase == 3:
            velocity.linear.x = self.TUNNEL_SPEED
            velocity.angular.z = 0.0
            rospy.loginfo(f"🚇 Выезд... {elapsed:.1f}/{self.TUNNEL_EXIT_DURATION}с")

            if elapsed > self.TUNNEL_EXIT_DURATION:
                self.tunnel_mode = False
                self.tunnel_phase = 0
                self.tunnel_completed = True
                rospy.loginfo("✅ ТУННЕЛЬ ПРОЙДЕН!")
                self.stop_robot()
                return

        self.pub_vel.publish(velocity)

    # ============================================================
    # МЕТОДЫ ДЛЯ ВНЕШНЕГО ИСПОЛЬЗОВАНИЯ
    # ============================================================

    def is_completed(self):
        return self.tunnel_completed

    def is_active(self):
        return self.tunnel_mode

    def reset(self):
        self.tunnel_mode = False
        self.tunnel_phase = 0
        self.tunnel_time = 0
        self.tunnel_completed = False
        rospy.loginfo("🔄 Состояние туннеля сброшено")
'''