#!/usr/bin/env python3
"""
parking_controller.py — Diagnostic version: logs all blobs.
"""

import rospy
import math
from time import time
from blobs_msgs.msg import BlobArray
from sensor_msgs.msg import Imu
from geometry_msgs.msg import Twist
from .base_controller import BaseController
from utils.angle_utils import get_angle_delta, rad_to_deg, deg_to_rad
from config.robot_config import (
    PARKING_SPEED_FORWARD,
    PARKING_SPEED_BACKWARD,
    PARKING_ANGULAR_SPEED,
    PARKING_DRIVE_STRAIGHT_DURATION,
    PARKING_STOP_DURATION,
    PARKING_TARGET_ANGLE_LEFT,
    PARKING_TARGET_ANGLE_RIGHT,
    PARKING_ANGLE_TOLERANCE,
    PARKING_TURN_TIMEOUT,
)


class ParkingController(BaseController):
    def __init__(self):
        super().__init__()

        self.PARKING_SPEED_FORWARD = PARKING_SPEED_FORWARD
        self.PARKING_SPEED_BACKWARD = PARKING_SPEED_BACKWARD
        self.PARKING_ANGULAR_SPEED = PARKING_ANGULAR_SPEED
        self.PARKING_DRIVE_STRAIGHT_DURATION = PARKING_DRIVE_STRAIGHT_DURATION
        self.PARKING_STOP_DURATION = PARKING_STOP_DURATION
        self.PARKING_TARGET_ANGLE_LEFT = deg_to_rad(PARKING_TARGET_ANGLE_LEFT)
        self.PARKING_TARGET_ANGLE_RIGHT = deg_to_rad(PARKING_TARGET_ANGLE_RIGHT)
        self.PARKING_ANGLE_TOLERANCE = deg_to_rad(PARKING_ANGLE_TOLERANCE)
        self.PARKING_TURN_TIMEOUT = PARKING_TURN_TIMEOUT

        self.current_heading = 0.0
        self.initial_heading = 0.0
        self.imu_available = False
        self.last_imu_time = 0

        self.parking_detected = False
        self.parking_started = False
        self.parking_phase = 0
        self.parking_time = 0
        self.parking_completed = False
        self.parking_sign_spotted = False

        # Centre region – relaxed
        self.CENTER_X_MIN = 180
        self.CENTER_X_MAX = 470
        self.CENTER_Y_MIN = 80
        self.CENTER_Y_MAX = 370

        self.blob_counter = 0

        rospy.Subscriber('/new_blobs', BlobArray, self._blob_callback)
        rospy.Subscriber('/imu', Imu, self._imu_callback)

        rospy.loginfo("🔍 ParkingController DIAGNOSTIC mode – logging all blobs")

    def _imu_callback(self, msg):
        q = msg.orientation
        self.current_heading = math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )
        self.imu_available = True
        self.last_imu_time = time()

    def _blob_callback(self, msg):
        if self.parking_completed or self.parking_started:
            return

        self.blob_counter += 1
        rospy.loginfo(f"📸 [{self.blob_counter}] Received {len(msg.blobs)} blobs")

        for blob in msg.blobs:
            x = blob.pose.x
            y = blob.pose.y
            # Try to get size if available
            size = blob.width * blob.height if hasattr(blob, 'width') else getattr(blob, 'size', 0)
            rospy.loginfo(f"🔍 Blob ID={blob.id}, x={x:.1f}, y={y:.1f}, size={size}")

            # If it's a parking sign (ID 1 or 2 or 3 – we try all)
            if blob.id in [1, 2, 3]:
                if self.CENTER_X_MIN < x < self.CENTER_X_MAX and self.CENTER_Y_MIN < y < self.CENTER_Y_MAX:
                    rospy.loginfo(f"🅿️ Parking blob in centre! ID={blob.id}, x={x:.1f}, y={y:.1f}")
                    self.parking_sign_spotted = True
                    # Trigger parking immediately (no distance check)
                    self.parking_detected = True
                    if not self.parking_started:
                        rospy.loginfo("🚗 STARTING PARKING (S-maneuver)")
                        self._start_parking()
                    break
                else:
                    rospy.loginfo(f"⏭️ Parking blob outside centre (x={x:.1f}, y={y:.1f})")

    def _start_parking(self):
        self.parking_started = True
        self.parking_phase = 1
        self.parking_time = time()
        self.initial_heading = self.current_heading
        rospy.loginfo("🅿️ PHASE 1: FORWARD + LEFT turn")

    def _check_turn_completed(self, initial, current, target, tolerance):
        delta = get_angle_delta(initial, current)
        return abs(delta) >= abs(target) - tolerance

    def _is_imu_valid(self):
        if not self.imu_available:
            return False
        if time() - self.last_imu_time > 1.0:
            return False
        return True

    def do_parking(self):
        if not self.parking_started or self.parking_completed:
            return

        now = time()
        elapsed = now - self.parking_time

        # PHASE 1: FORWARD + LEFT
        if self.parking_phase == 1:
            self.set_velocity(self.PARKING_SPEED_FORWARD, self.PARKING_ANGULAR_SPEED)

            if self._is_imu_valid():
                if self._check_turn_completed(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 2
                    self.parking_time = now
                    self.initial_heading = self.current_heading
                    rospy.loginfo("✅ Left turn complete")
                    rospy.loginfo("🅿️ PHASE 2: Drive STRAIGHT (1.5s)")
            elif elapsed > self.PARKING_TURN_TIMEOUT:
                self.parking_phase = 2
                self.parking_time = now
                rospy.logwarn("⚠️ Turn timeout")

        # PHASE 2: FORWARD
        elif self.parking_phase == 2:
            self.set_velocity(self.PARKING_SPEED_FORWARD, 0.0)

            if elapsed > self.PARKING_DRIVE_STRAIGHT_DURATION:
                self.parking_phase = 3
                self.parking_time = now
                self.initial_heading = self.current_heading
                rospy.loginfo("✅ Straight drive complete")
                rospy.loginfo("🅿️ PHASE 3: FORWARD + RIGHT turn")

        # PHASE 3: FORWARD + RIGHT
        elif self.parking_phase == 3:
            self.set_velocity(self.PARKING_SPEED_FORWARD, -self.PARKING_ANGULAR_SPEED)

            if self._is_imu_valid():
                if self._check_turn_completed(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_RIGHT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 4
                    self.parking_time = now
                    rospy.loginfo("✅ Right turn complete")
                    rospy.loginfo(f"🅿️ PHASE 4: STOP ({self.PARKING_STOP_DURATION}s)")
            elif elapsed > self.PARKING_TURN_TIMEOUT:
                self.parking_phase = 4
                self.parking_time = now
                rospy.logwarn("⚠️ Turn timeout")

        # PHASE 4: STOP
        elif self.parking_phase == 4:
            self.stop_robot()

            if elapsed > self.PARKING_STOP_DURATION:
                self.parking_phase = 5
                self.parking_time = now
                self.initial_heading = self.current_heading
                rospy.loginfo("✅ Stop complete")
                rospy.loginfo("🅿️ PHASE 5: BACKWARD + LEFT turn")

        # PHASE 5: BACKWARD + LEFT
        elif self.parking_phase == 5:
            self.set_velocity(self.PARKING_SPEED_BACKWARD, self.PARKING_ANGULAR_SPEED)

            if self._is_imu_valid():
                if self._check_turn_completed(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self._finish_parking()
                elif elapsed > self.PARKING_TURN_TIMEOUT:
                    rospy.logwarn("⚠️ Turn timeout")
                    self._finish_parking()
            elif elapsed > self.PARKING_TURN_TIMEOUT:
                self._finish_parking()

    def _finish_parking(self):
        self.parking_phase = 6
        self.parking_completed = True
        self.parking_started = False
        rospy.loginfo("✅ PARKING COMPLETE!")
        self.stop_robot()

    def is_completed(self):
        return self.parking_completed

    def is_detected(self):
        return self.parking_detected

    def is_active(self):
        return self.parking_started

    def run(self):
        if self.check_obstacle():
            return
        if self.is_active():
            self.do_parking()
        else:
            rospy.sleep(0.01)