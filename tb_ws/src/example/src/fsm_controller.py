#!/usr/bin/env python3
"""
Модуль: fsm_controller.py
Описание: FSM (Finite State Machine) для управления роботом

Состояния:
    GENERAL_0   — движение по линии (LineController)
    GENERAL_1   — поворот на месте (TurnController)
    PARKING     — парковка (ParkingController)
    TUNNEL      — туннель (TunnelController)
"""

import rospy
from blobs_msgs.msg import BlobArray
from utils.blob_utils import is_parking_sign, is_tunnel_sign, is_near_sign

from controllers.line_controller import LineController
from controllers.turn_controller import TurnController
from controllers.parking_controller import ParkingController
from controllers.tunnel_controller import TunnelController


class FSMController:
    """Главный FSM-контроллер"""

    # Состояния
    STATE_GENERAL_0 = 0   # Движение по линии
    STATE_GENERAL_1 = 1   # Поворот на месте
    STATE_PARKING = 2     # Парковка
    STATE_TUNNEL = 3      # Туннель

    def __init__(self):
        rospy.init_node('fsm_controller')

        # ========================================================
        # ИНИЦИАЛИЗАЦИЯ КОНТРОЛЛЕРОВ
        # ========================================================

        self.line = LineController()
        self.turn = TurnController()
        self.parking = ParkingController()
        self.tunnel = TunnelController()

        # ========================================================
        # ПОДПИСКИ
        # ========================================================

        rospy.Subscriber('/new_blobs', BlobArray, self.cb_blob)

        # ========================================================
        # ПЕРЕМЕННЫЕ СОСТОЯНИЯ
        # ========================================================

        self.current_state = self.STATE_GENERAL_0
        self.next_state = self.STATE_GENERAL_0

        # Флаги завершения миссий
        self.mission_completed = False

        rospy.loginfo("=" * 60)
        rospy.loginfo("🚦 FSM КОНТРОЛЛЕР ЗАПУЩЕН!")
        rospy.loginfo("Состояния: GENERAL_0 → GENERAL_1 → PARKING → TUNNEL")
        rospy.loginfo("=" * 60)

        self.main_loop()

    # ============================================================
    # ОБРАБОТЧИКИ
    # ============================================================

    def cb_blob(self, msg):
        """
        Обработчик blob'ов — детекция знаков
        Переключает состояния при обнаружении знаков
        """
        # Если сейчас в GENERAL_0 — проверяем знаки
        if self.current_state == self.STATE_GENERAL_0:
            for blob in msg.blobs:
                # ПАРКОВКА (id: 2)
                if is_parking_sign(blob) and is_near_sign(blob):
                    if not self.parking.is_completed():
                        rospy.loginfo("🅿️ ОБНАРУЖЕН ЗНАК ПАРКОВКИ → ПЕРЕХОД В PARKING")
                        self.next_state = self.STATE_PARKING
                        self.parking.start_parking()
                        return

                # ТУННЕЛЬ (id: 3)
                elif is_tunnel_sign(blob) and is_near_sign(blob):
                    if not self.tunnel.is_completed():
                        rospy.loginfo("🚇 ОБНАРУЖЕН ЗНАК ТУННЕЛЯ → ПЕРЕХОД В TUNNEL")
                        self.next_state = self.STATE_TUNNEL
                        self.tunnel.start_tunnel()
                        return

    # ============================================================
    # ОСНОВНОЙ ЦИКЛ
    # ============================================================

    def main_loop(self):
        """Главный цикл FSM"""
        rate = rospy.Rate(20)  # 20 Гц

        while not rospy.is_shutdown():
            # --- Проверяем завершение миссий ---
            if self.current_state == self.STATE_PARKING:
                if self.parking.is_completed():
                    rospy.loginfo("✅ ПАРКОВКА ЗАВЕРШЕНА → ВОЗВРАТ В GENERAL_0")
                    self.current_state = self.STATE_GENERAL_0
                    self.parking.reset()

            elif self.current_state == self.STATE_TUNNEL:
                if self.tunnel.is_completed():
                    rospy.loginfo("✅ ТУННЕЛЬ ЗАВЕРШЁН → ВОЗВРАТ В GENERAL_0")
                    self.current_state = self.STATE_GENERAL_0
                    self.tunnel.reset()

            elif self.current_state == self.STATE_GENERAL_1:
                if self.turn.is_completed():
                    rospy.loginfo("✅ ПОВОРОТ ЗАВЕРШЁН → ВОЗВРАТ В GENERAL_0")
                    self.current_state = self.STATE_GENERAL_0
                    self.turn.reset()

            # --- Переключение состояний ---
            if self.next_state != self.current_state:
                # Проверяем, можно ли переключиться
                if self.current_state == self.STATE_GENERAL_0:
                    self.current_state = self.next_state
                    rospy.loginfo(f"🔀 ПЕРЕКЛЮЧЕНИЕ: GENERAL_0 → {self.get_state_name(self.current_state)}")
                # Из других состояний возвращаемся только в GENERAL_0
                elif self.next_state == self.STATE_GENERAL_0:
                    self.current_state = self.STATE_GENERAL_0
                    rospy.loginfo(f"🔀 ПЕРЕКЛЮЧЕНИЕ: {self.get_state_name(self.current_state)} → GENERAL_0")

            # --- Выполняем текущее состояние ---
            self.execute_state()

            rate.sleep()

    def execute_state(self):
        """Выполняет текущее состояние"""
        if self.current_state == self.STATE_GENERAL_0:
            # LineController работает через callback
            pass

        elif self.current_state == self.STATE_GENERAL_1:
            self.turn.do_turn()

        elif self.current_state == self.STATE_PARKING:
            self.parking.do_parking()

        elif self.current_state == self.STATE_TUNNEL:
            # TunnelController работает через callback
            pass

    # ============================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # ============================================================

    def get_state_name(self, state):
        """Возвращает имя состояния"""
        names = {
            self.STATE_GENERAL_0: "GENERAL_0",
            self.STATE_GENERAL_1: "GENERAL_1",
            self.STATE_PARKING: "PARKING",
            self.STATE_TUNNEL: "TUNNEL",
        }
        return names.get(state, "UNKNOWN")

    def switch_to_general_0(self):
        """Принудительный переход в GENERAL_0"""
        self.next_state = self.STATE_GENERAL_0

    def switch_to_general_1(self, angle, duration=0):
        """Переход в GENERAL_1 для поворота"""
        self.next_state = self.STATE_GENERAL_1
        self.turn.set_target(angle, duration)

    def switch_to_parking(self):
        """Переход в PARKING"""
        self.next_state = self.STATE_PARKING
        self.parking.start_parking()

    def switch_to_tunnel(self):
        """Переход в TUNNEL"""
        self.next_state = self.STATE_TUNNEL
        self.tunnel.start_tunnel()


if __name__ == '__main__':
    try:
        fsm = FSMController()
    except rospy.ROSInterruptException:
        pass
