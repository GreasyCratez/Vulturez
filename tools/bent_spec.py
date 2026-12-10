"""bent_spec.py - Vulturez's BENT page: the analog EQ / pre / filter board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Vulturez's board).

The board is an all-analog signal path with a digital brain: dual op-amps for the gain, mids and filter stages (the
mids' peak is a gyrator, an op-amp pretending to be an inductor), a voltage doubler that gives the stages their rails,
the LPF pot and its timing caps, and an 8-bit MCU with digital pots that reads the knobs and moves the sound. The bends:
  RAIL     a trimpot in the doubler's supply line        -> the rails sag under load, the ceiling drops with the signal
  SLEW     a ceramic cap across an op-amp's feedback      -> the op-amp cannot keep up: loud highs turn into ramps
  CRACKLE  a worn LPF pot, its wiper lifting             -> the cutoff drops out now and then, with wiper noise
  BLEED    a lead from the MCU's clock to the output pad  -> the brain's scan leaks into the audio
  DRIFT    hot glue on the gyrator's trimmer              -> the mids' centre and the bass corner wander
  BIAS     a trimpot on an op-amp's bias network          -> the bias is off centre: one side clips first
  LPF CAP  three timing caps taped above the switch       -> the LPF's cap: Stock, Fat (cutoff / 5), Tiny (x 4)
  BEND     the toggle that switches all of it in (down = the stock pedal)
Petrol solder mask (dark blue-green), a vulture feather in the copper, REV GC-60.

Q-Links in COLUMNS (the house direction): left column (bank 1) Rail, Slew, Crackle, Bleed; right column (bank 2)
Drift, Bias, LPF Cap, BEND. The two-column layout is registered here at import (the Lost Hertz / Quackz / Ghostz way), so
bent_board.py stays identical to the master. The petrol mask and the feather are registered here too.
"""

import math

import bent_board as bb

# ---- Vulturez's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("petrol", dict(sub=(6, 28, 32), pour=(16, 66, 72), hi=(24, 84, 90), hi2=(42, 112, 118), hatch=(38, 106, 112),
                                   panel=(5, 19, 23), line=(206, 224, 224), dim=(178, 206, 208), edge=(3, 22, 26),
                                   bevel=(38, 98, 104)))

_mascot_mask = bb.mascot_mask


def _feather_mask(kind, x, y, s=1.0):
    """A vulture's flight feather: a curved quill, a long vane with ragged barb tips and one notch cut into it."""
    if kind != "feather":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    n = 40
    spine = []
    for k in range(n + 1):                                            # a gentle arc from the quill (bottom left) to the tip
        u = k / n
        spine.append((24 + 150 * u + 14 * math.sin(u * math.pi), 236 - 224 * u))
    left, right = [], []
    for k, (sx, sy) in enumerate(spine):
        u = k / n
        # tangent and normal
        ax, ay = spine[min(k + 1, n)]
        bx, by = spine[max(k - 1, 0)]
        tx, ty = ax - bx, ay - by
        ln = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / ln, tx / ln
        wv = 0.0 if u < 0.14 else 33 * math.sin(math.pi * min(1.0, (u - 0.14) / 0.86) ** 0.8)
        jag = 5.0 * (1 if k % 2 == 0 else -1) * (1 if u > 0.2 else 0)          # ragged barb tips
        notch = 14.0 if 0.52 < u < 0.60 else 0.0                              # a split in the vane
        left.append((sx + nx * (wv * 0.9 + jag - notch), sy + ny * (wv * 0.9 + jag - notch)))
        right.append((sx - nx * (wv * 1.1 + jag * 0.8 - notch * 0.6), sy - ny * (wv * 1.1 + jag * 0.8 - notch * 0.6)))
    outline = left + right[::-1]
    d.polygon(bb.pts([T(*q) for q in outline]), fill=255)
    # barb lines cut out of the vane (fine parallel strokes), the quill kept solid
    for k in range(4, n - 2, 2):
        (sx, sy) = spine[k]
        a = T(sx, sy)
        qx, qy = left[k]
        b = T(qx, qy)
        d.line(bb.pts([a, b]), fill=0, width=max(1, bb.PW(0.8)))
        qx, qy = right[k]
        b = T(qx, qy)
        d.line(bb.pts([a, b]), fill=0, width=max(1, bb.PW(0.8)))
    d.line(bb.pts([T(*q) for q in spine]), fill=255, width=bb.PW(3.0 * s))
    extras.append(([T(*q) for q in outline] + [T(*outline[0])], 3.0))
    extras.append(([T(*q) for q in spine[:int(n * 0.16)]], 3.0))                # the bare quill, gold
    dots.append((T(*spine[-1])[0], T(*spine[-1])[1], 3.5 * s))
    return m, extras, dots


bb.mascot_mask = _feather_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
OP1 = (520, 96)          # TL072: the gain stage
OP2 = (520, 212)         # TL072: the mids' gyrator and the filter stage
DBL = (780, 96)          # the voltage doubler (charge pump)
RAILP = (652, 96)        # RAIL: the trimpot in the supply line
SLEWC = (384, 150)       # SLEW: the ceramic cap across the op-amp's feedback
LPFPOT = (430, 330)      # the LPF pot (CRACKLE)
MCU = (820, 276)         # the brain
XTAL = (640, 316)        # its crystal
GYRO = (660, 206)        # DRIFT: the gyrator's trimmer
BIASP = (900, 152)       # BIAS: the trimpot on the bias network
DIGI = (700, 400)        # the digital pots
OUTP = (470, 504)        # the output pad


def parts(d, lyr):
    _ = lyr
    bb.dip(d, OP1[0], OP1[1], 8, 132, 44, ["TL072", "GAIN"], print_size=14)
    bb.silk_text(d, (OP1[0] - 90, OP1[1] - 14), "U1", 14)
    bb.dip(d, OP2[0], OP2[1], 8, 132, 44, ["TL072", "MIDS"], print_size=14)
    bb.silk_text(d, (OP2[0] - 90, OP2[1] - 14), "U2", 14)
    bb.dip(d, DBL[0], DBL[1], 8, 120, 44, ["ICL7660", "DOUBLER"], print_size=13)
    bb.silk_text(d, (DBL[0] + 70, DBL[1] - 14), "U3", 14)
    bb.electrolytic(d, 900, 96, 15, "100u")
    bb.electrolytic(d, 944, 96, 15, "47u", col=(20, 56, 40))
    bb.trimpot(d, RAILP[0], RAILP[1], 26, 150)
    bb.silk_text(d, (RAILP[0] - 22, RAILP[1] + 22), "RAIL", 12)
    bb.ceramic(d, SLEWC[0], SLEWC[1], 11, "100p")
    bb.silk_text(d, (SLEWC[0] - 14, SLEWC[1] - 30), "C4", 13)
    bb.trimpot(d, GYRO[0], GYRO[1], 24, 30)
    bb.silk_text(d, (GYRO[0] - 22, GYRO[1] + 20), "GYR", 12)
    bb.pot(d, LPFPOT[0], LPFPOT[1], 24, "LPF")
    bb.silk_text(d, (LPFPOT[0] + 20, LPFPOT[1] - 44), "RV3", 13)
    bb.trimpot(d, BIASP[0], BIASP[1], 24, 70)
    bb.silk_text(d, (BIASP[0] - 22, BIASP[1] + 20), "BIAS", 12)
    bb.dip(d, MCU[0], MCU[1], 20, 110, 40, ["MCU", "8-BIT"], print_size=13)
    bb.silk_text(d, (MCU[0] + 62, MCU[1] - 6), "U4", 14)
    bb.crystal(d, XTAL[0], XTAL[1], "8.000")
    bb.dip(d, DIGI[0], DIGI[1], 8, 96, 40, ["MCP4251", "DIGIPOT"], print_size=12)
    bb.silk_text(d, (DIGI[0] + 54, DIGI[1] - 6), "U5", 14)
    bb.solder_joint(d, OUTP[0], OUTP[1], 8)
    bb.silk_text(d, (OUTP[0] - 16, OUTP[1] + 14), "OUT", 12)
    bb.resistor(d, 700, 770, 492)
    bb.silk_text(d, (722, 470), "R9", 13)


def on_tape(d, lyr):
    _ = lyr
    # LPF CAP: three timing caps taped above the switch (Stock, Fat, Tiny)
    for x, label, col in ((640, "10n", (196, 120, 40)), (724, "47n", (40, 60, 150)), (808, "2n2", (200, 60, 50))):
        bb.film_box(d, x, 540, 46, 24, label, col)
        bb.leads(d, (x - 12, 552), (x - 16, 564), 2)
        bb.leads(d, (x + 12, 552), (x + 16, 564), 2)


PRODUCT = "Vulturez"
TABS = ["PEDAL", "HIDDEN", "DIPS", "MIDI", "BENT"]
ACTIVE = 4
DEMO = {"Rail": (0.4, "40 %"), "Slew": (0.0, "Off"), "Crackle": (0.25, "25 %"), "Bleed": (0.35, "35 %"),
        "Drift": (0.5, "50 %"), "Bias": (0.15, "15 %"), "LPF Cap": (1, ""), "Bend": (1, "")}

SPEC = dict(
    mask="petrol",
    title="VULTUREZ",
    rev="REV GC-60",
    mascot=("feather", 806, 372, 0.62),
    seed=60,
    top=[
        dict(kind="knob", param="Rail", name="Rail", pad_dx=LPAD, to=(RAILP[0] - 16, RAILP[1] + 8),
             path=bb.route_hv(lpad(0), (RAILP[0] - 16, RAILP[1] + 8))),
        dict(kind="knob", param="Slew", name="Slew", pad_dx=LPAD, to=(SLEWC[0] - 14, SLEWC[1] + 6),
             path=bb.route_hv(lpad(1), (SLEWC[0] - 14, SLEWC[1] + 6))),
        dict(kind="knob", param="Crackle", name="Crackle", pad_dx=LPAD, to=(LPFPOT[0] - 22, LPFPOT[1] + 8),
             path=bb.route_hv(lpad(2), (LPFPOT[0] - 22, LPFPOT[1] + 8))),
        dict(kind="knob", param="Bleed", name="Bleed", pad_dx=LPAD, to=(XTAL[0] - 36, XTAL[1] + 8),
             path=bb.route_hv(lpad(3), (XTAL[0] - 36, XTAL[1] + 8))),
    ],
    bottom=[
        dict(kind="knob", param="Drift", name="Drift", pad_dx=RPAD, to=(GYRO[0] + 16, GYRO[1] - 6),
             path=bb.route_hv(rpad(0), (GYRO[0] + 16, GYRO[1] - 6))),
        dict(kind="knob", param="Bias", name="Bias", pad_dx=RPAD, to=(BIASP[0] + 16, BIASP[1] + 6),
             path=bb.route_hv(rpad(1), (BIASP[0] + 16, BIASP[1] + 6))),
        dict(kind="seg", param="LPF Cap", name="LPF Cap", options=["Stock", "Fat", "Tiny"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(OP1[0] + 68, OP1[1]), (RAILP[0] - 16, RAILP[1])],                              # the rail into the gain stage
        [(RAILP[0] + 16, RAILP[1]), (DBL[0] - 62, DBL[1])],                              # the doubler to the rail
        [(OP1[0] - 68, OP1[1] + 8), (410, OP1[1] + 8), (410, OP2[1] - 8), (OP2[0] - 68, OP2[1] - 8)],   # gain -> mids
        [(OP2[0] + 68, OP2[1]), (GYRO[0] - 16, GYRO[1])],                                # the gyrator
        [(OP2[0] - 68, OP2[1] + 10), (396, OP2[1] + 10), (396, LPFPOT[1] - 30), (LPFPOT[0], LPFPOT[1] - 24)],   # mids -> LPF pot
        [(LPFPOT[0] + 24, LPFPOT[1] + 10), (500, LPFPOT[1] + 10), (500, OUTP[1] - 14), (OUTP[0], OUTP[1] - 8)],   # LPF -> output
        [(XTAL[0] + 30, XTAL[1]), (MCU[0] - 58, MCU[1] + 14)],                           # crystal -> brain
        [(MCU[0], MCU[1] + 22), (DIGI[0], DIGI[1] - 22)],                                # brain -> digipots
        [(DIGI[0] - 50, DIGI[1] - 8), (610, DIGI[1] - 8), (610, 250), (OP2[0] + 40, OP2[1] + 24)],   # digipots -> mids stage
    ],
    parts=parts,
    tape=[(724, 544, 262, 46, 0.8, 60), (GYRO[0] + 8, GYRO[1] + 22, 60, 22, -4.0, 17)],
    on_tape=on_tape,
    wires=[
        ((MCU[0] + 40, MCU[1] + 24), (900, 380), (740, 500), (OUTP[0] + 8, OUTP[1] + 4), (226, 60, 60)),         # BLEED: clock -> out
        ((OP1[0] - 40, OP1[1] + 24), (450, 150), (420, 128), (SLEWC[0] + 8, SLEWC[1] - 8), (240, 200, 40)),      # SLEW: feedback cap
    ],
    leads=[],
    glue=[(GYRO[0], GYRO[1] + 2, 30, 24)],
    kapton=[(MCU[0] - 30, MCU[1] + 40, 56, 14, 6, 21)],
    notes=[
        (360, 24, "rails sag", 19, -2),
        (340, 232, "op-amp can't keep up", 17, 3),
        (338, 392, "dirty pot", 19, -3),
        (536, 330, "brain leaks", 19, 3),
        (590, 240, "gyrator drifts", 19, -2),
        (780, 214, "bias off centre", 19, 3),
        (640, 508, "fat / tiny cap", 19, -3, bb.PAINT_RED),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(350, 170), (944, 440)],
    tag=(590, 440),
    legend=(360, 570),
)
