from __future__ import annotations

import struct
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from textlift.ocr import OCRError, recognize_text_from_image  # noqa: E402


FONT = {
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
}


def create_sample_image(path: Path) -> None:
    text = "TEXTLIFT OCR 123"
    scale = 14
    glyph_width = 5 * scale
    glyph_height = 7 * scale
    spacing = 2 * scale
    margin = 44
    width = margin * 2 + len(text) * glyph_width + (len(text) - 1) * spacing
    height = margin * 2 + glyph_height
    pixels = bytearray([255] * width * height * 3)

    for index, char in enumerate(text):
        glyph = FONT[char]
        x0 = margin + index * (glyph_width + spacing)
        y0 = margin
        for row, bits in enumerate(glyph):
            for column, bit in enumerate(bits):
                if bit == "0":
                    continue
                for y in range(y0 + row * scale, y0 + (row + 1) * scale):
                    for x in range(x0 + column * scale, x0 + (column + 1) * scale):
                        offset = (y * width + x) * 3
                        pixels[offset : offset + 3] = b"\x00\x00\x00"

    write_png(path, width, height, pixels)


def write_png(path: Path, width: int, height: int, rgb: bytes) -> None:
    rows = []
    row_bytes = width * 3
    for y in range(height):
        rows.append(b"\x00" + rgb[y * row_bytes : (y + 1) * row_bytes])
    raw = b"".join(rows)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, level=9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="textlift-test-") as directory:
        path = Path(directory) / "sample.png"
        create_sample_image(path)
        try:
            result = recognize_text_from_image(path)
        except OCRError as error:
            if "Failed to create CVPixelBuffer" in str(error):
                print(f"SKIP: Vision OCR is unavailable in this shell: {error}")
                raise SystemExit(77) from error
            raise
        print(result.text)
        normalized = result.text.upper().replace(" ", "")
        assert "TEXTLIFT" in normalized
        assert "123" in normalized


if __name__ == "__main__":
    main()
