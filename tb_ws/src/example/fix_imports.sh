#!/bin/bash
# fix_imports.sh

echo "🔧 Исправление импортов..."

# controllers/__init__.py
cat > src/controllers/__init__.py << 'EOF'
#!/usr/bin/env python3
from .base_controller import BaseController
from .line_follow_controller import LineFollowController
from .traffic_controller import TrafficController
from .parking_controller import ParkingController
from .tunnel_controller import TunnelController

__all__ = [
    'BaseController',
    'LineFollowController',
    'TrafficController',
    'ParkingController',
    'TunnelController',
]
EOF

# services/__init__.py
cat > src/services/__init__.py << 'EOF'
#!/usr/bin/env python3
from .position_buffer import PositionBuffer
from .traverse_player import TraversePlayer
from .wall_follower import WallFollower
from .traffic_light_node import TrafficLightNode

__all__ = [
    'PositionBuffer',
    'TraversePlayer',
    'WallFollower',
    'TrafficLightNode',
]
EOF

# utils/__init__.py
cat > src/utils/__init__.py << 'EOF'
#!/usr/bin/env python3
from .angle_utils import normalize_angle, get_angle_delta, rad_to_deg, deg_to_rad
from .blob_utils import is_green_traffic_light, is_parking_sign, is_tunnel_sign, is_near_sign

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

# src/__init__.py
cat > src/__init__.py << 'EOF'
#!/usr/bin/env python3
from .controllers import *
from .services import *
from .utils import *

__all__ = [
    'BaseController',
    'LineFollowController',
    'TrafficController',
    'ParkingController',
    'TunnelController',
    'PositionBuffer',
    'TraversePlayer',
    'WallFollower',
    'TrafficLightNode',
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

echo "✅ Импорты исправлены!"
