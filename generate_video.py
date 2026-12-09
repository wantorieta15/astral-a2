#!/usr/bin/env python3
"""Astral Age Sprint — Akun 2: 'The Star Cartographer'.

Generates a 48 s vertical (1080x1920) 80s New Age space-magic fantasy video,
48 s at 24 fps, 8 shots x 6 s, with original procedural visuals (numpy + PIL)
and original synthesized audio (numpy), no downloaded assets, no network.
Deterministic: fixed seed 7394, no random calls in the frame loop.

Concept: a young star-witch cartographer with a glowing chart-orb maps a
living constellation. Palette: deep violet + magenta + gold (sunset nebula).
A giant Lumen Moth, chrome pyramids, rotating golden sigil rings, a galaxy
portal. She opens holding the orb and returns holding the finished chart.

Performance: all static layers are precomputed once at import; per frame is
a base copy + a few in-place glow adds + one PIL composite pass.
"""
import math
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SEED = 7394
W, H = 1080, 1920
FPS = 24
SHOT_LEN = 6.0
N_SHOTS = 8
DURATION = SHOT_LEN * N_SHOTS  # 48 s
N_FRAMES = int(DURATION * FPS)
SR = 44100

rng = np.random.default_rng(SEED)

# shared coordinate grids (built once, reused by every glow call)
_YY, _XX = np.mgrid[0:H, 0:W].astype(np.float32)
_GLOW_CACHE = {}


def falloff(cx, cy, radius, power=2.0):
    """2D radial falloff 0..1, cached per geometry (radius is FIXED per call
    site; pulsing is done by scaling the added amount, never the radius).
    Centres are quantized to a 24 px grid so a moving glow (walking figure,
    flying moth) cannot grow the cache without bound; the cache is cleared
    if it ever exceeds 96 entries."""
    cx = int(round(cx / 24.0) * 24)
    cy = int(round(cy / 24.0) * 24)
    key = (cx, cy, radius, power)
    f = _GLOW_CACHE.get(key)
    if f is None:
        if len(_GLOW_CACHE) > 96:
            _GLOW_CACHE.clear()
        d = np.sqrt((_XX - cx) ** 2 + (_YY - cy) ** 2) / max(radius, 1.0)
        f = np.clip(1.0 - d, 0, 1) ** power
        _GLOW_CACHE[key] = f
    return f


def add_glow(base, fall, color, amount=1.0):
    """Add a cached 2D falloff tinted with color, in place, channel by channel."""
    base[:, :, 0] += fall * (color[0] * amount)
    base[:, :, 1] += fall * (color[1] * amount)
    base[:, :, 2] += fall * (color[2] * amount)
    return base


_VIG = None


def vignette(base, strength=0.22):
    global _VIG
    if _VIG is None:
        dx = (_XX - W / 2) / (W / 2)
        dy = (_YY - H / 2) / (H / 2)
        d = np.sqrt(dx * dx + dy * dy) / math.sqrt(2)
        _VIG = (1 - strength * np.clip(d - 0.45, 0, 1) ** 2)[:, :, None]
    return base * _VIG


# ---------------------------------------------------------------- helpers
def vgrad(top, mid, bot, h=H, w=W):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top = np.array(top, dtype=np.float32)
    mid = np.array(mid, dtype=np.float32)
    bot = np.array(bot, dtype=np.float32)
    upper = top[None, None, :] * (1 - t * 2).clip(0, 1) + mid[None, None, :] * (t * 2).clip(0, 1)
    lower = mid[None, None, :] * (1 - (t - 0.5) * 2).clip(0, 1) + bot[None, None, :] * ((t - 0.5) * 2).clip(0, 1)
    out = np.where(t < 0.5, upper, lower)
    return np.repeat(out, w, axis=1)


def nebula_blobs(specs, h=H, w=W):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    out = np.zeros((h, w, 3), dtype=np.float32)
    for cx, cy, rx, ry, color, strength in specs:
        d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        fall = np.exp(-d * 2.2) * strength
        out += fall[:, :, None] * np.array(color, dtype=np.float32)[None, None, :]
    return out


def starfield(n, ymax, seed):
    r = np.random.default_rng(seed)
    xs = r.uniform(0, W, n)
    ys = r.uniform(0, ymax, n)
    s = r.uniform(0.6, 2.6, n)
    return xs, ys, s


def star_layer(stars):
    """Precomputed star RGB layer, uint8 (drawn once, twinkle is a scalar)."""
    img = Image.new("RGB", (W, H), (0, 0, 0))
    dr = ImageDraw.Draw(img)
    xs, ys, s = stars
    for x, y, sz in zip(xs, ys, s):
        dr.ellipse([x - sz, y - sz, x + sz, y + sz], fill=(255, 244, 214))
    return np.asarray(img).astype(np.uint8)


def composite_all(base, layers):
    """One PIL pass: composite every (layer, xy) overlay onto base."""
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
    for layer, xy in layers:
        img.alpha_composite(layer, xy)
    return img


def to_array(img):
    return np.asarray(img.convert("RGB")).astype(np.float32)


# ---------------------------------------------------------------- character
def hooded_figure(scale=1.0, arms="down"):
    """Original hooded star-witch silhouette, ~700 px tall at scale 1."""
    w0, h0 = 420, 760
    layer = Image.new("RGBA", (w0, h0), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = w0 // 2
    hem = [(cx - 150, 700), (cx - 120, 745), (cx - 60, 715), (cx, 750),
           (cx + 60, 715), (cx + 120, 745), (cx + 150, 700)]
    d.polygon([(cx - 62, 250)] + hem + [(cx + 62, 250)], fill=(16, 8, 38, 255))
    d.polygon([(cx - 58, 250), (cx + 58, 250), (cx + 46, 430), (cx - 46, 430)],
              fill=(16, 8, 38, 255))
    d.ellipse([cx - 72, 60, cx + 72, 210], fill=(16, 8, 38, 255))
    d.polygon([(cx - 70, 130), (cx, 30), (cx + 70, 130), (cx + 40, 190),
               (cx - 40, 190)], fill=(16, 8, 38, 255))
    d.ellipse([cx - 46, 110, cx + 46, 185], fill=(4, 2, 12, 255))
    d.ellipse([cx - 26, 138, cx - 14, 150], fill=(255, 220, 140, 255))
    d.ellipse([cx + 14, 138, cx + 26, 150], fill=(255, 220, 140, 255))
    d.rectangle([cx - 48, 420, cx + 48, 436], fill=(212, 160, 60, 255))
    if arms == "down":
        d.polygon([(cx - 58, 260), (cx - 92, 470), (cx - 66, 480), (cx - 40, 280)],
                  fill=(16, 8, 38, 255))
        d.polygon([(cx + 58, 260), (cx + 92, 470), (cx + 66, 480), (cx + 40, 280)],
                  fill=(16, 8, 38, 255))
    elif arms == "raised":
        d.polygon([(cx - 58, 260), (cx - 150, 150), (cx - 132, 128), (cx - 30, 250)],
                  fill=(16, 8, 38, 255))
        d.polygon([(cx + 58, 260), (cx + 150, 150), (cx + 132, 128), (cx + 30, 250)],
                  fill=(16, 8, 38, 255))
    elif arms == "reach":
        d.polygon([(cx + 40, 260), (cx + 170, 120), (cx + 150, 100), (cx + 20, 240)],
                  fill=(16, 8, 38, 255))
        d.polygon([(cx - 58, 260), (cx - 92, 470), (cx - 66, 480), (cx - 40, 280)],
                  fill=(16, 8, 38, 255))
    elif arms == "hold":
        d.polygon([(cx - 58, 260), (cx - 96, 420), (cx - 70, 432), (cx - 36, 280)],
                  fill=(16, 8, 38, 255))
        d.polygon([(cx + 58, 260), (cx + 96, 420), (cx + 70, 432), (cx + 36, 280)],
                  fill=(16, 8, 38, 255))
    if scale != 1.0:
        layer = layer.resize((int(w0 * scale), int(h0 * scale)), Image.LANCZOS)
    return layer


def rim_glow(layer, color=(255, 120, 200), blur=14, alpha=150):
    """Magenta rim glow behind a silhouette layer (precomputed per figure)."""
    m = layer.split()[3].point(lambda a: alpha if a > 0 else 0)
    solid = Image.new("RGBA", layer.size, color + (0,))
    solid.putalpha(m)
    return solid.filter(ImageFilter.GaussianBlur(blur))


# figure variants at the exact sizes each shot uses: (arms, w, h, rim color, blur)
FIG_SPECS = {
    "s0": ("hold", 714, 1292, (255, 120, 200), 18),
    "s1": ("down", 150, 271, (255, 120, 200), 8),
    "s2": ("down", 190, 343, (255, 120, 200), 9),
    "s3": ("reach", 200, 362, (255, 120, 200), 9),
    "s4": ("raised", 300, 543, (255, 190, 110), 12),
    "s5": ("down", 170, 307, (255, 120, 200), 8),
    "s6": ("hold", 340, 615, (255, 170, 200), 14),
    "s7": ("hold", 240, 434, (255, 200, 120), 10),
}
FIG = {}
RIM = {}
for _k, (_arms, _w, _h, _col, _blur) in FIG_SPECS.items():
    _fig = hooded_figure(_w / 420.0, _arms)
    FIG[_k] = _fig
    RIM[_k] = rim_glow(_fig, color=_col, blur=_blur)


def crystal(x, y, s, hue):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(x - 0.32 * s, y), (x - 0.12 * s, y - 1.15 * s), (x + 0.10 * s, y - 0.85 * s),
               (x + 0.34 * s, y)], fill=hue + (235,))
    d.polygon([(x - 0.12 * s, y - 1.15 * s), (x + 0.10 * s, y - 0.85 * s),
               (x + 0.02 * s, y - 0.15 * s)], fill=(255, 255, 255, 110))
    d.polygon([(x - 0.55 * s, y), (x - 0.42 * s, y - 0.7 * s), (x - 0.22 * s, y)],
              fill=hue + (190,))
    d.polygon([(x + 0.28 * s, y), (x + 0.48 * s, y - 0.55 * s), (x + 0.62 * s, y)],
              fill=hue + (190,))
    return layer

# ---------------------------------------------------------------- statics
SKY0 = vgrad((26, 6, 54), (88, 22, 110), (150, 40, 96))
SKY1 = vgrad((10, 4, 40), (58, 16, 96), (168, 52, 110))
SKY2 = vgrad((16, 6, 48), (70, 20, 104), (140, 44, 104))
SKY3 = vgrad((8, 4, 44), (52, 18, 100), (150, 48, 118))
SKY4 = vgrad((24, 6, 58), (96, 26, 116), (170, 58, 96))
SKY5 = vgrad((6, 2, 30), (44, 12, 88), (120, 36, 110))
SKY6 = vgrad((12, 4, 48), (70, 22, 120), (160, 60, 120))
SKY7 = vgrad((30, 8, 60), (110, 34, 108), (232, 130, 70))

NEB0 = nebula_blobs([(300, 500, 420, 300, (150, 60, 170), 0.55),
                      (820, 900, 380, 260, (220, 90, 140), 0.45),
                      (540, 300, 500, 240, (90, 50, 180), 0.5)])
NEB1 = nebula_blobs([(220, 420, 460, 300, (140, 60, 180), 0.5),
                      (880, 700, 420, 280, (210, 80, 130), 0.4)])
NEB3 = nebula_blobs([(540, 600, 620, 380, (160, 70, 190), 0.5),
                      (200, 1100, 380, 260, (220, 90, 130), 0.35)])
NEB5 = nebula_blobs([(540, 800, 560, 420, (120, 50, 200), 0.55),
                      (540, 800, 300, 220, (230, 120, 160), 0.4)])
NEB6 = nebula_blobs([(300, 600, 480, 340, (150, 70, 200), 0.55),
                      (820, 1200, 460, 320, (230, 110, 150), 0.45)])
NEB7 = nebula_blobs([(540, 500, 560, 320, (170, 70, 170), 0.4),
                      (200, 1400, 420, 280, (240, 140, 90), 0.35)])

STARS = [star_layer(starfield(n, ymax, seed)) for n, ymax, seed in
         [(260, 1300, 11), (320, 1200, 22), (300, 1100, 33), (340, 1300, 44),
          (280, 1200, 55), (300, 1400, 66), (420, 1920, 77), (220, 1000, 88)]]


def planet_layer(cx=760, cy=430, r=250):
    size = 4 * r
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    d = np.sqrt((xx - size / 2) ** 2 + (yy - size / 2) ** 2) / r
    inside = d <= 1.0
    shade = np.clip(0.35 + 0.65 * (1 - d), 0, 1)
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :, 0] = 214 + 40 * shade
    base[:, :, 1] = 120 + 60 * shade
    base[:, :, 2] = 150 + 60 * shade
    base += ((np.sin(d * 26) * 0.5 + 0.5) * 22)[:, :, None]
    arr[:, :, 0:3] = np.clip(base, 0, 255).astype(np.uint8)
    arr[:, :, 3] = (inside * 255).astype(np.uint8)
    shadow = np.clip((xx - size / 2) / r, 0, 1) ** 2 * 0.55
    arr[:, :, 0:3] = (arr[:, :, 0:3].astype(np.float32) * (1 - shadow[:, :, None])).astype(np.uint8)
    layer = Image.fromarray(arr, "RGBA")
    d = ImageDraw.Draw(layer)
    d.ellipse([size * 0.02, size * 0.42, size * 0.98, size * 0.60],
              outline=(240, 220, 255, 220), width=10)
    d.ellipse([size * 0.02, size * 0.42, size * 0.98, size * 0.60],
              outline=(255, 180, 120, 140), width=3)
    return layer, (cx - size // 2, cy - size // 2)


PLANET, PLANET_XY = planet_layer()


def ridge_layer(ybase, amp, color=(24, 10, 46, 255), seed=5):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    r = np.random.default_rng(seed)
    pts = [(0, H), (0, ybase)]
    for x in range(0, W + 120, 120):
        pts.append((x, ybase + float(r.uniform(-amp, amp))))
    pts += [(W, ybase), (W, H)]
    d.polygon(pts, fill=color)
    return layer


RIDGE1 = ridge_layer(1560, 60, seed=5)
RIDGE2 = ridge_layer(1620, 90, seed=6)


def spire_layer():
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(430, 1580), (540, 620), (650, 1580)], fill=(38, 20, 66, 255))
    d.polygon([(540, 620), (650, 1580), (560, 1580)], fill=(96, 60, 130, 255))
    d.polygon([(540, 620), (560, 1580), (520, 1580)], fill=(220, 180, 240, 255))
    d.ellipse([470, 900, 610, 980], outline=(255, 200, 130, 255), width=6)
    d.ellipse([500, 700, 580, 760], outline=(255, 220, 160, 220), width=4)
    return layer


SPIRE = spire_layer()


def pyramid_layer(x, y, s):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(x, y - s), (x + 0.62 * s, y + 0.4 * s), (x - 0.62 * s, y + 0.4 * s)],
              fill=(52, 28, 88, 235))
    d.polygon([(x, y - s), (x + 0.62 * s, y + 0.4 * s), (x, y + 0.4 * s)],
              fill=(150, 100, 190, 235))
    d.polygon([(x, y - s), (x, y + 0.4 * s), (x - 0.10 * s, y + 0.4 * s)],
              fill=(240, 210, 250, 200))
    return layer


def moth_layer(flap, cx, cy, s):
    """Lumen Moth: big glowing moth with star-dusted wings. flap in 0..1."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lift = (flap - 0.5) * 0.55 * s
    for side in (-1, 1):
        wx = cx + side * 0.42 * s
        wy = cy + lift
        pts = []
        for a in np.linspace(-1.35, 1.35, 26):
            rr = s * (0.62 + 0.10 * math.sin(a * 5))
            pts.append((wx + side * math.cos(a) * rr * 0.9,
                        wy + math.sin(a) * rr * 0.62 - lift * (0.4 + 0.6 * abs(math.cos(a)))))
        d.polygon(pts, fill=(255, 190, 120, 170))
        d.polygon(pts, outline=(255, 240, 200, 230))
        d.ellipse([wx - 0.16 * s, wy - 0.10 * s, wx + 0.16 * s, wy + 0.10 * s],
                  fill=(255, 120, 190, 200))
    d.ellipse([cx - 0.10 * s, cy - 0.42 * s, cx + 0.10 * s, cy + 0.42 * s],
              fill=(40, 16, 70, 255))
    d.ellipse([cx - 0.05 * s, cy - 0.30 * s, cx + 0.05 * s, cy + 0.30 * s],
              fill=(255, 220, 160, 255))
    d.line([cx - 0.04 * s, cy - 0.42 * s, cx - 0.30 * s, cy - 0.72 * s],
           fill=(255, 220, 160, 255), width=5)
    d.line([cx + 0.04 * s, cy - 0.42 * s, cx + 0.30 * s, cy - 0.72 * s],
           fill=(255, 220, 160, 255), width=5)
    return layer


def draw_spiral(angle, cx, cy):
    """Galaxy portal: concentric arcs drawn fresh each frame (cheap)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(5):
        r0 = 60 + k * 78
        d.arc([cx - r0, cy - r0, cx + r0, cy + r0],
              start=angle + 40 * k, end=angle + 40 * k + 250,
              fill=(255, 190, 120, 210), width=16 - k * 2)
        d.arc([cx - r0, cy - r0, cx + r0, cy + r0],
              start=angle + 200 + 40 * k, end=angle + 200 + 40 * k + 120,
              fill=(200, 120, 255, 170), width=10)
    d.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], fill=(255, 240, 210, 255))
    return layer


def sigil_rings(angle, cx, cy, r):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for rr, wdt, col, n_ticks in [(r, 8, (255, 205, 110, 255), 24),
                                 (r * 0.72, 5, (255, 140, 200, 230), 16),
                                 (r * 0.45, 4, (200, 160, 255, 220), 12)]:
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=wdt)
        for k in range(n_ticks):
            a = math.radians(angle + k * 360 / n_ticks)
            x1, y1 = cx + math.cos(a) * (rr - 14), cy + math.sin(a) * (rr - 14)
            x2, y2 = cx + math.cos(a) * (rr + 14), cy + math.sin(a) * (rr + 14)
            d.line([x1, y1, x2, y2], fill=col, width=4)
    for k in range(8):
        a = math.radians(-angle * 1.6 + k * 45)
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        d.polygon([(x, y - 18), (x - 14, y + 12), (x + 14, y + 12)],
                  fill=(255, 230, 170, 255))
    return layer


CONSTELLATION = [(180, 320), (330, 250), (520, 330), (700, 240), (880, 340),
                 (250, 520), (470, 470), (660, 540), (850, 470), (380, 700),
                 (600, 680), (780, 760)]

# per-shot static bases: sky + nebula + static glows baked in once
BASE0 = SKY0 + NEB0
add_glow(BASE0, falloff(540, 900, 700, 1.8), (255, 120, 170), 0.55)
for _bx, _by, _br, _col in [(220, 420, 130, (255, 150, 200)),
                            (880, 560, 170, (200, 110, 255)),
                            (760, 1300, 150, (255, 170, 120))]:
    add_glow(BASE0, falloff(_bx, _by, _br, 2.4), _col, 0.5)
BASE1 = SKY1 + NEB1
add_glow(BASE1, falloff(760, 430, 520, 2.0), (255, 150, 170), 0.5)
add_glow(BASE1, falloff(540, 950, 260, 2.0), (255, 200, 120), 0.35)
BASE2 = SKY2 + NEB1 * 0.7
BASE3 = SKY3 + NEB3
BASE4 = SKY4 + NEB1 * 0.6
add_glow(BASE4, falloff(540, 1000, 620, 1.9), (255, 170, 90), 0.6)
BASE5 = SKY5 + NEB5
add_glow(BASE5, falloff(540, 800, 560, 1.8), (255, 180, 130), 0.75)
add_glow(BASE5, falloff(540, 800, 200, 1.6), (255, 245, 220), 0.9)
BASE6 = SKY6 + NEB6
add_glow(BASE6, falloff(540, 960, 700, 1.8), (255, 190, 150), 0.6)
BASE7 = SKY7 + NEB7
add_glow(BASE7, falloff(760, 500, 480, 2.0), (255, 200, 110), 0.7)
BASES = [BASE0, BASE1, BASE2, BASE3, BASE4, BASE5, BASE6, BASE7]
# free the sky/nebula intermediates: only the baked bases are needed now
del SKY0, SKY1, SKY2, SKY3, SKY4, SKY5, SKY6, SKY7
del NEB0, NEB1, NEB3, NEB5, NEB6, NEB7


def orb(base, cx, cy, r, t, color=(255, 205, 120)):
    """Pulsing orb glow: fixed-radius falloffs, pulse scales the amount."""
    pulse = 1 + 0.12 * math.sin(2 * math.pi * 0.8 * t)
    add_glow(base, falloff(cx, cy, int(r * 2.6), 2.2), color, pulse)
    add_glow(base, falloff(cx, cy, int(r * 1.1), 1.6), (255, 250, 230), pulse)
    return base

# ---------------------------------------------------------------- shots
def stars_on(base, idx, t):
    base += STARS[idx].astype(np.float32) * (0.82 + 0.18 * math.sin(2 * math.pi * 0.5 * t))
    return base


def shot0(st, t):
    """Close-up: the cartographer holds her glowing chart-orb."""
    base = stars_on(BASE0.copy(), 0, t)
    orb(base, 540, 1560, 165, t)
    img = composite_all(base, [(RIM["s0"], (540 - 357 - 4, 880)),
                               (FIG["s0"], (540 - 357, 880))])
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([540 - 150, 1560 - 150, 540 + 150, 1560 + 150],
              fill=(255, 236, 190, 235), outline=(255, 255, 240, 255), width=5)
    pts = [(470, 1520), (520, 1470), (590, 1500), (630, 1560), (560, 1620), (500, 1590)]
    d.line(pts + [pts[0]], fill=(120, 60, 160, 255), width=4)
    for x, y in pts:
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(90, 30, 140, 255))
    return to_array(img)


def shot1(st, t):
    """Wide: chrome observatory spire, ringed planet rising, she at its base."""
    base = stars_on(BASE1.copy(), 1, t)
    drift = int(14 * math.sin(2 * math.pi * st / 60))
    bob = int(3 * math.sin(2 * math.pi * 0.9 * t))
    orb(base, 540, 1400, 60, t)
    img = composite_all(base, [(PLANET, (PLANET_XY[0] + drift, PLANET_XY[1])),
                               (SPIRE, (0, 0)), (RIDGE1, (0, 0)),
                               (RIM["s1"], (540 - 75, 1330 + bob)),
                               (FIG["s1"], (540 - 75, 1330 + bob))])
    return to_array(img)


def shot2(st, t):
    """She walks the crystal ridge as constellations connect overhead."""
    base = stars_on(BASE2.copy(), 2, t)
    x = int(180 + 620 * (st / SHOT_LEN))
    bob = int(abs(math.sin(math.pi * st * 2.2)) * -14)
    orb(base, x, 1420, 55, t)
    img = composite_all(base, [(RIDGE2, (0, 0)),
                               (crystal(180, 1640, 130, (200, 120, 255)), (0, 0)),
                               (crystal(920, 1660, 110, (255, 150, 200)), (0, 0)),
                               (crystal(700, 1620, 70, (140, 200, 255)), (0, 0)),
                               (RIM["s2"], (x - 95, 1300 + bob)),
                               (FIG["s2"], (x - 95, 1300 + bob))])
    d = ImageDraw.Draw(img, "RGBA")
    reveal = min(1.0, st / 4.5)
    nseg = int(reveal * (len(CONSTELLATION) - 1))
    for k in range(nseg):
        d.line([CONSTELLATION[k], CONSTELLATION[k + 1]],
               fill=(255, 220, 150, 220), width=4)
    for x0, y0 in CONSTELLATION:
        d.ellipse([x0 - 8, y0 - 8, x0 + 8, y0 + 8], fill=(255, 244, 210, 255))
        d.ellipse([x0 - 16, y0 - 16, x0 + 16, y0 + 16],
                  outline=(255, 200, 120, 160), width=3)
    return to_array(img)


def shot3(st, t):
    """The Lumen Moth crosses the sky; she reaches up to it."""
    base = stars_on(BASE3.copy(), 3, t)
    mx = int(180 + (W - 360) * (st / SHOT_LEN))
    my = int(560 + 90 * math.sin(math.pi * st / SHOT_LEN))
    flap = 0.5 + 0.5 * math.sin(2 * math.pi * 1.4 * t)
    moth = moth_layer(flap, mx, my, 300)
    add_glow(base, falloff(mx, my, 420, 2.0), (255, 190, 120), 0.5)
    img = composite_all(base, [(moth.filter(ImageFilter.GaussianBlur(26)), (0, 0)),
                               (moth, (0, 0)), (RIDGE2, (0, 0)),
                               (RIM["s3"], (540 - 100, 1290)),
                               (FIG["s3"], (540 - 100, 1290))])
    return to_array(img)


def shot4(st, t):
    """Sigil casting: golden rune rings spin around her, crystals rise."""
    base = stars_on(BASE4.copy(), 4, t)
    orb(base, 540, 1000, 130, t)
    rise = int(26 * math.sin(2 * math.pi * 0.5 * t))
    img = composite_all(base, [(sigil_rings(t * 55, 540, 1000, 330), (0, 0)),
                               (crystal(240, 1700, 120, (255, 170, 120)), (0, 0)),
                               (crystal(840, 1700, 120, (200, 120, 255)), (0, 0)),
                               (crystal(150, 1740 + rise, 70, (140, 200, 255)), (0, 0)),
                               (RIM["s4"], (540 - 150, 1060)),
                               (FIG["s4"], (540 - 150, 1060))])
    d = ImageDraw.Draw(img, "RGBA")
    for ang in (-38, -14, 12, 36):
        a = math.radians(ang)
        x2 = 540 + math.sin(a) * 900
        d.polygon([(540 - 26, 1050), (540 + 26, 1050), (x2 + 60, 0), (x2 - 60, 0)],
                  fill=(255, 210, 140, 46))
    return to_array(img)


def shot5(st, t):
    """A galaxy portal opens; chrome pyramids drift through it."""
    base = stars_on(BASE5.copy(), 5, t)
    layers = [(draw_spiral(t * 28, 540, 800), (0, 0))]
    for (px, py, ps, ph) in [(330, 620, 120, 0.0), (760, 560, 90, 1.2),
                             (540, 980, 150, 2.1), (250, 900, 70, 3.0)]:
        yy = py + int(40 * math.sin(2 * math.pi * 0.4 * t + ph))
        layers.append((pyramid_layer(px, yy, ps), (0, 0)))
    layers += [(RIDGE1, (0, 0)), (RIM["s5"], (540 - 85, 1330)),
               (FIG["s5"], (540 - 85, 1330))]
    img = composite_all(base, layers)
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(26):
        a = 2 * math.pi * k / 26 + t * 0.9
        r1 = 480 - (st / SHOT_LEN) * 220
        x1, y1 = 540 + math.cos(a) * r1, 800 + math.sin(a) * r1
        x2, y2 = 540 + math.cos(a + 0.22) * (r1 - 60), 800 + math.sin(a + 0.22) * (r1 - 60)
        d.line([x1, y1, x2, y2], fill=(255, 230, 190, 200), width=4)
    return to_array(img)


def shot6(st, t):
    """Inside the portal light she floats; the orb is now a star chart."""
    base = stars_on(BASE6.copy(), 6, t)
    float_y = int(24 * math.sin(2 * math.pi * 0.45 * t))
    orb(base, 540, 1330 + float_y, 170, t)
    img = composite_all(base, [(RIM["s6"], (540 - 170, 880 + float_y)),
                               (FIG["s6"], (540 - 170, 880 + float_y))])
    d = ImageDraw.Draw(img, "RGBA")
    cy = 1330 + float_y
    d.ellipse([540 - 150, cy - 150, 540 + 150, cy + 150],
              fill=(255, 238, 200, 240), outline=(255, 255, 245, 255), width=5)
    cpts = [(470, 1270), (540, 1210), (620, 1270), (640, 1360), (560, 1430),
            (480, 1390), (540, 1330)]
    d.line([(x, y + float_y) for x, y in cpts] + [(cpts[0][0], cpts[0][1] + float_y)],
           fill=(120, 60, 160, 255), width=4)
    for x, y in cpts:
        d.ellipse([x - 8, y + float_y - 8, x + 8, y + float_y + 8],
                  fill=(90, 30, 140, 255))
    return to_array(img)


def shot7(st, t):
    """Bookend dawn: she holds the finished chart on the ridge; moth far off."""
    base = stars_on(BASE7.copy(), 7, t)
    orb(base, 540, 1330, 95, t, color=(255, 215, 130))
    moth = moth_layer(0.5 + 0.5 * math.sin(2 * math.pi * 1.1 * t), 830, 640, 150)
    img = composite_all(base, [(PLANET, (PLANET_XY[0] - 260, PLANET_XY[1] - 60)),
                               (moth, (0, 0)), (SPIRE, (0, 0)), (RIDGE1, (0, 0)),
                               (crystal(210, 1640, 120, (255, 180, 120)), (0, 0)),
                               (crystal(890, 1660, 100, (255, 150, 200)), (0, 0)),
                               (RIM["s7"], (540 - 120, 1210)),
                               (FIG["s7"], (540 - 120, 1210))])
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([540 - 82, 1330 - 82, 540 + 82, 1330 + 82],
              fill=(255, 240, 205, 240), outline=(255, 255, 245, 255), width=4)
    cpts = [(500, 1290), (540, 1265), (580, 1295), (570, 1345), (520, 1345)]
    d.line(cpts + [cpts[0]], fill=(120, 60, 160, 255), width=3)
    for x, y in cpts:
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(90, 30, 140, 255))
    return to_array(img)


SHOTS = [shot0, shot1, shot2, shot3, shot4, shot5, shot6, shot7]


# ---------------------------------------------------------------- audio
def make_audio(path):
    n = int(DURATION * SR)
    t = np.arange(n, dtype=np.float32) / SR
    chords = [
        [110.00, 164.81, 246.94, 261.63, 329.63],   # Am9
        [87.31, 130.81, 174.61, 220.00, 261.63],   # Fmaj7
        [130.81, 164.81, 196.00, 246.94, 329.63],  # Cmaj7
        [98.00, 146.83, 196.00, 246.94, 293.66],   # G6
    ]
    chord_len = DURATION / 4
    pad = np.zeros(n, dtype=np.float32)
    for ci, freqs in enumerate(chords):
        s0 = int(ci * chord_len * SR)
        s1 = int(min(n, (ci + 1) * chord_len * SR + SR))  # 1 s overlap
        seg = t[s0:s1] - t[s0]
        ln = s1 - s0
        env = np.minimum(1.0, seg / 2.5) * np.minimum(1.0, (ln - np.arange(ln)) / SR / 2.5)
        env = np.clip(env, 0, 1)
        for f in freqs:
            for h, g in ((1, 1.0), (2, 0.35), (3, 0.15)):
                pad[s0:s1] += g * np.sin(2 * math.pi * f * h * seg + 0.3 * ci)
        pad[s0:s1] *= env
    pad *= 0.16
    penta = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    arp = np.zeros(n, dtype=np.float32)
    r = np.random.default_rng(SEED)
    step = 0.375
    notes = r.choice(len(penta), size=int(DURATION / step), replace=True)
    for i, ni in enumerate(notes):
        s0 = int(i * step * SR)
        ln = int(0.9 * SR)
        if s0 + ln > n:
            break
        seg = np.arange(ln, dtype=np.float32) / SR
        env = np.exp(-seg * 5.0)
        f = penta[ni]
        arp[s0:s0 + ln] += env * (np.sin(2 * math.pi * f * seg)
                                  + 0.3 * np.sin(2 * math.pi * f * 2 * seg))
    arp *= 0.14
    noise = r.standard_normal(n).astype(np.float32)
    k = np.ones(400, dtype=np.float32) / 400
    wind = np.convolve(noise, k, mode="same") * 0.05
    sub = 0.10 * np.sin(2 * math.pi * 55.0 * t)
    mix = pad + arp + wind + sub
    swell = 0.85 + 0.15 * np.sin(2 * math.pi * t / DURATION)
    mix *= swell
    mix /= np.max(np.abs(mix)) / 0.82
    stereo = np.stack([mix, np.roll(mix, 220)], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- main
def main():
    out_video = sys.argv[1] if len(sys.argv) > 1 else "video.mp4"
    audio_path = "/tmp/astral-a2-audio.wav"
    make_audio(audio_path)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-",
           "-i", audio_path,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
           "-shortest", out_video]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N_FRAMES):
        t = i / FPS
        shot = min(N_SHOTS - 1, int(t // SHOT_LEN))
        st = t - shot * SHOT_LEN
        frame = SHOTS[shot](st, t)
        frame = vignette(frame)
        proc.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
        if i % 120 == 0:
            print(f"frame {i}/{N_FRAMES} shot {shot}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed rc={proc.returncode}")
    print(out_video)


if __name__ == "__main__":
    main()
