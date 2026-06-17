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
