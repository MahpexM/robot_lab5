#!/usr/bin/env python3
"""
Утилиты для работы с углами
"""

import math



def normalize_angle(angle):
    """
    Приводит угол к диапазону [-pi, pi]
    
    Аргументы:
        angle: float — угол в радианах
    
    Возвращает:
        float — нормализованный угол
    """
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


def get_angle_delta(start, current):
    """
    Вычисляет разницу между двумя углами с учётом перехода через 0
    
    Аргументы:
        start: float — начальный угол
        current: float — текущий угол
    
    Возвращает:
        float — разница углов в радианах
    """
    delta = current - start
    return normalize_angle(delta)


def rad_to_deg(rad):
    """Переводит радианы в градусы"""
    return math.degrees(rad)


def deg_to_rad(deg):
    """Переводит градусы в радианы"""
    return math.radians(deg)
