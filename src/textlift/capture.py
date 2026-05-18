from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


SCREEN_CAPTURE = "/usr/sbin/screencapture"


class CaptureCancelled(RuntimeError):
    """Raised when the user cancels the native screen selection UI."""


@dataclass(frozen=True)
class CaptureResult:
    image_path: Path


def capture_selection() -> CaptureResult:
    """Run macOS' native region picker and return the captured PNG path."""
    fd, raw_path = tempfile.mkstemp(prefix="textlift-", suffix=".png")
    os.close(fd)
    path = Path(raw_path)
    path.unlink(missing_ok=True)

    command = [SCREEN_CAPTURE, "-i", "-s", "-x", "-t", "png", str(path)]
    result = subprocess.run(command, capture_output=True, text=True, check=False)

    if result.returncode != 0 or not path.exists() or path.stat().st_size == 0:
        path.unlink(missing_ok=True)
        raise CaptureCancelled("Screen selection was cancelled.")

    return CaptureResult(image_path=path)
