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
