from __future__ import annotations

from AppKit import NSPasteboard, NSPasteboardTypeString


def copy_text(text: str) -> None:
    pasteboard = NSPasteboard.generalPasteboard()
    pasteboard.clearContents()
    pasteboard.setString_forType_(text, NSPasteboardTypeString)
