"""vulture.py - Vulturez's bird and wordmark, drawn from code: the black spread-wing vulture landed on its record crate, and
VULTUREZ in wide flared-serif capitals built stroke by stroke (no font does it).

The outline is the one from 0.1.0, corrected by hand there: raised wings, six separate finger primaries, a bare neck and a
bald hooked head turned aside. 0.2.0 keeps it point for point and only adds what is INSIDE it: every covert, secondary
and primary as its own feather with an edge, a shaft and barbs. MIT, (c) 2026 GreasyCratez.
"""
import math

from PIL import Image, ImageDraw

SS = 4
BIRD_W, BIRD_H = 564, 132     # the bird's canvas, flat px
UP = 20                       # room above the old canvas: its top cut the highest finger feathers off
BIRD = (15, 15, 18)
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
    """L mask of the word, cap height cap_h px (drawn at SS x, then reduced)."""
    h = cap_h * SS
    pad = int(h * 0.1)
    m = Image.new("L", (int(h * (len(word) * 1.2 + 1)), h + 2 * pad), 0)
    d = ImageDraw.Draw(m)
    x = pad
    for ch in word:
        x += _glyph(d, ch, x, pad, h) + WM_GAP * h
    m = m.crop(m.getbbox())
    return m.resize((max(1, m.width // SS), max(1, m.height // SS)), Image.LANCZOS)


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


def _lerp(pts, u):
    """A point on a polyline, u = 0..1 along its x."""
    x = pts[0][0] + (pts[-1][0] - pts[0][0]) * u
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        if x <= xb or (xb, yb) == pts[-1]:
            return x, ya + (yb - ya) * (x - xa) / max(1e-6, xb - xa)


LEAD = [(12, 38), (60, 29), (110, 20), (158, 10), (190, 3), (203, 6)]           # the wing's front edge, from the body's middle
TRAIL = [(12, 74), (44, 77), (92, 74), (140, 69), (180, 62), (212, 48)]        # its scalloped back edge


def _wing(u, v):
    (xa, ya), (xb, yb) = _lerp(LEAD, u), _lerp(TRAIL, u)
    return xa + (xb - xa) * v, ya + (yb - ya) * v


def bird(s):
    """The finished bird as an RGBA picture, s px per flat px (drawn at 2 s, then reduced)."""
    out, s = s, s * 2
    cw, ch, mid = BIRD_W * s, BIRD_H * s, BIRD_W / 2
    sil = Image.new("L", (cw, ch), 0)
    d = ImageDraw.Draw(sil)

    def P_(pts):
        return [(px * s, (py + UP) * s) for px, py in pts]

    def circle(dr, x0, y0, x1, y1, fill):
        dr.ellipse([x0 * s, (y0 + UP) * s, x1 * s, (y1 + UP) * s], fill=fill)
    prim = []
    for sign in (1, -1):
        def Pw(pts):
            return [((mid + sign * dx) * s, (py + UP) * s) for dx, py in pts]
        # the arm: leading edge rising from the shoulder to the wrist, a broad hand, the trailing edge sweeping back in
        d.polygon(Pw([(12, 38), (60, 29), (110, 20), (158, 10), (190, 3), (203, 12), (211, 32), (209, 50), (180, 57),
                      (140, 63), (92, 69), (44, 72), (12, 66)]), fill=255)
        for k in range(9):                                       # secondaries: the scalloped trailing edge
            xx, yy = mid + sign * (40 + 20 * k), 72 - k * 2.1
            circle(d, xx - 11, yy - 8, xx + 11, yy + 6, 255)
        for i, ln in enumerate((52, 66, 76, 80, 72, 58)):        # the fingers: six separate primaries, tips curling up
            t_ = i / 5
            cl = _feather_w(d, sign, mid, s, mid + 182 + 24 * t_, 10 + 36 * t_ + UP, -30 + 9.5 * i, ln, 13.0, 4.2, -9)
            prim.append((sign, cl))
            for (x, y), rr in ((cl[0], 6.4), (cl[-1], .9)):      # round where it leaves the hand and at its very tip
                x = mid + sign * (x - mid)
                circle(d, x - rr, y - UP - rr, x + rr, y - UP + rr, 255)
    d.polygon(P_([(mid - 34, 34), (mid + 34, 34), (mid + 40, 62), (mid - 40, 62)]), fill=255)
    circle(d, mid - 29, 25.6, mid + 29, 44, 255)                                                        # the ruff
    d.polygon(P_([(mid - 5, 14), (mid + 7, 14), (mid + 9, 30), (mid - 8, 30)]), fill=255)              # bare neck
    circle(d, mid - 9, 2, mid + 11, 20, 255)                                                            # bald head
    d.polygon(P_([(mid + 6, 5), (mid + 18, 6), (mid + 23, 8.4), (mid + 26, 12), (mid + 26, 15.5), (mid + 24.6, 19.4), (mid + 22.6, 16), (mid + 16, 13.6),
                  (mid + 8, 16)]), fill=255)                                                             # hooked beak
    # ---- the plumage, back to front: secondaries, three rows of coverts, primaries
    art = Image.new("RGB", (cw, ch), BIRD)
    a = ImageDraw.Draw(art)

    def feather(sign, base, tip, w, shade, edge, barbs=True):
        """One laid feather: a rounded blade from base to tip (offsets from the middle), lit edge, shaft, fine barbs."""
        (x0, y0), (x1, y1) = base, tip
        ln = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
        nx, ny = -uy, ux
        prof = [(0, .42), (.35, .5), (.70, .5), (.86, .43), (.95, .27), (1, 0)]
        at = lambda t, o: ((mid + sign * (x0 + ux * ln * t + nx * o)) * s, (y0 + uy * ln * t + ny * o + UP) * s)  # noqa: E731
        lf, rt = [at(t, w * k) for t, k in prof], [at(t, -w * k) for t, k in prof]
        a.polygon(lf + rt[::-1], fill=shade)
        if barbs:
            n = int(ln / 1.7)
            for j in range(2, n):
                t = j / n
                k = .46 if t < .75 else .46 * (1 - (t - .75) / .27)
                for o in (-1, 1):
                    a.line([at(t - .10, 0), at(min(1, t + .06), o * w * max(.05, k))], fill=tuple(v + 15 for v in shade), width=max(1, int(s * .22)))
        a.line(rt, fill=(4, 4, 6), width=int(s * .8), joint="curve")
        a.line(lf + rt[-2:-3:-1], fill=edge, width=max(1, int(s * .55)), joint="curve")
        a.line([at(.02, 0), at(.93, 0)], fill=tuple(int(v * .8) for v in edge), width=max(1, int(s * .4)))
    for sign in (1, -1):
        for i in range(15, -1, -1):                              # secondaries
            u = .10 + .87 * i / 15
            feather(sign, _wing(max(0, u - .03), .42), _wing(min(1, u + .02), 1.04), 14, (20, 20, 24), (104, 106, 116))
        for v0, v1, n, w, sh, ed in ((.24, .68, 17, 12, (25, 25, 30), (112, 114, 124)), (.10, .44, 21, 9.5, (22, 22, 26), (98, 100, 110)),
                                     (-.04, .24, 25, 8, (27, 27, 32), (88, 90, 100))):
            for i in range(n - 1, -1, -1):                       # greater, median and lesser coverts
                u = .05 + .93 * i / (n - 1)
                feather(sign, _wing(max(0, u - .02), v0), _wing(min(1, u + .015), v1), w, sh, ed, v1 > .3)
    for sign, cl in prim:                                        # each finger: shaft, barbs sweeping to the tip, a lit front edge
        n = len(cl) - 1
        for j in range(3 * n):
            t = j / 3
            k = int(t)
            x, y = (cl[k][c] + (cl[k + 1][c] - cl[k][c]) * (t - k) for c in (0, 1))
            ang = math.atan2(cl[k + 1][1] - cl[k][1], cl[k + 1][0] - cl[k][0])
            w = (13 + (4.2 - 13) * t / n) / 2
            for o in (-1, 1):
                aa = ang + o * .5
                x2, y2 = x + math.cos(aa) * w * 2.0, y + math.sin(aa) * w * 2.0
                a.line([((mid + sign * (x - mid)) * s, y * s), ((mid + sign * (x2 - mid)) * s, y2 * s)], fill=(44, 44, 51) if o < 0 else (34, 34, 40), width=max(1, int(s * .24)))
        a.line([((mid + sign * (x - mid)) * s, y * s) for x, y in cl[:-1]], fill=(136, 138, 148), width=max(1, int(s * .6)), joint="curve")
    # ruff, neck and head
    for k in range(-24, 25):
        t = k / 24
        x, y = mid + t * 26, 27.4 + 4.6 * t * t
        a.line(P_([(x * .96 + mid * .04, y), (x + t * 6, y + 12)]), fill=(92, 94, 104) if k % 2 else (46, 46, 54), width=max(1, int(s * .4)))
    a.polygon(P_([(mid - 5, 13), (mid + 7, 13), (mid + 8, 28.5), (mid - 7, 28.5)]), fill=(24, 24, 28))
    for y in (19.5, 22, 24.5, 27):                               # wrinkles of the bare neck
        a.line(P_([(mid - 5.5, y), (mid, y + 1), (mid + 6.5, y - .4)]), fill=(84, 84, 94), width=max(1, int(s * .4)), joint="curve")
    circle(a, mid - 9, 2, mid + 11, 20, (24, 24, 28))
    a.arc([(mid - 7.6) * s, (3.4 + UP) * s, (mid + 9) * s, (18.8 + UP) * s], 175, 292, fill=(118, 120, 130), width=int(s * .6))   # light on the skull
    a.line(P_([(mid + 8, 12.4), (mid + 16, 11.8), (mid + 22, 13.4)]), fill=(120, 120, 130), width=max(1, int(s * .5)), joint="curve")   # the gape
    a.line(P_([(mid + 9, 7), (mid + 16, 7.4), (mid + 22, 10.6)]), fill=(150, 150, 160), width=max(1, int(s * .6)), joint="curve")
    circle(a, mid + 12.6, 8.6, mid + 14.4, 10.2, (3, 3, 4))
    circle(a, mid + 2.2, 6.2, mid + 7.8, 11.8, (6, 6, 8))
    circle(a, mid + 3, 7, mid + 7, 11, (240, 238, 232))          # the eye
    circle(a, mid + 4.6, 8, mid + 6.4, 9.8, (8, 8, 10))
    # ---- the crate it stands on, behind the word
    cx0, cx1, cy0, cy1 = mid - 122, mid + 122, 57, 99
    d.rectangle([v * s for v in (cx0, cy0 + UP, cx1, cy1 + UP)], fill=255)
    a.rectangle([v * s for v in (cx0, cy0 + UP, cx1, cy1 + UP)], fill=(17, 17, 20))
    cream = (206, 204, 198)
    a.rectangle([v * s for v in (cx0 + 2.6, cy0 + UP + 1.6, cx1 - 2.6, cy1 + UP - 2.4)], outline=(120, 120, 122), width=max(1, int(s * .8)))
    for k in range(17):                                          # milk-crate holes
        hx = cx0 + 14 + k * (cx1 - cx0 - 28 - 8) / 16
        a.rounded_rectangle([v * s for v in (hx, 90 + UP, hx + 8, 94.4 + UP)], radius=s, fill=cream)
        a.line([(hx * s, (90 + UP) * s), ((hx + 8) * s, (90 + UP) * s)], fill=(96, 96, 96), width=max(1, int(s * .8)))
    im = art.convert("RGBA")
    im.putalpha(sil)
    return im.resize((BIRD_W * out, BIRD_H * out), Image.LANCZOS)


if __name__ == "__main__":
    b = bird(4)
    bg = Image.new("RGBA", b.size, (226, 223, 216, 255))
    bg.alpha_composite(b)
    bg.save("build/bird.png")
