from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import Quartz
import Vision
from Foundation import NSURL


class OCRError(RuntimeError):
    pass


@dataclass(frozen=True)
class RecognizedText:
    text: str
    line_count: int


def recognize_text_from_image(image_path: str | Path) -> RecognizedText:
    cg_image = _load_cg_image(Path(image_path))

    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setUsesLanguageCorrection_(True)

    if hasattr(request, "setAutomaticallyDetectsLanguage_"):
        request.setAutomaticallyDetectsLanguage_(True)

    handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg_image, {})
    ok, error = handler.performRequests_error_([request], None)
    if not ok:
        raise OCRError(str(error) if error else "Vision OCR failed.")

    observations = request.results() or []
    lines = []
    for observation in observations:
        candidates = observation.topCandidates_(1)
        if not candidates:
            continue
        candidate = candidates[0]
        text = str(candidate.string()).strip()
        if not text:
            continue
        box = observation.boundingBox()
        lines.append((-box.origin.y, box.origin.x, text))

    ordered_lines = [text for _, _, text in sorted(lines)]
    return RecognizedText(text="\n".join(ordered_lines).strip(), line_count=len(ordered_lines))


def _load_cg_image(path: Path):
    url = NSURL.fileURLWithPath_(str(path))
    source = Quartz.CGImageSourceCreateWithURL(url, None)
    if source is None:
        raise OCRError(f"Could not read image: {path}")

    image = Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
    if image is None:
        raise OCRError(f"Could not decode image: {path}")
    return image
