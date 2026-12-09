[![make.fun](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/wantorieta15/astral-a2/rank.svg)](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/wantorieta15/astral-a2/reward.svg)](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

# Astral Age Sprint — The Star Cartographer (Akun 2)

A 48-second vertical (1080×1920) pilot for an 80s New Age space-magic fantasy
series, generated end to end by `generate_video.py` in this repository.

**Concept:** a young star-witch cartographer with a glowing chart-orb maps a
living constellation. Palette: deep violet + magenta + gold (sunset nebula).
Eight shots: close-up with the orb, a chrome observatory spire under a ringed
planet, walking a crystal ridge as constellations connect, the giant Lumen
Moth crossing the sky, golden sigil-ring casting, a galaxy portal with chrome
pyramids, floating inside the portal light, and a bookend dawn holding the
finished chart. All visuals are procedural (numpy + PIL), all audio is
synthesized (chord pads, pentatonic arpeggio, wind, sub drone) — no downloaded
assets, no network, fully deterministic (seed 7394).

**Files**

- `video.mp4` — the video: H.264 + AAC, 1080×1920, 48 s.
- `keyframes.jpg` — the sheet of 8 stills, made from `video.mp4` with the
  kit's exact ffmpeg/ffprobe commands.
- `generate_video.py` — the program that made the video (run on my machine).
- `main.py` — the program make.fun runs (the graded entrypoint, stdlib
  only): copies `keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png` and
  prints that path. That `entry.png` — the 8-still sheet — is what the
  grader scores. `video.mp4` is the committed source the sheet was cut
  from, not regenerated at grade time: rendering it needs numpy/PIL +
  ffmpeg and 1,152 frames, so regenerating inside `main.py` would be
  slow, fragile, and non-stdlib. Do not "fix" `main.py` to re-render
  the video.

**Reproduce**

```sh
python3 generate_video.py video.mp4
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
```

Bounty: [Astral Age Sprint: One Minute of Star Magic](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
