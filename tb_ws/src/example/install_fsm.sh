#!/bin/bash
# ========================================================================
# install_fsm.sh — Установка FSM (ядро системы)
# Модули: robot_fsm.py + __init__.py
# Зависимости: все контроллеры + TrafficLightNode
# ========================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}  🧠 УСТАНОВКА FSM (конечный автомат)${NC}"
echo -e "${BLUE}================================================================${NC}"

# ================================================================
# 1. ПУТИ
# ================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$SCRIPT_DIR/src"

mkdir -p "$SRC_DIR"

echo -e "${GREEN}✅ Папка: $SRC_DIR${NC}"

# ================================================================
# 2. ЧИСТКА
# ================================================================

echo -e "\n${YELLOW}🗑️  Чистка старых файлов...${NC}"
rm -f "$SRC_DIR/__init__.py" 2>/dev/null
rm -f "$SRC_DIR/robot_fsm.py" 2>/dev/null

# ================================================================
# 3. __init__.py
# ================================================================

cat > "$SRC_DIR/__init__.py" << 'EOF'
#!/usr/bin/env python3
"""
example package
Robot control system with FSM architecture
"""

from controllers import *
from services import *
from utils import *

__all__ = [
    # Controllers
    'BaseController',
    'LineFollowController',
    'TrafficController',
    'ParkingController',
    'TunnelController',
    # Services
    'PositionBuffer',
    'TraversePlayer',
    'WallFollower',
    'TrafficLightNode',
    # Utils
    'normalize_angle',
    'get_angle_delta',
    'rad_to_deg',
    'deg_to_rad',
    'is_green_traffic_light',
    'is_parking_sign',
    'is_tunnel_sign',
    'is_near_sign',
]
EOF

echo -e "${GREEN}✅ $SRC_DIR/__init__.py${NC}"

# ================================================================
# 4. robot_fsm.py
# ================================================================

cat > "$SRC_DIR/robot_fsm.py" << 'EOF'
#!/usr/bin/env python3
"""
robot_fsm.py — Конечный автомат (ядро системы)
Управляет переключением между состояниями:
    LINE_FOLLOW → TRAFFIC → LINE_FOLLOW → PARKING → LINE_FOLLOW → TUNNEL → DONE

Светофор — ОДИН РАЗ, остается GREEN навсегда.
Движение — ТОЛЬКО ВПЕРЕД, от старта до финиша.
"""

import rospy
from controllers.line_follow_controller import LineFollowController
from controllers.traffic_controller import TrafficController
from controllers.parking_controller import ParkingController
from controllers.tunnel_controller import TunnelController
from services.traffic_light_node import TrafficLightNode


class RobotFSM:
    def __init__(self):
        rospy.init_node('robot_fsm', anonymous=True)
        
        # Инициализация контроллеров
        self.line_follow = LineFollowController()
        self.traffic = TrafficController()
        self.parking = ParkingController()
        self.tunnel = TunnelController()
        
        # Инициализация светофора (независимый OOP-объект)
        self.traffic_light = TrafficLightNode()
        
        # Состояния
        self.STATES = {
            'LINE_FOLLOW': 0,
            'TRAFFIC': 1,
            'PARKING': 2,
            'TUNNEL': 3,
            'DONE': 4
        }
        
        self.current_state = self.STATES['LINE_FOLLOW']
        
        # Счетчик для светофора (только один раз)
        self.traffic_count = 0
        self.MAX_TRAFFIC = 1  # ТОЛЬКО ОДИН РАЗ!
        
        # Флаг завершения
        self.mission_complete = False
        
        # Частота цикла
        self.rate = rospy.Rate(10)
        
        rospy.loginfo("=" * 60)
        rospy.loginfo("🚦 ROBOT FSM INITIALIZED")
        rospy.loginfo("=" * 60)
        rospy.loginfo("States:")
        rospy.loginfo("  0: LINE_FOLLOW")
        rospy.loginfo("  1: TRAFFIC (ONCE ONLY)")
        rospy.loginfo("  2: PARKING")
        rospy.loginfo("  3: TUNNEL")
        rospy.loginfo("  4: DONE")
        rospy.loginfo("=" * 60)
        rospy.loginfo("Starting in LINE_FOLLOW state")

    def _log_state(self, state_name):
        """Логирование перехода"""
        rospy.loginfo(f"🔄 FSM: → {state_name}")

    def run(self):
        """Основной цикл FSM"""
        while not rospy.is_shutdown() and not self.mission_complete:
            
            # ============================================================
            # СОСТОЯНИЕ: LINE_FOLLOW
            # ============================================================
            if self.current_state == self.STATES['LINE_FOLLOW']:
                self.line_follow.run()
                
                # Проверяем детекцию светофора (через traffic controller)
                # Переход в TRAFFIC если светофор обнаружен
                # Используем флаг из traffic controller или проверяем через /new_blobs
                if self.traffic_count == 0 and self._is_traffic_light_detected():
                    self._log_state('TRAFFIC')
                    self.current_state = self.STATES['TRAFFIC']
                    # Включаем режим приближения к парковке
                    self.line_follow.enable_parking_approach(False)
                
                # Проверяем детекцию знака парковки
                if self.traffic_count > 0 and self._is_parking_sign_detected():
                    self._log_state('PARKING')
                    self.current_state = self.STATES['PARKING']
                    self.line_follow.enable_parking_approach(True)
                
                # Проверяем детекцию знака тоннеля
                if self._is_tunnel_sign_detected():
                    self._log_state('TUNNEL')
                    self.current_state = self.STATES['TUNNEL']
                    self.line_follow.enable_parking_approach(False)
            
            # ============================================================
            # СОСТОЯНИЕ: TRAFFIC (ОДИН РАЗ)
            # ============================================================
            elif self.current_state == self.STATES['TRAFFIC']:
                self.traffic.run()
                
                if self.traffic.is_green():
                    rospy.loginfo("🟢 Traffic light is GREEN!")
                    self.traffic_count += 1
                    rospy.loginfo(f"📊 Traffic count: {self.traffic_count}/{self.MAX_TRAFFIC}")
                    
                    # Возвращаемся в LINE_FOLLOW
                    self._log_state('LINE_FOLLOW')
                    self.current_state = self.STATES['LINE_FOLLOW']
            
            # ============================================================
            # СОСТОЯНИЕ: PARKING
            # ============================================================
            elif self.current_state == self.STATES['PARKING']:
                self.parking.run()
                
                if self.parking.is_completed():
                    rospy.loginfo("✅ Parking completed!")
                    # Возвращаемся в LINE_FOLLOW
                    self._log_state('LINE_FOLLOW')
                    self.current_state = self.STATES['LINE_FOLLOW']
                    self.line_follow.enable_parking_approach(False)
            
            # ============================================================
            # СОСТОЯНИЕ: TUNNEL
            # ============================================================
            elif self.current_state == self.STATES['TUNNEL']:
                self.tunnel.run()
                
                if self.tunnel.is_completed():
                    rospy.loginfo("✅ Tunnel completed!")
                    self._log_state('DONE')
                    self.current_state = self.STATES['DONE']
            
            # ============================================================
            # СОСТОЯНИЕ: DONE
            # ============================================================
            elif self.current_state == self.STATES['DONE']:
                rospy.loginfo("🏁 MISSION COMPLETE! Stopping robot...")
                
                # Останавливаем робота
                self.line_follow.stop_robot()
                
                # Запускаем мигание желтым
                self.traffic_light.start_blinking()
                
                self.mission_complete = True
                rospy.loginfo("💡 Traffic light blinking yellow")
                rospy.loginfo("=" * 60)
                rospy.loginfo("🏁 ROBOT FINISHED")
                rospy.loginfo("=" * 60)
            
            # Задержка
            self.rate.sleep()

    # ============================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ДЛЯ ДЕТЕКЦИИ
    # ============================================================

    def _is_traffic_light_detected(self):
        """
        Проверяет, обнаружен ли светофор
        Использует данные из TrafficController
        """
        # В реальности здесь проверка через /new_blobs
        # Для простоты используем флаг из TrafficController
        # или проверяем наличие блоба с id=0
        return rospy.get_param('~traffic_detected', False)

    def _is_parking_sign_detected(self):
        """
        Проверяет, обнаружен ли знак парковки
        """
        return rospy.get_param('~parking_detected', False)

    def _is_tunnel_sign_detected(self):
        """
        Проверяет, обнаружен ли знак тоннеля
        """
        return rospy.get_param('~tunnel_detected', False)


# ============================================================
# ТОЧКА ВХОДА
# ============================================================

if __name__ == '__main__':
    try:
        fsm = RobotFSM()
        fsm.run()
    except rospy.ROSInterruptException:
        pass
    except KeyboardInterrupt:
        rospy.loginfo("⏹️ FSM interrupted by user")
EOF

echo -e "${GREEN}✅ $SRC_DIR/robot_fsm.py${NC}"

# ================================================================
# 5. УСТАНОВКА ПРАВ ИСПОЛНЕНИЯ
# ================================================================

find "$SRC_DIR" -name "*.py" -exec chmod +x {} \;

# ================================================================
# 6. ИТОГ
# ================================================================

echo -e "\n${BLUE}================================================================${NC}"
echo -e "${GREEN}✅ FSM УСТАНОВЛЕНА${NC}"
echo -e "${BLUE}================================================================${NC}"

echo -e "\n${YELLOW}📁 Структура:${NC}"
echo -e "${BLUE}$SRC_DIR/${NC}"
echo -e "├── ${GREEN}__init__.py${NC}"
echo -e "└── ${GREEN}robot_fsm.py${NC}"
echo -e "    └── RobotFSM (конечный автомат)${NC}"

echo -e "\n${YELLOW}📊 Последовательность состояний:${NC}"
echo -e "  ${GREEN}LINE_FOLLOW${NC} → ${YELLOW}TRAFFIC${NC} (1 раз) → ${GREEN}LINE_FOLLOW${NC} → ${BLUE}PARKING${NC} → ${GREEN}LINE_FOLLOW${NC} → ${PURPLE}TUNNEL${NC} → ${RED}DONE${NC}"

echo -e "\n${GREEN}🎉 ВСЕ МОДУЛИ УСТАНОВЛЕНЫ!${NC}"
echo -e "${BLUE}================================================================${NC}"
