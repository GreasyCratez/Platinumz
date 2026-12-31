#!/usr/bin/env python3
"""Platinumz skin: a matte warm-platinum workstation panel drawn from code, with a faded peach-and-periwinkle touch display
(bitmap lettering, LCD grid, noise, uneven backlight), black ribbed knobs with printed scales and charcoal keys with a red lamp.

    python tools/make_skin.py build/params.json skins [--preview docs/skin-preview]

Writes skins/ (TUI.json, Q-Links.json, PNGs). Needs Pillow + numpy. No maker's names: our own wordmark and the
Greasy.wtf mark (tools/gc_mark.py).

Pages: PLATINUMZ | PROGRAM (osc 1, osc 2, LFO) | FILTER/ENV (osc 1, osc 2) | COMBI (parts, ranges, routing) |
ARP | FX (inserts, master). Every control column is one Q-Link bank, most played first, top to bottom.
"""
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SDK = os.path.abspath(os.environ.get("MPC_SDK") or os.path.join(PROJ, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SDK, "tools"))

import gc_mark  # noqa: E402
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, label_data,  # noqa: E402
                    knob_filmstrip_data, button_data, knob_overlay_data, menu_overlay_data, overlay_component)
from knob_indent_line import indent_line_strip  # noqa: E402
from ms_list import MS  # noqa: E402

W, H = 1280, 628
COLX = [34, 342, 650, 958]
ROWY = [128, 252, 376, 500]
CW, CH = 288, 118

PLAT_TOP, PLAT_BOT = (209, 208, 203), (178, 177, 173)          # warm, matte: sampled from a photo of the real thing
INK = (24, 24, 26)
BLUE_INK = (44, 58, 140)
LCD_BG_HI, LCD_BG_LO = (253, 226, 184), (246, 200, 140)        # the washed-out peach of an old colour STN display
LCD_BAR, LCD_BAR2 = (118, 126, 214), (96, 106, 208)              # title bar, selected line
LCD_INK, LCD_PALE = (62, 66, 178), (255, 243, 222)
BG = (34, 34, 36)
KNOB, FR = 72, 101
DIAL = 100                                                                   # the big data dial (front page PROGRAM)
CATS = ["KEYS", "CLAV/PLUCK", "BELL/MALLET", "STRINGS", "BRASS/WIND", "SYNTH LEAD", "BASS", "SYNTH PAD", "CHOIR/VOX",
        "GUITAR", "HITS/FX", "DRUMS"]


def font(size, weight=600):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", "Montserrat-VF.ttf"), size)
    f.set_variation_by_axes([weight])
    return f


def fit(text, size, width, weight=600):
    """The font at `size`, or a little smaller when the text is wider than `width`."""
    while size > 15 and font(size, weight).getlength(text) > width:
        size -= 1
    return font(size, weight)


def ruled(d, x0, x1, y, text, size=19):
    """A section title between two hairlines, as printed on the workstations."""
    f = font(size)
    w = f.getlength(text) / 2 + 10
    c = (x0 + x1) / 2
    d.text((c, y), text, font=f, fill=INK + (255,), anchor="mm")
    for a, b in ((x0, c - w), (c + w, x1)):
        if b - a > 6:
            d.line([a, y, b, y], fill=INK + (255,), width=1)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def slug(s):
    return "".join(c if c.isalnum() else "_" for c in s.lower())


def rect(x, y, w, h):
    return "%d %d %d %d" % (round(x), round(y), round(w), round(h))


# ---- art -------------------------------------------------------------------------------------------------------------
_PANEL = []


def clouds(rng, w, h, size):
    """Smooth noise with blobs about `size` pixels wide, unit strength."""
    n = rng.normal(0, 1, (max(3, int(h / size) + 2), max(3, int(w / size) + 2))).astype(np.float32)
    n = np.asarray(Image.fromarray(n).resize((w, h), Image.BICUBIC))
    return n / max(1e-6, float(n.std()))


def platinum():
    """Matte platinum paint: warm grey, a fine metallic grain, one broad soft light. No brush lines."""
    if not _PANEL:
        rng = np.random.default_rng(11)
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        t = np.clip(0.82 * y / H + 0.18 * (x / W), 0, 1)[..., None]
        a = np.array(PLAT_TOP, np.float32) * (1 - t) + np.array(PLAT_BOT, np.float32) * t
        a += (11 * np.exp(-(((x - 0.62 * W) + 0.55 * (y - 200)) / 330) ** 2))[..., None]
        grain = rng.normal(0, 1, (H, W)).astype(np.float32)
        soft = clouds(rng, W, H, 2.2) * 0.35
        fleck = np.where(rng.random((H, W)) > 0.9965, 13.0, 0.0)            # the odd metal flake
        a += (grain * 1.7 + soft * 5.0 + fleck)[..., None]
        _PANEL.append(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA"))
    return _PANEL[0].copy()


def groove(im, x0, x1, y):
    """The moulded step that runs along the top of the case."""
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i, (c, a) in enumerate(((255, 60), (90, 60), (50, 150), (70, 90), (255, 150), (255, 60))):
        d.line([x0, y + i, x1, y + i], fill=(c, c, int(c * 0.97), a))
    im.alpha_composite(lay)


def panel():
    im = platinum()
    d = ImageDraw.Draw(im)
    for x0, x1, flip in ((0, 16, False), (W - 16, W, True)):                 # rounded aluminium end caps
        for i in range(x0, x1):
            t = (i - x0) / 15.0
            t = 1 - t if flip else t
            g = 118 + 112 * np.exp(-((t - 0.42) / 0.26) ** 2)
            d.line([i, 0, i, H], fill=(int(g), int(g * 0.985), int(g * 0.95), 255))
    for x, hi in ((16, 17), (W - 17, W - 18)):
        d.line([x, 0, x, H], fill=(58, 57, 54, 255))
        d.line([hi, 0, hi, H], fill=(228, 225, 218, 255))
    groove(im, 18, W - 19, 112)
    return im


def plate(im, box):
    """The printed outline round one Q-Link column (the same box as its rectangle)."""
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle([x0, y0, x1 - 1, y1 - 1], 5, fill=(255, 253, 246, 22), outline=INK + (150,))
    im.alpha_composite(lay)


def display(im, box, bezel=10, radius=12, bars=()):
    """The display: a platinum recess, black glass surround and the tired colour LCD itself.
    bars = (x0, y0, x1, y1, colour) in panel pixels: they are part of the LCD, so they get its grid and noise too."""
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x0 - 3, y0 - 3, x1 + 3, y1 + 3], 5, fill=(126, 122, 115, 255))
    d.line([x0 - 2, y1 + 3, x1 + 2, y1 + 3], fill=(240, 237, 230, 255), width=2)
    d.line([x1 + 3, y0, x1 + 3, y1 + 2], fill=(226, 223, 215, 255), width=2)
    d.rounded_rectangle(box, 4, fill=(13, 13, 14, 255))
    d.line([x0 + 4, y0 + 1, x1 - 4, y0 + 1], fill=(64, 64, 66, 255))
    lx, ly = x0 + bezel, y0 + bezel
    w, h = x1 - x0 - 2 * bezel, y1 - y0 - 2 * bezel
    rng = np.random.default_rng(1999 + h)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h
    t = np.clip(0.75 * v + 0.35 * u - 0.05, 0, 1)[..., None]
    a = np.array(LCD_BG_HI, np.float32) * (1 - t) + np.array(LCD_BG_LO, np.float32) * t
    for bx0, by0, bx1, by1, col in bars:
        bx0, by0, bx1, by1 = bx0 - lx, by0 - ly, bx1 - lx, by1 - ly
        a[by0:by1, bx0:bx1] = np.array(col, np.float32) + (t[by0:by1, bx0:bx1] - 0.4) * 10
        a[by1:by1 + 26, bx0:bx1] -= np.linspace(11, 0, len(a[by1:by1 + 26]), dtype=np.float32)[:, None, None]   # crosstalk under it

    cw, ch = w // 2 + 1, h // 2 + 1
    cells = np.kron(rng.normal(0, 1, (ch, cw)).astype(np.float32), np.ones((2, 2), np.float32))[:h, :w]
    tint = np.kron(rng.normal(0, 1, (ch, cw, 3)).astype(np.float32), np.ones((2, 2, 1), np.float32))[:h, :w]
    cols = np.repeat(np.kron(rng.normal(0, 1, cw), [1, 1])[None, :w], h, axis=0).astype(np.float32)
    lines = np.repeat(np.kron(rng.normal(0, 1, ch), [1, 1])[:h, None], w, axis=1).astype(np.float32)
    a += (cells * 3.6 + cols * 1.6 + lines * 1.3)[..., None] + tint * 2.6                    # per-dot noise, weak columns and rows
    mott = clouds(rng, w, h, 60)                                                                # uneven ageing: pinker here, greener there
    a += np.dstack([mott * 1.0, -mott * 0.8, mott * 1.9])
    a -= np.where((x.astype(int) % 2 == 1) | (y.astype(int) % 2 == 1), 4.5, 0.0)[..., None]   # the gaps between dots
    a += (15 * np.exp(-u / 0.10) + 7 * np.exp(-(1 - u) / 0.05))[..., None] * np.array([1.0, 1.02, 1.15], np.float32)   # tube backlight leaks
    edge = np.minimum(np.minimum(x, y), np.minimum(w - 1 - x, h - 1 - y))
    a *= (1 - 0.20 * np.exp(-edge / 2.2) - 0.05 * np.exp(-edge / 16))[..., None]
    a[:7] *= np.linspace(0.62, 1, 7, dtype=np.float32)[:len(a[:7]), None, None]               # the surround's shadow on the glass
    haze = np.clip(1 - np.abs((u + 0.55 * v) - 0.52) / 0.22, 0, 1) ** 1.5
    a = a * (1 - 0.055 * haze[..., None]) + 255 * 0.055 * haze[..., None]                    # a washed-out reflection
    im.alpha_composite(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA"), (lx, ly))


_DOTS = {}


def dots(text):
    """`text` in the 16-dot display font, as a 14-row array of 0 and 1."""
    if text not in _DOTS:
        f = ImageFont.truetype(os.path.join(HERE, "fonts", "DotGothic16-Subset.ttf"), 16)
        im = Image.new("L", (len(text) * 18 + 8, 24), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((0, 0), text, font=f, fill=255)
        _DOTS[text] = (np.asarray(im)[6:20, :max(8, (im.getbbox() or (0, 0, 8))[2] + 1)] > 127).astype(np.float32)
    return _DOTS[text]


def lcd_alpha(m, px, py, seed=0):
    """Dots to screen pixels: a gap between them, a little unevenness, and the slow LCD's faint ghost down and right."""
    rng = np.random.default_rng(seed)
    big = np.kron(m * rng.uniform(0.86, 1.0, m.shape).astype(np.float32), np.ones((py, px), np.float32))
    yy, xx = np.mgrid[0:big.shape[0], 0:big.shape[1]]
    big *= np.where((xx % px == px - 1) | (yy % py == py - 1), 0.84, 1.0)
    ghost = np.zeros_like(big)
    ghost[2:, 3:] = big[:-2, :-3]
    return np.maximum(big, ghost * 0.17)


def lcd_text(text, w, scale, col, just="left"):
    """A w-wide picture of `text` on the LCD. Too long at full width: narrower dots, as those displays did."""
    m = dots(text)
    px = scale
    while m.shape[1] * px > w + 1 and px > 1:
        px -= 1
    a = lcd_alpha(m, px, scale, sum(map(ord, text)))[:, :w]
    im = Image.new("RGBA", (w, 14 * scale), col + (0,))
    x = {"left": 0, "right": w - a.shape[1], "centre": (w - a.shape[1]) // 2}[just]
    lay = Image.new("RGBA", (a.shape[1], a.shape[0]), col + (255,))
    lay.putalpha(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)))
    im.paste(lay, (max(0, x), 0))
    return im


def lcd_strip(texts, w, scale, col, just="left"):
    h = 14 * scale
    strip = Image.new("RGBA", (w, h * len(texts)), col + (0,))
    for i, t in enumerate(texts):
        strip.paste(lcd_text(t, w, scale, col, just), (0, i * h))
    return strip


_KNOB = []


BODY = 62                                                                    # the knob inside its 72 px picture


def knob_art():
    """An all-black ribbed knob: soft rubber skirt, satin cap with a bevelled edge, lit from the top left."""
    if _KNOB:
        return _KNOB[0]
    k, s = 4, KNOB + 24
    r, c = BODY / 2.0, s / 2.0
    n = s * k
    sh = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    for i in range(9):                                                       # a tall knob: its shadow runs down and right
        ds.ellipse([(c - r + i) * k, (c - r + i * 1.1) * k, (c + r + i) * k, (c + r + i * 1.1) * k], fill=(30, 27, 22, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(2.6 * k))
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x, y = (xx + 0.5) / k - c, (yy + 0.5) / k - c
    rad, ang = np.hypot(x, y), np.arctan2(y, x)
    lit = np.clip(np.cos(ang - np.radians(-125)), 0, 1)
    rib = np.cos(ang * 30)
    g = 17 + 20 * lit + (13 + 34 * lit) * np.clip(rib, 0, 1) ** 2 - 8 * np.clip(-rib, 0, 1)             # ribbed side
    cap = r - 7.0
    g = np.where(rad <= cap + 1.8, 26 + 112 * lit ** 1.5, g)                                             # bevel
    dish = 40 + 15 * (-(x + y) / (2 * cap)) + 5 * (rad / cap) ** 2
    g = np.where(rad <= cap, dish, g)
    g = np.where(rad > r - 0.9, 12 + 40 * lit, g)
    g += np.random.default_rng(5).normal(0, 1.6, g.shape)
    edge = r - 0.8 * (0.5 - 0.5 * rib)
    alpha = np.clip((edge - rad) * k + 0.5, 0, 1) * 255
    body = Image.fromarray(np.dstack([np.clip(g, 0, 255), np.clip(g * 0.99, 0, 255), np.clip(g * 0.98, 0, 255), alpha]).astype(np.uint8), "RGBA")
    out = Image.alpha_composite(sh, body).resize((s, s), Image.LANCZOS)
    _KNOB.append(out)
    return out


def scale_ring(im, cx, cy):
    """The printed scale: a thin arc and eleven ticks over the knob's 270 degrees."""
    k, s = 4, 96
    lay = Image.new("RGBA", (s * k, s * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    r0 = BODY / 2.0 + 3.5
    d.arc([(s / 2 - r0) * k, (s / 2 - r0) * k, (s / 2 + r0) * k, (s / 2 + r0) * k], 135, 405, fill=INK + (230,), width=int(1.1 * k))
    for i in range(11):
        a = np.radians(135 + 27 * i)
        r1 = r0 + (5.5 if i in (0, 5, 10) else 3.8)
        d.line([(s / 2 + r0 * np.cos(a)) * k, (s / 2 + r0 * np.sin(a)) * k, (s / 2 + r1 * np.cos(a)) * k, (s / 2 + r1 * np.sin(a)) * k],
               fill=INK + (255,), width=int(1.5 * k))
    im.alpha_composite(lay.resize((s, s), Image.LANCZOS), (int(cx - s / 2), int(cy - s / 2)))


def knob_body(im, cx, cy):
    scale_ring(im, cx, cy)
    art = knob_art()
    im.alpha_composite(art, (int(cx - art.width / 2), int(cy - art.height / 2)))


def dial_art():
    """The data dial: the same black knob, bigger, with a flat matte cap and finer grip ribs."""
    k, body = 4, 96.0
    r, c, n = body / 2.0, DIAL / 2.0, DIAL * k
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x, y = (xx + 0.5) / k - c, (yy + 0.5) / k - c
    rad, ang = np.hypot(x, y), np.arctan2(y, x)
    lit = np.clip(np.cos(ang - np.radians(-125)), 0, 1)
    rib = np.cos(ang * 44)
    g = 17 + 20 * lit + (13 + 34 * lit) * np.clip(rib, 0, 1) ** 2 - 8 * np.clip(-rib, 0, 1)
    cap = r - 7.5
    g = np.where(rad <= cap + 2.0, 28 + 112 * lit ** 1.5, g)
    g = np.where(rad <= cap, 50 + 13 * (-(x + y) / (2 * cap)), g)
    g = np.where(rad > r - 0.9, 12 + 40 * lit, g)
    g += np.random.default_rng(7).normal(0, 1.6, g.shape)
    alpha = np.clip((r - 0.8 * (0.5 - 0.5 * rib) - rad) * k + 0.5, 0, 1) * 255
    body_im = Image.fromarray(np.dstack([np.clip(g, 0, 255), np.clip(g * 0.99, 0, 255), np.clip(g * 0.98, 0, 255), alpha]).astype(np.uint8), "RGBA")
    return body_im.resize((DIAL, DIAL), Image.LANCZOS)


def dial_body(im, cx, cy):
    s, k = DIAL + 32, 4
    sh = Image.new("RGBA", (s * k, s * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    for i in range(10):
        d.ellipse([(s / 2 - 48 + i) * k, (s / 2 - 48 + i * 1.1) * k, (s / 2 + 48 + i) * k, (s / 2 + 48 + i * 1.1) * k], fill=(30, 27, 22, 115))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * k)).resize((s, s), Image.LANCZOS), (int(cx - s / 2), int(cy - s / 2)))
    im.alpha_composite(dial_art(), (int(cx - DIAL / 2), int(cy - DIAL / 2)))


def dimple_strip():
    """The finger dimple going round the dial: a shallow dish, lit from the top left like everything else
    (so its upper-left wall is in shadow and its lower-right wall catches the light)."""
    k, rr, orbit = 4, 13.0, 23.0
    n = DIAL * k
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    strip = Image.new("RGBA", (DIAL, DIAL * FR), (0, 0, 0, 0))
    for f in range(FR):
        a = np.radians(135 + 270.0 * f / (FR - 1))
        x = (xx + 0.5) / k - DIAL / 2 - orbit * np.cos(a)
        y = (yy + 0.5) / k - DIAL / 2 - orbit * np.sin(a)
        rad = np.hypot(x, y) / rr
        slope = (x + y) / (rr * 1.414)                                       # -1 upper left ... +1 lower right
        g = 44 + 66 * slope * np.clip(rad, 0, 1) ** 0.8 + 6 * slope
        lip = np.exp(-((rad - 1.0) / 0.09) ** 2)
        g += lip * (95 * np.clip(slope, 0, 1) - 22 * np.clip(-slope, 0, 1) + 14)
        g = np.clip(g, 6, 215)
        alpha = np.clip((1.10 - rad) * rr * k / 2, 0, 1) * 255
        im = Image.fromarray(np.dstack([g, g * 0.99, g * 0.975, alpha]).astype(np.uint8), "RGBA")
        strip.paste(im.resize((DIAL, DIAL), Image.LANCZOS), (0, f * DIAL))
    return strip


def pointer_strip():
    r = BODY / 2.0
    return indent_line_strip(KNOB, FR, (KNOB / 2.0, KNOB / 2.0), (r, 0), (0, -r), sweep=270.0, rho=(0.30, 0.90),
                             width=0.115, paint=(244, 242, 236))


def key_art(w, h, lit, caption, size=18, led=True):
    """A charcoal key with a red lamp; lit = the lamp glows and the cap is pressed a shade lighter."""
    k, pad = 4, 5
    im = Image.new("RGBA", ((w + 2 * pad) * k, (h + 2 * pad) * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([(pad - 2) * k, (pad - 2) * k, (pad + w + 2) * k, (pad + h + 2) * k], 5 * k, fill=(20, 19, 18, 235))      # the slot
    d.line([(pad + 2) * k, (pad + h + 2.5) * k, (pad + w - 2) * k, (pad + h + 2.5) * k], fill=(238, 235, 228, 200), width=k)
    top, bot = ((116, 115, 113), (82, 81, 80)) if lit else ((92, 91, 90), (58, 57, 57))
    face = Image.new("RGBA", im.size, (0, 0, 0, 0))
    f = ImageDraw.Draw(face)
    for j in range(h * k):
        t = j / float(h * k)
        f.line([pad * k, pad * k + j, (pad + w) * k, pad * k + j], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bot)) + (255,))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([pad * k, pad * k, (pad + w) * k, (pad + h) * k], 3 * k, fill=255)
    im.paste(face, (0, 0), mask)
    d.line([(pad + 3) * k, (pad + 1) * k, (pad + w - 3) * k, (pad + 1) * k], fill=(196, 194, 190, 210), width=k)
    d.line([(pad + 3) * k, (pad + h - 1.5) * k, (pad + w - 3) * k, (pad + h - 1.5) * k], fill=(26, 25, 25, 220), width=2 * k)
    ty = pad + h / 2
    if led:
        box = [(pad + w / 2 - 9) * k, (pad + 8) * k, (pad + w / 2 + 9) * k, (pad + 13) * k]
        if lit:
            glow = Image.new("RGBA", im.size, (255, 40, 30, 0))
            ImageDraw.Draw(glow).rounded_rectangle([box[0] - 5 * k, box[1] - 4 * k, box[2] + 5 * k, box[3] + 4 * k], 6 * k, fill=(255, 40, 30, 190))
            im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(3.5 * k)))
        d.rounded_rectangle(box, 2 * k, fill=(255, 78, 60, 255) if lit else (72, 26, 24, 255))
        if lit:
            d.rounded_rectangle([box[0] + 3 * k, box[1] + k, box[2] - 3 * k, box[1] + 2.4 * k], k, fill=(255, 206, 190, 255))
        ty += 7
    d.text(((pad + w / 2) * k, ty * k), caption, font=fit(caption, size * k, (w - 8) * k), fill=(255, 255, 255, 255), anchor="mm")
    return im.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)


def wave_strip(w, h):
    """One picture per wave, cut from the ROM: four periods of a pitched sound, the whole of a hit."""
    data = open(os.path.join(PROJ, "Content", "platinumz.rom"), "rb").read()
    ns, nz, n = struct.unpack_from("<III", data, 4)
    base = 16 + ns * 12 + nz * 24
    pcm = np.frombuffer(data, "<i2", n, base).astype(np.float32) / 32768
    strip = Image.new("RGBA", (w, h * ns), (0, 0, 0, 0))
    for i in range(ns):
        first, count, flags = struct.unpack_from("<III", data, 16 + i * 12)
        zones = [struct.unpack_from("<ffIIIBBBB", data, 16 + ns * 12 + j * 24) for j in range(first, first + count)]
        key = 36 if flags & 1 else 60
        z = next((z for z in zones if z[5] <= key <= z[6]), zones[0])
        root, rate, start, length, loop = z[:5]
        x = pcm[start:start + length]
        if flags & 1:
            seg = x[:int(rate * 0.25)]
        else:
            seg_len = int(rate / (440 * 2 ** ((root - 69) / 12)) * 4)
            at = min(max(0, len(x) - seg_len - 1), int(rate * 0.12))
            seg = x[at:at + seg_len]
        gw, gh = w // 2, h // 2                                              # drawn in the display's own dots
        m = np.zeros((gh, gw), np.float32)
        m[gh // 2, ::3] = 0.45
        top = max(1e-4, float(np.abs(seg).max()))
        edges = np.linspace(0, len(seg), gw + 1).astype(int)
        prev = None
        for c in range(gw):
            part = seg[edges[c]:max(edges[c + 1], edges[c] + 1)]
            y0 = int(round((gh - 1) / 2 - float(part.max()) / top * (gh / 2 - 2)))
            y1 = int(round((gh - 1) / 2 - float(part.min()) / top * (gh / 2 - 2)))
            a0, a1 = (min(y0, prev[1]), max(y1, prev[0])) if prev else (y0, y1)
            m[max(0, a0):a1 + 1, c] = 1
            prev = (y0, y1)
        a = np.zeros((h, w), np.float32)
        big = lcd_alpha(m, 2, 2, i)
        a[:big.shape[0], :big.shape[1]] = big
        im = Image.new("RGBA", (w, h), LCD_INK + (255,))
        im.putalpha(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)))
        strip.paste(im, (0, i * h))
    assert ns == len(MS)
    return strip


# ---- the skin --------------------------------------------------------------------------------------------------------
class Skin:
    def __init__(self, params):
        data = json.load(open(params, encoding="utf-8"))
        self.table = {p["name"]: p for p in data["params"]}
        self.assets, self.defs, self.used = {}, {}, set()
        self.assets["pointer.png"] = pointer_strip()
        self.assets["dimple.png"] = dimple_strip()
        for lit in (False, True):
            s = "on" if lit else "off"
            self.assets["key_%s.png" % s] = key_art(84, 58, lit, "ON" if lit else "OFF", 20)
            for n, c in enumerate(CATS):
                self.assets["cat%d_%s.png" % (n, s)] = key_art(120, 56, lit, c, 17)
        self.assets["waves.png"] = wave_strip(216, 76)
        waves = [m[0] for m in MS]
        self.lcd = {}                                                        # live display text: one picture per value
        for key, texts, w, scale, col, just in (
                ("program", ["%03d %s" % (i + 1, n) for i, n in enumerate(data["programs"])], 486, 3, LCD_PALE, "left"),
                ("category", list(self.table["Category"]["choices"]), 232, 2, LCD_PALE, "right"),
                ("wave", waves, 232, 2, LCD_INK, "left"), ("hiwave", ["Same"] + waves, 232, 2, LCD_INK, "left")):
            self.assets["lcd_%s.png" % key] = lcd_strip(texts, w, scale, col, just)
            self.lcd[key] = (len(texts), w, 14 * scale)

    def index(self, name):
        if name not in self.table:
            sys.exit("make_skin: no parameter named %r" % name)
        return self.table[name]["index"]

    def bind(self, name):
        self.used.add(name)
        return [("Data", "Parameter %d" % self.index(name))]


def focus(w, h):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(LCD_BAR2)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 2.0)), rect(0, 0, w, h), "No", "Show", "WhenFocussed")


def overlay_name(p):
    if p["kind"] == "choice" and 2 <= len(p.get("choices") or []) <= 64:
        return "menu overlay"
    if p["kind"] == "int" and p.get("min", 0) < 0:
        return "bipolar overlay"
    return "knob overlay"


class Page:
    def __init__(self, skin, fn, sub, tab, title):
        self.s, self.fn, self.sub, self.tab, self.title = skin, fn, sub, tab, title
        self.bg = panel()
        self.children, self.frames, self.banks = [], [], []

    def lcd(self, param, kind, x, y, name):
        """Live text on the display, in its own dots."""
        n, w, h = self.s.lcd[kind]
        key = "lcd_" + kind
        self.s.defs[key] = component_definition([], [entry("t", "Knob", knob_filmstrip_data(key + ".png", n), rect(0, 0, w, h),
                                                           "No", "Show", "Always")], "00000000", ignore_mouse=True)
        self.children.append(entry(name, key, obj(("version", 1), ("handleName", "Data")), rect(x, y, w, h), "No", "Hide", "Always",
                                   remap=self.s.bind(param)))

    def lcd_print(self, x, y, text, col):
        self.bg.alpha_composite(lcd_text(text, 232, 2, col), (x, y))

    def wordmark(self):
        d = ImageDraw.Draw(self.bg)
        f, x = font(35, 560), 36
        for ch in "PLATINUMZ":
            d.text((x, 47), ch, font=f, fill=INK + (255,), anchor="ls")
            x += f.getlength(ch) + 2.5
        d.line([36, 55, x - 3, 55], fill=BLUE_INK + (255,), width=2)
        gc_mark.stamp(self.bg, 38, 62, 96, INK)
        d.text((146, 82), "MUSIC WORKSTATION", font=fit("MUSIC WORKSTATION", 18, 200), fill=BLUE_INK + (255,), anchor="lm")

    def header(self):
        """Every page but the first: the wordmark, the program in a small display, the page's name."""
        self.wordmark()
        display(self.bg, (384, 8, 896, 104), 8, 10, [(392, 16, 888, 48, LCD_BAR), (392, 50, 888, 96, LCD_BAR2)])
        self.lcd_print(400, 18, "PROGRAM", LCD_PALE)
        self.lcd("Program", "program", 400, 52, "program name")
        self.lcd("Category", "category", 648, 18, "program category")
        d = ImageDraw.Draw(self.bg)
        ruled(d, 916, W - 34, 56, self.title, 22)

    def controls(self, param, p, x, y, w, h, kx, ky, val_box, val_size, val_just):
        """One live control at cell x, y: the knob (or key) at kx, ky inside it, its value in val_box."""
        kids = [focus(w, h)]
        dial = param == "Program" and w < 200                                # the front page's data dial
        if p["kind"] == "bool":
            kids.append(entry("key", "Button", button_data("key_on.png", "key_off.png", 1, 1), rect(kx + KNOB // 2 - 47, ky + 2, 94, 68), "No", "Show", "Always"))
            acts = [action("Mouse Down", "Q-Link", "Data", "")]
        else:
            size, art = (DIAL, "dimple.png") if dial else (KNOB, "pointer.png")
            left, top = (kx - (DIAL - KNOB) // 2, ky - 4) if dial else (kx, ky)
            (dial_body if dial else knob_body)(self.bg, x + left + size // 2, y + top + size // 2)
            kids.append(entry("knob", "Knob", knob_filmstrip_data(art, FR), rect(left, top, size, size), "No", "Show", "Always"))
            acts = [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", overlay_name(p)),
                    action("Enter Pressed", "Show Overlay", "Data", overlay_name(p))]
        if val_box and p["kind"] != "bool" and param != "_" and not dial:
            kids.append(entry("value", "Label", label_data("Value", argb(INK), float(val_size), val_just, weight="SemiBold"),
                              rect(*val_box), "No", "Show", "Always"))
        key = "ctl_%s_%d_%d" % (slug(param), w, val_size)
        self.s.defs[key] = component_definition(acts, kids, "00000000")
        self.children.append(entry(param, key, obj(("version", 1), ("handleName", "Data")), rect(x, y, w, h), "Yes", "Hide", "Always",
                                   remap=self.s.bind(param)))

    def grid(self, cols):
        """The four columns of four: knob at the left, its name and value beside it."""
        for c, col in enumerate(cols):
            rows = [r for r, item in enumerate(col) if item]
            names = []
            if rows:
                box = (COLX[c] - 6, ROWY[rows[0]] - 4, COLX[c] + CW + 6, ROWY[rows[-1]] + CH + 4)
                self.frames.append(box)
                plate(self.bg, box)
            for r, item in enumerate(col):
                names.append(item[0] if item else None)
                if not item:
                    continue
                param, text = item
                x, y = COLX[c], ROWY[r]
                p = self.s.table.get(param) or sys.exit("make_skin: %s: no parameter %r" % (self.tab, param))
                d = ImageDraw.Draw(self.bg)
                d.text((x + 104, y + 34), text.upper(), font=fit(text.upper(), 21, CW - 110), fill=INK + (255,), anchor="lm")
                d.line([x + 104, y + 53, x + CW - 8, y + 53], fill=INK + (170,), width=1)
                self.controls(param, p, x, y, CW, CH, 14, 23, (104, 58, CW - 108, 44), 22 if param.endswith("Program") else 29,
                              "left verticallyCentred")
            self.banks.append(names)
        return self

    def column(self, x, items):
        """A narrow column of the front page: name over the knob, value under it."""
        w = 162
        box = (x, 122, x + w, 624)
        self.frames.append(box)
        plate(self.bg, box)
        names = []
        for r, (param, text) in enumerate(items):
            y = 126 + r * 124
            p = self.s.table[param]
            d = ImageDraw.Draw(self.bg)
            d.text((x + w / 2, y + 11), text.upper(), font=fit(text.upper(), 18, w - 10), fill=INK + (255,), anchor="mm")
            self.controls(param, p, x + 3, y, w - 6, 122, (w - 6 - KNOB) // 2, 25, (0, 95, w - 6, 27), 23, "horizontallyCentred verticallyCentred")
            names.append(param)
        self.banks.append(names)

    def qmap(self):
        m = {}
        for b, names in enumerate(self.banks):
            for i, n in enumerate(names):
                if n:
                    m[13 + b - 4 * i] = self.s.index(n)
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


def front(skin):
    p = Page(skin, 0, 0, "PLATINUMZ", "PLATINUMZ")
    p.wordmark()
    d = ImageDraw.Draw(p.bg)
    p.column(30, [("Program", "Program"), ("Volume", "Volume"), ("Transpose", "Transpose"), ("Ribbon", "Ribbon")])
    p.column(200, [("Arpeggiator", "Arp"), ("A Pattern", "Arp Pattern"), ("SW1 Oct Up", "SW1 Oct Up"), ("SW2 Osc2 Off", "SW2 Osc2 Off")])
    p.column(918, [("RT Cutoff", "Cutoff"), ("RT Resonance", "Resonance"), ("RT EG Int", "EG Amount"), ("RT Release", "Release")])
    p.column(1088, [("Reverb Send", "Reverb"), ("Mod Send", "Chorus / Mod"), ("Osc1 Level", "Osc 1"), ("Osc2 Level", "Osc 2")])
    ruled(d, 918, 1250, 62, "REALTIME CONTROLS", 19)

    display(p.bg, (372, 10, 908, 372), 12, 16, [(384, 22, 896, 54, LCD_BAR), (384, 60, 896, 112, LCD_BAR2)])
    p.lcd_print(396, 24, "PROGRAM", LCD_PALE)
    p.lcd("Category", "category", 652, 24, "front category")
    p.lcd("Program", "program", 398, 65, "front program")
    g = ImageDraw.Draw(p.bg)
    for n, x in ((1, 398), (2, 650)):
        p.lcd_print(x, 120, "OSC %d" % n, LCD_INK)
        p.lcd("Osc%d Wave" % n, "wave", x, 150, "front wave %d" % n)
        g.rectangle([x, 186, x + 232, 275], outline=LCD_INK + (255,), width=2)
        key = "wave_view"
        skin.defs[key] = component_definition([], [entry("w", "Knob", knob_filmstrip_data("waves.png", len(MS)), rect(0, 0, 216, 76),
                                                         "No", "Show", "Always")], "00000000", ignore_mouse=True)
        p.children.append(entry("wave picture %d" % n, key, obj(("version", 1), ("handleName", "Data")), rect(x + 8, 193, 216, 76),
                                "No", "Hide", "Always", remap=skin.bind("Osc%d Wave" % n)))
        p.lcd_print(x, 288, "HARD TOUCH %d" % n, LCD_INK)
        p.lcd("Osc%d Hi Wave" % n, "hiwave", x, 320, "front hi %d" % n)

    ruled(d, 378, 904, 391, "CATEGORY", 18)
    kids = []
    for n in range(len(CATS)):
        col, row = n % 4, n // 4
        kids.append(entry("cat %d" % n, "Button", button_data("cat%d_on.png" % n, "cat%d_off.png" % n, n, len(CATS)),
                          rect(col * 133, row * 70, 130, 66), "No", "Show", "Always"))
    skin.defs["category_keys"] = component_definition([], kids, "00000000")
    p.children.append(entry("Category keys", "category_keys", obj(("version", 1), ("handleName", "Data")), rect(376, 406, 532, 208),
                            "No", "Hide", "Always", remap=skin.bind("Category")))
    return p


def osc(skin, fn, sub, n):
    o = "Osc%d " % n
    p = Page(skin, fn, sub, "OSC %d" % n, "OSCILLATOR %d" % n)
    p.header()
    return p.grid([
        [(o + "Wave", "Wave"), (o + "Hi Wave", "Hard Wave"), (o + "Vel Switch", "Hard From"), (o + "Level", "Level")],
        [(o + "Octave", "Octave"), (o + "Semi", "Semitone"), (o + "Fine", "Fine"), (o + "Pan", "Pan")],
        [(o + "Delay", "Delay"), (o + "Vel>Level", "Touch > Level"), (o + "Pitch EG", "Pitch Env"), (o + "Pitch Time", "Pitch Time")],
        [("Voice Mode", "Voice Mode"), ("Glide", "Glide"), ("Bend Range", "Bend Range"), ("Prog Level", "Prog Level")]])


def filt(skin, sub, n):
    o = "Osc%d " % n
    p = Page(skin, 2, sub, "FILTER %d" % n, "FILTER / ENV %d" % n)
    p.header()
    return p.grid([
        [(o + "Cutoff", "Cutoff"), (o + "Reso", "Resonance"), (o + "EG Amount", "Env Amount"), (o + "Filter", "Type")],
        [(o + "F Attack", "Filt Attack"), (o + "F Decay", "Filt Decay"), (o + "F Sustain", "Filt Sustain"), (o + "F Release", "Filt Release")],
        [(o + "Attack", "Amp Attack"), (o + "Decay", "Amp Decay"), (o + "Sustain", "Amp Sustain"), (o + "Release", "Amp Release")],
        [(o + "Low Cut", "Low Cut"), (o + "Key Track", "Key Track"), (o + "Vel>Filter", "Touch > Filter"), None]])


def parts(skin, sub, tab, title, rows):
    p = Page(skin, 3, sub, tab, title)
    p.header()
    first = {"Program": ("Program", "1 Program"), "Transpose": ("Transpose", "1 Transpose")}      # part 1 is the program itself
    return p.grid([[(("P%d " % n) + name, "%d %s" % (n, text)) if (n > 1 or name not in first) else first[name]
                    if name else None for name, text in rows] if rows else [] for n in (1, 2, 3, 4)])


def pages(skin):
    P = [front(skin), osc(skin, 1, 0, 1), osc(skin, 1, 1, 2)]
    p = Page(skin, 1, 2, "LFO", "LFO / VIBRATO")
    p.header()
    P.append(p.grid([
        [("Vib Rate", "Vib Rate"), ("Vib Depth", "Vib Depth"), ("Vib Delay", "Vib Delay"), ("Vib Shape", "Vib Shape")],
        [("Wheel Vib", "Wheel Vib"), ("Press>Filter", "Press > Filter"), ("Octave", "Prog Octave"), None],
        [("LFO2 Rate", "LFO 2 Rate"), ("LFO2 Shape", "LFO 2 Shape"), ("LFO2 Sync", "LFO 2 Sync"), None],
        [("LFO2>Filter", "To Filter"), ("LFO2>Level", "To Level"), ("LFO2>Pan", "To Pan"), None]]))
    P += [filt(skin, 0, 1), filt(skin, 1, 2)]
    P.append(parts(skin, 0, "COMBI", "COMBINATION", [("Program", "Program"), ("Level", "Level"), ("Pan", "Pan"), ("Arp", "Arp")]))
    P.append(parts(skin, 1, "RANGES", "COMBI RANGES", [("Key Low", "Key Low"), ("Key High", "Key High"), ("Vel Low", "Vel Low"), ("Vel High", "Vel High")]))
    P.append(parts(skin, 2, "ROUTING", "COMBI ROUTING", [("Transpose", "Transpose"), ("Output", "Output"), ("Program", "Program"), ("Arp", "Arp")]))
    p = Page(skin, 4, 0, "ARP", "ARPEGGIATORS")
    p.header()
    P.append(p.grid([
        [("A Pattern", "A Pattern"), ("A Speed", "A Speed"), ("A Gate", "A Gate"), ("A Octaves", "A Octaves")],
        [("A Velocity", "A Velocity"), ("A Swing", "A Swing"), ("Arpeggiator", "Arp On"), ("Arp Latch", "Latch")],
        [("B Pattern", "B Pattern"), ("B Speed", "B Speed"), ("B Gate", "B Gate"), ("B Octaves", "B Octaves")],
        [("B Velocity", "B Velocity"), ("B Swing", "B Swing"), ("P1 Arp", "Part 1 Arp"), ("P2 Arp", "Part 2 Arp")]]))
    p = Page(skin, 5, 0, "INSERTS", "INSERT EFFECTS")
    p.header()
    P.append(p.grid([
        [("Insert1 Type", "Insert 1"), ("Insert1 Time", "1 Time"), ("Insert1 Tone", "1 Tone"), ("Insert1 Depth", "1 Depth")],
        [("Insert2 Type", "Insert 2"), ("Insert2 Time", "2 Time"), ("Insert2 Tone", "2 Tone"), ("Insert2 Depth", "2 Depth")],
        [("Insert1 Mix", "1 Mix"), ("Insert2 Mix", "2 Mix"), None, None],
        [None, None, None, None]]))
    p = Page(skin, 5, 1, "MASTER", "MASTER EFFECTS")
    p.header()
    P.append(p.grid([
        [("Master Mod", "Mod Type"), ("Mod Time", "Mod Time"), ("Mod Depth", "Mod Depth"), ("Mod Send", "Mod Send")],
        [("Reverb Type", "Reverb"), ("Reverb Time", "Rev Time"), ("Reverb Tone", "Rev Tone"), ("Reverb Send", "Rev Send")],
        [("EQ Low", "EQ Low"), ("EQ Mid", "EQ Mid"), ("EQ Mid Freq", "Mid Freq"), ("EQ High", "EQ High")],
        [("Master Tune", "Tune"), ("Ribbon To", "Ribbon To"), ("Transpose", "Transpose"), ("Volume", "Volume")]]))
    return P


def main():
    def arg(k):
        return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    skin = Skin(sys.argv[1])
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    P = pages(skin)

    # every parameter but the category keys' own is a control somewhere
    tabs, maps = [], []
    for p in P:
        for a in p.frames:
            assert a[0] >= 2 and a[1] >= 2 and a[2] <= W - 2 and a[3] <= H - 2, (p.tab, a)
        bg = "bg_%s.png" % slug(p.tab)
        p.bg.convert("RGB").save(os.path.join(out, bg), optimize=True)
        tabs.append(obj(("version", 1), ("tabName", p.tab), ("fnKeyIndex", p.fn), ("fnKeySubIndex", p.sub),
                        ("componentDefinition", component_definition([], p.children, argb(BG), bg_image=bg)),
                        ("qlinkBoundsData", ["%d %d %d %d" % (a, b, c - a, e - b) for a, b, c, e in p.frames])))
        maps.append(obj(("Tab", p.fn + 1), ("SubTab", p.sub + 1), ("Bank Direction", "Column"), ("Q-Links", p.qmap())))
    skin.defs["knob overlay"] = overlay_component("KnobOverlay", knob_overlay_data(False), argb(BG))
    skin.defs["bipolar overlay"] = overlay_component("KnobOverlay", knob_overlay_data(True), argb(BG))
    skin.defs["menu overlay"] = overlay_component("MenuOverlay", menu_overlay_data(), argb(BG))
    for name, im in skin.assets.items():
        im.save(os.path.join(out, name), optimize=True)
    repl = [obj(("key", "Parameter %d" % skin.table[n]["index"]), ("value", list(skin.table[n]["choices"])))
            for n in sorted(skin.used, key=lambda n: skin.table[n]["index"])
            if skin.table[n]["kind"] in ("bool", "choice") and skin.table[n].get("choices")]
    info = obj(("version", 1), ("type", "CompleteDescription"))
    tui = obj(("version", 1),
              ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                           ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in skin.defs.items()]))),
              ("replacementStrings", repl), ("info", info), ("tabs", tabs))
    qlinks = obj(("version", 4), ("info", info), ("Screen Mode Q-Links", obj(("version", 4), ("map", maps))),
                 ("Program Mode Q-Links", P[0].qmap()))
    for name, data in (("TUI.json", obj(("pageData", tui))), ("Q-Links.json", qlinks)):
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(dump_json(data) + "\n")

    missing = [n for n, v in skin.table.items() if n not in skin.used]
    print("parameters on no page:", missing)
    prev = arg("--preview")
    if prev:
        os.makedirs(prev, exist_ok=True)
        for p in P:
            p.bg.convert("RGB").save(os.path.join(prev, "%d.%d %s.png" % (p.fn + 1, p.sub + 1, p.tab)))
    pngs = [Image.open(os.path.join(out, f)).size for f in os.listdir(out) if f.endswith(".png")]
    print("skin written to %s (%d tabs, %d files, %.1f MB on disk, %.0f MB decoded)"
          % (out, len(tabs), len(os.listdir(out)), sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out)) / 1e6,
             sum(w * h * 4 for w, h in pngs) / 1e6))


if __name__ == "__main__":
    main()
