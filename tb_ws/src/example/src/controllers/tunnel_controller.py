#!/usr/bin/env python3
"""
tunnel_controller.py — Проход тоннеля
Подфазы:
  1. TraversePlayer (СРАЗУ после знака тоннеля)
  2. Approach wall (/scan < 1 м)
  3. Right turn 90° (IMU)
  4. WallFollower (левая стена)
  5. Exit detection
"""

import rospy
import math
from time import time
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from blobs_msgs.msg import BlobArray
from .base_controller import BaseController
from services.position_buffer import PositionBuffer
from services.traverse_player import TraversePlayer
from services.wall_follower import WallFollower
from utils.blob_utils import is_tunnel_sign, is_near_sign
from utils.angle_utils import get_angle_delta, rad_to_deg, deg_to_rad


class TunnelController(BaseController):
    def __init__(self):
        super().__init__()
        
        # Сервисы
        self.buffer = PositionBuffer()
        self.traverse_player = TraversePlayer(speed=0.15, kp_angular=0.8)
        self.wall_follower = WallFollower(target_distance=0.5, kp=0.8, speed=0.15)
        
        # Параметры
        self.WALL_DISTANCE = 1.0  # метров
        self.TURN_ANGLE = deg_to_rad(90)  # правый поворот
        self.ANGLE_TOLERANCE = deg_to_rad(5)
        
        # Состояние
        self.phase = 'IDLE'  # IDLE, TRAVERSE, APPROACH, TURN, WALL_FOLLOW, EXIT
        self.tunnel_started = False
        self.tunnel_completed = False
        
        # Для поворота
        self.turn_started = False
        self.initial_heading = 0.0
        self.turn_start_time = 0
        
        # Позиция
        self.pose_x = 0.0
        self.pose_y = 0.0
        self.current_heading = 0.0
        
        # Параметры для TraversePlayer
        self.N_POINTS = 3  # количество точек для интерполяции (2, 4 или 5)
        
        # Подписки
        rospy.Subscriber('/new_blobs', BlobArray, self._blob_callback)
        rospy.Subscriber('/scan', LaserScan, self._scan_callback)
        rospy.Subscriber('/odom', Odometry, self._odom_callback)
        
        rospy.loginfo(f"✅ TunnelController initialized (N_POINTS={self.N_POINTS})")

    def _odom_callback(self, msg):
        """Callback для /odom — обновляет позицию"""
        pose = msg.pose.pose
        self.pose_x = pose.position.x
        self.pose_y = pose.position.y
        
        # Извлекаем ориентацию
        q = pose.orientation
        self.current_heading = math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )

    def _scan_callback(self, msg):
        """Callback для /scan — обновляет расстояния"""
        # Используется в WallFollower
        pass

    def _blob_callback(self, msg):
        """Callback для /new_blobs — детекция знака тоннеля"""
        if self.tunnel_completed or self.tunnel_started:
            return
        
        for blob in msg.blobs:
            if is_tunnel_sign(blob) and is_near_sign(blob):
                rospy.loginfo("🚇 TUNNEL SIGN DETECTED!")
                self._start_tunnel()
                break

    def _start_tunnel(self):
        """Запускает режим тоннеля (СРАЗУ после знака)"""
        self.tunnel_started = True
        self.phase = 'TRAVERSE'
        
        # Получаем N точек из буфера
        points = self.buffer.get_last_n_points(self.N_POINTS)
        
        if len(points) >= 2:
            rospy.loginfo(f"🚇 Starting TraversePlayer with {len(points)} points")
            self.traverse_player.start(points, num_steps=20)
        else:
            rospy.logwarn(f"⚠️ Not enough points for TraversePlayer (got {len(points)}, need >=2)")
            # Запасной вариант: просто едем вперед
            self.phase = 'APPROACH'

    def _is_at_wall(self):
        """Проверяет, достиг ли робот стены (по /scan)"""
        # Используем данные из wall_follower
        distances = self.wall_follower.get_distances()
        return distances['left'] < self.WALL_DISTANCE

    def _check_turn_complete(self):
        """Проверяет, завершен ли поворот на 90°"""
        delta = get_angle_delta(self.initial_heading, self.current_heading)
        return abs(delta) >= abs(self.TURN_ANGLE) - self.ANGLE_TOLERANCE

    def run(self):
        """Основной цикл (вызывается из FSM)"""
        if self.tunnel_completed or not self.tunnel_started:
            return
        
        # ============================================================
        # ПОДФАЗА: TRAVERSE (сразу после знака)
        # ============================================================
        if self.phase == 'TRAVERSE':
            if self.traverse_player.is_running():
                # Выполняем шаг интерполяции
                done = self.traverse_player.step(self.current_heading)
                if done:
                    rospy.loginfo("🚇 TraversePlayer complete, approaching wall...")
                    self.phase = 'APPROACH'
                    self.wall_follower.start()
            else:
                # Если TraversePlayer не запущен, переходим к подходу
                rospy.logwarn("⚠️ TraversePlayer not running, switching to APPROACH")
                self.phase = 'APPROACH'
                self.wall_follower.start()
        
        # ============================================================
        # ПОДФАЗА: APPROACH (подход к стене)
        # ============================================================
        elif self.phase == 'APPROACH':
            # Выполняем шаг WallFollower (в режиме подхода к стене)
            if not self.wall_follower.is_active:
                self.wall_follower.start()
            
            # Проверяем расстояние до стены
            if self._is_at_wall():
                rospy.loginfo(f"🚇 Wall reached! (distance < {self.WALL_DISTANCE}m)")
                self.wall_follower.stop()
                self.phase = 'TURN'
                self.turn_started = False
                self.turn_start_time = time()
                rospy.loginfo("🚇 Starting RIGHT turn 90°")
            else:
                # Продолжаем двигаться к стене
                self.wall_follower.step()
        
        # ============================================================
        # ПОДФАЗА: TURN (правый поворот 90°)
        # ============================================================
        elif self.phase == 'TURN':
            if not self.turn_started:
                self.initial_heading = self.current_heading
                self.turn_started = True
                self.turn_start_time = time()
                rospy.loginfo("🔄 Turning right 90°...")
            
            # Выполняем поворот
            velocity = Twist()
            velocity.linear.x = 0.05
            velocity.angular.z = -0.5  # ВПРАВО (отрицательный)
            self.pub_vel.publish(velocity)
            
            # Проверяем завершение поворота
            if self._check_turn_complete():
                rospy.loginfo("✅ Right turn complete!")
                self.phase = 'WALL_FOLLOW'
                self.turn_started = False
                self.wall_follower.start()
                rospy.loginfo("🚇 Starting wall follow")
            elif time() - self.turn_start_time > 4.0:
                rospy.logwarn("⚠️ Turn timeout, switching to wall follow")
                self.phase = 'WALL_FOLLOW'
                self.turn_started = False
                self.wall_follower.start()
        
        # ============================================================
        # ПОДФАЗА: WALL_FOLLOW (следование вдоль левой стены)
        # ============================================================
        elif self.phase == 'WALL_FOLLOW':
            # Проверяем выход из тоннеля
            if self.wall_follower.is_exit_detected(threshold=1.5):
                rospy.loginfo("🚇 Exit detected! Leaving tunnel...")
                self.phase = 'EXIT'
                self.wall_follower.stop()
            else:
                # Продолжаем следование
                self.wall_follower.step()
        
        # ============================================================
        # ПОДФАЗА: EXIT (выход)
        # ============================================================
        elif self.phase == 'EXIT':
            # Просто едем вперед и проверяем выход
            if self.pose_x > 2.0:  # Условный критерий выхода
                self._finish_tunnel()
            else:
                velocity = Twist()
                velocity.linear.x = 0.15
                velocity.angular.z = 0.0
                self.pub_vel.publish(velocity)

    def _finish_tunnel(self):
        """Завершает проход тоннеля"""
        self.tunnel_completed = True
        self.tunnel_started = False
        self.stop_robot()
        rospy.loginfo("✅ TUNNEL COMPLETE!")

    def is_completed(self):
        """Возвращает True если тоннель пройден"""
        return self.tunnel_completed

    def set_n_points(self, n):
        """
        Устанавливает количество точек для TraversePlayer
        
        Args:
            n: int — 2, 4 или 5
        """
        if n in [2, 4, 5]:
            self.N_POINTS = n
            rospy.loginfo(f"📌 TraversePlayer N_POINTS set to {n}")
        else:
            rospy.logwarn(f"⚠️ Invalid N_POINTS: {n}, using default 3")
            self.N_POINTS = 3

    def run(self):
        """Основной цикл (вызывается из FSM)"""
        if self.tunnel_completed or not self.tunnel_started:
            return
        
        self._process_phase()
        rospy.sleep(0.01)

    def _process_phase(self):
        """Обработка текущей фазы"""
        if self.phase == 'TRAVERSE':
            if self.traverse_player.is_running():
                done = self.traverse_player.step(self.current_heading)
                if done:
                    rospy.loginfo("🚇 TraversePlayer complete, approaching wall...")
                    self.phase = 'APPROACH'
                    self.wall_follower.start()
            else:
                rospy.logwarn("⚠️ TraversePlayer not running, switching to APPROACH")
                self.phase = 'APPROACH'
                self.wall_follower.start()
        
        elif self.phase == 'APPROACH':
            if not self.wall_follower.is_active:
                self.wall_follower.start()
            
            if self._is_at_wall():
                rospy.loginfo(f"🚇 Wall reached! (distance < {self.WALL_DISTANCE}m)")
                self.wall_follower.stop()
                self.phase = 'TURN'
                self.turn_started = False
                self.turn_start_time = time()
                rospy.loginfo("🚇 Starting RIGHT turn 90°")
            else:
                self.wall_follower.step()
        
        elif self.phase == 'TURN':
            if not self.turn_started:
                self.initial_heading = self.current_heading
                self.turn_started = True
                self.turn_start_time = time()
                rospy.loginfo("🔄 Turning right 90°...")
            
            velocity = Twist()
            velocity.linear.x = 0.05
            velocity.angular.z = -0.5
            self.pub_vel.publish(velocity)
            
            if self._check_turn_complete():
                rospy.loginfo("✅ Right turn complete!")
                self.phase = 'WALL_FOLLOW'
                self.turn_started = False
                self.wall_follower.start()
                rospy.loginfo("🚇 Starting wall follow")
            elif time() - self.turn_start_time > 4.0:
                rospy.logwarn("⚠️ Turn timeout, switching to wall follow")
                self.phase = 'WALL_FOLLOW'
                self.turn_started = False
                self.wall_follower.start()
        
        elif self.phase == 'WALL_FOLLOW':
            if self.wall_follower.is_exit_detected(threshold=1.5):
                rospy.loginfo("🚇 Exit detected! Leaving tunnel...")
                self.phase = 'EXIT'
                self.wall_follower.stop()
            else:
                self.wall_follower.step()
        
        elif self.phase == 'EXIT':
            if self.pose_x > 2.0:
                self._finish_tunnel()
            else:
                velocity = Twist()
                velocity.linear.x = 0.15
                velocity.angular.z = 0.0
                self.pub_vel.publish(velocity)
