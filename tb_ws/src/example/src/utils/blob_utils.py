#!/usr/bin/env python3
"""
Утилиты для работы с blob'ами
"""


def is_near_sign(blob, center_min=200, center_max=450):
    """
    Проверяет, находится ли знак в непосредственной близости от робота
    
    Аргументы:
        blob: Blob — объект из топика /new_blobs
        center_min: int — минимальное значение x для близости
        center_max: int — максимальное значение x для близости
    
    Возвращает:
        bool — True если знак близко
    """
    if center_min < blob.pose.x < center_max:
        return True
    return False


def get_blob_id(blob):
    """
    Возвращает ID blob'а
    
    ID:
        0 — зелёный светофор
        1 — красный светофор
        2 — знак парковки
        3 — знак туннеля
    """
    return blob.id


def is_green_traffic_light(blob):
    """Проверяет, является ли blob зелёным светофором"""
    return blob.id == 0


def is_parking_sign(blob):
    """Проверяет, является ли blob знаком парковки"""
    return blob.id == 2


def is_tunnel_sign(blob):
    """Проверяет, является ли blob знаком туннеля"""
    return blob.id == 3
