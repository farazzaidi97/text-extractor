from __future__ import annotations

import objc
from AppKit import (
    NSBackingStoreBuffered,
    NSColor,
    NSFont,
    NSFloatingWindowLevel,
    NSMakeRect,
    NSScreen,
    NSTextField,
    NSView,
    NSWindow,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorTransient,
    NSWindowStyleMaskBorderless,
)
from Foundation import NSObject, NSTimer


class ToastPresenter(NSObject):
    def init(self):
        self = objc.super(ToastPresenter, self).init()
        if self is None:
            return None
        self._window = None
        self._timer = None
        return self

    def show_message(self, message: str, duration: float = 2.4) -> None:
        self.hide()

        screen = NSScreen.mainScreen()
        visible = screen.visibleFrame() if screen else NSMakeRect(0, 0, 900, 700)
        width = min(420, max(260, len(message) * 7 + 72))
        height = 56
        x = visible.origin.x + (visible.size.width - width) / 2
        y = visible.origin.y + visible.size.height - height - 46

        window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(x, y, width, height),
            NSWindowStyleMaskBorderless,
            NSBackingStoreBuffered,
            False,
        )
        window.setOpaque_(False)
        window.setBackgroundColor_(NSColor.clearColor())
        window.setLevel_(NSFloatingWindowLevel)
        window.setIgnoresMouseEvents_(True)
        window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorTransient
        )

        container = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, width, height))
        container.setWantsLayer_(True)
        layer = container.layer()
        layer.setCornerRadius_(12)
        layer.setBackgroundColor_(NSColor.windowBackgroundColor().colorWithAlphaComponent_(0.94).CGColor())
        layer.setBorderWidth_(1)
        layer.setBorderColor_(NSColor.separatorColor().colorWithAlphaComponent_(0.65).CGColor())

        label = NSTextField.labelWithString_(message)
        label.setFont_(NSFont.systemFontOfSize_weight_(14, 0.2))
        label.setTextColor_(NSColor.labelColor())
        label.setAlignment_(1)
        label.setLineBreakMode_(4)
        label.setFrame_(NSMakeRect(18, 16, width - 36, 22))
        container.addSubview_(label)

        window.setContentView_(container)
        window.orderFrontRegardless()

        self._window = window
        self._timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            duration,
            self,
            "hideTimerFired:",
            None,
            False,
        )

    def hideTimerFired_(self, _timer) -> None:
        self.hide()

    def hide(self) -> None:
        if self._timer is not None:
            self._timer.invalidate()
            self._timer = None
        if self._window is not None:
            self._window.orderOut_(None)
            self._window = None
