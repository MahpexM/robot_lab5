#!/bin/bash
# ========================================================================
# install_services.sh — Установка сервисов
# Модули: position_buffer.py, traverse_player.py, wall_follower.py, traffic_light_node.py
# Зависимости: utils (angle_utils, blob_utils)
# ========================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}  ⚙️  УСТАНОВКА SERVICES (независимые объекты)${NC}"
echo -e "${BLUE}================================================================${NC}"

# ================================================================
# 1. ПУТИ
# ================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$SCRIPT_DIR/src"
SERVICES_DIR="$SRC_DIR/services"

mkdir -p "$SERVICES_DIR"

echo -e "${GREEN}✅ Папка: $SERVICES_DIR${NC}"

# ================================================================
# 2. ЧИСТКА
# ================================================================

echo -e "\n${YELLOW}🗑️  Чистка старых файлов...${NC}"
rm -f "$SERVICES_DIR"/*.py 2>/dev/null

# ================================================================
# 3. __init__.py
# ================================================================

cat > "$SERVICES_DIR/__init__.py" << 'EOF'
#!/usr/bin/env python3
from position_buffer import PositionBuffer
from traverse_player import TraversePlayer
from wall_follower import WallFollower
from traffic_light_node import TrafficLightNode

__all__ = [
    'PositionBuffer',
    'TraversePlayer',
    'WallFollower',
    'TrafficLightNode',
]
EOF

echo -e "${GREEN}✅ $SERVICES_DIR/__init__.py${NC}"

# ================================================================
# 4. position_buffer.py
# ================================================================

cat > "$SERVICES_DIR/position_buffer.py" << 'EOF'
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

    def size(self):
        """Возвращает текущее количество точек в буфере"""
        return len(self.buffer)

    def is_full(self):
        """Проверяет, заполнен ли буфер"""
        return len(self.buffer) == self.buffer.maxlen
EOF

echo -e "${GREEN}✅ $SERVICES_DIR/position_buffer.py${NC}"

# ================================================================
# 5. traverse_player.py
# ================================================================

cat > "$SERVICES_DIR/traverse_player.py" << 'EOF'
#!/usr/bin/env python3
"""
traverse_player.py — Движение по прямой с интерполяцией
Использует N точек из PositionBuffer (2, 4 или 5)
Строит прямую линию между первой и последней точкой
Фиксирует массив при создании (НЕ обновляется)
"""

import rospy
import math
from geometry_msgs.msg import Twist
from utils.angle_utils import normalize_angle


class TraversePlayer:
    def __init__(self, speed=0.15, kp_angular=0.8):
        """
        Args:
            speed: float — линейная скорость (м/с)
            kp_angular: float — коэффициент пропорциональности для угла
        """
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.speed = speed
        self.kp_angular = kp_angular
        
        # Фиксированный массив точек (устанавливается при вызове start)
        self.fixed_points = None
        self.is_active = False
        self.interpolation_steps = 20
        self.current_step = 0
        self.target_angle = 0.0
        
        rospy.loginfo(f"✅ TraversePlayer initialized (speed={speed}, kp={kp_angular})")

    def start(self, points, num_steps=20):
        """
        Запускает движение по интерполяции
        
        Args:
            points: list — список точек из PositionBuffer
            num_steps: int — количество шагов интерполяции
        
        Returns:
            bool — True если успешно запущен
        """
        if not points or len(points) < 2:
            rospy.logwarn("⚠️ Недостаточно точек для интерполяции")
            return False
        
        # ФИКСИРУЕМ массив точек (НЕ ОБНОВЛЯЕТСЯ)
        self.fixed_points = list(points)
        self.interpolation_steps = max(2, num_steps)
        self.current_step = 0
        self.is_active = True
        
        # Вычисляем целевую ориентацию (по первой и последней точке)
        first = self.fixed_points[0]
        last = self.fixed_points[-1]
        dx = last['x'] - first['x']
        dy = last['y'] - first['y']
        self.target_angle = math.atan2(dy, dx)
        
        rospy.loginfo(f"🚀 TraversePlayer started with {len(points)} points, target_angle={math.degrees(self.target_angle):.1f}°")
        rospy.loginfo(f"📌 Points FIXED (will not update): {len(points)} points")
        
        return True

    def step(self, current_theta):
        """
        Выполняет один шаг интерполяции
        
        Args:
            current_theta: float — текущая ориентация робота (рад)
            
        Returns:
            bool — True если движение завершено
        """
        if not self.is_active:
            return True
        
        if self.current_step >= self.interpolation_steps:
            self._stop()
            rospy.loginfo("✅ TraversePlayer: interpolation complete")
            return True
        
        # Вычисляем целевые координаты на шаге
        t = self.current_step / self.interpolation_steps
        first = self.fixed_points[0]
        last = self.fixed_points[-1]
        
        target_x = first['x'] + t * (last['x'] - first['x'])
        target_y = first['y'] + t * (last['y'] - first['y'])
        
        # Управление по углу
        error = normalize_angle(self.target_angle - current_theta)
        
        twist = Twist()
        twist.linear.x = self.speed
        twist.angular.z = self.kp_angular * error
        
        # Ограничение угловой скорости
        max_angular = 1.0
        if abs(twist.angular.z) > max_angular:
            twist.angular.z = max_angular if twist.angular.z > 0 else -max_angular
        
        self.pub_vel.publish(twist)
        
        rospy.logdebug(f"🔄 Step {self.current_step}/{self.interpolation_steps}, target_angle={math.degrees(self.target_angle):.1f}°, error={math.degrees(error):.1f}°")
        
        self.current_step += 1
        return False

    def _stop(self):
        """Останавливает робота и завершает режим"""
        twist = Twist()
        twist.linear.x = 0.0
        twist.angular.z = 0.0
        self.pub_vel.publish(twist)
        self.is_active = False

    def stop(self):
        """Принудительная остановка"""
        self._stop()
        rospy.loginfo("⏹️ TraversePlayer stopped")

    def is_running(self):
        """Возвращает True если активен"""
        return self.is_active

    def get_progress(self):
        """
        Возвращает прогресс интерполяции
        
        Returns:
            float — прогресс от 0.0 до 1.0
        """
        if self.interpolation_steps == 0:
            return 0.0
        return self.current_step / self.interpolation_steps
EOF

echo -e "${GREEN}✅ $SERVICES_DIR/traverse_player.py${NC}"

# ================================================================
# 6. wall_follower.py
# ================================================================

cat > "$SERVICES_DIR/wall_follower.py" << 'EOF'
#!/usr/bin/env python3
"""
wall_follower.py — Следование вдоль левой стены
Использует данные /scan для контроля дистанции
"""

import rospy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan


class WallFollower:
    def __init__(self, target_distance=0.5, kp=0.8, speed=0.15):
        """
        Args:
            target_distance: float — целевое расстояние до стены (м)
            kp: float — коэффициент пропорциональности
            speed: float — линейная скорость (м/с)
        """
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.target_distance = target_distance
        self.kp = kp
        self.speed = speed
        
        self.is_active = False
        self.left_distance = 2.0
        self.right_distance = 2.0
        self.front_distance = 3.0
        
        rospy.Subscriber('/scan', LaserScan, self._scan_callback)
        rospy.loginfo(f"✅ WallFollower initialized (target={target_distance}m, kp={kp})")

    def _scan_callback(self, msg):
        """Callback для /scan — обновляет расстояния до стен"""
        if not self.is_active:
            return
        
        # Левая стена (индексы 80-100, примерно -90°)
        left_indices = slice(80, 100)
        left_ranges = msg.ranges[left_indices]
        left_ranges = [r for r in left_ranges if r > 0.1 and r < 10.0]
        if left_ranges:
            self.left_distance = min(left_ranges)
        
        # Правая стена (индексы -100 до -80, примерно +90°)
        right_indices = slice(-100, -80) if len(msg.ranges) >= 100 else slice(0, 20)
        right_ranges = msg.ranges[right_indices]
        right_ranges = [r for r in right_ranges if r > 0.1 and r < 10.0]
        if right_ranges:
            self.right_distance = min(right_ranges)
        
        # Передняя стена (индексы 0-10, примерно 0°)
        front_ranges = msg.ranges[0:10]
        front_ranges = [r for r in front_ranges if r > 0.1 and r < 10.0]
        if front_ranges:
            self.front_distance = min(front_ranges)

    def start(self):
        """Запускает режим следования вдоль стены"""
        self.is_active = True
        rospy.loginfo("🚀 WallFollower started")

    def stop(self):
        """Останавливает режим следования"""
        self.is_active = False
        twist = Twist()
        twist.linear.x = 0.0
        twist.angular.z = 0.0
        self.pub_vel.publish(twist)
        rospy.loginfo("⏹️ WallFollower stopped")

    def step(self):
        """
        Выполняет один шаг следования вдоль стены
        
        Returns:
            bool — True если нужно продолжать, False если препятствие
        """
        if not self.is_active:
            return False
        
        twist = Twist()
        
        # Проверка препятствия спереди
        if self.front_distance < 0.3:
            rospy.logwarn("⚠️ Obstacle detected! Stopping.")
            self.stop()
            return False
        
        # Ошибка по дистанции до левой стены
        error = self.target_distance - self.left_distance
        
        # Управление
        twist.linear.x = self.speed
        
        # Если слишком близко к левой стене — поворачиваем вправо
        # Если слишком далеко — поворачиваем влево
        twist.angular.z = self.kp * error
        
        # Ограничение угловой скорости
        max_angular = 0.8
        if abs(twist.angular.z) > max_angular:
            twist.angular.z = max_angular if twist.angular.z > 0 else -max_angular
        
        self.pub_vel.publish(twist)
        
        rospy.logdebug(f"🧱 Wall follow: left={self.left_distance:.2f}m, right={self.right_distance:.2f}m, front={self.front_distance:.2f}m")
        
        return True

    def get_distances(self):
        """
        Возвращает текущие расстояния до стен
        
        Returns:
            dict — {left, right, front}
        """
        return {
            'left': self.left_distance,
            'right': self.right_distance,
            'front': self.front_distance
        }

    def is_near_wall(self, distance=1.0):
        """
        Проверяет, находится ли робот на указанном расстоянии от левой стены
        
        Args:
            distance: float — порог расстояния (м)
            
        Returns:
            bool — True если расстояние до левой стены < порога
        """
        return self.left_distance < distance

    def is_exit_detected(self, threshold=1.5):
        """
        Проверяет, выехал ли робот из тоннеля
        (стена исчезла с обеих сторон)
        
        Args:
            threshold: float — порог расстояния (м)
            
        Returns:
            bool — True если выход обнаружен
        """
        return self.left_distance > threshold and self.right_distance > threshold
EOF

echo -e "${GREEN}✅ $SERVICES_DIR/wall_follower.py${NC}"

# ================================================================
# 7. traffic_light_node.py
# ================================================================

cat > "$SERVICES_DIR/traffic_light_node.py" << 'EOF'
#!/usr/bin/env python3
"""
traffic_light_node.py — Независимый OOP-объект светофора
Управляет состояниями GREEN → YELLOW → RED → GREEN
Поддерживает режим мигания желтым (после DONE)
"""

import rospy
import time
import threading
from std_msgs.msg import Int32, Bool


class TrafficLightNode:
    def __init__(self):
        self.state = 'GREEN'
        self.is_triggered = False
        self.is_blinking = False
        self.blink_thread = None
        self.blink_running = False
        
        # Состояния: GREEN=0, YELLOW=1, RED=2, BLINKING=3
        self.state_map = {'GREEN': 0, 'YELLOW': 1, 'RED': 2, 'BLINKING': 3}
        
        # Публикация состояния
        self.pub_state = rospy.Publisher('/traffic_state', Int32, queue_size=1)
        
        # Подписка на триггер
        rospy.Subscriber('/traffic_trigger', Bool, self._trigger_callback)
        
        rospy.loginfo("✅ TrafficLightNode initialized in GREEN state")

    def _trigger_callback(self, msg):
        """Callback для /traffic_trigger — запускает цикл переключения"""
        if msg.data and not self.is_triggered:
            self.is_triggered = True
            rospy.loginfo("🚦 Trigger received! Starting sequence...")
            self._run_sequence()

    def _run_sequence(self):
        """Выполняет полный цикл GREEN → YELLOW → RED → GREEN"""
        # YELLOW — сигнал к замедлению
        self._set_state('YELLOW')
        rospy.loginfo("🟡 YELLOW — decelerate")
        time.sleep(0.5)
        
        # RED — полная остановка (4 секунды)
        self._set_state('RED')
        rospy.loginfo("🔴 RED — full stop (4s)")
        time.sleep(4.0)
        
        # GREEN — можно ехать
        self._set_state('GREEN')
        rospy.loginfo("🟢 GREEN — proceed")
        
        # Сбрасываем триггер
        self.is_triggered = False
        
        # Остаемся GREEN навсегда (не переключаемся больше)

    def _set_state(self, state):
        """Устанавливает состояние светофора"""
        if state in self.state_map:
            self.state = state
            self.pub_state.publish(Int32(data=self.state_map[state]))
            rospy.logdebug(f"🚦 State: {state}")

    def start_blinking(self):
        """Запускает мигание желтым (после DONE)"""
        if self.is_blinking:
            return
        
        self.is_blinking = True
        self.blink_running = True
        
        # Запускаем в отдельном потоке
        self.blink_thread = threading.Thread(target=self._blink_loop)
        self.blink_thread.daemon = True
        self.blink_thread.start()
        
        rospy.loginfo("💡 Yellow blinking started")

    def stop_blinking(self):
        """Останавливает мигание"""
        self.blink_running = False
        self.is_blinking = False
        if self.blink_thread:
            self.blink_thread.join(timeout=1.0)
        self._set_state('GREEN')
        rospy.loginfo("💡 Yellow blinking stopped")

    def _blink_loop(self):
        """Цикл мигания желтым (интервал 0.5 сек)"""
        blink_state = False
        while self.blink_running and not rospy.is_shutdown():
            if blink_state:
                self.pub_state.publish(Int32(data=self.state_map['YELLOW']))
            else:
                # В выключенном состоянии публикуем "пустое" состояние
                # или просто не публикуем ничего
                self.pub_state.publish(Int32(data=self.state_map['GREEN']))  # OFF
            
            blink_state = not blink_state
            time.sleep(0.5)
        
        # Восстанавливаем состояние при остановке
        self._set_state('GREEN')

    def get_state(self):
        """Возвращает текущее состояние"""
        return self.state

    def is_green(self):
        """Проверяет, горит ли зеленый"""
        return self.state == 'GREEN'

    def is_red(self):
        """Проверяет, горит ли красный"""
        return self.state == 'RED'

    def is_yellow(self):
        """Проверяет, горит ли желтый"""
        return self.state == 'YELLOW'

    def is_blinking_active(self):
        """Проверяет, активно ли мигание"""
        return self.is_blinking
EOF

echo -e "${GREEN}✅ $SERVICES_DIR/traffic_light_node.py${NC}"

# ================================================================
# 8. ИТОГ
# ================================================================

echo -e "\n${BLUE}================================================================${NC}"
echo -e "${GREEN}✅ SERVICES УСТАНОВЛЕНЫ${NC}"
echo -e "${BLUE}================================================================${NC}"

echo -e "\n${YELLOW}📁 Структура:${NC}"
echo -e "${BLUE}$SERVICES_DIR/${NC}"
echo -e "├── ${GREEN}__init__.py${NC}"
echo -e "├── ${GREEN}position_buffer.py${NC}"
echo -e "│   └── PositionBuffer (буфер 5 точек, интервал 1с)${NC}"
echo -e "├── ${GREEN}traverse_player.py${NC}"
echo -e "│   └── TraversePlayer (интерполяция по N точкам)${NC}"
echo -e "├── ${GREEN}wall_follower.py${NC}"
echo -e "│   └── WallFollower (следование вдоль левой стены)${NC}"
echo -e "└── ${GREEN}traffic_light_node.py${NC}"
echo -e "    └── TrafficLightNode (OOP-объект светофора)${NC}"

echo -e "\n${GREEN}🎉 ГОТОВО! Сервисы установлены.${NC}"
