from __future__ import annotations

import os
import threading
from pathlib import Path

import objc
import Quartz
from AppKit import (
    NSAlert,
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSEventModifierFlagCommand,
    NSEventModifierFlagShift,
    NSMenu,
    NSMenuItem,
    NSStatusBar,
    NSVariableStatusItemLength,
)
from Foundation import NSObject
from PyObjCTools import AppHelper

from textlift import __version__
from textlift.capture import CaptureCancelled, capture_selection
from textlift.clipboard import copy_text
from textlift.hotkey import GlobalHotKey, HotKeyRegistrationError
from textlift.ocr import OCRError, recognize_text_from_image
from textlift.toast import ToastPresenter


class TextLiftApp(NSObject):
    def init(self):
        self = objc.super(TextLiftApp, self).init()
        if self is None:
            return None
        self.status_item = None
        self.toast = ToastPresenter.alloc().init()
        self.hotkey = None
        self.busy = False
        self.last_error = ""
        return self

    def applicationDidFinishLaunching_(self, _notification) -> None:
        NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)
        self._build_menu()
        self._register_hotkey()
        self.toast.show_message("TextLift ready: Command+Shift+T")

    def applicationWillTerminate_(self, _notification) -> None:
        if self.hotkey is not None:
            self.hotkey.unregister()

    def extractText_(self, _sender) -> None:
        self.start_extraction()

    def checkPermissions_(self, _sender) -> None:
        self.check_permissions(request=True)

    def showAbout_(self, _sender) -> None:
        alert = NSAlert.alloc().init()
        alert.setMessageText_("TextLift")
        alert.setInformativeText_(
            f"Version {__version__}\n\nPress Command+Shift+T, drag around visible text, and TextLift copies it to the clipboard."
        )
        alert.addButtonWithTitle_("OK")
        alert.runModal()

    def quit_(self, _sender) -> None:
        NSApplication.sharedApplication().terminate_(self)

    def start_extraction(self) -> None:
        if self.busy:
            self.toast.show_message("TextLift is already capturing")
            return

        if not self.check_permissions(request=True):
            self.toast.show_message("Allow Screen Recording, then restart TextLift")
            return

        self.busy = True
        self.toast.show_message("Drag around text to copy")
        thread = threading.Thread(target=self._capture_and_ocr, name="TextLiftCapture", daemon=True)
        thread.start()

    def check_permissions(self, request: bool = False) -> bool:
        if Quartz.CGPreflightScreenCaptureAccess():
            self.toast.show_message("Screen Recording permission is allowed")
            return True

        if request:
            Quartz.CGRequestScreenCaptureAccess()
        self.last_error = "Screen Recording permission is required."
        return False

    def _build_menu(self) -> None:
        self.status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        button = self.status_item.button()
        if button is not None:
            button.setTitle_("TextLift")

        menu = NSMenu.alloc().init()
        extract_item = self._menu_item("Extract Text", "extractText:", "t")
        extract_item.setKeyEquivalentModifierMask_(NSEventModifierFlagCommand | NSEventModifierFlagShift)
        menu.addItem_(extract_item)
        menu.addItem_(self._menu_item("Check Permissions", "checkPermissions:", ""))
        menu.addItem_(NSMenuItem.separatorItem())
        menu.addItem_(self._menu_item("About TextLift", "showAbout:", ""))
        menu.addItem_(self._menu_item("Quit", "quit:", "q"))
        self.status_item.setMenu_(menu)

    def _menu_item(self, title: str, action: str, key: str) -> NSMenuItem:
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, key)
        item.setTarget_(self)
        return item

    def _register_hotkey(self) -> None:
        try:
            self.hotkey = GlobalHotKey(lambda: AppHelper.callAfter(self.start_extraction))
            self.hotkey.register()
        except HotKeyRegistrationError as error:
            self.last_error = str(error)
            self.toast.show_message("Hotkey needs permission or is unavailable")

    def _capture_and_ocr(self) -> None:
        image_path: Path | None = None
        try:
            capture = capture_selection()
            image_path = capture.image_path
            result = recognize_text_from_image(image_path)
        except CaptureCancelled:
            AppHelper.callAfter(self._finish_capture, "Capture cancelled", False)
            return
        except OCRError as error:
            AppHelper.callAfter(self._finish_capture, f"OCR failed: {error}", False)
            return
        except Exception as error:
            AppHelper.callAfter(self._finish_capture, f"TextLift failed: {error}", False)
            return
        finally:
            if image_path is not None:
                try:
                    os.unlink(image_path)
                except OSError:
                    pass

        text = result.text.strip()
        if not text:
            AppHelper.callAfter(self._finish_capture, "No text found", False)
            return

        AppHelper.callAfter(self._copy_and_finish, text, result.line_count)

    def _copy_and_finish(self, text: str, line_count: int) -> None:
        copy_text(text)
        suffix = "line" if line_count == 1 else "lines"
        self._finish_capture(f"Copied {line_count} {suffix}", True)

    def _finish_capture(self, message: str, _success: bool) -> None:
        self.busy = False
        self.toast.show_message(message)


def main() -> None:
    app = NSApplication.sharedApplication()
    delegate = TextLiftApp.alloc().init()
    app.setDelegate_(delegate)
    AppHelper.runEventLoop()
