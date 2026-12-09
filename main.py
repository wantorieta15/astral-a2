"""Astral Age Sprint — Akun 2 entrypoint (program/v1).

The video was made before entry by generate_video.py in this repository
(procedural numpy + PIL visuals, synthesized audio, no network, no assets).
This program only hands in the sheet of its stills: it copies keyframes.jpg
(made from video.mp4 with the kit's exact ffmpeg commands) to
/output/entry.png and prints that path.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "keyframes.jpg")
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
OUT = os.path.join(OUT_DIR, "entry.png")

os.makedirs(OUT_DIR, exist_ok=True)
shutil.copyfile(SRC, OUT)
print(OUT)
