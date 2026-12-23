#!/usr/bin/env python3
"""Draw the ZunoOS night wallpapers (dark-mode companions of the wave pictures).

    python3 make_night.py OUT_DIR [WIDTH HEIGHT]

Writes night-1.jpg, night-2.jpg, night-3.jpg and a 160x90 -thumb.jpg for each.
Original artwork made by this script; nothing is copied from elsewhere, so it
is under the same terms as the rest of ZunoOS (see NOTICE.md).
"""
import sys
import numpy as np
from PIL import Image


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def draw(w, h, sky_top, sky_low, glow, glow2, glow_at, dunes, stars, seed, glow_k=0.55, glow2_k=0.45):
    rng = np.random.default_rng(seed)
    s = h / 1440.0                     # sizes are given for 2560x1440
    y = np.arange(h, dtype=np.float32)[:, None] / h
    x = np.arange(w, dtype=np.float32)[None, :] / w
    aspect = w / h

    # Sky: dark at the top, a little lighter towards the horizon.
    img = hexc(sky_top) * (1 - y[..., None] ** 1.4) + hexc(sky_low) * (y[..., None] ** 1.4)
    img = np.broadcast_to(img, (h, w, 3)).copy()

    # Horizon glow: a wide soft ellipse with a warmer core.
    gx, gy = glow_at
    d = np.sqrt(((x - gx) * aspect / 1.9) ** 2 + ((y - gy) / 0.42) ** 2)
    img += hexc(glow) * (np.exp(-(d / 0.55) ** 2) * glow_k)[..., None]
    d2 = np.sqrt(((x - gx) * aspect / 1.2) ** 2 + ((y - gy) / 0.20) ** 2)
    img += hexc(glow2) * (np.exp(-(d2 / 0.45) ** 2) * glow2_k)[..., None]

    # A few faint stars in the upper sky.
    if stars:
        n = int(stars * w * h / (2560 * 1440))
        sx = rng.integers(0, w, n)
        sy = (rng.random(n) ** 1.8 * h * 0.55).astype(int)
        b = rng.random(n) ** 3 * 0.55 + 0.08
        for px, py, bb in zip(sx, sy, b):
            r = 1 if bb < 0.4 else 2
            y0, y1, x0, x1 = max(py - r, 0), min(py + r + 1, h), max(px - r, 0), min(px + r + 1, w)
            yy, xx = np.mgrid[y0:y1, x0:x1]
            f = np.exp(-((yy - py) ** 2 + (xx - px) ** 2) / (0.6 * r * r)) * bb
            img[y0:y1, x0:x1] += f[..., None] * np.array([0.85, 0.88, 1.0], np.float32)

    # Dunes, back to front: a silky body with light along the crest.
    for base, tilt, waves, body_top, body_low, rim, rim_w, rim_k in dunes:
        crest = base + tilt * (x[0] - 0.5)
        for amp, freq, phase in waves:
            crest += amp * np.sin(2 * np.pi * (freq * x[0] + phase))
        crest_px = crest * h
        dist = (y * h - crest_px[None, :])            # pixels below the crest
        cover = smooth(-1.2, 1.2, dist)                 # anti-aliased edge
        depth = 1 - np.exp(-np.clip(dist, 0, None) / (0.22 * h))
        body = hexc(body_top) * (1 - depth[..., None]) + hexc(body_low) * depth[..., None]
        # The crest catches the glow: brighter where the dune faces it.
        slope = np.gradient(crest_px)[None, :] * np.tanh((gx - x) * aspect * 3)
        face = np.clip(0.55 + slope * 0.35 / s, 0.2, 1.4)
        near = np.exp(-((x - gx) * aspect / 1.6) ** 2)
        line = np.exp(-np.clip(dist, 0, None) / (rim_w * s)) * rim_k * face * (0.35 + 0.65 * near)
        body = body + hexc(rim) * line[..., None]
        # Soft sheen a little below the crest.
        sheen = np.exp(-((dist - 90 * s) / (110 * s)) ** 2) * 0.16 * (0.4 + 0.6 * near)
        body = body + hexc(rim) * sheen[..., None]
        img = img * (1 - cover[..., None]) + body * cover[..., None]

    # Vignette and dithering against banding.
    v = np.sqrt(((x - 0.5) * 1.1) ** 2 + ((y - 0.45) * 1.25) ** 2)
    img *= (1 - 0.35 * smooth(0.35, 0.95, v))[..., None]
    img = np.clip(img, 0, 1) * 255 + rng.uniform(-0.6, 0.6, (h, w, 1))
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


PICTURES = {
    # Midnight: indigo night, violet and magenta glow (the dark twin of the first wave picture).
    "night-1": dict(sky_top="#07081a", sky_low="#1d1656", glow="#6a3dff", glow2="#ff4f9a", glow_at=(0.68, 0.55), stars=220, seed=1, glow2_k=0.36,
                    dunes=[(0.55, -0.10, [(0.060, 0.55, 0.05), (0.018, 1.6, 0.4)], "#3b2790", "#140d3a", "#ff8ad0", 9, 0.95),
                           (0.66, 0.12, [(0.075, 0.45, 0.55), (0.020, 1.3, 0.2)], "#2e2388", "#0e0a30", "#c39bff", 11, 0.85),
                           (0.80, -0.14, [(0.070, 0.40, 0.30), (0.015, 1.9, 0.7)], "#22207a", "#080824", "#8c9cff", 13, 0.75),
                           (0.93, 0.08, [(0.050, 0.55, 0.80), (0.012, 1.7, 0.1)], "#171a60", "#04051a", "#6688ff", 15, 0.60)]),
    # Aurora: deep blue night with a teal and violet glow.
    "night-2": dict(sky_top="#030915", sky_low="#0b2442", glow="#1aa6c4", glow2="#6d5cff", glow_at=(0.30, 0.54), stars=340, seed=2,
                    glow_k=0.42, glow2_k=0.30,
                    dunes=[(0.58, 0.12, [(0.060, 0.50, 0.25), (0.016, 1.5, 0.6)], "#14406a", "#061630", "#70f2e4", 9, 0.90),
                           (0.70, -0.12, [(0.075, 0.42, 0.70), (0.018, 1.4, 0.3)], "#123562", "#04102a", "#9ab2ff", 11, 0.80),
                           (0.82, 0.14, [(0.065, 0.45, 0.15), (0.014, 1.6, 0.9)], "#0d2a54", "#030b1e", "#58ccff", 13, 0.70),
                           (0.94, -0.06, [(0.045, 0.60, 0.45), (0.010, 2.0, 0.2)], "#091d42", "#020714", "#4a86ff", 15, 0.55)]),
    # Dusk: dark plum with an ember glow, the warm one.
    "night-3": dict(sky_top="#0d0612", sky_low="#2c0f30", glow="#c2306b", glow2="#ff8a3d", glow_at=(0.52, 0.60), stars=100, seed=3,
                    glow_k=0.50, glow2_k=0.38,
                    dunes=[(0.60, -0.12, [(0.055, 0.55, 0.40), (0.016, 1.7, 0.1)], "#5a1b4e", "#1c0819", "#ffad66", 9, 0.95),
                           (0.71, 0.12, [(0.070, 0.45, 0.05), (0.018, 1.3, 0.5)], "#4a1650", "#150616", "#ff7a9c", 11, 0.85),
                           (0.83, -0.10, [(0.065, 0.40, 0.65), (0.012, 1.9, 0.3)], "#341543", "#0d0512", "#d07aff", 13, 0.70),
                           (0.95, 0.06, [(0.045, 0.55, 0.25), (0.012, 1.6, 0.8)], "#221034", "#06030b", "#a066ff", 15, 0.55)]),
}

if __name__ == "__main__":
    out = sys.argv[1]
    w, h = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (2560, 1440)
    for name, p in PICTURES.items():
        im = draw(w, h, **p)
        im.save(f"{out}/{name}.jpg", quality=90, subsampling=0)
        im.resize((160, 90), Image.LANCZOS).save(f"{out}/{name}-thumb.jpg", quality=80)
        print(name)
