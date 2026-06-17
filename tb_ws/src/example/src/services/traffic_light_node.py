#!/usr/bin/env python3
"""
traffic_light_node.py — Независимый OOP-объект светофора
Управляет состояниями GREEN → YELLOW → RED → GREEN
Поддерживает режим мигания желтым (после DONE)
"""

import rospy
import time
import threading
from std_msgs.msg import Int32, Bool


class TrafficLightNode:
    def __init__(self):
        self.state = 'GREEN'
        self.is_triggered = False
        self.is_blinking = False
        self.blink_thread = None
        self.blink_running = False
        
        # Состояния: GREEN=0, YELLOW=1, RED=2, BLINKING=3
        self.state_map = {'GREEN': 0, 'YELLOW': 1, 'RED': 2, 'BLINKING': 3}
        
        # Публикация состояния
        self.pub_state = rospy.Publisher('/traffic_state', Int32, queue_size=1)
        
        # Подписка на триггер
        rospy.Subscriber('/traffic_trigger', Bool, self._trigger_callback)
        
        rospy.loginfo("✅ TrafficLightNode initialized in GREEN state")

    def _trigger_callback(self, msg):
        """Callback для /traffic_trigger — запускает цикл переключения"""
        if msg.data and not self.is_triggered:
            self.is_triggered = True
            rospy.loginfo("🚦 Trigger received! Starting sequence...")
            self._run_sequence()

    def _run_sequence(self):
        """Выполняет полный цикл GREEN → YELLOW → RED → GREEN"""
        # YELLOW — сигнал к замедлению
        self._set_state('YELLOW')
        rospy.loginfo("🟡 YELLOW — decelerate")
        time.sleep(0.5)
        
        # RED — полная остановка (4 секунды)
        self._set_state('RED')
        rospy.loginfo("🔴 RED — full stop (4s)")
        time.sleep(4.0)
        
        # GREEN — можно ехать
        self._set_state('GREEN')
        rospy.loginfo("🟢 GREEN — proceed")
        
        # Сбрасываем триггер
        self.is_triggered = False
        
        # Остаемся GREEN навсегда (не переключаемся больше)

    def _set_state(self, state):
        """Устанавливает состояние светофора"""
        if state in self.state_map:
            self.state = state
            self.pub_state.publish(Int32(data=self.state_map[state]))
            rospy.logdebug(f"🚦 State: {state}")

    def start_blinking(self):
        """Запускает мигание желтым (после DONE)"""
        if self.is_blinking:
            return
        
        self.is_blinking = True
        self.blink_running = True
        
        # Запускаем в отдельном потоке
        self.blink_thread = threading.Thread(target=self._blink_loop)
        self.blink_thread.daemon = True
        self.blink_thread.start()
        
        rospy.loginfo("💡 Yellow blinking started")

    def stop_blinking(self):
        """Останавливает мигание"""
        self.blink_running = False
        self.is_blinking = False
        if self.blink_thread:
            self.blink_thread.join(timeout=1.0)
        self._set_state('GREEN')
        rospy.loginfo("💡 Yellow blinking stopped")

    def _blink_loop(self):
        """Цикл мигания желтым (интервал 0.5 сек)"""
        blink_state = False
        while self.blink_running and not rospy.is_shutdown():
            if blink_state:
                self.pub_state.publish(Int32(data=self.state_map['YELLOW']))
            else:
                # В выключенном состоянии публикуем "пустое" состояние
                # или просто не публикуем ничего
                self.pub_state.publish(Int32(data=self.state_map['GREEN']))  # OFF
            
            blink_state = not blink_state
            time.sleep(0.5)
        
        # Восстанавливаем состояние при остановке
        self._set_state('GREEN')

    def get_state(self):
        """Возвращает текущее состояние"""
        return self.state

    def is_green(self):
        """Проверяет, горит ли зеленый"""
        return self.state == 'GREEN'

    def is_red(self):
        """Проверяет, горит ли красный"""
        return self.state == 'RED'

    def is_yellow(self):
        """Проверяет, горит ли желтый"""
        return self.state == 'YELLOW'

    def is_blinking_active(self):
        """Проверяет, активно ли мигание"""
        return self.is_blinking
