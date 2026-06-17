#!/bin/bash
# ========================================================================
# install_utils.sh — Установка утилит (чистые функции)
# Модули: angle_utils.py, blob_utils.py
# Зависимости: НЕТ
# ========================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}  🔧 УСТАНОВКА UTILS (чистые функции)${NC}"
echo -e "${BLUE}================================================================${NC}"

# ================================================================
# 1. ПУТИ
# ================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$SCRIPT_DIR/src"
UTILS_DIR="$SRC_DIR/utils"

mkdir -p "$UTILS_DIR"

echo -e "${GREEN}✅ Папка: $UTILS_DIR${NC}"

# ================================================================
# 2. ЧИСТКА
# ================================================================

echo -e "\n${YELLOW}🗑️  Чистка старых файлов...${NC}"
rm -f "$UTILS_DIR"/*.py 2>/dev/null

# ================================================================
# 3. __init__.py
# ================================================================

cat > "$UTILS_DIR/__init__.py" << 'EOF'
#!/usr/bin/env python3
from angle_utils import normalize_angle, get_angle_delta, rad_to_deg, deg_to_rad
from blob_utils import is_green_traffic_light, is_parking_sign, is_tunnel_sign, is_near_sign

__all__ = [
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

echo -e "${GREEN}✅ $UTILS_DIR/__init__.py${NC}"

# ================================================================
# 4. angle_utils.py
# ================================================================

cat > "$UTILS_DIR/angle_utils.py" << 'EOF'
#!/usr/bin/env python3
"""
angle_utils.py — Утилиты для работы с углами
Чистые функции, без состояния
"""

import math


def normalize_angle(angle):
    """
    Приводит угол к диапазону [-π, π]
    
    Args:
        angle: float — угол в радианах
        
    Returns:
        float — нормализованный угол
    """
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


def get_angle_delta(start, current):
    """
    Вычисляет разницу между текущим и начальным углом
    с нормализацией
    
    Args:
        start: float — начальный угол (рад)
        current: float — текущий угол (рад)
        
    Returns:
        float — нормализованная разница (рад)
    """
    return normalize_angle(current - start)


def rad_to_deg(rad):
    """Перевод радиан в градусы"""
    return math.degrees(rad)


def deg_to_rad(deg):
    """Перевод градусов в радианы"""
    return math.radians(deg)


def is_angle_reached(current, target, tolerance):
    """
    Проверяет, достигнут ли целевой угол с допуском
    
    Args:
        current: float — текущий угол (рад)
        target: float — целевой угол (рад)
        tolerance: float — допуск (рад)
        
    Returns:
        bool — True если угол достигнут
    """
    delta = abs(normalize_angle(current - target))
    return delta <= tolerance


def angle_difference(a, b):
    """
    Вычисляет минимальную разницу между двумя углами
    
    Args:
        a: float — первый угол (рад)
        b: float — второй угол (рад)
        
    Returns:
        float — минимальная разница (рад)
    """
    return normalize_angle(a - b)
EOF

echo -e "${GREEN}✅ $UTILS_DIR/angle_utils.py${NC}"

# ================================================================
# 5. blob_utils.py
# ================================================================

cat > "$UTILS_DIR/blob_utils.py" << 'EOF'
#!/usr/bin/env python3
"""
blob_utils.py — Утилиты для детекции blobs (знаков)
Чистые функции, без состояния
"""


def is_near_sign(blob, center_min=200, center_max=450):
    """
    Проверяет, находится ли blob в зоне детекции
    
    Args:
        blob: Blob — объект из /new_blobs
        center_min: int — минимальная координата x
        center_max: int — максимальная координата x
        
    Returns:
        bool — True если blob в зоне
    """
    return center_min < blob.pose.x < center_max


def is_green_traffic_light(blob):
    """
    Проверяет, является ли blob зеленым светофором
    
    Args:
        blob: Blob — объект из /new_blobs
        
    Returns:
        bool — True если это зеленый светофор
    """
    return blob.id == 0


def is_parking_sign(blob):
    """
    Проверяет, является ли blob знаком парковки
    
    Args:
        blob: Blob — объект из /new_blobs
        
    Returns:
        bool — True если это знак парковки
    """
    return blob.id == 2


def is_tunnel_sign(blob):
    """
    Проверяет, является ли blob знаком тоннеля
    
    Args:
        blob: Blob — объект из /new_blobs
        
    Returns:
        bool — True если это знак тоннеля
    """
    return blob.id == 3


def is_any_sign(blob):
    """
    Проверяет, является ли blob любым значимым знаком
    
    Args:
        blob: Blob — объект из /new_blobs
        
    Returns:
        bool — True если это любой из знаков (0, 2, 3)
    """
    return blob.id in (0, 2, 3)


def get_sign_type(blob):
    """
    Возвращает тип знака в виде строки
    
    Args:
        blob: Blob — объект из /new_blobs
        
    Returns:
        str — 'traffic_light', 'parking', 'tunnel', или 'unknown'
    """
    if is_green_traffic_light(blob):
        return 'traffic_light'
    elif is_parking_sign(blob):
        return 'parking'
    elif is_tunnel_sign(blob):
        return 'tunnel'
    else:
        return 'unknown'
EOF

echo -e "${GREEN}✅ $UTILS_DIR/blob_utils.py${NC}"

# ================================================================
# 6. ИТОГ
# ================================================================

echo -e "\n${BLUE}================================================================${NC}"
echo -e "${GREEN}✅ UTILS УСТАНОВЛЕНЫ${NC}"
echo -e "${BLUE}================================================================${NC}"

echo -e "\n${YELLOW}📁 Структура:${NC}"
echo -e "${BLUE}$UTILS_DIR/${NC}"
echo -e "├── ${GREEN}__init__.py${NC}"
echo -e "├── ${GREEN}angle_utils.py${NC}"
echo -e "│   ├── normalize_angle()${NC}"
echo -e "│   ├── get_angle_delta()${NC}"
echo -e "│   ├── rad_to_deg()${NC}"
echo -e "│   ├── deg_to_rad()${NC}"
echo -e "│   ├── is_angle_reached()${NC}"
echo -e "│   └── angle_difference()${NC}"
echo -e "└── ${GREEN}blob_utils.py${NC}"
echo -e "    ├── is_near_sign()${NC}"
echo -e "    ├── is_green_traffic_light()${NC}"
echo -e "    ├── is_parking_sign()${NC}"
echo -e "    ├── is_tunnel_sign()${NC}"
echo -e "    ├── is_any_sign()${NC}"
echo -e "    └── get_sign_type()${NC}"

echo -e "\n${GREEN}🎉 ГОТОВО! Утилиты установлены.${NC}"
