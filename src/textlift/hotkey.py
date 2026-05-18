from __future__ import annotations

import ctypes
from ctypes import POINTER, Structure, byref, c_int32, c_uint32, c_void_p
from typing import Callable

import Quartz


def _four_char_code(value: bytes) -> int:
    return int.from_bytes(value, byteorder="big", signed=False)


class EventHotKeyID(Structure):
    _fields_ = [("signature", c_uint32), ("id", c_uint32)]


class EventTypeSpec(Structure):
    _fields_ = [("eventClass", c_uint32), ("eventKind", c_uint32)]


EventHandlerProcPtr = ctypes.CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)


class HotKeyRegistrationError(RuntimeError):
    pass


class _CarbonHotKey:
    """Register Command+Shift+T with Carbon and call a Python handler."""

    # Carbon/HIToolbox constants. PyObjC 12.1 exposes the registration function
    # but not the event-handler installer, so this small bridge keeps the app
    # dependency-light while still using Carbon's real global hotkey API.
    _KEY_T = 17
    _CMD_KEY = 1 << 8
    _SHIFT_KEY = 1 << 9
    _NO_OPTIONS = 0
    _EVENT_HOTKEY_PRESSED = 5
    _EVENT_CLASS_KEYBOARD = _four_char_code(b"keyb")
    _SIGNATURE = _four_char_code(b"TxLt")

    def __init__(self, callback: Callable[[], None]) -> None:
        self._callback = callback
        self._carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        self._handler_ref = c_void_p()
        self._hotkey_ref = c_void_p()
        self._callback_ref = EventHandlerProcPtr(self._event_handler)
        self._registered = False
        self._configure_signatures()

    def _configure_signatures(self) -> None:
        self._carbon.GetApplicationEventTarget.argtypes = []
        self._carbon.GetApplicationEventTarget.restype = c_void_p

        self._carbon.InstallEventHandler.argtypes = [
            c_void_p,
            EventHandlerProcPtr,
            c_uint32,
            POINTER(EventTypeSpec),
            c_void_p,
            POINTER(c_void_p),
        ]
        self._carbon.InstallEventHandler.restype = c_int32

        self._carbon.RegisterEventHotKey.argtypes = [
            c_uint32,
            c_uint32,
            EventHotKeyID,
            c_void_p,
            c_uint32,
            POINTER(c_void_p),
        ]
        self._carbon.RegisterEventHotKey.restype = c_int32

        self._carbon.UnregisterEventHotKey.argtypes = [c_void_p]
        self._carbon.UnregisterEventHotKey.restype = c_int32

        self._carbon.RemoveEventHandler.argtypes = [c_void_p]
        self._carbon.RemoveEventHandler.restype = c_int32

    def register(self) -> None:
        target = self._carbon.GetApplicationEventTarget()
        if not target:
            raise HotKeyRegistrationError("Could not get the application event target.")

        event_type = EventTypeSpec(
            self._EVENT_CLASS_KEYBOARD,
            self._EVENT_HOTKEY_PRESSED,
        )
        status = self._carbon.InstallEventHandler(
            target,
            self._callback_ref,
            1,
            byref(event_type),
            None,
            byref(self._handler_ref),
        )
        if status != 0:
            raise HotKeyRegistrationError(f"Could not install hotkey handler ({status}).")

        hotkey_id = EventHotKeyID(self._SIGNATURE, 1)
        status = self._carbon.RegisterEventHotKey(
            self._KEY_T,
            self._CMD_KEY | self._SHIFT_KEY,
            hotkey_id,
            target,
            self._NO_OPTIONS,
            byref(self._hotkey_ref),
        )
        if status != 0:
            self.unregister()
            raise HotKeyRegistrationError(f"Command+Shift+T is unavailable ({status}).")

        self._registered = True

    def unregister(self) -> None:
        if self._hotkey_ref:
            self._carbon.UnregisterEventHotKey(self._hotkey_ref)
            self._hotkey_ref = c_void_p()
        if self._handler_ref:
            self._carbon.RemoveEventHandler(self._handler_ref)
            self._handler_ref = c_void_p()
        self._registered = False

    def _event_handler(self, _next_handler: c_void_p, _event: c_void_p, _user_data: c_void_p) -> int:
        try:
            self._callback()
        except Exception:
            return 0
        return 0

    @property
    def registered(self) -> bool:
        return self._registered


class _QuartzEventTapHotKey:
    """Fallback hotkey implementation for shortcuts Carbon cannot claim."""

    _KEY_T = 17

    def __init__(self, callback: Callable[[], None]) -> None:
        self._callback = callback
        self._tap = None
        self._source = None
        self._registered = False

    def register(self) -> None:
        mask = Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown)
        self._tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGHeadInsertEventTap,
            0,
            mask,
            self._event_tap_callback,
            None,
        )
        if self._tap is None:
            raise HotKeyRegistrationError(
                "Command+Shift+T fallback needs Accessibility/Input Monitoring permission."
            )

        self._source = Quartz.CFMachPortCreateRunLoopSource(None, self._tap, 0)
        Quartz.CFRunLoopAddSource(
            Quartz.CFRunLoopGetCurrent(),
            self._source,
            Quartz.kCFRunLoopCommonModes,
        )
        Quartz.CGEventTapEnable(self._tap, True)
        self._registered = True

    def unregister(self) -> None:
        if self._tap is not None:
            Quartz.CGEventTapEnable(self._tap, False)
        self._tap = None
        self._source = None
        self._registered = False

    def _event_tap_callback(self, proxy, event_type, event, refcon):
        if event_type != Quartz.kCGEventKeyDown:
            return event

        keycode = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode)
        autorepeat = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventAutorepeat)
        flags = Quartz.CGEventGetFlags(event)
        has_command = bool(flags & Quartz.kCGEventFlagMaskCommand)
        has_shift = bool(flags & Quartz.kCGEventFlagMaskShift)

        if keycode == self._KEY_T and has_command and has_shift and not autorepeat:
            self._callback()
            return None
        return event

    @property
    def registered(self) -> bool:
        return self._registered


class GlobalHotKey:
    """Use Carbon first, then a Quartz event tap fallback if needed."""

    def __init__(self, callback: Callable[[], None]) -> None:
        self._callback = callback
        self._backend = None
        self._last_error = ""

    def register(self) -> None:
        carbon = _CarbonHotKey(self._callback)
        try:
            carbon.register()
        except HotKeyRegistrationError as carbon_error:
            self._last_error = str(carbon_error)
        else:
            self._backend = carbon
            return

        event_tap = _QuartzEventTapHotKey(self._callback)
        try:
            event_tap.register()
        except HotKeyRegistrationError as event_tap_error:
            raise HotKeyRegistrationError(f"{self._last_error} {event_tap_error}") from event_tap_error

        self._backend = event_tap

    def unregister(self) -> None:
        if self._backend is not None:
            self._backend.unregister()
            self._backend = None

    @property
    def registered(self) -> bool:
        return bool(self._backend and self._backend.registered)
