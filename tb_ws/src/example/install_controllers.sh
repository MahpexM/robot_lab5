#!/bin/bash
# ========================================================================
# install_controllers.sh — Установка контроллеров
# Модули: base_controller.py, line_follow_controller.py, 
#         traffic_controller.py, parking_controller.py, tunnel_controller.py
# Зависимости: utils, services
# ========================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}  🎮 УСТАНОВКА CONTROLLERS (активные модули)${NC}"
echo -e "${BLUE}================================================================${NC}"

# ================================================================
# 1. ПУТИ
# ================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$SCRIPT_DIR/src"
CONTROLLERS_DIR="$SRC_DIR/controllers"

mkdir -p "$CONTROLLERS_DIR"

echo -e "${GREEN}✅ Папка: $CONTROLLERS_DIR${NC}"

# ================================================================
# 2. ЧИСТКА
# ================================================================

echo -e "\n${YELLOW}🗑️  Чистка старых файлов...${NC}"
rm -f "$CONTROLLERS_DIR"/*.py 2>/dev/null

# ================================================================
# 3. __init__.py
# ================================================================

cat > "$CONTROLLERS_DIR/__init__.py" << 'EOF'
#!/usr/bin/env python3
from base_controller import BaseController
from line_follow_controller import LineFollowController
from traffic_controller import TrafficController
from parking_controller import ParkingController
from tunnel_controller import TunnelController

__all__ = [
    'BaseController',
    'LineFollowController',
    'TrafficController',
    'ParkingController',
    'TunnelController',
]
EOF

echo -e "${GREEN}✅ $CONTROLLERS_DIR/__init__.py${NC}"

# ================================================================
# 4. base_controller.py
# ================================================================

cat > "$CONTROLLERS_DIR/base_controller.py" << 'EOF'
#!/usr/bin/env python3
"""
base_controller.py — Базовый класс для всех контроллеров
Содержит общие методы: stop_robot, move_forward, turn
"""

import rospy
from geometry_msgs.msg import Twist


class BaseController:
    def __init__(self):
        """Инициализация базового контроллера"""
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.stop_flag = False
        rospy.logdebug("BaseController initialized")

    def stop_robot(self):
        """Полная остановка робота"""
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)
        rospy.logdebug("🛑 Robot stopped")

    def move_forward(self, speed=0.15):
        """Движение вперед с заданной скоростью"""
        velocity = Twist()
        velocity.linear.x = speed
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)

    def move_backward(self, speed=0.08):
        """Движение назад с заданной скоростью"""
        velocity = Twist()
        velocity.linear.x = -abs(speed)
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)

    def turn(self, angular_speed=0.5, direction=1):
        """
        Поворот на месте
        
        Args:
            angular_speed: float — угловая скорость (рад/с)
            direction: int — 1 = влево, -1 = вправо
        """
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = direction * angular_speed
        self.pub_vel.publish(velocity)

    def set_velocity(self, linear, angular):
        """Прямая установка скоростей"""
        velocity = Twist()
        velocity.linear.x = linear
        velocity.angular.z = angular
        self.pub_vel.publish(velocity)

    def is_stopped(self):
        """Возвращает статус остановки"""
        return self.stop_flag
EOF

echo -e "${GREEN}✅ $CONTROLLERS_DIR/base_controller.py${NC}"

# ================================================================
# 5. line_follow_controller.py
# ================================================================

cat > "$CONTROLLERS_DIR/line_follow_controller.py" << 'EOF'
#!/usr/bin/env python3
"""
line_follow_controller.py — Следование по линии с PID-регулятором
Поддерживает левый bias при приближении к парковке
"""

import rospy
from std_msgs.msg import Float64
from geometry_msgs.msg import Twist
from base_controller import BaseController


class LineFollowController(BaseController):
    def __init__(self):
        super().__init__()
        
        # PID параметры
        self.kp = 0.004
        self.ki = 0.000005
        self.kd = 0.0
        
        # Переменные PID
        self.integral = 0.0
        self.prev_error = 0.0
        
        # Bias (смещение влево при парковке)
        self.left_bias = 0.0
        self.parking_approach = False
        
        # Скорость
        self.base_speed = 0.15
        
        # Подписка на ошибку линии
        rospy.Subscriber('/error_lane', Float64, self._error_callback)
        
        rospy.loginfo("✅ LineFollowController initialized")

    def _error_callback(self, error_msg):
        """Callback для /error_lane — PID-регулятор"""
        if self.stop_flag:
            self.stop_robot()
            return
        
        error = error_msg.data
        
        # Применяем левый bias если активен
        error_corrected = error - self.left_bias
        
        # PID расчет
        proportional = self.kp * error_corrected
        self.integral += self.ki * error_corrected
        
        # Анти-виндап (ограничение интеграла)
        max_integral = 0.5
        if self.integral > max_integral:
            self.integral = max_integral
        elif self.integral < -max_integral:
            self.integral = -max_integral
        
        derivative = self.kd * (error_corrected - self.prev_error)
        self.prev_error = error_corrected
        
        control = proportional + self.integral + derivative
        
        # Отправка команды
        velocity = Twist()
        velocity.angular.z = control
        velocity.linear.x = self.base_speed - 0.1 * abs(control)
        velocity.linear.x = max(0.0, min(0.2, velocity.linear.x))
        
        self.pub_vel.publish(velocity)

    def set_left_bias(self, bias):
        """
        Устанавливает смещение влево (для парковки)
        
        Args:
            bias: float — величина смещения (0.0 = нет смещения)
        """
        self.left_bias = bias
        if bias > 0:
            rospy.loginfo(f"⬅️ Left bias set to {bias}")

    def enable_parking_approach(self, enable=True):
        """
        Включает/выключает режим приближения к парковке
        """
        self.parking_approach = enable
        if enable:
            self.set_left_bias(0.05)  # Смещение влево
            rospy.loginfo("🅿️ Parking approach mode enabled (left bias)")
        else:
            self.set_left_bias(0.0)
            rospy.loginfo("🅿️ Parking approach mode disabled")

    def is_near_parking(self):
        """Возвращает True если активен режим парковки"""
        return self.parking_approach

    def run(self):
        """Основной цикл (вызывается из FSM)"""
        rospy.sleep(0.01)  # Небольшая задержка
EOF

echo -e "${GREEN}✅ $CONTROLLERS_DIR/line_follow_controller.py${NC}"

# ================================================================
# 6. traffic_controller.py
# ================================================================

cat > "$CONTROLLERS_DIR/traffic_controller.py" << 'EOF'
#!/usr/bin/env python3
"""
traffic_controller.py — Взаимодействие со светофором (ОДИН РАЗ)
Детектирует светофор, отправляет триггер, ждет GREEN
"""

import rospy
from time import time
from std_msgs.msg import Int32, Bool
from blobs_msgs.msg import BlobArray
from base_controller import BaseController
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
EOF

echo -e "${GREEN}✅ $CONTROLLERS_DIR/traffic_controller.py${NC}"

# ================================================================
# 7. parking_controller.py
# ================================================================

cat > "$CONTROLLERS_DIR/parking_controller.py" << 'EOF'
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
from base_controller import BaseController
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
EOF

echo -e "${GREEN}✅ $CONTROLLERS_DIR/parking_controller.py${NC}"

# ================================================================
# 8. tunnel_controller.py
# ================================================================

cat > "$CONTROLLERS_DIR/tunnel_controller.py" << 'EOF'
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
from base_controller import BaseController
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
EOF

echo -e "${GREEN}✅ $CONTROLLERS_DIR/tunnel_controller.py${NC}"

# ================================================================
# 9. ИТОГ
# ================================================================

echo -e "\n${BLUE}================================================================${NC}"
echo -e "${GREEN}✅ CONTROLLERS УСТАНОВЛЕНЫ${NC}"
echo -e "${BLUE}================================================================${NC}"

echo -e "\n${YELLOW}📁 Структура:${NC}"
echo -e "${BLUE}$CONTROLLERS_DIR/${NC}"
echo -e "├── ${GREEN}__init__.py${NC}"
echo -e "├── ${GREEN}base_controller.py${NC}"
echo -e "│   └── BaseController (базовый класс)${NC}"
echo -e "├── ${GREEN}line_follow_controller.py${NC}"
echo -e "│   └── LineFollowController (PID по линии)${NC}"
echo -e "├── ${GREEN}traffic_controller.py${NC}"
echo -e "│   └── TrafficController (светофор, ОДИН РАЗ)${NC}"
echo -e "├── ${GREEN}parking_controller.py${NC}"
echo -e "│   └── ParkingController (4 фазы S-маневр)${NC}"
echo -e "└── ${GREEN}tunnel_controller.py${NC}"
echo -e "    └── TunnelController (TraversePlayer + WallFollower)${NC}"

echo -e "\n${GREEN}🎉 ГОТОВО! Контроллеры установлены.${NC}"
