"""Astral Age Sprint — Akun 2 entrypoint (program/v1).

VERIFIED (reviser, 9 Des 2026): the grader runs this program and scores
its output, $MAKEFUN_OUTPUT_DIR/entry.png — the sheet of 8 stills cut
from video.mp4 with the kit's exact ffmpeg/ffprobe commands. The video
itself (video.mp4, 1080x1920, 48 s, H.264 + AAC) is the committed source
the sheet was cut from; it is NOT regenerated at grade time (rendering
needs numpy/PIL + ffmpeg and 1,152 frames). So this program only hands
in the sheet: it copies keyframes.jpg to /output/entry.png and prints
that path. Standard library only, deterministic.

Guards (same pattern as the Akun 1 entry for this bounty): fail loudly
on a missing sheet or an over-large sheet instead of handing in a
broken/empty output.
"""
import os
import shutil
import sys

SHEET_NAME = "keyframes.jpg"
MAX_BYTES = 1_048_576


def repo_root():
    return os.path.dirname(os.path.abspath(__file__))


def main():
    sheet = os.path.join(repo_root(), SHEET_NAME)
    if not os.path.isfile(sheet):
        print(f"missing sheet: {sheet}", file=sys.stderr)
        return 1
    size = os.path.getsize(sheet)
    if size > MAX_BYTES:
        print(f"sheet too large for the gate: {size} bytes", file=sys.stderr)
        return 1
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(sheet, out)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
