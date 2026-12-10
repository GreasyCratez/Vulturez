#!/usr/bin/env python3
"""Vulturez skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The first screen is split 50 / 50, as on Ghostz, MoodRing and DownBad: the pedal on the left half, its HIDDEN OPTIONS on
the right half.

The face follows the real all-analog EQ / pre / filter (the product photo, briefs/Vulturez-ref/photo_front.jpg): a
satin white die-cast box, six black knobs (a black skirt, a bright chrome ring, a dark brushed dome, a wide white bar
pointer), small grey grotesque labels, the thin outline box round FREQ / MIDS and the mids toggle, a bracket line from
BASS to its toggle and one from LPF to its toggle, three chrome toggles with their little range icons (growing
triangles, dot and ellipses, rising bars), the big black spread-wing bird across the middle with the wordmark over it in
wide flared serif capitals, three LEDs in dark bezels, the preset toggle between two round chrome footswitches with
black caps, jacks on the sides, the red dip banks over the top edge. Our spin, one idea: the crate vulture. Our bird
stands where theirs flies: the same black spread-wing silhouette, same size and density, but a vulture with a bare
neck that has landed on a record crate, its feathers engraved as fine parallel strokes; VULTUREZ in the same wide
flared serif (drawn here letter by letter: no font will do it). The crate mark sits on a line between the footswitches.

Five tabs (function keys):
  PEDAL   the face. Q-Links in columns, one per colour block of the pedal: A GAIN / BASS / BASS TOGGLE, B FREQ / MIDS /
          MIDS TOGGLE, C VOLUME / LPF / LPF TOGGLE, then the footswitch strip DRIVE / PRESET / BYPASS.
  HIDDEN  the same screen; Q-Links D RAMP / CLOCK DIV / MPC SYNC, E EXPRESSION / DRIVE TONE / EXP PEDAL, F SPREAD.
  DIPS    the back edge as on the pedal: two red banks (ON / OFF and RISE / FALL), labels in white.
  MIDI    expression, clock division, MIDI channel, MPC tempo, preset save and the pedal's CC chart.
  BENT    the circuit-bent board (tools/bent_board.py, shared by the family; tools/bent_spec.py).

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws value labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (registers Vulturez's petrol mask and feather mascot)

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/ (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Volume", "Gain", "Freq", "Bass", "Mids", "LPF", "Bass Tog", "Mids Tog", "LPF Tog", "Drive", "Preset", "Engage",
          "Ramp", "Clock Div", "MIDI Clock", "Expression", "Exp Active", "Drive Tone", "Spread",
          "Ramp Freq", "Ramp Volume", "Ramp Bass", "Ramp Mids", "Ramp LPF", "Bounce", "Buffer", "MoToByp",
          "Dir Freq", "Dir Volume", "Dir Bass", "Dir Mids", "Dir LPF", "Drive Mode", "Reset Mode", "Sweep",
          "MIDI Ch", "Save Left", "Save Right",
          "Rail", "Slew", "Crackle", "Bleed", "Drift", "Bias", "LPF Cap", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
RF = ["Rise", "Fall"]
CHOICES = {"Bass Tog": ["Small", "Moderate", "Big"], "Mids Tog": ["Wide", "Focused", "Narrow"],
           "LPF Tog": ["1-Pole", "2-Pole", "Resonant"], "Preset": ["Left", "Live", "Right"],
           "MIDI Clock": ["Ignore", "Follow"],
           "Dir Freq": RF, "Dir Volume": RF, "Dir Bass": RF, "Dir Mids": RF, "Dir LPF": RF,
           "Drive Mode": ["Drive", "Hold"], "Reset Mode": ["Hold", "Reset"], "Sweep": ["Bottom", "Top"],
           "Clock Div": ["4 Bars", "2 Bars", "1 Bar", "Half", "Quarter", "Q Trip", "Eighth", "8th Trip", "16th"],
           "LPF Cap": ["Stock", "Fat", "Tiny"]}
BOOLS = ["Drive", "Engage", "Exp Active", "Ramp Freq", "Ramp Volume", "Ramp Bass", "Ramp Mids", "Ramp LPF", "Bounce",
         "Buffer", "MoToByp", "Save Left", "Save Right", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette, sampled from the product photo: satin white enclosure, black hardware, grey print, a red dip strip
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (240, 238, 233)      # the satin white, warmed a touch (the photo's pure white is loud on the MPC screen)
BODY_LO = (222, 219, 213)
PRINT = (84, 84, 90)           # the grey print on the white face (labels)
PRINT_SOFT = (112, 112, 116)   # the little range icons, the outline box lines
INK = (236, 238, 238)          # light print on the dark pages and the hidden panel
INK_SOFT = (176, 182, 182)
LIME = (112, 182, 178)         # the petrol-teal accent (name kept from the family code): "ours" titles on dark panels
WORD = (16, 16, 18)            # the wordmark's cream
DARK = (14, 16, 18)
BIRD = (13, 13, 15)            # the black of the bird
OUT_TOP, OUT_BOT = (32, 36, 38), (20, 23, 25)     # the MIDI page's side panel
HID_TOP, HID_BOT = (52, 58, 60), (33, 38, 40)     # the hidden-options panel: graphite in the face's cool grey
NOTE = (150, 202, 198)         # the small range words round the hidden knobs: the accent, quieter
BG_TOP, BG_BOT = (17, 19, 20), (7, 8, 9)
C_BASS, C_MIDS, C_LPF = (212, 158, 100), (112, 182, 178), (200, 128, 156)    # the three colour blocks of the EQ picture
RED = (226, 38, 43)            # GreasyCratez red
DIP_RED = (190, 50, 54)
DIP_RED_HI = (214, 80, 82)
DIP_RED_LO = (130, 28, 32)
RED_LED = (255, 64, 56)
GREEN_LED = (96, 232, 120)
W, HT = 1280, 628
SS = 4

# Face geometry: the left half of the screen. Columns at the real panel's thirds, rows in the real order.
FACE_X, FACE_Y, FACE_W, FACE_H = 12, 8, 612, 612
COLS = [128, 318, 508]
KNOB = 78
K1Y, K2Y = 55, 182
FK2Y = 186                    # the face's second knob row sits 4 px lower (room for GAIN's '(RAMP)')
NAME_DY = 10                  # printed name centre below the knob's bottom edge
PILL_DY, VAL_H, PILL_W = 21, 18, 92
FACE_PDY = 34                 # the face knobs: value pill below the printed name (and '(RAMP)')
CELL_W = 110
TOG_Y = 320                   # lever centre
LEV, LEV_H = 60, 98           # lever disc size, lever cell height (the printed legend travels inside the cell)
QHALF = 95                    # half the width of a Q-Link column frame (columns B and C share an edge)
BOX = (225, 12, 411, 392)     # the outline box round FREQ / MIDS and the mids toggle (x0, y0, x1, y1)
BIRD_X, BIRD_Y, BIRD_W, BIRD_H = 36, 386, 564, 110     # the bird's canvas on the screen
WORD_Y = 436                  # wordmark cap-height centre
CAP_H = 34                    # wordmark cap height
SUB_Y = 463
LED_Y, LEDS = 510, 36
FS_LABEL_Y = 530
PRE_Y, PRE = 547, 52
FS_Y, FS = 579, 76
JACK_Y = (320, 434)
# Hidden options: the right half. Three columns, the same rows as the face.
HID_X, HID_W = 660, 610
HCOLS = [762, 965, 1168]
HHALF = 85
SPINE_X = 642
SAVE_Y, SAVE = 514, 84        # the two round SAVE buttons
SCOPE = (846, 438, 1090, 580) # the EQ breakdown picture between them (x0, y0, x1, y1)


def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight="Medium"):
    f = ImageFont.truetype(FONT_MONT, size)
    f.set_variation_by_name(weight)
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def text_width(text, fnt, track):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    return sum(tmp.textlength(ch, font=fnt) for ch in text) + track * (len(text) - 1)


def rotated_text(text, fnt, fill, track=1.5, pad=4, ccw=True):
    """Text rotated 90 degrees (ccw: reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90 if ccw else -90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    p = xx * dx + yy * dy
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    c1, c2 = np.array(c1, np.float32), np.array(c2, np.float32)
    arr = c1[None, None, :] + (c2 - c1)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def glaze(im, shape, box_or_pts, fill, width=0):
    """Composite a translucent ellipse / line / polygon over an RGBA image; returns the new image."""
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    if shape == "ellipse":
        od.ellipse(box_or_pts, fill=fill)
    elif shape == "line":
        od.line(box_or_pts, fill=fill, width=width)
    else:
        od.polygon(box_or_pts, fill=fill)
    return Image.alpha_composite(im, ov)


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def metal(big, cx, cy, r, base=168, amp=70, lobes=2, rot=-35.0, spin=True, seed=1, tint=(1.0, 1.0, 1.02)):
    """Polished or spun metal disc (RGBA, big x big): brightness swings round the angle (the room reflected in it),
    a lit top-left, fine concentric spin lines."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    b = base + amp * np.cos(lobes * (ang - math.radians(rot)))
    b += 22 * np.cos(ang - math.radians(-135))                         # top-left light
    if spin:
        rng = np.random.default_rng(seed)
        rings = rng.normal(0, 1, 4096).astype(np.float32)
        idx = np.clip((rr / max(r, 1) * 4000).astype(np.int32), 0, 4095)
        b += 7 * rings[idx]
    b = np.clip(b, 0, 255)
    rgb = np.stack([b * tint[0], b * tint[1], b * tint[2]], -1)
    a = np.clip((r - rr) * 1.5, 0, 1) * 255
    arr = np.concatenate([np.clip(rgb, 0, 255), a[..., None]], -1).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0):
    """The pedal's knob from above: a black skirt with a fine knurl, a bright chrome ring, a dark brushed dome, a wide
    white bar pointer cut through ring and dome. Drawn at 4x; the pointer stays exact over every frame."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.07, big * 0.12, big * 0.97, big * 1.0], fill=(0, 0, 0, 150))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.035)))
    skirt_r = big * 0.47
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - c, yy - c
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    # the skirt: black, lit from the upper left
    lit = 0.5 + 0.5 * np.cos(ang - math.radians(-135))
    sk = 12 + 30 * lit ** 2 + 18 * np.clip((rr / skirt_r - 0.9) * 10, 0, 1) * lit
    a = np.clip((skirt_r - rr) * 1.5, 0, 1) * 255
    sk_im = Image.fromarray(np.concatenate([np.stack([sk, sk, sk * 1.04], -1).clip(0, 255), a[..., None]], -1).astype(np.uint8), "RGBA")
    base = Image.alpha_composite(base, sk_im)
    d = ImageDraw.Draw(base)
    for k in range(96):                                           # the knurl: fine ticks on the skirt's edge
        an = 2 * math.pi * k / 96
        l2 = math.cos(an + math.radians(135))
        col = (150, 150, 156, int(40 + 90 * max(0.0, l2))) if k % 2 == 0 else (0, 0, 0, 120)
        d.line([(c + math.cos(an) * skirt_r * 0.86, c + math.sin(an) * skirt_r * 0.86),
                (c + math.cos(an) * skirt_r * 0.995, c + math.sin(an) * skirt_r * 0.995)], fill=col, width=max(1, int(SS * 0.8)))
    d.ellipse([c - skirt_r, c - skirt_r, c + skirt_r, c + skirt_r], outline=(0, 0, 0, 230), width=int(SS * 0.9))
    # the chrome ring
    ring_o, ring_i = big * 0.375, big * 0.325
    ring = metal(big, c, c, ring_o, base=150, amp=95, lobes=2, rot=-40, spin=False, tint=(1.0, 1.0, 1.03))
    base = Image.alpha_composite(base, ring)
    d = ImageDraw.Draw(base)
    d.ellipse([c - ring_i, c - ring_i, c + ring_i, c + ring_i], fill=(8, 8, 10, 255))
    # the dome: dark, brushed (a conic sheen), a soft top-left glint
    dome_r = big * 0.31
    br = 20 + 30 * np.clip(np.cos(2 * (ang - math.radians(-50))), 0, 1) ** 3 + 22 * np.clip(np.cos(2 * (ang - math.radians(130))), 0, 1) ** 4
    br = br * (0.85 + 0.15 * (1 - rr / dome_r)) + (np.clip(1 - np.sqrt((dx + dome_r * 0.35) ** 2 + (dy + dome_r * 0.4) ** 2) / (dome_r * 0.8), 0, 1) ** 2) * 26
    a = np.clip((dome_r - rr) * 1.5, 0, 1) * 255
    base = Image.alpha_composite(base, Image.fromarray(
        np.concatenate([np.stack([br, br, br * 1.05], -1).clip(0, 255), a[..., None]], -1).astype(np.uint8), "RGBA"))
    d = ImageDraw.Draw(base)
    d.ellipse([c - dome_r, c - dome_r, c + dome_r, c + dome_r], outline=(0, 0, 0, 200), width=int(SS * 0.8))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        an = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        ux, uy = math.cos(an), math.sin(an)
        px, py = -uy, ux
        w_ = big * 0.085
        r0, r1 = dome_r * 0.06, ring_o * 1.02

        def quad(rad0, rad1, half):
            return [(c + ux * rad0 + px * half, c + uy * rad0 + py * half), (c + ux * rad1 + px * half, c + uy * rad1 + py * half),
                    (c + ux * rad1 - px * half, c + uy * rad1 - py * half), (c + ux * rad0 - px * half, c + uy * rad0 - py * half)]
        dd.polygon(quad(r0 - SS, r1 + SS * 0.6, w_ / 2 + SS * 1.3), fill=(4, 4, 6, 255))      # the slot
        dd.polygon(quad(r0, r1, w_ / 2), fill=(250, 250, 248, 255))                           # the white bar
        dd.line([(c + ux * r0 + px * w_ * 0.28, c + uy * r0 + py * w_ * 0.28), (c + ux * r1 + px * w_ * 0.28, c + uy * r1 + py * w_ * 0.28)],
                fill=(200, 200, 198, 255), width=max(1, int(SS * 0.7)))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def toggle_disc(big, c, pos, cy=None):
    """Mini toggle from above: knurled ring nut, hex nut, bushing, chrome bat (pos -1 / 0 / 1)."""
    cy = c if cy is None else cy
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.44 + SS * 2, cy - big * 0.44 + SS * 4, c + big * 0.44 + SS * 2, cy + big * 0.44 + SS * 4],
                               fill=(0, 0, 0, 160))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    ring_r = big * 0.44
    im = Image.alpha_composite(im, metal(big, c, cy, ring_r, base=150, amp=45, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    for k in range(64):                                   # the knurl
        a = 2 * math.pi * k / 64
        lit = math.cos(a + math.radians(135))
        col = (255, 255, 255, int(50 + 70 * max(0.0, lit))) if k % 2 == 0 else (30, 30, 34, int(80 + 60 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * ring_r * 0.78, cy + math.sin(a) * ring_r * 0.78),
                (c + math.cos(a) * ring_r * 0.99, cy + math.sin(a) * ring_r * 0.99)], fill=col, width=max(1, int(SS * 0.9)))
    d.ellipse([c - ring_r, cy - ring_r, c + ring_r, cy + ring_r], outline=(40, 40, 44, 220), width=SS)
    hx = hex_points(c, cy, big * 0.34, 0)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hx, fill=255)
    nut = metal(big, c, cy, big * 0.34, base=180, amp=55, lobes=1, rot=-135, spin=False)
    nut.putalpha(ImageChops.multiply(nut.getchannel("A"), m))
    im = Image.alpha_composite(im, nut)
    d = ImageDraw.Draw(im)
    d.polygon(hx, outline=(70, 70, 76, 255))
    im = Image.alpha_composite(im, metal(big, c, cy, big * 0.20, base=170, amp=60, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.12, cy - big * 0.12, c + big * 0.12, cy + big * 0.12], fill=(34, 32, 36, 255))
    tip = (c + pos * big * 0.27, cy)
    if pos:
        for k in range(16, 0, -1):
            t = k / 16
            w_ = big * (0.06 + 0.035 * (1 - t))
            px_ = c + (tip[0] - c) * t
            col = mix((252, 252, 252), (120, 120, 128), 0.2 + 0.55 * (1 - t))
            d.ellipse([px_ - w_, cy - w_, px_ + w_, cy + w_], fill=rgba(col))
    ball = metal(big, tip[0], tip[1], big * (0.095 if pos else 0.125), base=200, amp=50, lobes=1, rot=-135, spin=False)
    im = Image.alpha_composite(im, ball)
    return glaze(im, "ellipse", [tip[0] - big * 0.05, tip[1] - big * 0.065, tip[0] + big * 0.0, tip[1] - big * 0.02], (255, 255, 255, 210))





def lever_strip(legend, positions, w=CELL_W, h=LEV_H, disc=LEV, ink=None):
    """A toggle cell: the lever disc at the top, the pedal's printed legend below it (it travels inside the cell, so the
    Q-Link frame never cuts it). legend: 'bass' (three growing triangles), 'mids' (a dot, a small and a tall ellipse),
    'lpf' (three rising bars), 'sync' / 'exp' (words, light print for the dark hidden panel) or None."""
    ink = ink or PRINT_SOFT
    bw, bh = w * SS, h * SS
    base = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    ly = disc * SS + 4 * SS
    iy = ly + 15 * SS
    gap = 34 * SS
    if legend == "bass":
        for k, hh in enumerate((7, 11, 16)):
            x = bw / 2 + (k - 1) * gap
            d.polygon([(x - hh * 0.5 * SS, iy - hh * SS), (x - hh * 0.5 * SS, iy + hh * SS), (x + hh * 0.9 * SS, iy)], fill=rgba(ink))
    elif legend == "mids":
        for k, (rx, ry) in enumerate(((7, 4.5), (4.5, 8.5), (3.0, 13))):
            x = bw / 2 + (k - 1) * gap
            d.ellipse([x - rx * SS, iy - ry * SS, x + rx * SS, iy + ry * SS], fill=rgba(ink))
    elif legend == "lpf":
        for k, hh in enumerate((7, 12, 17)):
            x = bw / 2 + (k - 1) * gap
            d.polygon([(x - 7 * SS, iy + 10 * SS), (x - 7 * SS, iy + 10 * SS - hh * SS), (x - 2 * SS, iy + 10 * SS - hh * SS - 2 * SS),
                       (x + 7 * SS, iy + 10 * SS - (hh - 5) * SS), (x + 7 * SS, iy + 10 * SS)], fill=rgba(ink))
    elif legend == "sync":
        f1 = font(FONT_SEMI, 15 * SS)
        tracked(d, (bw * 0.22, ly + 10 * SS), "FREE", f1, rgba(INK), track=1.0 * SS)
        tracked(d, (bw * 0.78, ly + 10 * SS), "MPC", f1, rgba(INK), track=1.0 * SS)
    elif legend == "exp":
        f1 = font(FONT_SEMI, 15 * SS)
        tracked(d, (bw * 0.22, ly + 10 * SS), "OFF", f1, rgba(INK), track=1.0 * SS)
        tracked(d, (bw * 0.78, ly + 10 * SS), "ON", f1, rgba(INK), track=1.0 * SS)
    strip = Image.new("RGBA", (w, h * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        im = base.copy()
        tg = toggle_disc(disc * SS, disc * SS / 2, pos)
        im.alpha_composite(tg, (int(bw / 2 - disc * SS / 2), 0))
        strip.paste(downsample(im, w, h), (0, fi * h))
    return strip


def small_lever_strip(size, positions):
    big = size * SS
    strip = Image.new("RGBA", (size, size * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        strip.paste(downsample(toggle_disc(big, big / 2, pos), size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """Footswitch from above, as in the drawing: a round chrome washer, the hex nut on it (points left and right), a
    dark gap, a polished bezel and a brushed, slightly domed cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.47 + SS * 3, c - big * 0.47 + SS * 6, c + big * 0.47 + SS * 3, c + big * 0.47 + SS * 6],
                               fill=(0, 0, 0, 175))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.48, base=150, amp=52, lobes=2, rot=-40, spin=False))   # washer
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], outline=(52, 52, 58, 255), width=SS)
    hx = hex_points(c, c, big * 0.465, 0)                                                                       # the nut
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hx, fill=255)
    nut = metal(big, c, c, big * 0.48, base=186, amp=58, lobes=3, rot=-30, spin=False)
    nut.putalpha(ImageChops.multiply(nut.getchannel("A"), m))
    nsh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(nsh).polygon([(x + SS, y + SS * 2) for x, y in hx], fill=(0, 0, 0, 120))
    im = Image.alpha_composite(im, nsh.filter(ImageFilter.GaussianBlur(SS * 1.5)))
    im = Image.alpha_composite(im, nut)
    d = ImageDraw.Draw(im)
    d.polygon(hx, outline=(74, 74, 80, 255))
    for k in range(6):                                                                                          # facet edges
        im = glaze(im, "line", [hx[k], (c + (hx[k][0] - c) * 0.86, c + (hx[k][1] - c) * 0.86)], (255, 255, 255, 80), SS)
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.385, c - big * 0.385, c + big * 0.385, c + big * 0.385], fill=(32, 32, 36, 255))   # the gap
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.365, base=150, amp=70, lobes=2, rot=140, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.365, c - big * 0.365, c + big * 0.365, c + big * 0.365], outline=(70, 70, 76, 255), width=SS)
    dy = SS * 2 if pressed else 0
    capr = big * (0.285 if not pressed else 0.27)
    d.ellipse([c - capr - SS * 2, c - capr - SS * 2 + dy, c + capr + SS * 2, c + capr + SS * 2 + dy], fill=(56, 56, 62, 255))
    im = Image.alpha_composite(im, metal(big, c, c + dy, capr, base=214, amp=34, lobes=2, rot=-40, spin=True, seed=3))
    sheen = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([c - capr * 0.62, c - capr * 0.70 + dy, c + capr * 0.05, c - capr * 0.10 + dy], fill=(255, 255, 255, 70))
    im = Image.alpha_composite(im, sheen.filter(ImageFilter.GaussianBlur(capr * 0.12)))
    return downsample(im, size, size)


def led_strip(size, colours):
    """LED: a dark bezel and a lens per frame (None = dark)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(col, 70))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
        sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([c - big * 0.34, c - big * 0.30, c + big * 0.38, c + big * 0.40], fill=(0, 0, 0, 120))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 2)))
        im = Image.alpha_composite(im, metal(big, c, c, big * 0.34, base=168, amp=60, lobes=2, rot=-40, spin=False))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.34, c - big * 0.34, c + big * 0.34, c + big * 0.34], outline=(20, 20, 22, 255), width=SS)
        d.ellipse([c - big * 0.22, c - big * 0.22, c + big * 0.22, c + big * 0.22], fill=(22, 22, 25, 255))
        lens = col if col else (58, 52, 54)
        d.ellipse([c - big * 0.17, c - big * 0.17, c + big * 0.17, c + big * 0.17], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
        im = glaze(im, "ellipse", [c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], (255, 255, 255, 130))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def pill_button(text, on, w, h, colour, text_on=DARK, sub=None):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=min(h, 22) * SS / 2,
                        fill=rgba(colour) if on else (0, 0, 0, 80), outline=rgba(colour), width=int(SS * 1.6))
    tc = rgba(text_on) if on else rgba(colour)
    if sub:
        tracked(d, (w * SS / 2, h * SS * 0.40), text, mont(int(h * SS * 0.42), "Bold"), tc, track=SS)
        tracked(d, (w * SS / 2, h * SS * 0.76), sub, font(FONT_SEMI, 15 * SS), tc, track=SS * 1.2)
    else:
        tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(min(h * 0.46, 19) * SS)), tc, track=SS * 1.2)
    return downsample(big, w, h)


def round_button(size, label, on, colour=LIME, fpx=17):
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([big * 0.02, big * 0.02, big * 0.98, big * 0.98], fill=rgba(colour, 130))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.08, big * 0.08, big * 0.92, big * 0.92], fill=rgba(colour) if on else (26, 25, 24, 255),
              outline=rgba(colour), width=int(SS * 2.2))
    tracked(d, (c, c), label, font(FONT_SEMI, int(fpx * SS)), rgba(DARK) if on else rgba(colour), track=SS * 0.6)
    return downsample(im, size, size)


def dip_switch(down, w, h):
    """One slot of a red dip bank, as on the back edge: a dark recess with a white slider (up or down)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bw, bh = w * SS, h * SS
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=SS * 4, fill=rgba(DIP_RED_LO))
    d.rounded_rectangle([SS * 2, SS * 2, bw - SS * 2, bh - SS * 2], radius=SS * 3, fill=(96, 14, 18, 255))
    sh = int(bh * 0.46)
    y0 = bh - SS * 3 - sh if down else SS * 3
    d.rounded_rectangle([SS * 4, y0 + SS * 2, bw - SS * 4, y0 + sh + SS * 2], radius=SS * 3, fill=(50, 6, 8, 160))
    d.rounded_rectangle([SS * 4, y0, bw - SS * 4, y0 + sh], radius=SS * 3, fill=(246, 244, 242, 255))
    for k in range(3):
        yy = y0 + sh * (0.35 + 0.15 * k)
        d.line([(SS * 8, yy), (bw - SS * 8, yy)], fill=(196, 192, 192, 255), width=SS)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# The wordmark: wide flared-serif capitals, drawn stroke by stroke (no font will do it). Units are cap heights; every
# letter is our own construction: a thick stem, hairline joins, wedge serifs that flare out of the stem.
# ------------------------------------------------------------------------------------------------------------------
WM_T = 0.205         # the thick stroke
WM_H = 0.058         # the hairline
WM_GAP = 0.13        # space between letters


def _serif(d, cx, y, h, top, sw, w=0.30):
    """A flared wedge serif at the top (top=True, y is the top edge) or the bottom (y is the bottom edge) of a stem
    of width sw centred on cx."""
    wd, th, br = w * h, 0.040 * h, 0.075 * h
    sgn = 1 if top else -1
    pts_ = [(cx - wd / 2, y), (cx + wd / 2, y), (cx + wd / 2, y + sgn * th), (cx + sw / 2 + br, y + sgn * th),
            (cx + sw / 2, y + sgn * (th + br)), (cx - sw / 2, y + sgn * (th + br)), (cx - sw / 2 - br, y + sgn * th),
            (cx - wd / 2, y + sgn * th)]
    d.polygon(pts_, fill=255)


def _rect(d, x0, y0, x1, y1):
    d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], fill=255)


def _stamp(d, pts_, wfunc):
    """Stamp round dots along a polyline with a width that varies along it (variable-width stroke)."""
    seg = [math.hypot(pts_[k + 1][0] - pts_[k][0], pts_[k + 1][1] - pts_[k][1]) for k in range(len(pts_) - 1)]
    total, run = sum(seg) or 1.0, 0.0
    for k in range(len(pts_) - 1):
        n = max(1, int(seg[k] / 1.0))
        for j in range(n):
            u = (run + seg[k] * j / n) / total
            wd = wfunc(u)
            px = pts_[k][0] + (pts_[k + 1][0] - pts_[k][0]) * j / n
            py = pts_[k][1] + (pts_[k + 1][1] - pts_[k][1]) * j / n
            d.ellipse([px - wd / 2, py - wd / 2, px + wd / 2, py + wd / 2], fill=255)
        run += seg[k]


def _line(d, a, b, w):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    d.polygon([(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)], fill=255)


def _glyph(d, ch, x, y, h):
    """Draw one capital at (x, y) (top left), cap height h. Returns its advance width."""
    t, hr = WM_T * h, WM_H * h
    if ch == "V":
        d.polygon([(x + 0.04 * h, y), (x + 0.31 * h, y), (x + 0.55 * h, y + h), (x + 0.40 * h, y + h)], fill=255)
        _line(d, (x + 0.92 * h, y), (x + 0.50 * h, y + h), hr * 1.25)
        _serif(d, x + 0.175 * h, y, h, True, 0.26 * h)
        _serif(d, x + 0.92 * h, y, h, True, hr, w=0.30)
        return 1.04 * h
    if ch == "U":
        xl, xr = x + 0.13 * h, x + 0.80 * h
        yc = y + h - 0.34 * h
        _rect(d, xl - t / 2, y, xl + t / 2, yc)
        _rect(d, xr - hr / 2, y, xr + hr / 2, yc)
        arc = [((xl + xr) / 2 + (xr - xl) / 2 * math.cos(math.radians(180 - 180 * k / 60)),
                yc + 0.34 * h * math.sin(math.radians(180 * k / 60))) for k in range(61)]
        _stamp(d, arc, lambda u: hr + (t - hr) * (1 - u) ** 1.7)
        _serif(d, xl, y, h, True, t)
        _serif(d, xr, y, h, True, hr)
        return 0.96 * h
    if ch == "L":
        xs = x + 0.14 * h
        _rect(d, xs - t / 2, y, xs + t / 2, y + h)
        _rect(d, xs - t / 2, y + h - hr, x + 0.64 * h, y + h)
        _rect(d, x + 0.64 * h - hr, y + h - 0.13 * h, x + 0.64 * h, y + h)
        _serif(d, xs, y, h, True, t)
        _serif(d, xs, y + h, h, False, t)
        return 0.60 * h
    if ch == "T":
        xc = x + 0.43 * h
        _rect(d, x + 0.02 * h, y, x + 0.84 * h, y + hr * 1.2)
        _rect(d, x + 0.02 * h, y, x + 0.02 * h + hr, y + 0.12 * h)
        _rect(d, x + 0.84 * h - hr, y, x + 0.84 * h, y + 0.12 * h)
        _rect(d, xc - t / 2, y, xc + t / 2, y + h)
        _serif(d, xc, y + h, h, False, t)
        return 0.88 * h
    if ch == "R":
        xs = x + 0.14 * h
        _rect(d, xs - t / 2, y, xs + t / 2, y + h)
        xb, ry = x + 0.42 * h, 0.255 * h
        bowl = [(xs, y + hr / 2), (xb, y + hr / 2)]
        bowl += [(xb + 0.24 * h * math.cos(math.radians(-90 + 180 * k / 40)), y + ry + ry * math.sin(math.radians(-90 + 180 * k / 40)))
                 for k in range(41)]
        bowl += [(xb, y + 2 * ry), (xs, y + 2 * ry)]
        _stamp(d, bowl, lambda u: hr + (0.9 * t - hr) * math.exp(-((u - 0.5) / 0.20) ** 2))
        d.polygon([(x + 0.34 * h, y + 0.50 * h), (x + 0.34 * h + t * 1.1, y + 0.50 * h), (x + 0.86 * h, y + h),
                   (x + 0.86 * h - t * 1.25, y + h)], fill=255)
        _serif(d, xs, y, h, True, t)
        _serif(d, xs, y + h, h, False, t)
        _serif(d, x + 0.78 * h, y + h, h, False, t * 1.2, w=0.30)
        return 0.90 * h
    if ch == "E":
        xs = x + 0.14 * h
        _rect(d, xs - t / 2, y, xs + t / 2, y + h)
        _rect(d, xs, y, x + 0.70 * h, y + hr * 1.2)
        _rect(d, x + 0.70 * h - hr, y, x + 0.70 * h, y + 0.14 * h)
        _rect(d, xs, y + 0.48 * h, x + 0.58 * h, y + 0.48 * h + hr)
        _rect(d, x + 0.58 * h - hr, y + 0.43 * h, x + 0.58 * h, y + 0.53 * h)
        _rect(d, xs, y + h - hr * 1.2, x + 0.72 * h, y + h)
        _rect(d, x + 0.72 * h - hr, y + h - 0.14 * h, x + 0.72 * h, y + h)
        _serif(d, xs, y, h, True, t)
        _serif(d, xs, y + h, h, False, t)
        return 0.76 * h
    if ch == "Z":
        _rect(d, x + 0.02 * h, y, x + 0.80 * h, y + hr * 1.2)
        _rect(d, x + 0.02 * h, y, x + 0.02 * h + hr, y + 0.12 * h)
        _rect(d, x + 0.02 * h, y + h - hr * 1.2, x + 0.80 * h, y + h)
        _rect(d, x + 0.80 * h - hr, y + h - 0.12 * h, x + 0.80 * h, y + h)
        d.polygon([(x + 0.60 * h, y + hr), (x + 0.80 * h, y + hr), (x + 0.20 * h, y + h - hr), (x + 0.0 * h, y + h - hr)], fill=255)
        return 0.84 * h
    raise ValueError(ch)


def wordmark_mask(word, cap_h):
    """L mask of the word at screen size: cap height cap_h px (drawn at SS x, then reduced)."""
    h = cap_h * SS
    pad = int(h * 0.1)
    m = Image.new("L", (int(h * (len(word) * 1.2 + 1)), h + 2 * pad), 0)
    d = ImageDraw.Draw(m)
    x = pad
    for ch in word:
        x += _glyph(d, ch, x, pad, h) + WM_GAP * h
    m = m.crop(m.getbbox())
    return downsample(m, max(1, m.width // SS), max(1, m.height // SS))


def wordmark(word, cap_h, col, alpha=255):
    mk = wordmark_mask(word, cap_h)
    img = Image.new("RGBA", mk.size, rgba(col, 0))
    img.putalpha(mk.point(lambda v: v * alpha // 255))
    return img


def _feather_w(d, sign, mid, s, ox, oy, ang, length, w0, w1, curve):
    """One tapered feather (base ox, oy; direction ang degrees, 0 = right, y down), mirrored about the canvas centre
    when sign = -1. Returns the centreline in unmirrored canvas px."""
    cl = []
    n = 14
    x, y = ox, oy
    for k in range(n + 1):
        cl.append((x, y))
        a_k = ang + curve * (k / n) ** 2
        x += math.cos(math.radians(a_k)) * length / n
        y += math.sin(math.radians(a_k)) * length / n
    left, right = [], []
    for k, (px, py) in enumerate(cl):
        u = k / n
        w = (w0 * (1 - u) + w1 * u) * (1.0 if u < 0.85 else 1.0 - (u - 0.85) / 0.15 * 0.6) / 2
        a2 = math.radians(ang + curve * u * u)
        nx, ny = -math.sin(a2), math.cos(a2)
        left.append((px + nx * w, py + ny * w))
        right.append((px - nx * w, py - ny * w))

    def X(px):
        return (mid + sign * (px - mid)) * s
    d.polygon([(X(px), py * s) for px, py in left + right[::-1]], fill=255)
    return cl


def bird_layers():
    """The hero: a black vulture, wings raised in a wide V, six long separated primaries per wing, a solid body, a bare
    neck with a small bald head and hooked beak turned to one side, a ruff, talons gripping the top edge of a record
    crate that sits behind the wordmark. Returns (silhouette L, engraving L, overlay RGBA), all at SS x."""
    s = SS
    cw, ch = BIRD_W * s, BIRD_H * s
    sil = Image.new("L", (cw, ch), 0)
    eng = Image.new("L", (cw, ch), 0)
    d = ImageDraw.Draw(sil)
    de = ImageDraw.Draw(eng)
    mid = BIRD_W / 2

    def P_(pts_):
        return [(px * s, py * s) for px, py in pts_]
    lw = max(1, int(s * 0.8))
    for sign in (1, -1):
        def X(px):
            return (mid + sign * (px - mid)) * s

        def Pw(pts_):
            return [(X(mid + dx), py * s) for dx, py in pts_]
        # the arm of the wing: leading edge rising up and out from the shoulder to the wrist, a broad hand, and the
        # trailing edge sweeping back in under the word
        d.polygon(Pw([(12, 38), (60, 29), (110, 20), (158, 10), (190, 3), (203, 12), (211, 32), (209, 50), (180, 57),
                      (140, 63), (92, 69), (44, 72), (12, 66)]), fill=255)
        for k in range(9):                                       # secondaries: the scalloped trailing edge
            xx = 40 + 20 * k
            yy = 72 - k * 2.1
            d.ellipse([X(mid + xx - 11) if sign > 0 else X(mid + xx + 11), (yy - 8) * s,
                       X(mid + xx + 11) if sign > 0 else X(mid + xx - 11), (yy + 6) * s], fill=255)
        # the fingers: six separate primaries springing from the outer edge of the hand, spread like an open hand,
        # tips curling up
        for i, ln in enumerate((52, 66, 76, 80, 72, 58)):
            t_ = i / 5
            bx, by = mid + 182 + 24 * t_, 10 + 36 * t_
            cl = _feather_w(d, sign, mid, s, bx, by, -30 + 9.5 * i, ln, 13.0, 4.2, -9)
            de.line([(X(px), py * s) for px, py in cl[2:-3]], fill=255, width=lw)
        for r in range(1, 5):                                    # engraved covert rows, parallel to the leading edge
            row = [(mid + 30 + 160 * u, 38 - 30 * u + 6.5 * r + 1.2 * math.sin(u * 11 + r)) for u in [j / 30 for j in range(31)]]
            de.line([(X(px), py * s) for px, py in row], fill=255, width=lw)
    # body under the ruff (mostly behind the word), the ruff, the bare neck, the bald head in profile with a hooked beak
    d.polygon(P_([(mid - 34, 34), (mid + 34, 34), (mid + 40, 62), (mid - 40, 62)]), fill=255)
    for k in range(-7, 8):                                                                              # the ruff
        xx = mid + k * 3.4
        d.polygon(P_([(xx - 4, 26 + abs(k) * 0.5), (xx + 4, 26 + abs(k) * 0.5), (xx + k * 0.6, 40)]), fill=255)
    d.ellipse([c_ * s for c_ in (mid - 26, 27, mid + 26, 42)], fill=255)
    d.polygon(P_([(mid - 5, 14), (mid + 7, 14), (mid + 9, 30), (mid - 8, 30)]), fill=255)              # bare neck
    d.ellipse([c_ * s for c_ in (mid - 9, 2, mid + 11, 20)], fill=255)                                  # bald head
    d.polygon(P_([(mid + 6, 5), (mid + 18, 6), (mid + 25, 11), (mid + 25, 18), (mid + 21, 15), (mid + 16, 13),
                  (mid + 8, 16)]), fill=255)                                                             # hooked beak
    cx0, cx1, cy0, cy1 = mid - 122, mid + 122, 57, 96                                                    # the crate, behind the word
    d.rectangle([c_ * s for c_ in (cx0, cy0, cx1, cy1)], fill=255)
    ov = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    cream = (240, 238, 232)
    od.line(P_([(cx0 + 3, cy0 + 1), (cx1 - 3, cy0 + 1)]), fill=cream + (225,), width=max(1, int(s * 1.0)))
    od.line(P_([(cx0 + 3, cy1 - 3), (cx1 - 3, cy1 - 3)]), fill=cream + (140,), width=max(1, int(s * 0.8)))
    for xk in (cx0 + 8, cx1 - 8):
        od.line(P_([(xk, cy0 + 1), (xk, cy1 - 3)]), fill=cream + (140,), width=max(1, int(s * 0.8)))
    nh = 17                                                                                              # milk-crate holes
    for k in range(nh):
        hx = cx0 + 14 + k * (cx1 - cx0 - 28 - 8) / (nh - 1)
        od.rectangle(P_([(hx, 87), (hx + 8, 92)]), fill=cream + (120,))
    od.ellipse([c_ * s for c_ in (mid + 3, 7, mid + 7, 11)], fill=cream + (255,))                       # the eye
    od.line(P_([(mid + 9, 7.5), (mid + 14, 8)]), fill=cream + (150,), width=max(1, int(s * 0.7)))       # the cere line
    return sil, eng, ov


def draw_bird(im):
    """The bird, its engraving and its crate on the face (RGBA), at its place on the screen."""
    sil, eng, ov = bird_layers()
    bird = Image.new("RGBA", sil.size, rgba(BIRD, 0))
    bird.putalpha(sil)
    eng = ImageChops.multiply(eng, sil)
    strokes = Image.new("RGBA", sil.size, (84, 84, 92, 0))
    strokes.putalpha(eng.point(lambda v: int(v * 0.9)))
    bird = Image.alpha_composite(bird, strokes)
    bird = Image.alpha_composite(bird, ov)
    small = downsample(bird, BIRD_W, BIRD_H)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sa = Image.new("RGBA", small.size, (0, 0, 0, 0))
    sa.putalpha(small.getchannel("A").point(lambda v: int(v * 0.22)))
    sh.alpha_composite(sa, (BIRD_X + 2, BIRD_Y + 3))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    im.alpha_composite(small, (BIRD_X, BIRD_Y))


def keylined(im, mask, pos, col=BIRD, grow=5):
    """Black print with a white keyline: mask (L) placed at pos on the RGBA image im."""
    full = Image.new("L", im.size, 0)
    full.paste(mask, pos)
    big = full.filter(ImageFilter.MaxFilter(grow))
    key = Image.new("RGBA", im.size, (255, 255, 255, 0))
    key.putalpha(big.point(lambda v: v * 235 // 255))
    im.alpha_composite(key)
    ink = Image.new("RGBA", im.size, rgba(col, 0))
    ink.putalpha(full)
    im.alpha_composite(ink)


def enclosure(im, x0, y0, w, h, top, bot, radius=24, grain=True, seed=1):
    """Rounded die-cast box: soft drop shadow, matte powder coat (fine grain), a faint top-left edge light."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 4, y0 + 7, x0 + w + 4, y0 + h + 7], radius=radius, fill=(0, 0, 0, 170))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    body = np.array(linear(w, h, top, bot, 100), np.float32)
    if grain:
        rng = np.random.default_rng(seed)
        n = rng.normal(0, 2.2, (h, w)).astype(np.float32)
        body += n[..., None]
    body_im = Image.fromarray(np.clip(body + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body_im, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=(20, 19, 18, 230), width=2)
    hl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([x0 + 2, y0 + 2, x0 + w - 3, y0 + h - 3], radius=radius - 2, outline=(255, 255, 255, 34), width=2)
    hm = Image.new("L", im.size, 0)
    ImageDraw.Draw(hm).polygon([(x0, y0), (x0 + w * 0.8, y0), (x0, y0 + h * 0.6)], fill=255)
    hl.putalpha(ImageChops.multiply(hl.getchannel("A"), hm.filter(ImageFilter.GaussianBlur(40))))
    im.alpha_composite(hl)
    return m


def side_jack(im, x, y, left):
    """A jack's nut on the box side, seen edge-on as in the photo: a tall chrome block standing out past the edge."""
    w, h = 11, 50
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:h * SS, 0:w * SS].astype(np.float32)
    u = xx / (w * SS) if left else 1 - xx / (w * SS)          # 0 at the outer face
    b = 120 + 110 * np.sin(np.clip(u, 0, 1) * math.pi * 0.9 + 0.2) - 40 * u
    b += 26 * np.sin(yy / (h * SS) * math.pi * 6)              # the hex flats catch the light in bands
    arr = np.clip(np.stack([b, b, b * 1.03], -1), 0, 255)
    m = Image.new("L", big.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=3 * SS, fill=255)
    big = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    big.putalpha(m)
    nut = downsample(big, w, h)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    x0 = x - w + 2 if left else x - 2
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 2, y - h // 2 + 4, x0 + w + 2, y + h // 2 + 4], radius=3, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    im.alpha_composite(nut, (x0, y - h // 2))


def crate_mark(d, cx, cy, s, col, fill=None):
    """Our record crate: an open slatted box seen from the front, a record peeking out."""
    w, h = 26 * s, 17 * s
    d.ellipse([cx - 9 * s, cy - h / 2 - 9 * s, cx + 9 * s, cy - h / 2 + 9 * s], outline=rgba(col), width=max(1, int(1.6 * s)))
    d.ellipse([cx - 2.4 * s, cy - h / 2 - 2.4 * s, cx + 2.4 * s, cy - h / 2 + 2.4 * s], fill=rgba(col))
    d.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], fill=rgba(fill or BODY_LO), outline=rgba(col), width=max(1, int(1.8 * s)))
    for k in (-1, 1):
        d.line([(cx + k * w / 6, cy - h / 2), (cx + k * w / 6, cy + h / 2)], fill=rgba(col), width=max(1, int(1.4 * s)))
    d.line([(cx - w / 2, cy), (cx + w / 2, cy)], fill=rgba(col), width=max(1, int(1.2 * s)))


FACE_NAMES = (("GAIN", "FREQ", "VOLUME"), ("BASS", "MIDS", "LPF"))


def draw_face(im):
    x0, y0, w, h = FACE_X, FACE_Y, FACE_W, FACE_H
    cx = x0 + w / 2
    d = ImageDraw.Draw(im, "RGBA")
    for xx in (x0 + 128, x0 + 324):                          # the red dip banks peeking over the top edge
        d.rounded_rectangle([xx, y0 - 6, xx + 160, y0 + 6], radius=3, fill=rgba(DIP_RED))
        d.line([(xx + 4, y0 - 5), (xx + 156, y0 - 5)], fill=rgba(DIP_RED_HI), width=1)
        for k in range(8):
            sx = xx + 14 + k * 19
            d.rectangle([sx, y0 - 3, sx + 9, y0 + 2], fill=rgba(DIP_RED_LO))
    enclosure(im, x0, y0, w, h, BODY_HI, BODY_LO, radius=28, seed=11)
    for jy in JACK_Y:
        side_jack(im, x0, jy, True)
        side_jack(im, x0 + w, jy, False)
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_SEMI, 17)
    for r, ky in enumerate((K1Y, FK2Y)):
        for col in range(3):
            nm = FACE_NAMES[r][col]
            tracked(d, (COLS[col], ky + KNOB // 2 + NAME_DY - (2 if nm == "GAIN" else 0)), nm, lab, rgba(PRINT), track=1.8)
            if nm == "GAIN":
                tracked(d, (COLS[col], ky + KNOB // 2 + NAME_DY + 14), "(RAMP)", font(FONT_SEMI, 15), rgba(PRINT), track=1.2)
    # the outline box round FREQ / MIDS and the mids toggle, and the two bracket lines (BASS -> its toggle on the right
    # side, LPF -> its toggle on the left side)
    d.rounded_rectangle(BOX, radius=12, outline=rgba(PRINT_SOFT, 235), width=2)
    bx = COLS[0] + 68
    d.line([(COLS[0] + KNOB // 2 + 3, FK2Y), (bx, FK2Y), (bx, TOG_Y), (COLS[0] + LEV // 2 + 4, TOG_Y)], fill=rgba(PRINT_SOFT, 235), width=2, joint="curve")
    bx = COLS[2] - 68
    d.line([(COLS[2] - KNOB // 2 - 3, FK2Y), (bx, FK2Y), (bx, TOG_Y), (COLS[2] - LEV // 2 - 4, TOG_Y)], fill=rgba(PRINT_SOFT, 235), width=2, joint="curve")
    jf = font(FONT_SEMI, 15)
    for txt, x, y, ccw in (("MIDI", x0 + 14, JACK_Y[0], True), ("OUT", x0 + 14, JACK_Y[1], True),
                           ("EXP/CV", x0 + w - 13, JACK_Y[0], False), ("IN", x0 + w - 13, JACK_Y[1], False)):
        t = rotated_text(txt, jf, rgba(PRINT), track=1.0, pad=2, ccw=ccw)
        im.alpha_composite(t, (int(x - t.width / 2), int(y - t.height / 2)))
    # the bird, its crate, and the wordmark over it: black print with a white keyline where it crosses the bird
    draw_bird(im)
    wmask = wordmark_mask("VULTUREZ", CAP_H)
    wx, wy = int(cx - wmask.width / 2), int(WORD_Y - wmask.height / 2)
    keylined(im, wmask, (wx, wy))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (wx + wmask.width + 8, wy + 5), "TM", font(FONT_SEMI, 10), rgba(BIRD), track=0.5, anchor="lm")
    smask = Image.new("L", im.size, 0)
    tracked(ImageDraw.Draw(smask), (cx + 2, SUB_Y), "EQ  /  PREAMP  /  FILTER", font(FONT_SEMI, 14), 255, track=3.6)
    keylined(im, smask, (0, 0), grow=3)
    d = ImageDraw.Draw(im, "RGBA")
    cf = font(FONT_SEMI, 17)
    tracked(d, (COLS[0], FS_LABEL_Y), "DRIVE/HOLD", cf, rgba(PRINT), track=2)
    tracked(d, (COLS[2], FS_LABEL_Y), "BYPASS", cf, rgba(PRINT), track=2)
    # our mark where the maker's sits: a line between the footswitches with the crate on it
    my = 596
    d.line([(COLS[0] + FS // 2 + 8, my), (COLS[1] - 22, my)], fill=rgba(PRINT_SOFT, 230), width=2)
    d.line([(COLS[1] + 22, my), (COLS[2] - FS // 2 - 8, my)], fill=rgba(PRINT_SOFT, 230), width=2)
    crate_mark(d, COLS[1], my - 1, 0.72, PRINT_SOFT)
    tracked(d, (COLS[1], 611), "GREASYCRATEZ", font(FONT_SEMI, 15), rgba(PRINT_SOFT, 235), track=2.0)


# The small words round the hidden knobs: what the two ends of the travel do
TITLE_Y = 277                 # the captions over the hidden toggles
HID_NAMES = (("RAMP", "CLOCK DIV"), ("EXPRESSION", "DRIVE TONE"), ("SPREAD", None))
HID_PARAMS = (("Ramp", "Clock Div"), ("Expression", "Drive Tone"), ("Spread", None))
HID_ENDS = {"RAMP": ("20 S", "0.1 S"), "EXPRESSION": ("HEEL", "TOE"), "DRIVE TONE": ("-4 dB", "+4 dB"),
            "SPREAD": ("OFF", "FULL"), "CLOCK DIV": ("4 BAR", "16TH")}
HID_TOGGLES = ("MPC SYNC", "EXP PEDAL", None)
PHASE = (1092, 168, 1246, 300)  # the bounce-phase picture under SPREAD (x0, y0, x1, y1)


def _scope_glass(im, box):
    sx0, sy0, sx1, sy1 = box
    glass = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glass).rounded_rectangle([sx0, sy0, sx1, sy1], radius=10, fill=(11, 14, 15, 255), outline=(0, 0, 0, 255), width=2)
    im.alpha_composite(glass)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([sx0 - 1, sy0 - 1, sx1 + 1, sy1 + 1], radius=11, outline=rgba(LIME, 120), width=1)
    for k in range(1, 6):                                             # a faint graticule
        gx = sx0 + (sx1 - sx0) * k / 6
        d.line([(gx, sy0 + 6), (gx, sy1 - 6)], fill=rgba(LIME, 13), width=1)
    for k in range(1, 4):
        gy = sy0 + (sy1 - sy0) * k / 4
        d.line([(sx0 + 6, gy), (sx1 - 6, gy)], fill=rgba(LIME, 13), width=1)
    return d


def hidden_panel(im, lit):
    """The right half: what the pedal keeps out of sight (the RAMP time, the expression jack, preset saving) and what we
    added (DRIVE TONE, SPREAD, the MPC's clock). Same rows as the face."""
    x0, y0, w, h = HID_X, FACE_Y, HID_W, FACE_H
    enclosure(im, x0, y0, w, h, HID_TOP, HID_BOT, radius=24, seed=23)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0 + 8, y0 + 8, x0 + w - 9, y0 + h - 9], radius=17, outline=rgba(INK, 110), width=1)
    sp = rotated_text("HIDDEN OPTIONS", font(FONT_SEMI, 17), rgba(LIME if lit else INK_SOFT), track=4.0, pad=2)
    im.alpha_composite(sp, (int(SPINE_X - sp.width / 2), int(150 - sp.height / 2)))
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_SEMI, 18)
    note = font(FONT_SEMI, 15)
    for col, rows in enumerate(HID_NAMES):
        for name, ky in zip(rows, (K1Y, K2Y)):
            if not name:
                continue
            tracked(d, (HCOLS[col], ky + KNOB // 2 + NAME_DY), name, lab, rgba(INK), track=1.4 if len(name) > 8 else 1.8)
            lo, hi = HID_ENDS[name]
            for sgn, word, anc in ((-1, lo, "rm"), (1, hi, "lm")):
                tracked(d, (HCOLS[col] + sgn * (KNOB / 2 - 2), ky + 30), word, note, rgba(NOTE), track=0.6, anchor=anc)
    for cx, t in zip(HCOLS, HID_TOGGLES):
        if t:
            tracked(d, (cx, TITLE_Y), t, lab, rgba(INK), track=1.8)
    for dx in ((HCOLS[0] + HCOLS[1]) // 2, (HCOLS[1] + HCOLS[2]) // 2):
        for yy in range(26, 396, 9):
            d.ellipse([dx - 1, yy, dx + 1, yy + 2], fill=rgba(INK, 120))
    for xx in range(x0 + 26, x0 + w - 24, 9):
        d.ellipse([xx, 402, xx + 2, 404], fill=rgba(INK, 120))
    # SPREAD's partner: the bounce-phase picture (left channel solid, right channel a phase behind)
    px0, py0, px1, py1 = PHASE
    tracked(d, ((px0 + px1) / 2, py0 - 16), "BOUNCE PHASE", mont(14, "ExtraBold"), rgba(LIME), track=2.4)
    d = _scope_glass(im, PHASE)
    ymid, amp = (py0 + py1) / 2, (py1 - py0) / 2 - 20
    n = 120
    tri = lambda u: 1 - abs(((u * 2.0) % 2.0) - 1) * 2          # a triangle in -1..1, period 0.5
    ptsl = [(px0 + 12 + (px1 - px0 - 24) * k / n, ymid - amp * tri(k / n * 1.0)) for k in range(n + 1)]
    ptsr = [(px0 + 12 + (px1 - px0 - 24) * k / n, ymid - amp * tri(k / n * 1.0 - 0.125)) for k in range(n + 1)]
    d.line(ptsr, fill=rgba(NOTE, 150), width=2, joint="curve")
    d.line(ptsl, fill=rgba(WORD), width=3, joint="curve")
    tracked(d, (px0 + 12, py1 - 12), "L", note, rgba(WORD), track=0, anchor="lm")
    tracked(d, (px0 + 32, py1 - 12), "R behind", note, rgba(NOTE), track=0.4, anchor="lm")
    # the bottom strip: SAVE L and SAVE R (on the pedal: hold both footswitches), the EQ breakdown between them
    for cx, t in ((HCOLS[0], "LEFT SLOT"), (HCOLS[2], "RIGHT SLOT")):
        tracked(d, (cx, SAVE_Y - SAVE // 2 - 20), t, lab, rgba(INK), track=1.8)
    sx0, sy0, sx1, sy1 = SCOPE
    tracked(d, ((sx0 + sx1) / 2, sy0 - 15), "EQ BREAKDOWN", mont(15, "ExtraBold"), rgba(LIME), track=2.6)
    d = _scope_glass(im, SCOPE)
    gx0, gx1, gy0, gy1 = sx0 + 12, sx1 - 12, sy0 + 26, sy1 - 22
    db_lo, db_hi = -18.0, 12.0
    fx = lambda f: gx0 + (gx1 - gx0) * math.log(f / 50.0) / math.log(10000.0 / 50.0)
    dy = lambda v: gy1 - (gy1 - gy0) * (max(db_lo, min(db_hi, v)) - db_lo) / (db_hi - db_lo)
    for xx in range(int(gx0), int(gx1), 8):
        d.line([(xx, dy(0)), (xx + 3, dy(0))], fill=rgba(INK, 120), width=1)          # the 0 dB line
    tiny = font(FONT_SEMI, 13)
    for f, t in ((100, "100"), (1000, "1k"), (10000, "10k")):
        d.line([(fx(f), gy1 + 2), (fx(f), gy1 + 7)], fill=rgba(INK_SOFT, 200), width=1)
        tracked(d, (fx(f) - (0 if f < 10000 else 8), sy1 - 9), t, tiny, rgba(INK_SOFT), track=0.4)
    curves = (
        (C_BASS, lambda f: 8.0 / (1.0 + (f / 180.0) ** 2)),
        (C_MIDS, lambda f: 10.0 * math.exp(-(math.log(f / 1000.0) / 0.6) ** 2)),
        (C_LPF, lambda f: -10.0 * math.log10(1.0 + (f / 3500.0) ** 4)),
    )
    for col, fn in curves:
        pts = [(fx(50.0 * (200.0 ** (k / 100.0))), dy(fn(50.0 * (200.0 ** (k / 100.0))))) for k in range(101)]
        d.line(pts, fill=rgba(col), width=3, joint="curve")
    tracked(d, (sx0 + 12, sy0 + 13), "BASS", tiny, rgba(C_BASS), track=1.0, anchor="lm")
    tracked(d, ((sx0 + sx1) / 2, sy0 + 13), "MIDS", tiny, rgba(C_MIDS), track=1.0)
    tracked(d, (sx1 - 12, sy0 + 13), "LPF", tiny, rgba(C_LPF), track=1.0, anchor="rm")
    tracked(d, (x0 + w / 2, 597), "DRIVE TONE   SPREAD   MPC SYNC   CLOCK DIV   RAMP knob  are ours, not on the pedal",
            font(FONT_MED, 15), rgba(INK_SOFT), track=0.5)


def draw_pedal_tab(hidden_lit):
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_face(im)
    hidden_panel(im, hidden_lit)
    return im


# --- DIPS: the back edge, as in the photo ---------------------------------------------------------------------------
DIP_W, DIP_H, DIP_PITCH = 46, 96, 56
DIP_Y = 268
# (bank title, params left to right, labels). The left bank is ON / OFF (as on the pedal's back edge), the right RISE / FALL
DIP_BANKS = [
    ("ON / OFF", ["Ramp Freq", "Ramp Volume", "Ramp Bass", "Ramp Mids", "Ramp LPF", "Bounce", "Buffer", "MoToByp"],
     ["Freq", "Volume", "Lows", "Mids", "LPF", "Bounce", "Buffer", "MoToByp"]),
    ("RISE / FALL", ["Dir Freq", "Dir Volume", "Dir Bass", "Dir Mids", "Dir LPF", "Drive Mode", "Reset Mode", "Sweep"],
     ["Freq", "Volume", "Lows", "Mids", "LPF", "Drive", "Reset", "Sweep"]),
]
# The slider is UP for "on" / "rise" / H / T. The Dir switches are 0 = Rise, so their "on" (1 = Fall) image is DOWN;
# Reset Mode is 0 = Hold, which is UP.
UP_WHEN_ON = {p for _, ps, _ in DIP_BANKS for p in ps if not p.startswith("Dir ") and p != "Reset Mode"}
BLOCK_W = 8 * DIP_PITCH + 18
BLOCK_X = [168, 168 + BLOCK_W + 60]


def dip_x(bank, k):
    return BLOCK_X[bank] + 9 + k * DIP_PITCH + (DIP_PITCH - DIP_W) // 2


DIP_NOTES = [
    ("FREQ ... LPF", "left bank: on = the knob ramps or follows expression.  Right bank: rise or fall"),
    ("BOUNCE", "On: ramps back and forth.  Off: one ramp, then holds"),
    ("BUFFER", "No effect here: the pedal's own buffered-bypass option"),
    ("MOTOBYP", "Momentary bypass on the pedal; the touch screen latches"),
    ("DRIVE", "Up (H): the DRIVE key is a latching HOLD.  Down (D): it switches the drive stage"),
    ("RESET", "Up (H): the ramp runs while the key is held.  Down (R): it restarts on press"),
    ("SWEEP", "Up (T): knob .. full.  Down (B): 0 .. knob"),
]


def draw_dips_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, (24, 23, 26), (9, 9, 11), 90).convert("RGBA"))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (W / 2, 24), "THE BACK EDGE", mont(18, "ExtraBold"), rgba(LIME), track=2)
    tracked(d, (W / 2, 46), "dip switches as on the pedal (seen from behind)  -  saved with each preset", font(FONT_MED, 15),
            rgba(INK_SOFT), track=0.6)
    lab = font(FONT_SEMI, 18)
    for b, (bank, _, legends) in enumerate(DIP_BANKS):
        bx = BLOCK_X[b]
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([bx + 4, DIP_Y - 16 + 8, bx + BLOCK_W + 4, DIP_Y + DIP_H + 18 + 8], radius=6, fill=(0, 0, 0, 160))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        body = linear(BLOCK_W, DIP_H + 34, DIP_RED_HI, DIP_RED, 90).convert("RGBA")
        m = Image.new("L", body.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, body.size[0] - 1, body.size[1] - 1], radius=6, fill=255)
        im.paste(body, (bx, DIP_Y - 16), m)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([bx, DIP_Y - 16, bx + BLOCK_W - 1, DIP_Y + DIP_H + 17], radius=6, outline=rgba(DIP_RED_LO), width=2)
        for k in range(8):
            x = dip_x(b, k)
            tracked(d, (x + DIP_W / 2, DIP_Y - 7), str(8 - k), font(FONT_SEMI, 13), (255, 220, 214, 220), track=0)
            t = rotated_text(legends[k], lab, rgba(INK), track=1.0)
            im.alpha_composite(t, (int(x + DIP_W / 2 - t.width / 2), DIP_Y - 36 - t.height))
        d = ImageDraw.Draw(im, "RGBA")
        # the bracket over the first five switches (the ones expression or ramp can move), as printed on the back
        p0 = dip_x(b, 0) + DIP_W / 2
        p1 = dip_x(b, 4) + DIP_W / 2
        ytop = DIP_Y - 36 - 76
        d.line([(p0 - 8, ytop), (p1 + 8, ytop)], fill=rgba(INK, 220), width=2)
        for k in range(0, 5):
            xx = dip_x(b, k) + DIP_W / 2
            d.line([(xx, ytop), (xx, ytop + 10)], fill=rgba(INK, 220), width=2)
        # the printed box over the bracket
        ey = ytop - 34
        xm = (p0 + p1) / 2
        d.rounded_rectangle([xm - 138, ey - 15, xm + 138, ey + 15], radius=6, outline=rgba(INK, 220), width=2)
        tracked(d, (xm, ey), "Expression or Ramp Parameters", font(FONT_SEMI, 17), rgba(INK), track=0.8)
        d.line([(xm, ey + 15), (xm, ytop)], fill=rgba(INK, 200), width=2)
        # side box: on / off (left bank, at its left) and rise / fall (right bank, at its right); the first word is the top
        if b == 0:
            sx = bx - 70
            words = ("on", "off")
        else:
            sx = bx + BLOCK_W + 14
            words = ("rise", "fall")
        d.rounded_rectangle([sx, DIP_Y + 2, sx + 56, DIP_Y + DIP_H - 2], radius=6, outline=rgba(INK, 220), width=2)
        tracked(d, (sx + 28, DIP_Y + 26), words[0], font(FONT_SEMI, 18), rgba(INK), track=1)
        tracked(d, (sx + 28, DIP_Y + DIP_H - 26), words[1], font(FONT_SEMI, 18), rgba(INK), track=1)
        tracked(d, (bx + BLOCK_W / 2, DIP_Y + DIP_H + 40), bank, mont(16, "ExtraBold"), rgba(LIME), track=2)
    # the tap legend under the right bank's last three switches: up / down
    for k, (a, b_) in zip((5, 6, 7), (("H", "D"), ("H", "R"), ("T", "B"))):
        xx = dip_x(1, k) + DIP_W / 2
        tracked(d, (xx, DIP_Y + DIP_H + 62), "%s / %s" % (a, b_), font(FONT_SEMI, 15), rgba(INK, 235), track=0.8)
    tracked(d, (dip_x(1, 5) - 38, DIP_Y + DIP_H + 62), "up / down", font(FONT_MED, 15), rgba(INK_SOFT), track=0.5, anchor="rm")
    nf, bf = font(FONT_MED, 15), font(FONT_SEMI, 15)
    y0 = DIP_Y + DIP_H + 92
    for i, (k, txt) in enumerate(DIP_NOTES):
        col, row = i // 4, i % 4
        x = 24 + col * 628
        y = y0 + row * 22
        d.text((x, y), k, font=bf, fill=rgba(LIME))
        d.text((x + 126, y), txt, font=nf, fill=rgba(INK, 235))
    return im


# --- MIDI -----------------------------------------------------------------------------------------------------------
MIDI_ROW_Y = 150
MIDI_X = [150, 380, 610]


def draw_midi_tab():
    im = Image.new("RGBA", (W, HT), (0, 0, 0, 255))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    enclosure(im, 10, 6, 740, HT - 12, HID_TOP, HID_BOT, radius=22, seed=5)
    enclosure(im, 768, 6, 502, HT - 12, OUT_TOP, OUT_BOT, radius=18, seed=6)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (380, 32), "MIDI  &  TEMPO", mont(19, "ExtraBold"), rgba(LIME), track=2)
    lab = font(FONT_SEMI, 17)
    for x, n in zip(MIDI_X, ("EXPRESSION", "CLOCK DIV", "MIDI CH")):
        tracked(d, (x, MIDI_ROW_Y + KNOB // 2 + NAME_DY), n, lab, rgba(INK), track=1.4)
    d.rounded_rectangle([40, 76, 720, 268], radius=10, outline=rgba(LIME, 200), width=2)
    cap = font(FONT_SEMI, 17)
    for (x, y, t) in ((150, 300, "MPC TEMPO (SYNC)"), (150, 400, "EXPRESSION PEDAL"), (520, 300, "SAVE PRESET SLOT")):
        tracked(d, (x, y), t, cap, rgba(INK), track=1.6)
    crate_mark(d, 590, 440, 1.6, LIME, fill=HID_BOT)
    tiny = font(FONT_MED, 15)
    notes = ["Follow: RAMP and the clocked ramps lock to the MPC's tempo at CLOCK DIV while the song plays.",
             "Exp On: EXPRESSION moves the knobs whose left-bank dip is on, between their",
             "knob position and the heel / toe setting of the right-bank dip.",
             "Save stores the current settings in the preset toggle's L or R slot (the toggle recalls them)."]
    for i, t in enumerate(notes):
        d.text((24, 518 + i * 22), t, font=tiny, fill=rgba(INK, 220))
    tracked(d, (1019, 30), "PEDAL CC CHART", mont(18, "ExtraBold"), rgba(LIME), track=2)
    tracked(d, (1019, 52), "MIDI channel 2 by default (the MIDI CH knob)", font(FONT_MED, 14), rgba(INK_SOFT), track=0.6)
    rows = [("14", "GAIN"), ("15", "FREQ"), ("16", "VOLUME"), ("17", "BASS"), ("18", "MIDS"), ("19", "LPF"),
            ("20", "RAMP (ours)"), ("21", "BASS TOGGLE 1-3"), ("22", "MIDS TOGGLE 1-3"), ("23", "LPF TOGGLE 1-3"),
            ("100", "EXPRESSION"), ("102", "BYPASS"), ("103", "BYPASS + DRIVE")]
    cf, nf = font(FONT_SEMI, 15), font(FONT_MED, 15)
    for i, (c, n) in enumerate(rows):
        col, row = i // 9, i % 9
        x = 786 + col * 244
        y = 78 + row * 56
        d.rounded_rectangle([x, y, x + 54, y + 26], radius=6, fill=rgba(LIME))
        tracked(d, (x + 27, y + 13), c, cf, rgba(DARK), track=0.5)
        d.text((x + 62, y + 4), n, font=nf, fill=rgba(INK, 230))
    d.text((1030, 78 + 4 * 56 + 30), "103: value 127 / 85 / 45 / 0", font=nf, fill=rgba(INK_SOFT))
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def face_widgets():
    """PEDAL / HIDDEN tabs (the same screen)."""
    wg = []
    face_knobs = (("Gain", "Bass"), ("Freq", "Mids"), ("Volume", "LPF"))
    for col in range(3):
        for r, ky in enumerate((K1Y, FK2Y)):
            wg.append(dict(kind="knob", param=face_knobs[col][r], cx=COLS[col], cy=ky, size=KNOB, strip="knob_face.png", dark=True))
    for col, (p, strip) in enumerate((("Bass Tog", "lev_bass.png"), ("Mids Tog", "lev_mids.png"), ("LPF Tog", "lev_lpf.png"))):
        wg.append(dict(kind="lever", param=p, cx=COLS[col], top=TOG_Y - LEV // 2, w=CELL_W, h=LEV_H, strip=strip, frames=3))
    wg.append(dict(kind="lever", param="Preset", cx=COLS[1], top=PRE_Y - PRE // 2, w=PRE, h=PRE, strip="lev_preset.png", frames=3))
    wg.append(dict(kind="led", param="Drive", cx=COLS[0], cy=LED_Y, size=LEDS, strip="led_drive.png", frames=2))
    wg.append(dict(kind="led", param="Preset", cx=COLS[1], cy=LED_Y, size=LEDS, strip="led_preset.png", frames=3))
    wg.append(dict(kind="led", param="Engage", cx=COLS[2], cy=LED_Y, size=LEDS, strip="led_eng.png", frames=2))
    wg.append(dict(kind="stomp", param="Drive", cx=COLS[0], cy=FS_Y, size=FS))
    wg.append(dict(kind="stomp", param="Engage", cx=COLS[2], cy=FS_Y, size=FS))
    for col, ps in enumerate(HID_PARAMS):
        for p, ky in zip(ps, (K1Y, K2Y)):
            if p:
                wg.append(dict(kind="knob", param=p, cx=HCOLS[col], cy=ky, size=KNOB, strip="knob_face.png"))
    for col, (p, strip) in enumerate((("MIDI Clock", "lev_sync.png"), ("Exp Active", "lev_exp.png"))):
        wg.append(dict(kind="lever", param=p, cx=HCOLS[col], top=TOG_Y - LEV // 2, w=CELL_W, h=LEV_H, strip=strip, frames=2))
    wg.append(dict(kind="button", param="Save Left", cx=HCOLS[0], cy=SAVE_Y, size=SAVE, on="btn_savel_on.png", off="btn_savel_off.png"))
    wg.append(dict(kind="button", param="Save Right", cx=HCOLS[2], cy=SAVE_Y, size=SAVE, on="btn_saver_on.png", off="btn_saver_off.png"))
    return wg


def dips_widgets():
    wg = []
    for b, (_, params, _) in enumerate(DIP_BANKS):
        for k, p in enumerate(params):
            wg.append(dict(kind="dip", param=p, x=dip_x(b, k), y=DIP_Y, w=DIP_W, h=DIP_H, up_on=p in UP_WHEN_ON))
    return wg


def midi_widgets():
    wg = []
    for x, p in zip(MIDI_X, ("Expression", "Clock Div", "MIDI Ch")):
        wg.append(dict(kind="knob", param=p, cx=x, cy=MIDI_ROW_Y, size=KNOB, strip="knob_face.png"))
    for k, t in enumerate(("IGNORE", "FOLLOW")):
        wg.append(dict(kind="pill", param="MIDI Clock", idx=k, n=2, x=40 + k * 122, y=322, w=114, h=40, img="pill_mc_%d" % k, text=t))
    wg.append(dict(kind="pill", param="Exp Active", idx=1, n=1, x=96, y=422, w=104, h=40, img="pill_exp", text="EXP ON"))
    wg.append(dict(kind="pill", param="Save Left", idx=1, n=1, x=420, y=322, w=96, h=44, img="pill_savel", text="SAVE L"))
    wg.append(dict(kind="pill", param="Save Right", idx=1, n=1, x=526, y=322, w=96, h=44, img="pill_saver", text="SAVE R"))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def kname(wd):
    return "knob_%s_%d%s" % (wd["strip"].split(".")[0], wd["size"], "_d" if wd.get("dark") else "")


def knob_cell_def(strip, size, dark=False):
    """Knob + value readout. The cell is the knob plus a value strip below it (the printed name is in the background).
    dark: the value text is dark grey (for the white pedal face), else light (the dark panels)."""
    w, h = CELL_W, size + (FACE_PDY if dark else PILL_DY) + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(PRINT if dark else INK), 17.0),
                      "%d %d %d %d" % ((w - PILL_W) // 2, size + (FACE_PDY if dark else PILL_DY), PILL_W, VAL_H), "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def lever_def(strip, w, h, frames):
    children = [focus_child(w, h),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def strip_def(strip, w, h, frames):
    """The STEPS display: a film strip you can drag, with the pattern's name below it."""
    children = [focus_child(w, h + 24),
                entry("strip", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (w, h), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(LIME), 18.0), "0 %d %d %d" % (h + 2, w, 22), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + (FACE_PDY if wd.get("dark") else PILL_DY) + VAL_H
    if k == "lever":
        return wd["cx"] - wd["w"] // 2, wd["top"], wd["w"], wd["h"]
    if k in ("stomp", "button", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    if k == "strip":
        return wd["x"], wd["y"], wd["w"], wd["h"] + 24
    return wd["x"], wd["y"], wd["w"], wd["h"]


def build_tui(widgets_by_tab, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff141312"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))

    def children_for(widgets):
        ch = []
        for wd in widgets:
            p = wd["param"]
            remap = [("Data", H(p))]
            k = wd["kind"]
            x, y, w, h = widget_box(wd)
            if k == "knob":
                ch.append(entry(p, kname(wd), obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k == "lever":
                ch.append(entry(p + " lever", "lever_%s" % wd["strip"].split(".")[0], obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k == "strip":
                ch.append(entry(p + " strip", "strip_%s" % wd["strip"].split(".")[0], obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
            elif k == "pill":
                bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                                "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k in ("stomp", "button"):
                on, off = (("stomp_on.png", "stomp_off.png") if k == "stomp" else (wd["on"], wd["off"]))
                ch.append(entry(p, "Button", button_data(on, off, 1, 1), "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "led":
                strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                            ("numFrames", wd["frames"]), ("handleName", "Data"))
                ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
            elif k == "dip":
                on, off = ("dip_up.png", "dip_down.png") if wd["up_on"] else ("dip_down.png", "dip_up.png")
                ch.append(entry(p, "Button", button_data(on, off, 1, 1), "%d %d %d %d" % (x, y, w, h), "No", "Hide", "Always", remap=remap))
        return ch

    tabs = []
    specs = [("PEDAL", 0, "bg_pedal.png", widgets_by_tab["face"], pedal_qrects()),
             ("HIDDEN", 1, "bg_hidden.png", widgets_by_tab["face"], hidden_qrects()),
             ("DIPS", 2, "bg_dips.png", widgets_by_tab["dips"], [dip_qrect(g) for g in range(4)]),
             ("MIDI", 3, "bg_midi.png", widgets_by_tab["midi"], [midi_qrect()])]
    for name, fk, bg, widgets, rects in specs:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", 0),
                        ("componentDefinition", component_definition([], children_for(widgets), bgc, bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 4), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, ch in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(ch))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


# Q-Link columns (one bank per column, Bank Direction "Column": each column read top to bottom)
FACE_COLS = [["Gain", "Bass", "Bass Tog"], ["Freq", "Mids", "Mids Tog"], ["Volume", "LPF", "LPF Tog"],
             ["Drive", "Preset", "Engage"]]
HID_COLS = [["Ramp", "Clock Div", "MIDI Clock"], ["Expression", "Drive Tone", "Exp Active"], ["Spread"]]
COL_TOP = K1Y - KNOB // 2 - 6
COL_BOT = TOG_Y - LEV // 2 + LEV_H + 6


def pedal_qrects():
    """One frame per strip of the pedal. B and C share the edge between them (the shape title is split round it); the
    jack labels stay outside A and C. The fourth frame is the footswitch strip."""
    mid = COLS[1] + QHALF
    a = (COLS[0] - (QHALF - 10), COLS[0] + (QHALF - 10))
    b = (COLS[1] - (QHALF - 10), mid)
    c = (mid, COLS[2] + (QHALF - 10))
    rects = ["%d %d %d %d" % (l, COL_TOP, r - l, COL_BOT - COL_TOP) for l, r in (a, b, c)]
    l, r = COLS[0] - 60, COLS[2] + 60
    t, btm = LED_Y - LEDS // 2 - 3, FS_Y + FS // 2 + 3
    return rects + ["%d %d %d %d" % (l, t, r - l, btm - t)]


def hidden_qrects():
    rects = ["%d %d %d %d" % (cx - HHALF, COL_TOP, 2 * HHALF, COL_BOT - COL_TOP) for cx in HCOLS[:2]]
    bot = K1Y + KNOB // 2 + PILL_DY + VAL_H + 6
    return rects + ["%d %d %d %d" % (HCOLS[2] - HHALF, COL_TOP, 2 * HHALF, bot - COL_TOP)]


def dip_qrect(g):
    b, k0 = g // 2, (g % 2) * 4
    x0 = dip_x(b, k0) - 6
    x1 = dip_x(b, k0 + 3) + DIP_W + 6
    return "%d %d %d %d" % (x0, DIP_Y - 6, x1 - x0, DIP_H + 12)


def midi_qrect():
    x0 = MIDI_X[0] - CELL_W // 2 - 6
    x1 = MIDI_X[2] + CELL_W // 2 + 6
    y0 = MIDI_ROW_Y - KNOB // 2 - 6
    return "%d %d %d %d" % (x0, y0, x1 - x0, KNOB + PILL_DY + VAL_H + 12)


def build_qlinks():
    def qmap_rows(rows):
        m = {}
        for r, params in enumerate(rows):
            for c, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    def qmap_cols(cols):
        """Column c of the 4 x 4 grid, read top to bottom (Q-Links 13, 9, 5, 1 for the first)."""
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    dips = [DIP_BANKS[0][1][0:4], DIP_BANKS[0][1][4:8], DIP_BANKS[1][1][0:4], DIP_BANKS[1][1][4:8]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(HID_COLS))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(dips))),
               obj(("Tab", 4), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols([["Expression", "Clock Div", "MIDI Ch"]]))),
               obj(("Tab", 5), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap_cols([["Volume", "Gain", "Freq", "Bass"], ["Mids", "LPF", "Bass Tog", "Mids Tog"],
                      ["LPF Tog", "Drive", "Ramp", "Expression"], ["Drive Tone", "Spread", "Engage", "Clock Div"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Volume": 56, "Gain": 40, "Freq": 64, "Bass": 52, "Mids": 88, "LPF": 96, "Bass Tog": 1, "Mids Tog": 1, "LPF Tog": 0,
        "Drive": 0, "Preset": 1, "Engage": 1, "Ramp": 64, "Clock Div": 6, "MIDI Clock": 0, "Expression": 0, "Exp Active": 0,
        "Drive Tone": 64, "Spread": 30, "Ramp Freq": 1, "Ramp Mids": 1, "Bounce": 1, "Dir LPF": 1, "Drive Mode": 1, "MIDI Ch": 2}
KNOB_RANGE = {"MIDI Ch": (1, 16)}
DEMO_TEXT = {"Volume": "+0.0 dB", "Gain": "+6.3 dB", "Freq": "1.25 kHz", "Bass": "+3.1 dB", "Mids": "+7.3 dB", "LPF": "8.2 kHz",
             "Ramp": "1.4 s", "Spread": "24 %", "Drive Tone": "0.0 dB", "Clock Div": "Eighth", "Expression": "0", "MIDI Ch": "2"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    lo, hi = KNOB_RANGE.get(p, (0, 127))
    return (v - lo) / (hi - lo)


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=()):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        x, y, w, h = widget_box(wd)
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["cx"], y + s + (FACE_PDY if wd.get("dark") else PILL_DY) + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf,
                    rgba(PRINT if wd.get("dark") else INK), track=0.5)
        elif k in ("lever", "strip"):
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (x, y))
        elif k == "pill":
            on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"] if wd["n"] > 1 else norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (x, y))
        elif k in ("stomp", "button"):
            on = norm_of(p) >= 0.5
            img = assets["stomp_on.png" if on else "stomp_off.png"] if k == "stomp" else assets[wd["on"] if on else wd["off"]]
            im.alpha_composite(img, (x, y))
        elif k == "led":
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (x, y))
        elif k == "dip":
            on = DEMO.get(p, 0)
            up = (on and wd["up_on"]) or (not on and not wd["up_on"])
            im.alpha_composite(assets["dip_up.png" if up else "dip_down.png"], (x, y))
    for qr in qrects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        # Tap Div's label follows the MODE dip (S B H or tap divisions), so only the count must agree there
        n = p["name"]
        if n in CHOICES and p.get("choices"):
            if (p["choices"] != CHOICES[n]) if n != "Tap Div" else (len(p["choices"]) != len(CHOICES[n])):
                sys.exit("make_skin: choices of %s differ: %s" % (n, p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB))
    save("lev_bass.png", lever_strip("bass", [-1, 0, 1]))
    save("lev_mids.png", lever_strip("mids", [-1, 0, 1]))
    save("lev_lpf.png", lever_strip("lpf", [-1, 0, 1]))
    save("lev_sync.png", lever_strip("sync", [-1, 1], ink=INK))
    save("lev_exp.png", lever_strip("exp", [-1, 1], ink=INK))
    save("lev_preset.png", small_lever_strip(PRE, [-1, 0, 1]))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led_drive.png", led_strip(LEDS, [GREEN_LED, RED_LED]))
    save("led_eng.png", led_strip(LEDS, [None, GREEN_LED]))
    save("led_preset.png", led_strip(LEDS, [RED_LED, None, RED_LED]))
    for wd in face_widgets() + midi_widgets():
        if wd["kind"] == "pill":
            momentary = wd["param"] in ("Save Left", "Save Right")
            save(wd["img"] + "_on.png", pill_button(wd["text"], not momentary, wd["w"], wd["h"], LIME, sub=wd.get("sub")))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], LIME, sub=wd.get("sub")))
    for side in "LR":
        save("btn_save%s_on.png" % side.lower(), round_button(SAVE, "SAVE " + side, True, fpx=18))
        save("btn_save%s_off.png" % side.lower(), round_button(SAVE, "SAVE " + side, False, fpx=18))
    save("dip_down.png", dip_switch(True, DIP_W, DIP_H))
    save("dip_up.png", dip_switch(False, DIP_W, DIP_H))

    def pill_img(pw, rgba_):
        big = Image.new("RGBA", (pw * SS, VAL_H * SS), (0, 0, 0, 0))
        ImageDraw.Draw(big).rounded_rectangle([0, 0, pw * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=rgba_)
        return downsample(big, pw, VAL_H)

    bg_pedal, bg_hidden = draw_pedal_tab(False), draw_pedal_tab(True)
    bg_dips, bg_midi = draw_dips_tab(), draw_midi_tab()
    # Value slots are printed into the backgrounds (an Image widget under the value label was not drawn on the MPC):
    # a small engraved window in the paint
    for bg, widgets in ((bg_pedal, face_widgets()), (bg_hidden, face_widgets()), (bg_midi, midi_widgets())):
        for wd in widgets:
            if wd["kind"] == "knob":
                x = wd["cx"] - PILL_W // 2
                y = wd["cy"] - wd["size"] // 2 + wd["size"] + (FACE_PDY if wd.get("dark") else PILL_DY)
                bg.alpha_composite(pill_img(PILL_W, (0, 0, 0, 22) if wd.get("dark") else (0, 0, 0, 120)), (x, y))
                if not wd.get("dark"):
                    ImageDraw.Draw(bg, "RGBA").line([(x + 8, y + VAL_H), (x + PILL_W - 8, y + VAL_H)], fill=(255, 255, 255, 26), width=1)
    for n, im in (("bg_pedal.png", bg_pedal), ("bg_hidden.png", bg_hidden), ("bg_dips.png", bg_dips), ("bg_midi.png", bg_midi)):
        im.convert("RGB").save(os.path.join(a.out, n), optimize=True)

    # BENT page: the circuit-bent board (tools/bent_board.py + tools/bent_spec.py)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in face_widgets() + midi_widgets():
        if wd["kind"] == "knob":
            cell_defs.setdefault(kname(wd), knob_cell_def(wd["strip"], wd["size"], wd.get("dark", False)))
        if wd["kind"] == "lever":
            name = "lever_%s" % wd["strip"].split(".")[0]
            cell_defs.setdefault(name, lever_def(wd["strip"], wd["w"], wd["h"], wd["frames"]))
        if wd["kind"] == "strip":
            name = "strip_%s" % wd["strip"].split(".")[0]
            cell_defs.setdefault(name, strip_def(wd["strip"], wd["w"], wd["h"], wd["frames"]))
    tui = build_tui({"face": face_widgets(), "dips": dips_widgets(), "midi": midi_widgets()}, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, bg, wg, qr in (("PEDAL", bg_pedal, face_widgets(), pedal_qrects()),
                                 ("HIDDEN", bg_hidden, face_widgets(), hidden_qrects()),
                                 ("DIPS", bg_dips, dips_widgets(), [dip_qrect(0)]),
                                 ("MIDI", bg_midi, midi_widgets(), [midi_qrect()])):
            render_preview(bg, wg, assets, qr).convert("RGB").save(os.path.join(a.preview, "Vulturez - %s.png" % name))
            render_preview(bg, wg, assets).convert("RGB").save(os.path.join(a.preview, "Vulturez - %s (clean).png" % name))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Vulturez - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
