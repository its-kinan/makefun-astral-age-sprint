#!/usr/bin/env python3
"""Astral Age Sprint — render the pilot video with PIL + ffmpeg.

Everything is drawn from scratch with PIL (seeded, deterministic): nebula
skies, chrome crystals, glowing sigils, and the hooded traveller. Frames are
piped as raw video to ffmpeg, which encodes H.264 and synthesizes the score
(sine-pad, no samples, no fetched audio).

Modes:
  stills  -- render the 8 mid-shot frames of one concept as PNGs + a sheet
  video   -- render the full video to video.mp4
"""
import argparse
import math
import os
import random
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 540, 960          # render resolution; ffmpeg upscales to 1080x1920
FPS = 24
SECONDS = 60
N_SHOTS = 8
SHOT_LEN = SECONDS / N_SHOTS
SEED = 20261207

PALETTES = {
    "A": dict(  # Violet Ember
        name="Violet Ember",
        sky_top=(16, 6, 46), sky_mid=(58, 18, 96), sky_bot=(26, 8, 52),
        neb1=(123, 47, 190), neb2=(255, 79, 216), neb3=(255, 140, 90),
        star=(255, 244, 224), glow=(255, 79, 216), gold=(255, 196, 107),
        cloak=(58, 26, 110), cloak_dark=(30, 12, 62), trim=(255, 196, 107),
        chrome1=(226, 214, 255), chrome2=(150, 120, 220), chrome3=(70, 44, 130),
        ground=(10, 4, 28), portal_l=(168, 85, 247), portal_r=(255, 196, 107),
        dawn=(255, 150, 80),
    ),
    "B": dict(  # Teal Aurora
        name="Teal Aurora",
        sky_top=(3, 22, 34), sky_mid=(8, 64, 84), sky_bot=(4, 26, 40),
        neb1=(14, 125, 140), neb2=(77, 243, 255), neb3=(125, 255, 176),
        star=(235, 255, 250), glow=(77, 243, 255), gold=(255, 214, 120),
        cloak=(11, 61, 74), cloak_dark=(5, 32, 40), trim=(77, 243, 255),
        chrome1=(214, 240, 244), chrome2=(120, 190, 205), chrome3=(40, 90, 110),
        ground=(3, 16, 24), portal_l=(77, 243, 255), portal_r=(255, 214, 120),
        dawn=(255, 190, 110),
    ),
    "C": dict(  # Crimson Solstice
        name="Crimson Solstice",
        sky_top=(28, 7, 22), sky_mid=(96, 16, 52), sky_bot=(40, 8, 26),
        neb1=(179, 18, 63), neb2=(255, 122, 47), neb3=(255, 179, 71),
        star=(255, 238, 220), glow=(255, 122, 47), gold=(255, 179, 71),
        cloak=(110, 15, 42), cloak_dark=(58, 8, 24), trim=(255, 179, 71),
        chrome1=(255, 214, 222), chrome2=(220, 120, 140), chrome3=(130, 44, 70),
        ground=(24, 5, 16), portal_l=(255, 90, 90), portal_r=(255, 179, 71),
        dawn=(255, 122, 60),
    ),
}


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgrad(w, h, top, mid, bot):
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        c = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, bot, (t - 0.5) * 2)
        d.line([(0, y), (w, y)], fill=c)
    return img


def nebula_layer(rng, pal, w, h, n=46, alpha=110):
    """Soft airbrushed nebula clouds on a small canvas, blurred up."""
    sw, sh = w // 4, h // 4
    lay = Image.new("RGB", (sw, sh), (0, 0, 0))
    d = ImageDraw.Draw(lay)
    cols = [pal["neb1"], pal["neb2"], pal["neb3"]]
    for _ in range(n):
        cx = rng.uniform(0, sw)
        cy = rng.uniform(0, sh * 0.85)
        rx = rng.uniform(sw * 0.08, sw * 0.30)
        ry = rng.uniform(sh * 0.03, sh * 0.10)
        c = cols[rng.randrange(len(cols))]
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=c)
    lay = lay.filter(ImageFilter.GaussianBlur(14))
    lay = lay.resize((w, h), Image.LANCZOS)
    return lay


def add_glow(base, draw_fn, blur=12):
    """Draw draw_fn onto a layer, blur it, screen it onto base; return layer."""
    lay = Image.new("RGB", base.size, (0, 0, 0))
    d = ImageDraw.Draw(lay)
    draw_fn(d)
    soft = lay.filter(ImageFilter.GaussianBlur(blur))
    out = ImageChops.screen(base, soft)
    sharp = ImageChops.screen(out, lay)
    return sharp


def star_field(rng, w, h, n=260, ymax=0.92):
    stars = []
    for _ in range(n):
        x = rng.uniform(0, w)
        y = rng.uniform(0, h * ymax)
        r = rng.choice([0.6, 0.8, 1.0, 1.3, 1.8, 2.4])
        b = rng.uniform(0.35, 1.0)
        ph = rng.uniform(0, 6.28)
        sp = rng.uniform(0.4, 1.6)
        stars.append((x, y, r, b, ph, sp))
    return stars


def draw_stars(img, stars, t, pal, sparkle=True):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for (x, y, r, b, ph, sp) in stars:
        a = b * (0.55 + 0.45 * math.sin(t * sp + ph)) if sparkle else b
        a = max(0.08, min(1.0, a))
        v = int(255 * a)
        col = pal["star"] + (v,)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if r >= 1.8:
            d.line([x - r * 3, y, x + r * 3, y], fill=col, width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=col, width=1)
    return Image.alpha_composite(img.convert("RGBA"), ov)


def draw_sigil(d, cx, cy, r, color, rot=0.0, width=3):
    """Concentric rings, spokes and tick runes."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=width)
    d.ellipse([cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72],
              outline=color, width=2)
    for k in range(8):
        a = rot + k * math.pi / 4
        x1 = cx + math.cos(a) * r * 0.72
        y1 = cy + math.sin(a) * r * 0.72
        x2 = cx + math.cos(a) * r
        y2 = cy + math.sin(a) * r
        d.line([x1, y1, x2, y2], fill=color, width=2)
    for k in range(16):
        a = rot * 0.5 + k * math.pi / 8
        x1 = cx + math.cos(a) * r * 0.86
        y1 = cy + math.sin(a) * r * 0.86
        x2 = cx + math.cos(a) * r * 0.98
        y2 = cy + math.sin(a) * r * 0.98
        d.line([x1, y1, x2, y2], fill=color, width=2)
    d.ellipse([cx - r * 0.18, cy - r * 0.18, cx + r * 0.18, cy + r * 0.18],
              outline=color, width=2)
    # small orbiting dots
    for k in range(3):
        a = rot * 2 + k * 2.094
        x = cx + math.cos(a) * r * 1.12
        y = cy + math.sin(a) * r * 1.12
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=color)


def draw_crystal(d, x, y_base, wdt, hgt, pal):
    """Faceted chrome crystal pillar, base at y_base."""
    top = (x, y_base - hgt)
    bl = (x - wdt / 2, y_base)
    br = (x + wdt / 2, y_base)
    mid = (x + wdt * 0.18, y_base - hgt * 0.55)
    # left facet (bright), right facet (mid), tip facet (dark)
    d.polygon([top, mid, (x, y_base), bl], fill=pal["chrome1"])
    d.polygon([top, br, (x, y_base), mid], fill=pal["chrome2"])
    d.polygon([top, mid, (x, y_base)], fill=pal["chrome3"])
    d.line([top, bl], fill=(255, 255, 255), width=2)
    d.line([top, br], fill=(255, 255, 255), width=2)
    d.line([bl, br], fill=pal["chrome3"], width=2)


def draw_portal(d, cx, cy, rx, ry, color, t):
    # filled translucent interior first, then rings and swirl
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
              fill=color + (46,) if len(color) == 3 else color)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=color, width=5)
    d.ellipse([cx - rx * 0.82, cy - ry * 0.82, cx + rx * 0.82, cy + ry * 0.82],
              outline=color, width=2)
    # inner swirl arcs — thick and bright so they read at sheet size
    for k in range(3):
        a0 = t * 0.6 + k * 2.094
        a1 = a0 + 2.4
        d.arc([cx - rx * 0.6, cy - ry * 0.6, cx + rx * 0.6, cy + ry * 0.6],
              math.degrees(a0), math.degrees(a1), fill=(255, 255, 255), width=5)
        d.arc([cx - rx * 0.38, cy - ry * 0.38, cx + rx * 0.38, cy + ry * 0.38],
              math.degrees(a0 + 1.0), math.degrees(a0 + 2.6), fill=color, width=4)


def draw_traveller(d, x, y_feet, s, pal, pose="stand", t=0.0):
    """Hooded traveller. Origin at feet, s = figure height in px.
    Poses: stand, staff_up, arms_raised, walk."""
    cloak, dark, trim = pal["cloak"], pal["cloak_dark"], pal["trim"]
    top_y = y_feet - s
    sh_w = s * 0.17   # half shoulder width
    hem_w = s * 0.30  # half hem width
    # cloak body: shoulders -> flared hem with a soft S-curve
    pts = [
        (x - sh_w, top_y + s * 0.10),
        (x - sh_w * 0.92, top_y + s * 0.35),
        (x - hem_w * 0.82, top_y + s * 0.72),
        (x - hem_w, y_feet),
        (x + hem_w, y_feet),
        (x + hem_w * 0.82, top_y + s * 0.72),
        (x + sh_w * 0.92, top_y + s * 0.35),
        (x + sh_w, top_y + s * 0.10),
    ]
    d.polygon(pts, fill=cloak)
    # shading: dark half on the left
    d.polygon([(x - sh_w, top_y + s * 0.10), (x - sh_w * 0.92, top_y + s * 0.35),
               (x - hem_w * 0.82, top_y + s * 0.72), (x - hem_w, y_feet),
               (x - hem_w * 0.55, y_feet), (x - sh_w * 0.45, top_y + s * 0.35),
               (x - sh_w * 0.5, top_y + s * 0.10)], fill=dark)
    # rim light on the right edge
    d.line([(x + sh_w, top_y + s * 0.10), (x + sh_w * 0.92, top_y + s * 0.35),
            (x + hem_w * 0.82, top_y + s * 0.72), (x + hem_w, y_feet)],
           fill=trim, width=3)
    # hem trim + centre seam
    d.line([(x - hem_w, y_feet - 4), (x + hem_w, y_feet - 4)], fill=trim, width=3)
    d.line([(x, top_y + s * 0.30), (x, y_feet - 6)], fill=trim, width=2)
    # hood
    hx, hy, hr = x, top_y + s * 0.10, s * 0.115
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=cloak)
    d.polygon([(hx - hr * 0.7, hy - hr * 0.4), (hx, hy - hr * 1.75),
               (hx + hr * 0.7, hy - hr * 0.4)], fill=cloak)
    # face shadow + star-glint eyes
    d.ellipse([hx - hr * 0.62, hy - hr * 0.35, hx + hr * 0.62, hy + hr * 0.75],
              fill=(6, 3, 14))
    ey = hy + hr * 0.22
    for ex in (hx - hr * 0.26, hx + hr * 0.26):
        d.ellipse([ex - 2.5, ey - 2.5, ex + 2.5, ey + 2.5], fill=pal["star"])
    # staff (right side) with glowing orb + sigil ring
    sx = x + s * 0.30
    staff_top = top_y - s * 0.28 if pose == "staff_up" else top_y - s * 0.16
    d.line([(sx, y_feet - 6), (sx, staff_top)], fill=(40, 26, 18), width=5)
    d.line([(sx, y_feet - 6), (sx, staff_top)], fill=pal["gold"], width=1)
    orb_r = s * 0.055
    oy = staff_top - orb_r
    d.ellipse([sx - orb_r, oy - orb_r, sx + orb_r, oy + orb_r], fill=pal["gold"])
    d.ellipse([sx - orb_r * 0.5, oy - orb_r * 0.5, sx + orb_r * 0.5, oy + orb_r * 0.5],
              fill=(255, 255, 240))
    # arms
    if pose == "arms_raised":
        for sgn in (-1, 1):
            d.line([(x + sgn * sh_w * 0.7, top_y + s * 0.22),
                    (x + sgn * s * 0.34, top_y - s * 0.18)],
                   fill=cloak, width=9)
            d.line([(x + sgn * sh_w * 0.7, top_y + s * 0.22),
                    (x + sgn * s * 0.34, top_y - s * 0.18)],
                   fill=trim, width=2)
    else:
        # one arm reaching to the staff
        d.line([(x + sh_w * 0.8, top_y + s * 0.30), (sx, top_y + s * 0.42)],
               fill=cloak, width=8)


def ground_ridge(d, rng, w, y_base, pal, amp=46):
    pts = [(0, H)]
    x = 0
    while x < w:
        pts.append((x, y_base - rng.uniform(0, amp)))
        x += rng.uniform(50, 130)
    pts += [(w, H)]
    d.polygon(pts, fill=pal["ground"])


# ---------------------------------------------------------------- shots
def build_shot(shot, pal):
    """Return (static_bg_image, stars, meta) for a shot index 0..7."""
    rng = random.Random(SEED + shot * 101)
    bg = vgrad(W, H, pal["sky_top"], pal["sky_mid"], pal["sky_bot"])
    neb = nebula_layer(rng, pal, W, H)
    bg = ImageChops.screen(bg, neb)
    d = ImageDraw.Draw(bg)
    meta = {}
    if shot == 0:
        # traveller under a huge nebula sky; ridge below
        ground_ridge(d, rng, W, H * 0.86, pal)
        meta["trav"] = (W * 0.50, H * 0.86, 330, "stand")
    elif shot == 1:
        # sigil ignites behind the staff — close, dark, glowing
        bg = add_glow(bg, lambda dd: draw_sigil(dd, W * 0.62, H * 0.38, 190,
                                                 pal["glow"], rot=0.3), blur=18)
        d = ImageDraw.Draw(bg)
        ground_ridge(d, rng, W, H * 0.92, pal)
        meta["sigil"] = (W * 0.62, H * 0.38, 190)
        meta["trav"] = (W * 0.30, H * 0.92, 300, "staff_up")
    elif shot == 2:
        # chrome crystal gate
        d = ImageDraw.Draw(bg)
        for (cx, cw, ch) in [(W * 0.16, 92, 560), (W * 0.84, 92, 560),
                             (W * 0.30, 60, 380), (W * 0.70, 60, 380)]:
            draw_crystal(d, cx, H * 0.88, cw, ch, pal)
        # lintel beam of light between the tall pillars (thin, glowing)
        d.polygon([(W * 0.16, H * 0.88 - 560), (W * 0.84, H * 0.88 - 560),
                   (W * 0.84, H * 0.88 - 538), (W * 0.16, H * 0.88 - 538)],
                  fill=pal["chrome2"])
        d.line([(W * 0.16, H * 0.88 - 560), (W * 0.84, H * 0.88 - 560)],
               fill=(255, 255, 255), width=3)
        ground_ridge(d, rng, W, H * 0.88, pal)
        meta["trav"] = (W * 0.50, H * 0.88, 240, "walk")
    elif shot == 3:
        # nebula crossing — floating rock islands (tapered, lit tops)
        for (cx, cy, rw, rh) in [(W * 0.22, H * 0.55, 150, 34),
                                 (W * 0.72, H * 0.42, 170, 38),
                                 (W * 0.50, H * 0.78, 260, 44)]:
            # tapered rock: flat lit top, pointed underside
            d.polygon([(cx - rw, cy), (cx + rw, cy),
                       (cx + rw * 0.45, cy + rh * 2.2),
                       (cx - rw * 0.30, cy + rh * 2.4)],
                      fill=pal["ground"])
            d.ellipse([cx - rw, cy - rh, cx + rw, cy + rh * 0.55],
                      fill=lerp(pal["ground"], pal["neb1"], 0.45))
            d.arc([cx - rw, cy - rh, cx + rw, cy + rh * 0.55], 180, 360,
                  fill=pal["neb2"], width=3)
        meta["trav"] = (W * 0.50, H * 0.78, 250, "stand")
    elif shot == 4:
        # sigil constellation: stars in the shape of the traveller (hooded
        # figure star-map) — hood arc, cloak triangle, staff line
        cx0, cy0, sc = W * 0.50, H * 0.30, 150
        hood = []
        for k in range(9):
            a = math.pi * (1.05 + 0.9 * k / 8)
            hood.append((cx0 + math.cos(a) * sc * 0.55,
                         cy0 + math.sin(a) * sc * 0.55 - sc * 0.10))
        cloak = [(cx0 - sc * 0.62, cy0 + sc * 1.05),
                 (cx0 - sc * 0.30, cy0 + sc * 0.28),
                 (cx0, cy0 + sc * 0.22),
                 (cx0 + sc * 0.30, cy0 + sc * 0.28),
                 (cx0 + sc * 0.62, cy0 + sc * 1.05)]
        staff = [(cx0 + sc * 0.78, cy0 - sc * 0.15),
                 (cx0 + sc * 0.78, cy0 + sc * 1.05)]
        meta["constellation"] = [hood, cloak, staff]
        ground_ridge(d, rng, W, H * 0.88, pal)
        meta["trav"] = (W * 0.50, H * 0.88, 260, "staff_up")
    elif shot == 5:
        # the choice: two portals
        for (cx, col) in [(W * 0.22, pal["portal_l"]), (W * 0.78, pal["portal_r"])]:
            bg = add_glow(bg, lambda dd, cx=cx, col=col:
                          draw_portal(dd, cx, H * 0.42, 105, 150, col, 0.0),
                          blur=16)
        d = ImageDraw.Draw(bg)
        ground_ridge(d, rng, W, H * 0.88, pal)
        meta["portals"] = [(W * 0.22, pal["portal_l"]), (W * 0.78, pal["portal_r"])]
        meta["trav"] = (W * 0.50, H * 0.88, 280, "stand")
    elif shot == 6:
        # light burst — bright core behind the traveller
        bg = add_glow(bg, lambda dd: dd.ellipse(
            [W * 0.5 - 150, H * 0.42 - 150, W * 0.5 + 150, H * 0.42 + 150],
            fill=pal["gold"]), blur=40)
        d = ImageDraw.Draw(bg)
        ground_ridge(d, rng, W, H * 0.90, pal)
        meta["burst"] = (W * 0.5, H * 0.42)
        meta["trav"] = (W * 0.50, H * 0.90, 330, "arms_raised")
    elif shot == 7:
        # dawn home — warm gradient horizon band (soft edge), sun rising
        band = Image.new("RGB", (W, int(H * 0.26)), (0, 0, 0))
        bd = ImageDraw.Draw(band)
        for yy in range(band.height):
            tt = yy / max(1, band.height - 1)
            bd.line([(0, yy), (W, yy)],
                    fill=lerp(pal["dawn"], (255, 220, 150), tt))
        band = band.filter(ImageFilter.GaussianBlur(6))
        bg.paste(band, (0, int(H * 0.60)))
        d = ImageDraw.Draw(bg)
        # sun disc
        bg = add_glow(bg, lambda dd: dd.ellipse(
            [W * 0.5 - 70, H * 0.60 - 70, W * 0.5 + 70, H * 0.60 + 70],
            fill=(255, 236, 190)), blur=24)
        d = ImageDraw.Draw(bg)
        # distant hills in front of the band
        d.polygon([(0, H * 0.86), (W * 0.25, H * 0.76), (W * 0.55, H * 0.83),
                   (W * 0.8, H * 0.75), (W, H * 0.84), (W, H), (0, H)],
                  fill=lerp(pal["ground"], pal["dawn"], 0.25))
        ground_ridge(d, rng, W, H * 0.86, pal)
        meta["trav"] = (W * 0.50, H * 0.86, 300, "stand")
    stars = star_field(rng, W, H)
    return bg.convert("RGBA"), stars, meta


def render_frame(shot, t_global, t_shot, pal, cache):
    """One frame. cache holds per-shot (bg, stars, meta)."""
    if shot not in cache:
        cache[shot] = build_shot(shot, pal)
    bg, stars, meta = cache[shot]
    # slow vertical drift (camera breathe)
    dy = int(5 * math.sin(t_global * 0.35 + shot))
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    frame.paste(bg, (0, dy))
    frame = draw_stars(frame, stars, t_global, pal)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # animated overlays per shot
    if shot == 1 and "sigil" in meta:
        cx, cy, r = meta["sigil"]
        pulse = 0.75 + 0.25 * math.sin(t_shot * 2.2)
        glow_c = tuple(int(c * pulse) for c in pal["glow"]) + (255,)
        draw_sigil(d, cx, cy, r * (0.92 + 0.08 * pulse), glow_c,
                   rot=0.3 + t_shot * 0.12)
    if shot == 4 and "constellation" in meta:
        for path in meta["constellation"]:
            for i in range(len(path) - 1):
                d.line([path[i], path[i + 1]], fill=pal["glow"] + (200,), width=2)
            for (x, y) in path:
                r = 5 + 2 * math.sin(t_global * 1.5 + x)
                d.ellipse([x - r, y - r, x + r, y + r], fill=pal["gold"] + (255,))
        # bright star at the staff tip
        sx, sy = meta["constellation"][2][0]
        d.ellipse([sx - 8, sy - 8, sx + 8, sy + 8], fill=(255, 255, 240, 255))
    if shot == 5 and "portals" in meta:
        for (cx, col) in meta["portals"]:
            draw_portal(d, cx, H * 0.42, 105, 150, col, t_shot)
    if shot == 6 and "burst" in meta:
        bx, by = meta["burst"]
        for k in range(12):
            a = k * math.pi / 6 + t_shot * 0.15
            x2 = bx + math.cos(a) * 420
            y2 = by + math.sin(a) * 420
            d.line([(bx, by), (x2, y2)], fill=pal["gold"] + (120,), width=4)
        br = 60 + 26 * math.sin(t_shot * 2.0)
        d.ellipse([bx - br, by - br, bx + br, by + br], fill=(255, 250, 230, 235))
    if shot == 7:
        # sun climbs a little over the shot
        sy = H * 0.60 - t_shot * 4
        d.ellipse([W * 0.5 - 62, sy - 62, W * 0.5 + 62, sy + 62],
                  fill=(255, 240, 200, 255))
    # traveller (always on top, consistent design)
    if "trav" in meta:
        tx, ty, ts, pose = meta["trav"]
        bob = 0 if pose in ("arms_raised",) else int(2 * math.sin(t_shot * 1.8))
        draw_traveller(d, tx, ty + bob, ts, pal, pose=pose, t=t_shot)
    frame = Image.alpha_composite(frame, ov)
    return frame.convert("RGB")


def mid_frame_times():
    return [(i + 0.5) * SECONDS / N_SHOTS for i in range(N_SHOTS)]


def do_stills(concept, outdir):
    pal = PALETTES[concept]
    cache = {}
    os.makedirs(outdir, exist_ok=True)
    paths = []
    for i, t in enumerate(mid_frame_times()):
        shot = int(t // SHOT_LEN)
        img = render_frame(shot, t, t - shot * SHOT_LEN, pal, cache)
        p = os.path.join(outdir, "still-%d.png" % i)
        img.save(p)
        paths.append(p)
    # contact sheet 4x2 at the same tile size as the real keyframes
    sheet = Image.new("RGB", (1004, 886), (0, 0, 0))
    for i, p in enumerate(paths):
        im = Image.open(p).resize((248, 441), Image.LANCZOS)
        sheet.paste(im, (4 + (i % 4) * 252, 4 + (i // 4) * 445))
    sp = os.path.join(outdir, "sheet-%s.jpg" % concept)
    sheet.save(sp, quality=90)
    return sp


def do_video(concept, outpath):
    pal = PALETTES[concept]
    cache = {}
    total = int(SECONDS * FPS)
    audio = (
        "sine=frequency=110:duration=60,volume=0.20[a0];"
        "sine=frequency=164.81:duration=60,volume=0.14[a1];"
        "sine=frequency=220:duration=60,volume=0.16[a2];"
        "sine=frequency=277.18:duration=60,volume=0.10[a3];"
        "sine=frequency=329.63:duration=60,volume=0.08[a4];"
        "anoisesrc=color=pink:duration=60:seed=12345,volume=0.015,lowpass=f=800[a5];"
        "[a0][a1][a2][a3][a4][a5]amix=inputs=6:normalize=0,"
        "tremolo=f=0.1:d=0.35,afade=t=in:st=0:d=3,afade=t=out:st=57:d=3,"
        "aformat=sample_rates=44100:channel_layouts=stereo[aout];"
        "[0:v]scale=1080:1920:flags=lanczos[vout]"
    )
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
        "-r", str(FPS), "-i", "-",
        "-filter_complex", audio,
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "26",
        "-threads", "1", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        "-metadata", "creation_time=", "-metadata", "title=",
        "-movflags", "+faststart",
        outpath,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for n in range(total):
            t = n / FPS
            shot = min(N_SHOTS - 1, int(t // SHOT_LEN))
            img = render_frame(shot, t, t - shot * SHOT_LEN, pal, cache)
            proc.stdin.write(img.tobytes())
            if n % 240 == 0:
                print("frame %d/%d" % (n, total), flush=True)
    finally:
        proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        sys.exit("ffmpeg failed rc=%d" % rc)
    print("wrote", outpath)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--concept", choices=list(PALETTES), required=True)
    ap.add_argument("--mode", choices=["stills", "video"], required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.mode == "stills":
        print(do_stills(args.concept, args.out))
    else:
        do_video(args.concept, args.out)


if __name__ == "__main__":
    main()
