#!/usr/bin/env python3
"""
traffic_controller.py — Traffic light handler with distance‑based braking
and yellow‑light pass logic. Uses slope interpolation to detect passing.
"""

import rospy
import threading
import time
import math
from std_msgs.msg import Int32, Bool
from blobs_msgs.msg import BlobArray
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_srvs.srv import Empty
from .base_controller import BaseController
from config.robot_config import (
    TRAFFIC_GREEN_DURATION,
    TRAFFIC_YELLOW_DURATION,
    TRAFFIC_RED_DURATION,
    TRAFFIC_CYCLE_OFFSET,
    TRAFFIC_CLOSE_AREA_THRESHOLD,
    TRAFFIC_LIGHT_POSITION_X,
    TRAFFIC_LIGHT_POSITION_Y,
    TRAFFIC_STOP_DISTANCE,
    TRAFFIC_BRAKING_MARGIN,
    BRAKING_NORMAL_RATE,
    BRAKING_EMERGENCY_RATE,
    BRAKING_SPEED_THRESHOLD,
    TRAFFIC_PASS_ACCELERATION,
    TRAFFIC_PASS_MAX_SPEED,
)


class TrafficController(BaseController):
    def __init__(self):
        super().__init__()
        self.sub_state = rospy.Subscriber('/traffic_state', Int32, self._state_callback)
        self.sub_blobs = rospy.Subscriber('/new_blobs', BlobArray, self._blob_callback)
        self.sub_odom = rospy.Subscriber('/odom', Odometry, self._odom_callback)
        self.pub_emergency = rospy.Publisher('/robot/emergency_stop', Bool, queue_size=1)
        self.pub_brake_override = rospy.Publisher('/robot/brake_override', Bool, queue_size=1)

        # Internal state
        self.traffic_detected = False
        self.traffic_completed = False
        self.current_state = -1
        self.detection_time = None

        # Proximity (for logging, but braking uses distance)
        self.CLOSE_AREA_THRESHOLD = TRAFFIC_CLOSE_AREA_THRESHOLD
        self.is_close = False

        # Distance‑based parameters
        self.light_x = TRAFFIC_LIGHT_POSITION_X
        self.light_y = TRAFFIC_LIGHT_POSITION_Y
        self.stop_dist = TRAFFIC_STOP_DISTANCE
        self.braking_margin = TRAFFIC_BRAKING_MARGIN
        self.robot_x = 0.0
        self.robot_y = 0.0
        self.current_speed = 0.0

        # Distance buffer for slope detection
        self.distance_buffer = []
        self.buffer_size = 5
        self.min_distance = float('inf')
        self.passed_light = False

        # Slope counter for positive slope persistence
        self.positive_slope_count = 0
        self.positive_slope_threshold = 15   # ~1.5 seconds at 10 Hz

        # Braking state machine
        self.brake_state = 'IDLE'      # IDLE, BRAKING, STOPPED, PASSING
        self.brake_start_time = 0
        self.brake_target_speed = 0.0
        self.required_stop_distance = 0.0
        self.pass_accel = TRAFFIC_PASS_ACCELERATION
        self.pass_max_speed = TRAFFIC_PASS_MAX_SPEED

        # Config for deceleration
        self.normal_rate = BRAKING_NORMAL_RATE
        self.emergency_rate = BRAKING_EMERGENCY_RATE
        self.speed_threshold = BRAKING_SPEED_THRESHOLD

        # Track last published values to avoid spamming
        self._last_emergency = False
        self._last_brake = False

        # Master/slave sync
        self.master_available = False
        try:
            rospy.wait_for_service('/traffic_master_ready', timeout=1.0)
            master_ready = rospy.ServiceProxy('/traffic_master_ready', Empty)
            master_ready()
            self.master_available = True
            rospy.loginfo("✅ Connected to master traffic light. Disabling internal cycle.")
        except (rospy.ServiceException, rospy.ROSException):
            rospy.logwarn("⚠️ Master not found. Falling back to internal traffic light cycle.")
            self.master_available = False

        # Internal cycle fallback
        self.cycle_running = False
        self.external_state = -1
        self.last_external_time = 0
        self.GREEN_DURATION = TRAFFIC_GREEN_DURATION
        self.YELLOW_DURATION = TRAFFIC_YELLOW_DURATION
        self.RED_DURATION = TRAFFIC_RED_DURATION
        self.cycle_offset = TRAFFIC_CYCLE_OFFSET

        if not self.master_available:
            self._start_cycle()
        else:
            rospy.loginfo("🔄 Following master traffic light state.")

        rospy.loginfo("✅ TrafficController: distance‑based braking + yellow‑pass logic + slope pass detection")

    # ===== ODOM / DISTANCE =====
    def _odom_callback(self, msg):
        self.robot_x = msg.pose.pose.position.x
        self.robot_y = msg.pose.pose.position.y
        vx = msg.twist.twist.linear.x
        vy = msg.twist.twist.linear.y
        self.current_speed = math.hypot(vx, vy)

        dist = math.hypot(self.robot_x - self.light_x,
                          self.robot_y - self.light_y)

        # Update distance buffer
        now = time.time()
        self.distance_buffer.append((now, dist))
        if len(self.distance_buffer) > self.buffer_size:
            self.distance_buffer.pop(0)

        # Compute slope if we have enough samples
        if len(self.distance_buffer) >= self.buffer_size:
            first_time, first_dist = self.distance_buffer[0]
            last_time, last_dist = self.distance_buffer[-1]
            dt = last_time - first_time
            if dt > 0.1:
                slope = (last_dist - first_dist) / dt
                if slope > 0.01 and self.min_distance < 1.0:
                    self.positive_slope_count += 1
                    if self.positive_slope_count >= self.positive_slope_threshold and not self.passed_light:
                        self.passed_light = True
                        rospy.loginfo("🚦 Passed traffic light (positive slope for ~1.5s).")
                        self.traffic_completed = True
                        self._set_emergency(False)
                        self._set_brake(False)
                        self.brake_state = 'IDLE'
                else:
                    self.positive_slope_count = 0

        # Update minimum distance
        if dist < self.min_distance:
            self.min_distance = dist

        # Compute required stopping distance
        rate = self.emergency_rate if self.current_speed > self.speed_threshold else self.normal_rate
        if rate > 0:
            self.required_stop_distance = (self.current_speed ** 2) / (2 * rate)
        else:
            self.required_stop_distance = 0.0

    # ===== INTERNAL CYCLE (fallback) =====
    def _start_cycle(self):
        if self.cycle_running:
            return
        self.cycle_running = True
        t = threading.Thread(target=self._cycle_loop)
        t.daemon = True
        t.start()

    def _cycle_loop(self):
        pub = rospy.Publisher('/traffic_state', Int32, queue_size=10)
        if self.cycle_offset > 0:
            rospy.loginfo(f"⏳ Traffic light cycle starts in {self.cycle_offset:.1f}s")
            time.sleep(self.cycle_offset)

        cycle_start = time.time()
        phase_start = cycle_start
        current_state = 0
        last_log_time = 0

        while self.cycle_running and not rospy.is_shutdown():
            now = time.time()
            elapsed = now - cycle_start
            if elapsed < self.GREEN_DURATION:
                state = 0
            elif elapsed < self.GREEN_DURATION + self.YELLOW_DURATION:
                state = 1
            elif elapsed < self.GREEN_DURATION + self.YELLOW_DURATION + self.RED_DURATION:
                state = 2
            else:
                cycle_start = now
                state = 0

            if self.master_available:
                break

            self.current_state = state

            if state != current_state:
                current_state = state
                if state == 0:
                    rospy.loginfo("🟢 SWITCHING TO GREEN (internal)")
                elif state == 1:
                    rospy.loginfo("🟡 SWITCHING TO YELLOW (internal)")
                elif state == 2:
                    rospy.loginfo("🔴 SWITCHING TO RED (internal)")
                pub.publish(Int32(data=state))
                phase_start = now

            if now - last_log_time >= 1.0:
                last_log_time = now
                remaining = 0.0
                if state == 0:
                    remaining = max(0, self.GREEN_DURATION - (now - phase_start))
                    rospy.loginfo(f"🟢 GREEN remaining: {remaining:.1f}s")
                elif state == 1:
                    remaining = max(0, self.YELLOW_DURATION - (now - phase_start))
                    rospy.loginfo(f"🟡 YELLOW remaining: {remaining:.1f}s")
                elif state == 2:
                    remaining = max(0, self.RED_DURATION - (now - phase_start))
                    rospy.loginfo(f"🔴 RED remaining: {remaining:.1f}s")

            time.sleep(0.5)

    # ===== SUBSCRIBERS =====
    def _state_callback(self, msg):
        if self.passed_light or self.traffic_completed:
            return
        self.external_state = msg.data
        self.last_external_time = time.time()
        if self.external_state in [0,1,2] and not self.traffic_detected:
            rospy.loginfo("🚦 Traffic light detected via /traffic_state!")
            self.traffic_detected = True
            self.detection_time = time.time()
        if self.master_available:
            self.current_state = self.external_state

    def _blob_callback(self, msg):
        if self.passed_light or self.traffic_completed:
            return
        for blob in msg.blobs:
            if blob.id in [0,1,2]:
                area = blob.width * blob.height if hasattr(blob, 'width') else getattr(blob, 'size', 10000)
                self.is_close = area > self.CLOSE_AREA_THRESHOLD
                if self.is_close:
                    rospy.loginfo(f"🚦 Traffic light CLOSE (area={area})")
                if not self.traffic_detected:
                    self.traffic_detected = True
                    self.detection_time = time.time()
                return

    # ===== PUBLIC METHODS (used by FSM) =====
    def is_detected(self):
        return self.traffic_detected

    def is_green(self):
        return self.traffic_completed

    # ===== HELPER: only publish when state changes =====
    def _set_emergency(self, value):
        if self._last_emergency != value:
            self._last_emergency = value
            self.pub_emergency.publish(Bool(data=value))
            if value:
                rospy.logwarn("🛑 Emergency stop activated")
            else:
                rospy.loginfo("✅ Emergency stop released")

    def _set_brake(self, value):
        if self._last_brake != value:
            self._last_brake = value
            self.pub_brake_override.publish(Bool(data=value))
            if value:
                rospy.logwarn("🔧 Brake override active")
            else:
                rospy.loginfo("✅ Brake override released")

    # ===== BRAKING / PASSING LOGIC =====
    def _apply_brake(self, rate):
        if self.brake_state != 'BRAKING':
            self.brake_state = 'BRAKING'
            self.brake_start_time = time.time()
            self.brake_target_speed = self.current_speed
            self._set_brake(True)
            rospy.loginfo(f"🛞 Braking started (rate={rate:.2f} m/s²)")

        elapsed = time.time() - self.brake_start_time
        new_speed = max(0.0, self.brake_target_speed - rate * elapsed)
        if new_speed <= 0.01:
            self.stop_robot()
            self.brake_state = 'STOPPED'
            self._set_brake(False)
            self._set_emergency(True)
            rospy.loginfo("✅ Robot stopped (braking complete)")
            return
        twist = Twist()
        twist.linear.x = new_speed
        twist.angular.z = 0.0
        self.pub_vel.publish(twist)
        rospy.logdebug(f"Braking speed: {new_speed:.3f}")

    def _apply_acceleration(self, target_speed):
        if self.brake_state != 'PASSING':
            self.brake_state = 'PASSING'
            self.brake_start_time = time.time()
            self.brake_target_speed = self.current_speed
            self._set_brake(True)
            rospy.loginfo(f"🚀 Passing yellow – accelerating to {target_speed:.2f} m/s")

        elapsed = time.time() - self.brake_start_time
        new_speed = self.brake_target_speed + self.pass_accel * elapsed
        new_speed = min(new_speed, target_speed)

        if new_speed >= target_speed - 0.01:
            new_speed = target_speed

        twist = Twist()
        twist.linear.x = new_speed
        twist.angular.z = 0.0
        self.pub_vel.publish(twist)
        rospy.logdebug(f"Passing speed: {new_speed:.3f}")

    def run(self):
        # If passed or completed, release all brakes and return
        if self.passed_light or self.traffic_completed:
            if self.brake_state != 'IDLE':
                self._set_brake(False)
                self._set_emergency(False)
                self.brake_state = 'IDLE'
            rospy.sleep(0.01)
            return

        # Obstacle check (0.2 m)
        if self.check_obstacle():
            self._set_emergency(True)
            self._set_brake(False)
            rospy.sleep(0.01)
            return

        # If GREEN, release brakes and force movement
        if self.current_state == 0 and self.traffic_detected:
            if self.brake_state != 'IDLE' or self.stop_flag:
                rospy.loginfo("🟢 GREEN – Resuming normal operation")
                self._set_brake(False)
                self._set_emergency(False)
                self.brake_state = 'IDLE'
                self.stop_flag = False
                # Force a movement command to kickstart the line follower
                self.move_forward(0.1)
            rospy.sleep(0.01)
            return

        dist_to_light = math.hypot(self.robot_x - self.light_x,
                                   self.robot_y - self.light_y)

        # If moving away, release brake (safety)
        if dist_to_light > self.min_distance and self.brake_state != 'IDLE':
            rospy.loginfo("✅ Moving away from light – releasing brake")
            self._set_brake(False)
            self._set_emergency(False)
            self.brake_state = 'IDLE'
            rospy.sleep(0.01)
            return

        # Only act if light is RED or YELLOW, and the robot is close enough (distance < 3m)
        if self.traffic_detected and self.current_state in [1,2] and dist_to_light < 3.0:
            rate = self.emergency_rate if self.current_speed > self.speed_threshold else self.normal_rate
            req_stop = (self.current_speed ** 2) / (2 * rate) if rate > 0 else 0.0
            stop_threshold = req_stop + self.braking_margin

            if self.current_state == 1:  # YELLOW
                if dist_to_light <= stop_threshold:
                    rospy.loginfo(f"🟡 YELLOW – Can stop (dist={dist_to_light:.2f} <= {stop_threshold:.2f}) – braking")
                    if self.brake_state != 'BRAKING' and self.brake_state != 'STOPPED':
                        self._apply_brake(rate)
                    elif self.brake_state == 'STOPPED':
                        self._set_emergency(True)
                        self._set_brake(False)
                    else:
                        self._apply_brake(rate)
                else:
                    rospy.loginfo(f"🟡 YELLOW – Cannot stop (dist={dist_to_light:.2f} > {stop_threshold:.2f}) – accelerating")
                    target = min(max(self.current_speed, self.pass_max_speed), self.pass_max_speed)
                    self._apply_acceleration(target)
            elif self.current_state == 2:  # RED
                if dist_to_light <= stop_threshold:
                    if self.brake_state != 'BRAKING' and self.brake_state != 'STOPPED':
                        rospy.loginfo(f"🔴 RED – Braking (dist={dist_to_light:.2f} <= {stop_threshold:.2f})")
                        self._apply_brake(rate)
                    elif self.brake_state == 'STOPPED':
                        self._set_emergency(True)
                        self._set_brake(False)
                    else:
                        self._apply_brake(rate)
                else:
                    if self.brake_state != 'IDLE':
                        rospy.loginfo("🔴 RED but still far – releasing brake")
                        self._set_brake(False)
                        self._set_emergency(False)
                        self.brake_state = 'IDLE'
            else:
                if self.brake_state != 'IDLE':
                    self._set_brake(False)
                    self._set_emergency(False)
                    self.brake_state = 'IDLE'
        else:
            if self.brake_state != 'IDLE':
                self._set_brake(False)
                self._set_emergency(False)
                self.brake_state = 'IDLE'

        rospy.sleep(0.01)