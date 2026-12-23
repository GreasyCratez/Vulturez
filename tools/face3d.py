"""Vulturez's PEDAL / HIDDEN page as a stomp3d scene (0.2.0): the artwork and the hardware, in the flat page's own order.
The ivory pedal and its teal-slate hidden-options panel lie side by side on the desk. make_skin.py --scene exports it,
tools/stomp3d/bake.py bakes it into tools/chassis/. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "stomp3d"))
import stomp3d  # noqa: E402
import gc_mark  # noqa: E402
import skin  # noqa: E402
import vulture  # noqa: E402

SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
K = stomp3d.K

FACE = (12, 6, 612, 616)
HID = (658, 6, 612, 616)
COLS = [128, 318, 508]
HCOLS = [762, 965, 1168]
KNOB = 74
K1Y, K2Y, HK1Y = 64, 194, 58            # the face's first row stands clear of the FREQ / MIDS box line
NAME_DY, WIN_DY = 46, 69                 # printed name / value window centres below a knob's centre
WIN_W, WIN_H = 98, 24
TOG_Y, HTOG_Y = 308, 326                 # face / hidden toggles
ICON_Y = 351                             # the range icons under the face toggles
BOX = (225, 15, 411, 378)                # the outline box round FREQ / MIDS and the mids toggle
BIRD_X, BIRD_Y = 36, 388                 # the bird's old canvas on the page
WORD_Y, CAP_H, SUB_Y = 435.5, 34, 466.5
LED_Y, CAP_Y, FS_Y, FS = 508, 530, 581, 66
LED_TOP = 490                            # the LEDs' glow stays under this line (the Q-Link frame's top)
PRE_Y = 554
HLEG_Y = 367                             # the lit words under the hidden toggles
SAVE_Y, SAVE = 512, 88
SCOPE = (846, 426, 1090, 562)            # EQ BREAKDOWN
PHASE = (1094, 184, 1244, 312)           # BOUNCE PHASE

IVORY, IVORY_LO = (212, 207, 197), (198, 193, 182)
PRINT = (40, 40, 46)                     # the grey print on the face
LINE = (80, 80, 87)                   # its box, brackets and icons
INK = (238, 240, 238)
TEAL = (124, 200, 194)
NOTE = (164, 214, 208)
LIT, LIT_INK = (128, 208, 201), (10, 28, 31)   # a chosen word
HID_C, HID_LO = (36, 56, 60), (22, 34, 38)
DOTS = (112, 146, 146)
C_BASS, C_MIDS, C_LPF = (226, 170, 106), (124, 204, 198), (222, 144, 174)

FACE_NAMES = (("GAIN", "FREQ", "VOLUME"), ("BASS", "MIDS", "LPF"))
HID_NAMES = (("RAMP", "CLOCK DIV", "MPC SYNC"), ("EXPRESSION", "DRIVE TONE", "EXP PEDAL"), ("SPREAD", None, None))
HID_ENDS = {"RAMP": ("20 S", "0.1 S"), "EXPRESSION": ("HEEL", "TOE"), "DRIVE TONE": ("-4 dB", "+4 dB"),
            "SPREAD": ("OFF", "FULL"), "CLOCK DIV": ("4 BAR", "16TH")}


def icons(pr):
    """What the three toggles do: growing triangles, a dot to a tall ellipse, rising bars."""
    d, gap = pr.d, 34
    for k, h in enumerate((6.5, 9.5, 13)):
        x = COLS[0] + (k - 1) * gap
        d.polygon([(x - h * .5, ICON_Y - h), (x - h * .5, ICON_Y + h), (x + h * .9, ICON_Y)], fill=LINE)
        pr.note("bass icon", (x - h * .5, ICON_Y - h, x + h * .9, ICON_Y + h), None, LINE)
    for k, (rx, ry) in enumerate(((7, 4.5), (4.8, 8.5), (3.3, 13))):
        x = COLS[1] + (k - 1) * gap
        d.ellipse([x - rx, ICON_Y - ry, x + rx, ICON_Y + ry], fill=LINE)
        pr.note("mids icon", (x - rx, ICON_Y - ry, x + rx, ICON_Y + ry), None, LINE)
    for k, h in enumerate((7, 13, 19)):
        x, b = COLS[2] + (k - 1) * gap, ICON_Y + 11
        d.polygon([(x - 7, b), (x - 7, b - h), (x - 2, b - h - 2), (x + 7, b - h + 5), (x + 7, b)], fill=LINE)
        pr.note("lpf icon", (x - 7, b - h - 2, x + 7, b), None, LINE)


def hero(pr):
    """The bird on its crate and VULTUREZ across it: black print laid on thick, a heavy ivory outline round the letters."""
    b = vulture.bird(K)
    x, y = BIRD_X, BIRD_Y - vulture.UP
    m = Image.new("L", pr.im.size, 0)
    m.paste(b.getchannel("A"), (x * K, y * K))
    with pr.layer(opacity=.30, blur=2.2) as d:                           # a soft bed: the print stands off the enamel
        d.im.paste((40, 34, 26, 255), (int(1.2 * K), int(2.6 * K)), m)
    pr.paste(b, x, y)
    pr.raise_mask(m, 60, 1.4)
    wm = vulture.wordmark_mask("VULTUREZ", CAP_H * K)
    word = Image.new("L", pr.im.size, 0)
    word.paste(wm, (int(COLS[1] * K - wm.width / 2), int(WORD_Y * K - wm.height / 2)))
    big = word.filter(ImageFilter.GaussianBlur(2.1 * K)).point(lambda v: max(0, min(255, (v - 9) * 14)))
    pr.im.paste((246, 243, 235, 255), (0, 0), big)
    pr.im.paste((12, 12, 14, 255), (0, 0), word)
    pr.raise_mask(word, 100, 1.0)
    w, h = wm.width / K / 2, wm.height / K / 2
    pr.note("VULTUREZ", (COLS[1] - w, WORD_Y - h, COLS[1] + w, WORD_Y + h), None, (12, 12, 14))
    pr.text((COLS[1], SUB_Y), "EQ / PREAMP / FILTER", SEMI, 17.5, (244, 241, 232), track=3.4)


def screen(pr, sc, box, glow):
    """A sunk glass screen: near-black glass, a glow behind the traces, a faint graticule."""
    x0, y0, x1, y1 = box
    pr.d.rounded_rectangle([x0 - 3, y0 - 3, x1 + 3, y1 + 3], radius=10, fill=(6, 12, 14))
    with pr.layer(opacity=.45, blur=14) as g:
        g.ellipse([x0 + 34, y0 + 30, x1 - 34, y1 + 4], fill=glow + (255,))
    with pr.layer(opacity=.20) as g:
        for k in range(1, 6):
            gx = x0 + (x1 - x0) * k / 6
            g.line([(gx, y0 + 5), (gx, y1 - 5)], fill=TEAL + (255,), width=.8)
        for k in range(1, 4):
            gy = y0 + (y1 - y0) * k / 4
            g.line([(x0 + 5, gy), (x1 - 5, gy)], fill=TEAL + (255,), width=.8)
    sc.screen((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, (96, 120, 120), metal=.6, bezel=6, height=.075)


def glass(pr, box):
    x0, y0, x1, y1 = box
    m = Image.new("L", pr.im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([v * K for v in box], radius=9 * K, fill=255)
    with pr.layer(opacity=.05, mask=m) as g:                             # the room in the glass
        w = (x1 - x0) * .4
        g.polygon([(x0, y0), (x0 + w, y0), (x0 + w - 62, y1), (x0, y1)], fill=(255, 255, 255, 255))
        g.polygon([(x0 + w + 16, y0), (x0 + w + 34, y0), (x0 + w - 28, y1), (x0 + w - 46, y1)], fill=(255, 255, 255, 255))


def trace(pr, pts, col, width=2.8, glow=.6):
    with pr.layer(opacity=glow, blur=2.4) as g:
        g.line(pts, fill=col + (255,), width=width + 3)
    pr.d.line(pts, fill=col, width=width)


def eq_picture(pr, sc):
    """What the three colour blocks of the pedal do to the spectrum: bass shelf, mids bell, low-pass."""
    x0, y0, x1, y1 = SCOPE
    screen(pr, sc, SCOPE, (18, 62, 66))
    gx0, gx1, gy0, gy1 = x0 + 12, x1 - 12, y0 + 27, y1 - 29
    fx = lambda f: gx0 + (gx1 - gx0) * math.log(f / 50.0) / math.log(200.0)  # noqa: E731
    dy = lambda v: gy1 - (gy1 - gy0) * (max(-18.0, min(12.0, v)) + 18.0) / 30.0  # noqa: E731
    for xx in range(int(gx0), int(gx1), 8):                              # the 0 dB line
        pr.d.line([(xx, dy(0)), (xx + 3, dy(0))], fill=(150, 164, 164), width=1, caps=False)
    for f, t in ((100, "100"), (1000, "1k"), (10000, "10k")):
        pr.d.line([(fx(f), gy1 + 3), (fx(f), gy1 + 8)], fill=(170, 184, 184), width=1.2, caps=False)
        pr.text((fx(f) - (0 if f < 10000 else 9), y1 - 13), t, SEMI, 17.5, (204, 214, 212), track=.4)
    for col, fn in ((C_BASS, lambda f: 8.0 / (1.0 + (f / 180.0) ** 2)), (C_MIDS, lambda f: 10.0 * math.exp(-(math.log(f / 1000.0) / 0.6) ** 2)),
                    (C_LPF, lambda f: -10.0 * math.log10(1.0 + (f / 3500.0) ** 4))):
        trace(pr, [(fx(50.0 * 200.0 ** (k / 160.0)), dy(fn(50.0 * 200.0 ** (k / 160.0)))) for k in range(161)], col)
    pr.text((x0 + 12, y0 + 14), "BASS", SEMI, 17.5, C_BASS, track=1, anchor="lm")
    pr.text(((x0 + x1) / 2, y0 + 14), "MIDS", SEMI, 17.5, C_MIDS, track=1)
    pr.text((x1 - 12, y0 + 14), "LPF", SEMI, 17.5, C_LPF, track=1, anchor="rm")
    glass(pr, SCOPE)


def phase_picture(pr, sc):
    """SPREAD's partner: the bouncing ramp, left channel white, right channel a phase behind."""
    x0, y0, x1, y1 = PHASE
    screen(pr, sc, PHASE, (18, 62, 66))
    top, bot, n = y0 + 18, y1 - 34, 160
    tri = lambda u: 1 - abs(((u * 2.0) % 2.0) - 1) * 2  # noqa: E731
    line = lambda ph: [(x0 + 12 + (x1 - x0 - 24) * k / n, (top + bot) / 2 - (bot - top) / 2 * tri(k / n - ph)) for k in range(n + 1)]  # noqa: E731
    trace(pr, line(.125), (92, 164, 160), 2.2, .35)
    trace(pr, line(0), (244, 248, 246), 2.6, .45)
    pr.text((x0 + 13, y1 - 14), "L", SEMI, 17.5, (244, 248, 246), track=0, anchor="lm")
    pr.text((x0 + 34, y1 - 14), "R behind", SEMI, 17.5, NOTE, track=.4, anchor="lm")
    glass(pr, PHASE)


def build(widgets):
    """widgets = make_skin.face_widgets(): every live control in flat positions."""
    sc = stomp3d.Scene(
        slabs=[dict(id="face", rect=list(FACE), height=.95, radius=28, color=IVORY, color2=IVORY_LO, finish="satin",
                    jacks=[[-1, 312], [-1, 456], [1, 312], [1, 456]], dips=[[140, 300], [336, 496]]),
               dict(id="hidden", rect=list(HID), height=.42, radius=24, color=HID_C, color2=HID_LO, finish="satin", bevel=.07)],
        styles={"black": dict(shape="dome", height=.27, skirt=(20, 20, 23), cap_color=(26, 26, 30), cap=.78, rough=.24, coat=.7, collar=1)})
    pr = sc.print
    d = pr.d
    # ---- the pedal: outline box, the two bracket lines (BASS and LPF to their toggles), names
    d.rounded_rectangle(list(BOX), radius=13, outline=LINE, width=2)
    for x, s in ((COLS[0], 1), (COLS[2], -1)):
        d.line([(x + s * (KNOB / 2 + 5), K2Y), (x + s * 68, K2Y), (x + s * 68, TOG_Y), (x + s * 37, TOG_Y)], fill=LINE, width=2)
    for names, ky in zip(FACE_NAMES, (K1Y, K2Y)):
        for x, n in zip(COLS, names):
            if n == "GAIN":                                              # on one line, so the value window sits in the common row
                pr.text((x - 9, ky + NAME_DY), n, SEMI, 19, PRINT, track=1.6, anchor="rm")
                pr.text((x - 2, ky + NAME_DY), "(RAMP)", SEMI, 17.5, PRINT, track=.6, anchor="lm")
            else:
                pr.text((x, ky + NAME_DY), n, SEMI, 19, PRINT, track=1.8)
    icons(pr)
    for t, x, y, a in (("MIDI", FACE[0] + 22, 312, 90), ("OUT", FACE[0] + 22, 458, 90),
                       ("EXP/CV", FACE[0] + FACE[2] - 20, 312, -90), ("IN", FACE[0] + FACE[2] - 20, 458, -90)):
        pr.text((x, y), t, SEMI, 20, PRINT, track=.6, angle=a)
    hero(pr)
    pr.text((COLS[0], CAP_Y), "DRIVE/HOLD", SEMI, 18, PRINT, track=1.6)
    pr.text((COLS[2], CAP_Y), "BYPASS", SEMI, 18, PRINT, track=2)
    my = 594
    for s in (-1, 1):                                                    # our mark on the line between the footswitches
        d.line([(COLS[1] + s * 42, my), (COLS[1] + s * 140, my)], fill=LINE, width=2)
    pr.mark(gc_mark, COLS[1], my, 68, PRINT)
    # ---- the hidden panel: same rows as the face
    d.rounded_rectangle([HID[0] + 9, HID[1] + 9, HID[0] + HID[2] - 9, HID[1] + HID[3] - 9], radius=17, outline=DOTS, width=1.2)
    for x in ((HCOLS[0] + HCOLS[1]) / 2, (HCOLS[1] + HCOLS[2]) / 2):
        for y in range(28, 384, 9):
            d.ellipse([x - 1.2, y, x + 1.2, y + 2.4], fill=DOTS)
    for x in range(HID[0] + 28, HID[0] + HID[2] - 24, 9):
        d.ellipse([x, 391, x + 2.4, 393.4], fill=DOTS)
    for c, names in enumerate(HID_NAMES):
        for n, ky in zip(names, (HK1Y, K2Y)):
            if n:
                pr.text((HCOLS[c], ky + NAME_DY), n, SEMI, 19, INK, track=1.5)
                for s, w in zip((-1, 1), HID_ENDS[n]):
                    pr.text((HCOLS[c] + s * (KNOB / 2 + 3), ky + 27), w, SEMI, 17.5, NOTE, track=.4, anchor="rm" if s < 0 else "lm")
        if names[2]:
            pr.text((HCOLS[c], HTOG_Y - 36), names[2], SEMI, 19, INK, track=1.6)
    pr.text((HID[0] + 24, 492), "HIDDEN OPTIONS", SEMI, 17.5, TEAL, track=3.2, angle=90)
    for c, t in ((0, "LEFT SLOT"), (2, "RIGHT SLOT")):
        pr.text((HCOLS[c], SAVE_Y - 64), t, SEMI, 19, INK, track=1.6)
        d.ellipse([HCOLS[c] - SAVE / 2 - 5, SAVE_Y - SAVE / 2 - 5, HCOLS[c] + SAVE / 2 + 5, SAVE_Y + SAVE / 2 + 5], outline=TEAL, width=1.8)
    pr.text((1169, PHASE[1] - 18), "BOUNCE PHASE", MONT, 17.5, TEAL, track=1.0, variation="ExtraBold")
    phase_picture(pr, sc)
    pr.text(((SCOPE[0] + SCOPE[2]) / 2, SCOPE[1] - 20), "EQ BREAKDOWN", MONT, 17.5, TEAL, track=2.4, variation="ExtraBold")
    eq_picture(pr, sc)
    pr.text((965, 582), "DRIVE TONE    SPREAD    MPC SYNC    CLOCK DIV    RAMP knob", SEMI, 17.5, NOTE, track=.5)
    pr.text((965, 600), "are ours, not on the pedal", SEMI, 17.5, (178, 198, 196), track=.4)
    # ---- hardware from the live table
    on_face = lambda w: w["cx"] < 640  # noqa: E731
    skin.scene(sc, widgets, SEMI, window=lambda w: (26, 26, 30) if on_face(w) else (8, 16, 18),
               rim=lambda w: (150, 148, 144) if on_face(w) else (88, 118, 118), key=(16, 26, 28))
    return sc
