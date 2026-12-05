#!/usr/bin/env python3
"""Generate assets/scene.gif: redwood forest light, as a halftone-dot animation for the profile README.

Giant redwood trunks rise out of a fern floor, beams of morning sun slant through
the mist, a wizard walks the winding trail, summons a cat, and birds fly between the trunks.
Painted once: the misty green-gold air, ranks of trunks from faint and far to
massive and near with furrowed bark lit from the right, the fern floor and the
trail. Each frame moves the beams and mist, drifts motes, walks the wizard and
flies the birds; every moving part is periodic so the GIF loops seamlessly.
Run: python3 scripts/generate_scene.py
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 192, 120  # cells
CELL = 5  # output pixels per cell
GROUND = 84
FRAMES, FPS = 192, 12
LOOP = FRAMES / FPS  # seconds
BG = np.array([0.04, 0.05, 0.04])

yy, xx = np.mgrid[0:H, 0:W].astype(float)


def hex_(h):
    return np.array([int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)])


def mix(a, b, t):
    t = np.asarray(t, dtype=float)
    return a + (b - a) * (t[..., None] if t.ndim else t)


def clamp(v, lo=0.0, hi=1.0):
    return np.clip(v, lo, hi)


_PERM = np.random.default_rng(0).permutation(512)


def _hash(ix, iy, seed):
    return ((_PERM[(_PERM[(ix + seed * 17) % 512] + iy) % 512] * 2654435761) % 4294967296) / 4294967296


def noise2(x, y, seed=0):
    """Smooth value noise in [0, 1]."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(x0, y0, seed), _hash(x0 + 1, y0, seed)
    c, d = _hash(x0, y0 + 1, seed), _hash(x0 + 1, y0 + 1, seed)
    return (a + (b - a) * sx) * (1 - sy) + (c + (d - c) * sx) * sy


def fbm(x, y, octaves=3, seed=0):
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * noise2(x * 2**o, y * 2**o, seed + o)
        norm += amp
        amp *= 0.5
    return total / norm


def looped(fn, t, speed):
    """Blend fn(drift) with fn(drift - one loop) so a drifting texture repeats every LOOP seconds."""
    w = t / LOOP
    return fn(t * speed) * (1 - w) + fn((t - LOOP) * speed) * w


class Canvas:
    def __init__(self):
        self.px = np.zeros((H, W, 3))
        self.mask = np.zeros((H, W), int)

    def copy(self):
        c = Canvas()
        c.px, c.mask = self.px.copy(), self.mask.copy()
        return c

    def put(self, x, y, color, m=0):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H:
            self.px[y, x] = color
            if m:
                self.mask[y, x] = m

    def add(self, x, y, color, a):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H:
            self.px[y, x] = mix(self.px[y, x], color, min(a, 1))

    def rect(self, x0, y0, x1, y1, color, m=0):
        xa, xb = max(int(round(x0)), 0), min(int(round(x1)), W - 1)
        ya, yb = max(int(round(y0)), 0), min(int(round(y1)), H - 1)
        for y in range(ya, yb + 1):
            for x in range(xa, xb + 1):
                self.put(x, y, color, m)


AIR, TRUNK, FLOOR, TRAIL = 1, 2, 3, 4


def trail(y):
    return 96 + math.sin(y / 6) * 10 - (y - GROUND) * 1.4


def paint_base():
    base = Canvas()

    # misty green-gold air
    stops = [(0, hex_("#e8eed8")), (0.6, hex_("#c8d4b0")), (1, hex_("#a8bc94"))]
    for y in range(GROUND + 3):
        v = y / (GROUND + 2)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= v <= p1:
                base.px[y, :] = mix(c0, c1, (v - p0) / (p1 - p0))
        base.mask[y, :] = AIR

    # trunks far to near: faint and thin in the haze, massive and warm up close, furrowed bark lit from the right
    rng = np.random.default_rng(21)
    for far, n, wmin, wmax in ((0.8, 7, 3, 5), (0.55, 5, 5, 7), (0.25, 3, 8, 12), (0, 2, 16, 22)):
        lit = mix(hex_("#e8a07a"), hex_("#c8d0b0"), far)
        sh = mix(hex_("#7a3e32"), hex_("#a0ac8c"), far)
        for i in range(n):
            cx = (i + 0.2 + rng.random() * 0.6) / n * W
            w = wmin + rng.random() * (wmax - wmin)
            base0 = GROUND + (1 - far) * 10
            for y in range(int(min(H, base0))):
                flare = (y - base0 + 10) * 0.25 * (1 - far) if y > base0 - 10 else 0
                for x in range(math.floor(cx - w / 2 - flare), int(cx + w / 2 + flare) + 1):
                    u = (x - cx + w / 2 + flare) / (w + 2 * flare)
                    furrow = math.sin(x * (2.6 - far) + float(noise2(x / 2, y / 10, i)) * 2) > 0.55
                    c = mix(sh, lit, float(clamp(u * 1.2 - 0.1)))
                    base.put(x, y, mix(c, sh, 0.45 if furrow else 0), TRUNK)

    # the fern floor, bright where the sun reaches
    n = fbm(xx / 4, yy / 2.5, 3, 5)
    frond = noise2(xx / 1.6, yy / 1.2, 7) > 0.45 - n * 0.3
    fern = mix(np.where(frond[..., None], hex_("#b8dc80"), hex_("#6a9a50")), hex_("#3a5a32"), clamp((yy - GROUND) / 50))
    floor = (yy >= GROUND) & ~((base.mask == TRUNK) & (yy < GROUND + 4))
    base.px[floor] = fern[floor]
    base.mask[floor] = FLOOR

    # the trail winding through it
    for y in range(GROUND, H):
        w = 1 + (y - GROUND) * 0.18
        base.rect(trail(y) - w, y, trail(y) + w, y, hex_("#d8c4a0"), TRAIL)

    # balance: stretch tones a little toward full range
    lum = base.px @ np.array([0.3, 0.59, 0.11])
    lo, hi = np.percentile(lum, 2), np.percentile(lum, 98)
    base.px = clamp(mix(base.px, (base.px - lo) / (hi - lo), 0.45))
    return base


SUN = hex_("#fff8e0")


def beams(f, t):
    ys, dxs = np.mgrid[0 : GROUND + 6, -4:5]
    for b in range(4):
        x = 40 + b * 38 + ys * 0.55 + dxs
        n = looped(lambda d: fbm(x / 10 - d, ys / 8, 2, b + 3), t, 0.12)
        a = (1 - np.abs(dxs) / 5) * clamp(n * 1.5 - 0.15) * 0.75
        xi = np.round(x).astype(int)
        ok = (a > 0.02) & (xi >= 0) & (xi < W)
        f.px[ys[ok], xi[ok]] = mix(f.px[ys[ok], xi[ok]], SUN, a[ok])


def mist(f, t, y0=60, y1=92, color="#f4f4e4", alpha=0.4, speed=0.06, scale=24, cut=0.45):
    band = (yy >= y0) & (yy < y1)
    n = looped(lambda d: fbm(xx / scale - d, yy / (scale / 3), 3, 11), t, speed)
    edge = np.sin(np.pi * clamp((yy - y0) / (y1 - y0)))
    a = clamp((n - cut) / (1 - cut) * 2) * alpha * edge * band
    f.px = mix(f.px, hex_(color), a)


def motes(f, t):
    for k in range(20):
        x = (k * 37 + t * W / LOOP) % W  # one lap per loop
        y = (k * 23 + math.sin(2 * math.pi * t / LOOP * 2 + k) * 4) % 80
        f.add(x, y, SUN, 0.6)


def wizard(f, x, y, step, alpha=1.0, cast=0.0):
    """A small wizard, feet at (x, y): pointy hat, beard, robe, staff. cast (0..1) raises and lights the staff."""
    def dot(dx, dy, c, a=1.0):
        f.add(x + dx, y + dy, hex_(c), a * alpha)

    robe, trim, hat, leg = "#5a6cf0", "#ffd84a", "#7a4cf0", "#2a2420"
    if step < 0:  # standing still
        dot(-1, 0, leg); dot(1, 0, leg)
    elif step % 2:
        dot(-1, 0, leg); dot(1, -1, leg)
    else:
        dot(-1, -1, leg); dot(1, 0, leg)
    for dy in range(-4, 0):
        for dx in (-1, 0, 1):
            dot(dx, dy, robe)
    dot(0, -1, trim)
    dot(0, -5, "#e8c8a0")  # face
    dot(-1, -5, "#f4f4f0"); dot(-1, -4, "#f4f4f0")  # beard
    for dx in (-1, 0, 1):
        dot(dx, -6, hat)  # brim
    dot(0, -7, hat); dot(1, -8, hat)  # tip, flopping back
    if step % 4 == 0:
        dot(0, -7, trim)
    # staff, lifted while casting, its tip glowing brighter
    lift = round(2 * cast)
    for k in range(7):
        dot(-2, -k - lift, "#6a4a2a")
    glow = 0.45 + 0.55 * cast
    dot(-2, -7 - lift, "#bfe8ff")
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        dot(-2 + dx, -7 - lift + dy, "#bfe8ff", glow * 0.8)


# ginger cat sprites, facing right: o outline, f fur, s stripe, w white, e eye, n nose
CAT_SIT = [
    "        o   o ",
    "       ofo ofo",
    "       offfffo",
    "       ofefefo",
    "  oo   offnffo",
    " ofo   owwwwo ",
    " ofo  osfwwfo ",
    " oo  osffwwfo ",
    "  oooosffwwfo ",
    "   offfffffffo",
    "   ooooooooooo",
]
CAT_WALK_A = [
    "             o   o ",
    "            ofo ofo",
    " oo         offfffo",
    "ofo         ofefefo",
    "ofo         offnffo",
    " ofooooooooooffwwo ",
    "  offsffsffsffwwwo ",
    "  offsffsffsffwwo  ",
    "   offfffffffffo   ",
    "   ofo ofo  ofo ofo",
    "  ofo  oo    ofo oo",
    "  oo          oo   ",
]
CAT_WALK_B = [
    "             o   o ",
    "            ofo ofo",
    " oo         offfffo",
    "ofo         ofefefo",
    "ofo         offnffo",
    " ofooooooooooffwwo ",
    "  offsffsffsffwwwo ",
    "  offsffsffsffwwo  ",
    "   offfffffffffo   ",
    "    ofoofo ofo ofo ",
    "     oo ofo oo ofo ",
    "         oo     oo ",
]
CAT_COLORS = {"o": "#2a1a10", "f": "#ff9a3c", "s": "#c8641e", "w": "#fff4e8", "e": "#7cf07c", "n": "#ff8aa0"}
CAT_W = len(CAT_WALK_A[0])


def cat(f, x, y, step, alpha=1.0):
    """The cat with its feet on row y and its left edge at x; step < 0 sits."""
    sprite = CAT_SIT if step < 0 else (CAT_WALK_A, CAT_WALK_B)[step % 2]
    top = y - len(sprite) + 1
    for dy, row in enumerate(sprite):
        for dx, c in enumerate(row):
            if c in CAT_COLORS:
                f.add(x + dx, top + dy, hex_(CAT_COLORS[c]), alpha)


def summon(f, x, y, p):
    """Sparkles spiral in toward (x, y) as p goes 0..1, then flash."""
    for k in range(10):
        ang = 2 * math.pi * (k / 10 + p * 1.5)
        r = 12 * (1 - p) + 2
        f.add(x + r * math.cos(ang), y - 5 + r * 0.6 * math.sin(ang), hex_("#ff6af0" if k % 2 else "#6af0ff"), 1.0)
    if p > 0.85:
        flash = (p - 0.85) / 0.15
        for dx in range(-9, 10):
            for dy in range(-12, 2):
                d = math.hypot(dx, (dy + 5) * 1.3)
                if d < 9:
                    f.add(x + dx, y + dy, hex_("#ffffff"), (1 - d / 9) * flash)


def birds(f, t):
    """Two birds weaving between the trunks, each crossing twice per loop."""
    for i, (y0, ph) in enumerate(((30, 0.0), (42, 0.35))):
        p = (2 * t / LOOP + ph) % 1
        x = -6 + (W + 12) * p
        y = y0 + 5 * math.sin(2 * math.pi * p * 2 + i)
        up = int(t * FPS / 3 + i) % 2
        c = hex_("#2a2420")
        f.put(x, y, c)
        f.put(x - 1, y - up, c); f.put(x + 1, y - up, c)
        f.put(x - 2, y - 1 + up, c); f.put(x + 2, y - 1 + up, c)


# the wizard's story, in seconds of the loop
WALK_IN, CAST, POOF, STAND, HOP, RIDE, GONE = 8.5, 10.5, 11.3, 11.9, 12.2, 12.8, 15.8
STOP_Y = 101
CAT_BACK = 7  # rows above the cat's feet where a rider stands
CAT_SADDLE = 8  # columns in from the cat's left edge


def frame(base, t):
    f = base.copy()
    beams(f, t)
    mist(f, t)
    motes(f, t)
    birds(f, t)

    step = int(t * 4)
    wy = STOP_Y
    if t < WALK_IN:  # walk in from below the frame
        wy = round(lerp(H + 9, STOP_Y, t / WALK_IN))
    cast = clamp((t - WALK_IN) / (CAST - WALK_IN)) if WALK_IN <= t < POOF else 0.0

    # the cat: sits where the sparkles met, stands, then carries the wizard up the trail
    cy = STOP_Y + 1
    if t >= RIDE:
        cy = round(lerp(STOP_Y + 1, GROUND + 3, clamp((t - RIDE) / (GONE - RIDE))))
    cx = trail(cy) + 3
    alpha = 1.0 - clamp((t - (GONE - 1.2)) / 1.2)
    if t >= POOF:
        cat_step = -1 if t < STAND else (0 if t < RIDE else step)
        cat(f, cx, cy, cat_step, alpha)

    if t < HOP:  # on foot
        wizard(f, trail(wy), wy, step if t < WALK_IN else -1, 1.0, cast)
    else:  # hop up in an arc and ride, bobbing with the cat's stride
        bob = (step % 2) if t >= RIDE else 0
        ride_x, ride_y = cx + CAT_SADDLE, cy - CAT_BACK - bob
        k = clamp((t - HOP) / (RIDE - HOP))
        x = lerp(trail(STOP_Y), ride_x, k)
        y = lerp(STOP_Y, ride_y, k) - 7 * math.sin(math.pi * k)
        wizard(f, round(x), round(y), -1, alpha, 0.3 if t >= RIDE else 0.0)

    if CAST - 1.0 <= t < POOF + 0.3:
        summon(f, trail(STOP_Y + 1) + 3 + CAT_W // 2, STOP_Y + 1, clamp((t - (CAST - 1.0)) / (POOF - (CAST - 1.0))))
    return f.px


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------------ halftone dots

LEVELS = 8
EXTRAS = ["#ff6af0", "#6af0ff", "#ff9a3c", "#c8641e", "#7cf07c", "#5a6cf0", "#7a4cf0", "#ffd84a", "#f4f4f0", "#e8c8a0", "#bfe8ff", "#2a2420", "#6a4a2a"]


def dot_atlas():
    """Anti-aliased discs, small to nearly cell-filling."""
    s = 4
    g = (np.arange(CELL * s) + 0.5) / s - CELL / 2
    d = np.hypot(*np.meshgrid(g, g))
    out = []
    for k in range(LEVELS):
        r = CELL / 2 * (0.42 + 0.6 * k / (LEVELS - 1))
        disc = (d < r).astype(float)
        out.append(disc.reshape(CELL, s, CELL, s).mean((1, 3)))
    return np.stack(out)


DOTS = dot_atlas()


def to_dots(px):
    lum = px @ np.array([0.3, 0.59, 0.11])
    k = np.clip((lum ** 0.8) * LEVELS, 0, LEVELS - 1).astype(int)
    disc = DOTS[k][..., None]  # H, W, CELL, CELL, 1
    out = BG + disc * (px[:, :, None, None, :] - BG)
    return out.transpose(0, 2, 1, 3, 4).reshape(H * CELL, W * CELL, 3)


def main():
    base = paint_base()
    frames = []
    for i in range(FRAMES):
        img = to_dots(frame(base, i / FPS))
        frames.append(Image.fromarray((clamp(img) * 255).astype(np.uint8)))
    # like fitPalette's extras: reserve room for the small sprite colours so quantizing keeps them
    swatch = Image.new("RGB", (len(EXTRAS) * 40, 40))
    for i, c in enumerate(EXTRAS):
        swatch.paste(tuple(int(v * 255) for v in hex_(c)), (i * 40, 0, i * 40 + 40, 40))
    sample = Image.new("RGB", (frames[0].width, frames[0].height + 40))
    sample.paste(frames[0], (0, 0))
    for k in range(0, frames[0].width, swatch.width):
        sample.paste(swatch, (k, frames[0].height))
    palette = sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    paletted = [fr.quantize(palette=palette, dither=Image.Dither.NONE) for fr in frames]
    out = Path(__file__).resolve().parent.parent / "assets" / "scene.gif"
    out.parent.mkdir(exist_ok=True)
    paletted[0].save(out, save_all=True, append_images=paletted[1:], duration=round(1000 / FPS), loop=0)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
