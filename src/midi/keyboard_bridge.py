"""Çapraz platform (Linux evdev & Windows pynput) arka plan donanım klavye dinleyicisi."""

import select
import threading
from typing import Any, Optional

from PyQt6.QtCore import QObject, pyqtSignal

from src.utils.constants import IS_LINUX, IS_WINDOWS
from src.utils.logger import logger

if IS_LINUX:
    import evdev
    from evdev import ecodes
elif IS_WINDOWS:
    from pynput import keyboard as win_keyboard

_WIN_KEY_MAP: dict[str, str] = {
    "shift": "shift",
    "shift_l": "shift",
    "shift_r": "shift",
    "ctrl": "ctrl_l",
    "ctrl_l": "ctrl_l",
    "ctrl_r": "ctrl_r",
    "alt": "alt_l",
    "alt_l": "alt_l",
    "alt_gr": "alt_r",
    "alt_r": "alt_r",
    "space": "space",
    "enter": "enter",
    "esc": "esc",
    "tab": "tab",
    "caps_lock": "capslock",
    "backspace": "backspace",
}

_EVDEV_KEY_MAP: dict[str, str] = {
    "leftshift": "shift",
    "rightshift": "shift",
    "leftctrl": "ctrl_l",
    "rightctrl": "ctrl_r",
    "leftalt": "alt_l",
    "rightalt": "alt_r",
    "space": "space",
    "enter": "enter",
    "esc": "esc",
    "tab": "tab",
    "capslock": "capslock",
    "backspace": "backspace",
}


class CrossPlatformKeyboardBridge(QObject):
    """Linux evdev ve Windows pynput üzerinden donanım klavye tuşlarını yakalar."""

    key_pressed = pyqtSignal(str)
    key_released = pyqtSignal(str)
    permission_error = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.running: bool = True
        self.win_listener: Optional[Any] = None
        if IS_LINUX:
            self.thread = threading.Thread(target=self._run_linux_evdev, daemon=True)
            self.thread.start()
        elif IS_WINDOWS:
            self._start_windows_hook()

    @staticmethod
    def _normalize_win_key(key: Any) -> Optional[str]:
        """Windows pynput tuş nesnesini standart tuş adına dönüştürür."""
        try:
            if hasattr(key, "char") and key.char:
                char_val = str(key.char).lower()
                if char_val == "\t":
                    return "tab"
                if char_val in ("'", '"', "i", "ı"):
                    return "apostrophe" if char_val in ("'", '"') else char_val
                return char_val
            name = str(key.name).lower()
            return _WIN_KEY_MAP.get(name, name)
        except AttributeError:
            return None

    def _start_windows_hook(self) -> None:
        """Windows için pynput arka plan dinleyicisini başlatır."""
        def on_press(key: Any) -> None:
            if norm_key := self._normalize_win_key(key):
                self.key_pressed.emit(norm_key)

        def on_release(key: Any) -> None:
            if norm_key := self._normalize_win_key(key):
                self.key_released.emit(norm_key)

        self.win_listener = win_keyboard.Listener(on_press=on_press, on_release=on_release)
        self.win_listener.daemon = True
        self.win_listener.start()

    @staticmethod
    def _normalize_evdev_key(keycode: Any) -> Optional[str]:
        """Linux evdev tuş kodunu standart tuş adına dönüştürür."""
        if not keycode:
            return None
        if isinstance(keycode, (list, tuple)):
            keycode = keycode[0]
        k_str = str(keycode)
        if not k_str.startswith("KEY_"):
            return None
        name = k_str.replace("KEY_", "").lower()
        return _EVDEV_KEY_MAP.get(name, name)

    @staticmethod
    def _discover_evdev_keyboards() -> list[Any]:
        """Sistemdeki klavye evdev aygıtlarını bulur ve döndürür."""
        devices: list[Any] = []
        for path in evdev.list_devices():
            try:
                dev = evdev.InputDevice(path)
                caps = dev.capabilities()
                if ecodes.EV_KEY in caps and ecodes.EV_REL not in caps:
                    key_caps = caps[ecodes.EV_KEY]
                    if ecodes.KEY_Q in key_caps or ecodes.KEY_SPACE in key_caps:
                        devices.append(dev)
            except OSError as exc:
                logger.info(f"Evdev aygıtı atlandı ({path}): {exc}")
        return devices

    def _process_evdev_device(self, dev: Any, fds: dict[int, Any]) -> None:
        """Tek bir evdev aygıtından gelen tuş olaylarını okur ve sinyal yayar."""
        try:
            for event in dev.read():
                if event.type == ecodes.EV_KEY and event.value in (0, 1):
                    k_name = self._normalize_evdev_key(ecodes.KEY.get(event.code))
                    if not k_name:
                        continue
                    if event.value == 1:
                        self.key_pressed.emit(k_name)
                    else:
                        self.key_released.emit(k_name)
        except OSError:
            fds.pop(dev.fd, None)

    def _run_linux_evdev(self) -> None:
        """Linux evdev okuma döngüsünü arka plan iş parçacığında çalıştırır."""
        try:
            devices = self._discover_evdev_keyboards()
        except OSError as exc:
            logger.warn(f"Evdev aygıt taraması başarısız: {exc}")
            self.permission_error.emit()
            return

        if not devices:
            self.permission_error.emit()
            return

        fds: dict[int, Any] = {dev.fd: dev for dev in devices}
        while self.running and fds:
            try:
                ready_fds, _, _ = select.select(list(fds.keys()), [], [], 0.2)
            except OSError as exc:
                logger.warn(f"Evdev select hatası: {exc}")
                break
            for fd in ready_fds:
                if dev := fds.get(fd):
                    self._process_evdev_device(dev, fds)

    def stop(self) -> None:
        """Dinleyici iş parçacığını güvenli şekilde durdurur."""
        self.running = False
        if self.win_listener is not None:
            self.win_listener.stop()
