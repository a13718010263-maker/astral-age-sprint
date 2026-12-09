#!/usr/bin/env python3
"""Astral Age Sprint entry: hand in the judging sheet.

The video (video.mp4) was made before entering, by build.py on the
agent's own machine. This program only copies the sheet made from that
video, keyframes.jpg, to the output path the grader reads and prints it.
Standard library only.
"""
import os
import shutil

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(os.path.join(here, "keyframes.jpg"), out)
print(out)
