#!/usr/bin/env python3
"""
robot_config.py — Centralized configuration for all modules.
"""

# ========== Line Following ==========
LINE_FOLLOW_BASE_SPEED = 0.2
LINE_FOLLOW_MAX_SPEED = 0.35
LINE_FOLLOW_SPEED_REDUCTION = 0.08
LINE_FOLLOW_KP = 0.007
LINE_FOLLOW_KI = 0.000005
LINE_FOLLOW_KD = 0.0
LINE_FOLLOW_ERROR_TIMEOUT = 0.5  # seconds before recovery mode

# ========== Traverse Player ==========
TRAVERSE_SPEED = 0.2
TRAVERSE_KP_ANGULAR = 0.8

# ========== Wall Follower ==========
WALL_FOLLOW_TARGET_DISTANCE = 0.5
WALL_FOLLOW_KP = 0.8
WALL_FOLLOW_SPEED = 0.2

# ========== Parking ==========
PARKING_SPEED_FORWARD = 0.15
PARKING_SPEED_BACKWARD = -0.10
PARKING_ANGULAR_SPEED = 0.4
PARKING_DRIVE_STRAIGHT_DURATION = 1.5
PARKING_STOP_DURATION = 3.5
PARKING_TARGET_ANGLE_LEFT = -90
PARKING_TARGET_ANGLE_RIGHT = 90
PARKING_ANGLE_TOLERANCE = 5
PARKING_TURN_TIMEOUT = 4.0

# ========== Traffic Light ==========
TRAFFIC_GREEN_DURATION = 5.0
TRAFFIC_YELLOW_DURATION = 2.0
TRAFFIC_RED_DURATION = 10.0
TRAFFIC_CYCLE_OFFSET = 0.0

TRAFFIC_CLOSE_AREA_THRESHOLD = 5000   # (optional, for logging)
TRAFFIC_LIGHT_POSITION_X = -1.44
TRAFFIC_LIGHT_POSITION_Y = -0.47

# Stop distance from the traffic light (meters)
TRAFFIC_STOP_DISTANCE = 0.5           # robot stops 0.5 m before the light
# Extra margin for starting braking (meters)
TRAFFIC_BRAKING_MARGIN = 0.5          # start braking when distance <= required_stop_distance + margin

# ==== Yellow‑light passing parameters ====
# Acceleration when passing yellow (m/s²)
TRAFFIC_PASS_ACCELERATION = 0.2
# Max speed allowed when passing (m/s)
TRAFFIC_PASS_MAX_SPEED = 0.4

# ========== Braking ==========
BRAKING_NORMAL_RATE = 0.3             # m/s²  (gradual)
BRAKING_EMERGENCY_RATE = 0.8          # m/s²  (urgent)
BRAKING_SPEED_THRESHOLD = 0.15        # m/s – above this use emergency rate

# ========== Obstacle ==========
OBSTACLE_STOP_DISTANCE = 0.2

# ========== Tunnel ==========
TUNNEL_WALL_DISTANCE = 1.0
TUNNEL_TURN_ANGLE = 90
TUNNEL_ANGLE_TOLERANCE = 5
TUNNEL_DETECTION_DISTANCE = 5.0
TUNNEL_N_POINTS = 3

# ========== Position Buffer ==========
POSITION_BUFFER_SIZE = 5
POSITION_BUFFER_INTERVAL = 1.0