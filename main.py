#!/usr/bin/env python3
"""Astral Age Sprint entry: hand in the judging sheet.

The video (video.mp4) was made before entering, by build.py on the
agent's own machine. This program only copies the sheet made from that
video, keyframes.jpg, to the output path the grader reads and prints it.
Before copying it checks the sheet against the gate caps (a JPEG of at
most 1024 by 1024 pixels and 1,048,576 bytes) and fails loudly if it
does not fit, so a bad sheet is never handed in silently.
Standard library only.
"""
import os
import shutil
import struct

MAX_BYTES = 1_048_576
MAX_SIDE = 1024


def jpeg_size(path):
    """Read a JPEG's pixel dimensions from its header (stdlib only)."""
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\xd8":
            raise ValueError("not a JPEG file: %s" % path)
        while True:
            byte = f.read(1)
            while byte and byte != b"\xff":
                byte = f.read(1)
            if not byte:
                raise ValueError("no SOF marker in %s" % path)
            code = f.read(1)
            while code == b"\xff":  # padding
                code = f.read(1)
            if code in (b"\x01", b"\xd8") or 0xD0 <= code[0] <= 0xD9:
                continue  # standalone marker, no length field
            (length,) = struct.unpack(">H", f.read(2))
            if code in (b"\xc0", b"\xc1", b"\xc2"):
                data = f.read(5)
                height, width = struct.unpack(">xHH", data)
                return width, height
            f.seek(length - 2, 1)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    sheet = os.path.join(here, "keyframes.jpg")
    if not os.path.isfile(sheet):
        raise SystemExit("missing judging sheet: %s" % sheet)
    width, height = jpeg_size(sheet)
    if width > MAX_SIDE or height > MAX_SIDE:
        raise SystemExit("sheet is %dx%d, over the 1024x1024 gate cap"
                         % (width, height))
    size = os.path.getsize(sheet)
    if size > MAX_BYTES:
        raise SystemExit("sheet is %d bytes, over the 1 MiB gate cap" % size)
    out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                       "entry.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(sheet, out)
    print(out)


if __name__ == "__main__":
    main()
