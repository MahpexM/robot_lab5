#!/bin/bash
# ========================================================================
# install_all.sh — ПОЛНАЯ УСТАНОВКА ВСЕХ МОДУЛЕЙ
# Запускает: install_utils.sh → install_services.sh → install_controllers.sh → install_fsm.sh
# ========================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}  🚀 ПОЛНАЯ УСТАНОВКА ПАКЕТА example${NC}"
echo -e "${BLUE}================================================================${NC}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ================================================================
# 1. UTILS
# ================================================================

echo -e "\n${YELLOW}▶️ ШАГ 1: Установка UTILS${NC}"
chmod +x "$SCRIPT_DIR/install_utils.sh"
"$SCRIPT_DIR/install_utils.sh"

# ================================================================
# 2. SERVICES
# ================================================================

echo -e "\n${YELLOW}▶️ ШАГ 2: Установка SERVICES${NC}"
chmod +x "$SCRIPT_DIR/install_services.sh"
"$SCRIPT_DIR/install_services.sh"

# ================================================================
# 3. CONTROLLERS
# ================================================================

echo -e "\n${YELLOW}▶️ ШАГ 3: Установка CONTROLLERS${NC}"
chmod +x "$SCRIPT_DIR/install_controllers.sh"
"$SCRIPT_DIR/install_controllers.sh"

# ================================================================
# 4. FSM
# ================================================================

echo -e "\n${YELLOW}▶️ ШАГ 4: Установка FSM${NC}"
chmod +x "$SCRIPT_DIR/install_fsm.sh"
"$SCRIPT_DIR/install_fsm.sh"

# ================================================================
# 5. ИТОГ
# ================================================================

echo -e "\n${BLUE}================================================================${NC}"
echo -e "${GREEN}✅ ПОЛНАЯ УСТАНОВКА ЗАВЕРШЕНА${NC}"
echo -e "${BLUE}================================================================${NC}"

echo -e "\n${YELLOW}📁 Итоговая структура:${NC}"
echo -e "${BLUE}$SCRIPT_DIR/src/${NC}"
echo -e "├── ${GREEN}__init__.py${NC}"
echo -e "├── ${GREEN}robot_fsm.py${NC}"
echo -e "│"
echo -e "├── ${YELLOW}controllers/${NC}"
echo -e "│   ├── __init__.py"
echo -e "│   ├── base_controller.py"
echo -e "│   ├── line_follow_controller.py"
echo -e "│   ├── traffic_controller.py"
echo -e "│   ├── parking_controller.py"
echo -e "│   └── tunnel_controller.py"
echo -e "│"
echo -e "├── ${YELLOW}services/${NC}"
echo -e "│   ├── __init__.py"
echo -e "│   ├── position_buffer.py"
echo -e "│   ├── traverse_player.py"
echo -e "│   ├── wall_follower.py"
echo -e "│   └── traffic_light_node.py"
echo -e "│"
echo -e "└── ${YELLOW}utils/${NC}"
echo -e "    ├── __init__.py"
echo -e "    ├── angle_utils.py"
echo -e "    └── blob_utils.py"

echo -e "\n${GREEN}🎉 ГОТОВО! Система полностью установлена.${NC}"
echo -e "${BLUE}================================================================${NC}"
