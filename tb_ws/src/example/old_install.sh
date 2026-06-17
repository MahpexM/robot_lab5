#!/bin/bash
# ========================================================================
# Скрипт: setup_fixed_dirs.sh
# ПАПКИ: controllers/, services/, utils/ — ЕСТЬ
# ИМПОРТЫ: без точек (from utils.blob_utils import ...)
# ========================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}  🚀 УСТАНОВКА (папки есть, импорты без точек)${NC}"
echo -e "${BLUE}================================================================${NC}"

# ================================================================
# 1. ПУТИ
# ================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACKAGE_DIR="$SCRIPT_DIR/src/example"
SRC_DIR="$PACKAGE_DIR/src"
CONTROLLERS_DIR="$SRC_DIR/controllers"
SERVICES_DIR="$SRC_DIR/services"
UTILS_DIR="$SRC_DIR/utils"

echo -e "${GREEN}✅ Папка: $SRC_DIR${NC}"

# ================================================================
# 2. ЧИСТКА
# ================================================================

echo -e "\n${YELLOW}🗑️  Чистка...${NC}"
rm -rf "$CONTROLLERS_DIR" "$SERVICES_DIR" "$UTILS_DIR" 2>/dev/null
rm -f "$SRC_DIR"/*.py 2>/dev/null

# ================================================================
# 3. ПАПКИ
# ================================================================

echo -e "\n${YELLOW}📁 Создаю папки...${NC}"
mkdir -p "$CONTROLLERS_DIR" "$SERVICES_DIR" "$UTILS_DIR"

# ================================================================
# 4. __init__.py (БЕЗ ТОЧЕК)
# ================================================================

cat > "$SRC_DIR/__init__.py" << 'EOF'
#!/usr/bin/env python3
EOF

cat > "$CONTROLLERS_DIR/__init__.py" << 'EOF'
#!/usr/bin/env python3
from base_controller import BaseController
from line_follow_controller import LineFollowController
from traffic_controller import TrafficController
from parking_controller import ParkingController
from tunnel_controller import TunnelController

__all__ = [
    'BaseController',
    'LineFollowController',
    'TrafficController',
    'ParkingController',
    'TunnelController',
]
EOF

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

cat > "$UTILS_DIR/__init__.py" << 'EOF'
#!/usr/bin/env python3
from angle_utils import normalize_angle, get_angle_delta, rad_to_deg, deg_to_rad
from blob_utils import is_near_sign, is_green_traffic_light, is_parking_sign, is_tunnel_sign

__all__ = [
    'normalize_angle',
    'get_angle_delta',
    'rad_to_deg',
    'deg_to_rad',
    'is_near_sign',
    'is_green_traffic_light',
    'is_parking_sign',
    'is_tunnel_sign',
]
EOF

# ================================================================
# 5. UTILS
# ================================================================

cat > "$UTILS_DIR/angle_utils.py" << 'EOF'
#!/usr/bin/env python3
import math

def normalize_angle(angle):
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle

def get_angle_delta(start, current):
    return normalize_angle(current - start)

def rad_to_deg(rad):
    return math.degrees(rad)

def deg_to_rad(deg):
    return math.radians(deg)
EOF

cat > "$UTILS_DIR/blob_utils.py" << 'EOF'
#!/usr/bin/env python3

def is_near_sign(blob, center_min=200, center_max=450):
    return center_min < blob.pose.x < center_max

def is_green_traffic_light(blob):
    return blob.id == 0

def is_parking_sign(blob):
    return blob.id == 2

def is_tunnel_sign(blob):
    return blob.id == 3
EOF

# ================================================================
# 6. CONTROLLERS
# ================================================================

cat > "$CONTROLLERS_DIR/base_controller.py" << 'EOF'
#!/usr/bin/env python3
import rospy
from geometry_msgs.msg import Twist

class BaseController:
    def __init__(self):
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.stop_flag = False

    def stop_robot(self):
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)

    def move_forward(self, speed=0.15):
        velocity = Twist()
        velocity.linear.x = speed
        velocity.angular.z = 0.0
        self.pub_vel.publish(velocity)

    def turn(self, angular_speed=0.5, direction=1):
        velocity = Twist()
        velocity.linear.x = 0.0
        velocity.angular.z = direction * angular_speed
        self.pub_vel.publish(velocity)
EOF

cat > "$CONTROLLERS_DIR/line_follow_controller.py" << 'EOF'
#!/usr/bin/env python3
import rospy
from std_msgs.msg import Float64
from geometry_msgs.msg import Twist
from base_controller import BaseController

class LineFollowController(BaseController):
    def __init__(self):
        super().__init__()
        rospy.Subscriber('/error_lane', Float64, self.cb_error)
        self.kp = 0.004
        self.ki = 0.000005
        self.integral = 0.0
        self.left_bias = 0.0
        self.parking_approach = False
        rospy.loginfo("✅ LineFollowController initialized")

    def set_left_bias(self, bias):
        self.left_bias = bias

    def is_near_parking(self):
        return self.parking_approach

    def cb_error(self, error):
        if self.stop_flag:
            self.stop_robot()
            return

        proportional = self.kp * (error.data - self.left_bias)
        self.integral += self.ki * (error.data - self.left_bias)
        control = proportional + self.integral

        velocity = Twist()
        velocity.angular.z = control
        velocity.linear.x = 0.15 - 0.1 * abs(control)
        velocity.linear.x = max(0.0, min(0.2, velocity.linear.x))
        self.pub_vel.publish(velocity)

    def run(self):
        rospy.sleep(0.1)
EOF

cat > "$CONTROLLERS_DIR/traffic_controller.py" << 'EOF'
#!/usr/bin/env python3
import rospy
from time import time
from std_msgs.msg import Int32, Bool
from blobs_msgs.msg import BlobArray
from base_controller import BaseController
from utils.blob_utils import is_green_traffic_light

class TrafficController(BaseController):
    def __init__(self):
        super().__init__()
        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/traffic_state', Int32, self.cb_traffic_state)
        self.pub_traffic_trigger = rospy.Publisher('/traffic_trigger', Bool, queue_size=1)

        self.GREEN_DETECT_TIMEOUT = 0.5
        self.green_detected_time = 0
        self.trigger_sent = False
        self.traffic_state = 0
        self.traffic_completed = False
        self.green_detected = False
        rospy.loginfo("✅ TrafficController initialized")

    def cb_traffic_state(self, msg):
        self.traffic_state = msg.data
        if self.traffic_completed:
            self.stop_flag = False
            return
        if self.traffic_state in [2, 3]:
            self.stop_flag = True
            rospy.loginfo(f"🛑 STOP! (state={self.traffic_state})")
        elif self.traffic_state in [0, 4]:
            self.stop_flag = False
            rospy.loginfo(f"🟢 GO! (state={self.traffic_state})")
            self.traffic_completed = True

    def cb_blob(self, msg):
        now = time()
        self.green_detected = False
        for blob in msg.blobs:
            if is_green_traffic_light(blob) and not self.traffic_completed:
                self.green_detected = True
                self.green_detected_time = now
                rospy.loginfo(f"🟢 GREEN! (x={blob.pose.x}, y={blob.pose.y})")

        if self.green_detected and not self.trigger_sent and not self.traffic_completed:
            rospy.loginfo("🚦 Sending trigger!")
            self.pub_traffic_trigger.publish(Bool(data=True))
            self.trigger_sent = True

        if self.trigger_sent and (now - self.green_detected_time) > self.GREEN_DETECT_TIMEOUT:
            self.trigger_sent = False

    def is_green(self):
        return self.traffic_completed

    def run(self):
        rospy.sleep(0.1)
EOF

cat > "$CONTROLLERS_DIR/parking_controller.py" << 'EOF'
#!/usr/bin/env python3
import rospy
import math
from time import time
from blobs_msgs.msg import BlobArray
from sensor_msgs.msg import Imu
from geometry_msgs.msg import Twist
from base_controller import BaseController
from utils.angle_utils import get_angle_delta, rad_to_deg, deg_to_rad
from utils.blob_utils import is_parking_sign, is_near_sign

class ParkingController(BaseController):
    def __init__(self):
        super().__init__()
        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/imu', Imu, self.cb_imu)

        self.PARKING_SPEED_FORWARD = 0.12
        self.PARKING_SPEED_BACKWARD = -0.08
        self.PARKING_ANGULAR_SPEED = 0.4
        self.PARKING_DRIVE_STRAIGHT_DURATION = 2.5
        self.PARKING_STOP_DURATION = 3.5
        self.PARKING_TARGET_ANGLE_LEFT = deg_to_rad(-90)
        self.PARKING_TARGET_ANGLE_RIGHT = deg_to_rad(90)
        self.PARKING_ANGLE_TOLERANCE = deg_to_rad(5)
        self.PARKING_TURN_TIMEOUT = 4.0

        self.current_heading = 0.0
        self.initial_heading = 0.0
        self.imu_available = False
        self.last_imu_time = 0
        self.parking_started = False
        self.parking_phase = 0
        self.parking_time = 0
        self.parking_completed = False
        rospy.loginfo("✅ ParkingController initialized")

    def is_imu_valid(self):
        if not self.imu_available:
            return False
        if time() - self.last_imu_time > 1.0:
            return False
        return True

    def check_turn_complete(self, initial, current, target, tolerance):
        delta = get_angle_delta(initial, current)
        return abs(delta) >= abs(target) - tolerance

    def cb_imu(self, msg):
        q = msg.orientation
        self.current_heading = math.atan2(
            2 * (q.w * q.z + q.x * q.y),
            1 - 2 * (q.y * q.y + q.z * q.z)
        )
        self.imu_available = True
        self.last_imu_time = time()

    def cb_blob(self, msg):
        if self.parking_completed:
            return
        for blob in msg.blobs:
            if is_parking_sign(blob) and is_near_sign(blob):
                rospy.loginfo("🅿️ PARKING SIGN DETECTED!")
                if not self.parking_started:
                    rospy.loginfo("🚗 STARTING PARKING!")
                    self.start_parking()
                break

    def start_parking(self):
        self.parking_started = True
        self.parking_phase = 1
        self.parking_time = time()
        self.initial_heading = self.current_heading
        rospy.loginfo("🅿️ PARKING: phase 1 — LEFT turn while moving")

    def do_parking(self):
        if not self.parking_started:
            return

        now = time()
        elapsed = now - self.parking_time
        velocity = Twist()

        if self.parking_phase == 1:
            velocity.linear.x = self.PARKING_SPEED_FORWARD
            velocity.angular.z = self.PARKING_ANGULAR_SPEED

            if self.is_imu_valid():
                delta = get_angle_delta(self.initial_heading, self.current_heading)
                rospy.loginfo(f"🔄 LEFT: {rad_to_deg(delta):.1f}° / {rad_to_deg(self.PARKING_TARGET_ANGLE_LEFT):.0f}°")
                if self.check_turn_complete(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 2
                    self.parking_time = now
                    self.initial_heading = self.current_heading
                    rospy.loginfo("✅ LEFT turn complete!")
                    rospy.loginfo("🅿️ PARKING: phase 2 — RIGHT turn while moving")
            else:
                if elapsed > self.PARKING_TURN_TIMEOUT:
                    self.parking_phase = 2
                    self.parking_time = now
                    self.initial_heading = self.current_heading
                    rospy.logwarn("⚠️ Turn timeout (no IMU)")

        elif self.parking_phase == 2:
            if elapsed < self.PARKING_DRIVE_STRAIGHT_DURATION:
                velocity.linear.x = self.PARKING_SPEED_FORWARD
                velocity.angular.z = 0.0
                rospy.loginfo(f"➡️ Driving straight... {elapsed:.1f}/{self.PARKING_DRIVE_STRAIGHT_DURATION}s")
            else:
                velocity.linear.x = self.PARKING_SPEED_FORWARD
                velocity.angular.z = -self.PARKING_ANGULAR_SPEED

                if self.is_imu_valid():
                    delta = get_angle_delta(self.initial_heading, self.current_heading)
                    rospy.loginfo(f"🔄 RIGHT: {rad_to_deg(delta):.1f}° / {rad_to_deg(self.PARKING_TARGET_ANGLE_RIGHT):.0f}°")
                    if self.check_turn_complete(
                        self.initial_heading, self.current_heading,
                        self.PARKING_TARGET_ANGLE_RIGHT, self.PARKING_ANGLE_TOLERANCE
                    ):
                        self.parking_phase = 3
                        self.parking_time = now
                        rospy.loginfo("✅ RIGHT turn complete!")
                        rospy.loginfo(f"🅿️ PARKING: phase 3 — STOP {self.PARKING_STOP_DURATION}s")
                else:
                    if elapsed > self.PARKING_DRIVE_STRAIGHT_DURATION + self.PARKING_TURN_TIMEOUT:
                        self.parking_phase = 3
                        self.parking_time = now
                        rospy.logwarn("⚠️ Turn timeout (no IMU)")

        elif self.parking_phase == 3:
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0
            rospy.loginfo(f"⏸️ STOP... {elapsed:.1f}/{self.PARKING_STOP_DURATION}s")
            if elapsed > self.PARKING_STOP_DURATION:
                self.parking_phase = 4
                self.parking_time = now
                self.initial_heading = self.current_heading
                rospy.loginfo("🅿️ PARKING: phase 4 — BACKWARD + LEFT turn")

        elif self.parking_phase == 4:
            velocity.linear.x = self.PARKING_SPEED_BACKWARD
            velocity.angular.z = self.PARKING_ANGULAR_SPEED

            if self.is_imu_valid():
                delta = get_angle_delta(self.initial_heading, self.current_heading)
                rospy.loginfo(f"⬅️ BACKWARD + LEFT: {rad_to_deg(delta):.1f}°")
                if self.check_turn_complete(
                    self.initial_heading, self.current_heading,
                    self.PARKING_TARGET_ANGLE_LEFT, self.PARKING_ANGLE_TOLERANCE
                ):
                    self.parking_phase = 5
                    self.parking_completed = True
                    self.parking_started = False
                    rospy.loginfo("✅ PARKING COMPLETE!")
                    self.stop_robot()
                    return
            else:
                if elapsed > self.PARKING_TURN_TIMEOUT:
                    self.parking_phase = 5
                    self.parking_completed = True
                    self.parking_started = False
                    rospy.logwarn("⚠️ Turn timeout (no IMU)")
                    rospy.loginfo("✅ PARKING COMPLETE!")
                    self.stop_robot()
                    return

        self.pub_vel.publish(velocity)

    def is_completed(self):
        return self.parking_completed

    def is_active(self):
        return self.parking_started

    def run(self):
        if self.is_active():
            self.do_parking()
        else:
            rospy.sleep(0.1)
EOF

cat > "$CONTROLLERS_DIR/tunnel_controller.py" << 'EOF'
#!/usr/bin/env python3
import rospy
import math
from time import time
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from blobs_msgs.msg import BlobArray
from base_controller import BaseController
from services.position_buffer import PositionBuffer
from services.traverse_player import TraversePlayer
from services.wall_follower import WallFollower
from utils.blob_utils import is_tunnel_sign, is_near_sign
from utils.angle_utils import get_angle_delta, rad_to_deg

class TunnelController(BaseController):
    def __init__(self):
        super().__init__()
        self.buffer = PositionBuffer()
        self.traverse_player = TraversePlayer()
        self.wall_follower = WallFollower()

        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)
        rospy.Subscriber('/scan', LaserScan, self.cb_scan)
        rospy.Subscriber('/odom', Odometry, self.cb_odom)

        self.WALL_DISTANCE = 1.0
        self.scan_right = 0.0
        self.scan_front = 0.0
        self.pose_x = 0.0

        self.phase = 'APPROACH'
        self.tunnel_started = False
        self.tunnel_completed = False
        self.turn_started = False
        self.initial_heading = 0.0
        rospy.loginfo("✅ TunnelController initialized")

    def cb_odom(self, msg):
        self.pose_x = msg.pose.pose.position.x

    def cb_scan(self, msg):
        self.scan_front = min(msg.ranges[0:10])
        self.scan_right = min(msg.ranges[-100:-80])

    def cb_blob(self, msg):
        if self.tunnel_completed:
            return
        for blob in msg.blobs:
            if is_tunnel_sign(blob) and is_near_sign(blob):
                rospy.loginfo("🚇 TUNNEL SIGN DETECTED!")
                if not self.tunnel_started:
                    rospy.loginfo("🚇 STARTING TUNNEL!")
                    self.tunnel_started = True
                    self.phase = 'APPROACH'

    def run(self):
        if self.tunnel_completed or not self.tunnel_started:
            return

        if self.phase == 'APPROACH':
            self.approach_wall()
        elif self.phase == 'TURN':
            self.turn_right_90()
        elif self.phase == 'WALL_FOLLOW':
            self.wall_follower.follow()
        elif self.phase == 'EXIT':
            self.exit_tunnel()

    def approach_wall(self):
        rospy.loginfo("🚇 Approaching wall...")
        path = self.buffer.get_recent_path()
        if len(path) >= 3:
            self.traverse_player.play_path(path)

        if self.scan_right < self.WALL_DISTANCE:
            self.phase = 'TURN'
            rospy.loginfo("🚇 Wall reached! Starting right turn.")

    def turn_right_90(self):
        if not self.turn_started:
            self.initial_heading = self.buffer.current_heading
            self.turn_started = True

        velocity = Twist()
        velocity.linear.x = 0.05
        velocity.angular.z = -0.5

        delta = get_angle_delta(self.initial_heading, self.buffer.current_heading)
        rospy.loginfo(f"🔄 Turning right: {rad_to_deg(delta):.1f}° / 90°")

        if abs(delta) >= 1.57 - 0.087:
            self.phase = 'WALL_FOLLOW'
            self.turn_started = False
            rospy.loginfo("🚇 Turn complete! Starting wall follow.")
            self.wall_follower.start()

        self.pub_vel.publish(velocity)

    def exit_tunnel(self):
        rospy.loginfo("🚇 Exiting tunnel...")
        velocity = Twist()
        velocity.linear.x = 0.1
        self.pub_vel.publish(velocity)

        if self.pose_x > 2.0:
            self.tunnel_completed = True
            rospy.loginfo("✅ TUNNEL COMPLETE!")

    def is_completed(self):
        return self.tunnel_completed
EOF

# ================================================================
# 7. SERVICES
# ================================================================

cat > "$SERVICES_DIR/position_buffer.py" << 'EOF'
#!/usr/bin/env python3
import rospy
import math
from collections import deque
from nav_msgs.msg import Odometry

class PositionBuffer:
    def __init__(self, buffer_size=5, interval=1.0):
        self.buffer = deque(maxlen=buffer_size)
        self.interval = interval
        self.last_record = 0.0
        self.current_heading = 0.0
        rospy.Subscriber('/odom', Odometry, self.cb_odom)
        rospy.loginfo(f"✅ PositionBuffer initialized (size={buffer_size}, interval={interval}s)")

    def cb_odom(self, msg):
        now = rospy.get_time()
        if now - self.last_record >= self.interval:
            pose = msg.pose.pose
            self.buffer.append({
                'x': pose.position.x,
                'y': pose.position.y,
                'theta': self.get_yaw(pose.orientation),
                'time': now
            })
            self.last_record = now
            self.current_heading = self.get_yaw(pose.orientation)

    def get_yaw(self, orientation):
        q = orientation
        return math.atan2(2*(q.w*q.z + q.x*q.y), 1 - 2*(q.y*q.y + q.z*q.z))

    def get_recent_path(self):
        return list(self.buffer)
EOF

cat > "$SERVICES_DIR/traverse_player.py" << 'EOF'
#!/usr/bin/env python3
import rospy
from geometry_msgs.msg import Twist

class TraversePlayer:
    def __init__(self):
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        rospy.loginfo("✅ TraversePlayer initialized")

    def play_path(self, path):
        if not path or len(path) < 2:
            return

        velocity = Twist()
        last = path[-1]
        first = path[0]
        dx = last['x'] - first['x']
        dy = last['y'] - first['y']
        distance = (dx**2 + dy**2)**0.5

        if distance > 0.1:
            velocity.linear.x = 0.1
            velocity.angular.z = 0.0
        else:
            velocity.linear.x = 0.0
            velocity.angular.z = 0.0

        self.pub_vel.publish(velocity)
EOF

cat > "$SERVICES_DIR/wall_follower.py" << 'EOF'
#!/usr/bin/env python3
import rospy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan

class WallFollower:
    def __init__(self):
        self.pub_vel = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        self.active = False
        self.target_distance = 0.5
        rospy.Subscriber('/scan', LaserScan, self.cb_scan)
        rospy.loginfo("✅ WallFollower initialized")

    def start(self):
        self.active = True
        rospy.loginfo("🔹 Wall follower started")

    def stop(self):
        self.active = False

    def cb_scan(self, msg):
        if not self.active:
            return

        left_dist = min(msg.ranges[80:100])
        velocity = Twist()
        error = self.target_distance - left_dist
        velocity.linear.x = 0.15
        velocity.angular.z = error * 0.5
        self.pub_vel.publish(velocity)

    def follow(self):
        if not self.active:
            rospy.sleep(0.1)
EOF

cat > "$SERVICES_DIR/traffic_light_node.py" << 'EOF'
#!/usr/bin/env python3
import rospy
import time
from std_msgs.msg import Int32, Bool

class TrafficLightNode:
    def __init__(self):
        self.state = 'GREEN'
        self.pub_state = rospy.Publisher('/traffic_state', Int32, queue_size=1)
        rospy.Subscriber('/traffic_trigger', Bool, self.cb_trigger)

        self.state_map = {'GREEN': 0, 'YELLOW': 1, 'RED': 2, 'BLINKING': 3}
        self.triggered = False
        rospy.loginfo("✅ TrafficLightNode initialized")

    def cb_trigger(self, msg):
        if msg.data and not self.triggered:
            self.triggered = True
            rospy.loginfo("🚦 Trigger received! Starting sequence...")
            self.run_sequence()

    def run_sequence(self):
        time.sleep(0.5)
        self.state = 'YELLOW'
        self.pub_state.publish(Int32(data=self.state_map['YELLOW']))
        rospy.loginfo("🟡 YELLOW")
        time.sleep(0.5)

        self.state = 'RED'
        self.pub_state.publish(Int32(data=self.state_map['RED']))
        rospy.loginfo("🔴 RED")
        time.sleep(4.0)

        self.state = 'GREEN'
        self.pub_state.publish(Int32(data=self.state_map['GREEN']))
        rospy.loginfo("🟢 GREEN")
        self.triggered = False

    def start_blinking(self):
        rospy.loginfo("💡 Starting yellow blinking...")
        self.state = 'BLINKING'
        while not rospy.is_shutdown():
            self.pub_state.publish(Int32(data=self.state_map['YELLOW']))
            time.sleep(0.5)
            self.pub_state.publish(Int32(data=self.state_map['GREEN']))
            time.sleep(0.5)
EOF

# ================================================================
# 8. ROBOT FSM
# ================================================================

cat > "$SRC_DIR/robot_fsm.py" << 'EOF'
#!/usr/bin/env python3
import rospy
from controllers.line_follow_controller import LineFollowController
from controllers.traffic_controller import TrafficController
from controllers.parking_controller import ParkingController
from controllers.tunnel_controller import TunnelController
from services.traffic_light_node import TrafficLightNode

class RobotFSM:
    def __init__(self):
        rospy.init_node('robot_fsm')
        self.line_follow = LineFollowController()
        self.traffic = TrafficController()
        self.parking = ParkingController()
        self.tunnel = TunnelController()
        self.traffic_light = TrafficLightNode()

        self.state = 'LINE_FOLLOW'
        self.rate = rospy.Rate(10)
        rospy.loginfo("🚦 RobotFSM initialized. Starting in LINE_FOLLOW state.")

    def run(self):
        while not rospy.is_shutdown():
            if self.state == 'LINE_FOLLOW':
                self.line_follow.run()
                if self.line_follow.is_near_parking():
                    rospy.loginfo("➡️ Moving to TRAFFIC_1")
                    self.state = 'TRAFFIC_1'

            elif self.state == 'TRAFFIC_1':
                self.traffic.run()
                if self.traffic.is_green():
                    rospy.loginfo("➡️ Moving to PARKING")
                    self.state = 'PARKING'

            elif self.state == 'PARKING':
                self.parking.run()
                if self.parking.is_completed():
                    rospy.loginfo("➡️ Moving to TRAFFIC_2")
                    self.state = 'TRAFFIC_2'

            elif self.state == 'TRAFFIC_2':
                self.traffic.run()
                if self.traffic.is_green():
                    rospy.loginfo("➡️ Moving to TUNNEL")
                    self.state = 'TUNNEL'

            elif self.state == 'TUNNEL':
                self.tunnel.run()
                if self.tunnel.is_completed():
                    rospy.loginfo("🏁 All missions completed!")
                    self.state = 'DONE'
                    self.traffic_light.start_blinking()
                    break

            self.rate.sleep()

if __name__ == '__main__':
    try:
        fsm = RobotFSM()
        fsm.run()
    except rospy.ROSInterruptException:
        pass
EOF

# ================================================================
# 9. ИСПОЛНЯЕМЫЕ
# ================================================================

find "$SRC_DIR" -name "*.py" -exec chmod +x {} \;

# ================================================================
# 10. ИТОГ
# ================================================================

echo -e "\n${BLUE}================================================================${NC}"
echo -e "${GREEN}✅ ПРОЕКТ СОЗДАН!${NC}"
echo -e "${BLUE}================================================================${NC}"

echo -e "\n${YELLOW}📁 СТРУКТУРА:${NC}"
echo -e "${BLUE}$SRC_DIR/${NC}"
echo -e "├── ${GREEN}__init__.py${NC}"
echo -e "├── ${GREEN}robot_fsm.py${NC}"
echo -e "├── ${YELLOW}controllers/${NC}"
echo -e "│   ├── __init__.py"
echo -e "│   ├── base_controller.py"
echo -e "│   ├── line_follow_controller.py"
echo -e "│   ├── traffic_controller.py"
echo -e "│   ├── parking_controller.py"
echo -e "│   └── tunnel_controller.py"
echo -e "├── ${YELLOW}services/${NC}"
echo -e "│   ├── __init__.py"
echo -e "│   ├── position_buffer.py"
echo -e "│   ├── traverse_player.py"
echo -e "│   ├── wall_follower.py"
echo -e "│   └── traffic_light_node.py"
echo -e "└── ${YELLOW}utils/${NC}"
echo -e "    ├── __init__.py"
echo -e "    ├── angle_utils.py"
echo -e "    └── blob_utils.py"

echo -e "\n${BLUE}================================================================${NC}"
echo -e "${GREEN}🎉 ГОТОВО!${NC}"
