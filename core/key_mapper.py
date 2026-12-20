"""
Global hotkey / key mapping system.
User can map any key to: REC, PLAY, STOP, PAD_1 ... PAD_8
"""

from pynput import keyboard
from typing import Dict, Callable, Optional
import threading


class KeyMapper:
    def __init__(self):
        self.bindings: Dict[str, str] = {
            "r": "rec",
            "space": "stop_all",
            "1": "pad_0",
            "2": "pad_1",
            "3": "pad_2",
            "4": "pad_3",
            "5": "pad_4",
            "6": "pad_5",
            "7": "pad_6",
            "8": "pad_7",
        }
        self.callbacks: Dict[str, Callable] = {}
        self.listener: Optional[keyboard.Listener] = None
        self.enabled = True
        self._lock = threading.Lock()
        self.waiting_for_key: Optional[str] = None
        self.on_key_captured: Optional[Callable] = None

    def set_callback(self, action: str, callback: Callable):
        self.callbacks[action] = callback

    def start_listening(self):
        if self.listener is not None:
            return
        self.listener = keyboard.Listener(on_press=self._on_press)
        self.listener.daemon = True
        self.listener.start()

    def stop_listening(self):
        if self.listener:
            self.listener.stop()
            self.listener = None

    def _normalize(self, key) -> str:
        try:
            if hasattr(key, "char") and key.char:
                return key.char.lower()
            return str(key).replace("Key.", "").lower()
        except Exception:
            return ""

    def _on_press(self, key):
        if not self.enabled:
            return
        k = self._normalize(key)
        if not k:
            return

        with self._lock:
            if self.waiting_for_key is not None:
                action = self.waiting_for_key
                to_del = [kk for kk, a in self.bindings.items() if a == action]
                for kk in to_del:
                    del self.bindings[kk]
                self.bindings[k] = action
                self.waiting_for_key = None
                if self.on_key_captured:
                    self.on_key_captured(action, k)
                return

            action = self.bindings.get(k)
            if action and action in self.callbacks:
                try:
                    self.callbacks[action]()
                except Exception as e:
                    print(f"Key action error: {e}")

    def start_capture(self, action: str):
        self.waiting_for_key = action

    def get_key_for_action(self, action: str) -> Optional[str]:
        for k, a in self.bindings.items():
            if a == action:
                return k
        return None

    def get_state(self) -> dict:
        return dict(self.bindings)

    def load_state(self, state: dict):
        if isinstance(state, dict):
            self.bindings = {str(k): str(v) for k, v in state.items()}
