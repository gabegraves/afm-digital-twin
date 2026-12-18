# /// script
# requires-python = ">=3.11"
# dependencies = ["cairocffi==1.7.1"]
# ///
"""AFM contact mode. Draw the experiment at the recorded positions, with an
explanatory side view of the cantilever and an oblique cutaway of the sample.
The camera and times correspond to the supplied contact scans and narration."""

import argparse
import csv
import json
import math
import subprocess
import sys
from math import cos, exp, pi, sin
from pathlib import Path
from statistics import fmean

import cairocffi as ca

W, H = 1920, 1080
INK = "16202F"
GRAY = "4F5A68"
PALE = "D8DFE5"
BLUE = "174AAE"
RED = "BD410C"
PLUM = "63309D"
SOFT = "68B5D0"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from verify import verify

with (ROOT / "data" / "scans.csv").open() as f:
    samples = list(csv.DictReader(f))


def depth(column):
    profile = [float(row[column]) for row in samples]
    rim = fmean(profile[:20])
    return [rim - value for value in profile]


hi = depth("slow_high_z_nm")
lo = depth("slow_low_z_nm")
z = depth("slow_recovered_nm")
sticky = depth("sticky_recovered_nm")
surface_depth = depth("surface_nm")
bias_pm = [
    1000 * (float(r["sticky_recovered_nm"]) - float(r["surface_nm"])) for r in samples
]
rim_pm, insert_pm = fmean(bias_pm[:20]), fmean(bias_pm[40:57])
force_window = [
    (
        float(r["x_nm"]),
        float(r["slow_low_mean_force_nn"]),
        float(r["fast_low_mean_force_nn"]),
    )
    for r in samples
    if 400 <= float(r["x_nm"]) <= 580
]
loss = [x for x, _, fast in force_window if fast == 0]
recovery, resumed_force = next(
    (x, fast) for x, _, fast in force_window if x > loss[-1] and fast > 0
)


def feature(profile, center):
    index = round(center / 5)
    return f"{fmean(profile[index - 8 : index + 9]):.3f} nm"


def ramp(x):
    return min(1, max(0, x))


def ease(x):
    u = ramp(x)
    return u * u * (3 - 2 * u)


def rgb(s):
    return [int(s[i : i + 2], 16) / 255 for i in (0, 2, 4)]


def color(s, a=1):
    c.set_source_rgba(*rgb(s), a)


def label(x, y, s, size=34, col=INK, align=0, bold=False, font="Liberation Sans", a=1):
    c.select_font_face(font, 0, int(bold))
    c.set_font_size(size)
    box = c.text_extents(s)
    c.move_to(x - align * box[4], y)
    color(col, a)
    c.show_text(s)
    return box[4]


def path(points):
    c.new_path()
    c.move_to(*points[0])
    for q in points[1:]:
        c.line_to(*q)


def rule(pts, col=INK, w=2, a=1, dash=()):
    path(pts)
    color(col, a)
    c.set_line_width(w)
    c.set_dash(dash)
    c.stroke()
    c.set_dash(())


def shape(pts, col, a=1):
    path(pts)
    c.close_path()
    color(col, a) if isinstance(col, str) else c.set_source(col)
    c.fill()


def dot(x, y, r, col=INK, a=1):
    c.arc(x, y, r, 0, 2 * pi)
    color(col, a)
    c.fill()


def grad(x, y, x2, y2, *colors):
    g = ca.LinearGradient(x, y, x2, y2)
    for i, v in enumerate(colors):
        g.add_color_stop_rgb(i / (len(colors) - 1), *rgb(v))
    return g


def rect(x, y, w, h, col, a=1):
    c.rectangle(x, y, w, h)
    color(col, a)
    c.fill()


def arrow(x, y, X, Y, col=INK, w=3, scale=1):
    q = math.atan2(Y - y, X - x)
    l = 16 * scale
    rule([(x, y), (X - 6 * cos(q), Y - 6 * sin(q))], col, w)
    shape(
        [(X, Y)] + [(X - l * cos(q + k), Y - l * sin(q + k)) for k in (-0.37, 0.37)],
        col,
    )


def bracket(x, t, b, col):
    rule([(x - 11, t), (x + 11, t)], col, 2.5)
    rule([(x - 11, b), (x + 11, b)], col, 2.5)
    rule([(x, t), (x, b)], col, 2)


def heading(title, sub=""):
    label(114, 95, title, 52, INK, bold=True)
    label(1804, 93, sub, 32, GRAY, 1)
    rule([(114, 126), (1806, 126)], "BCC5CD", 2)


def code(y, name, load, col, flash=False):
    x = 221
    for s, K in [
        (name, col),
        (" = scan_line(line, Scan(load_nn=", INK),
        (load, col),
        ("))", INK),
    ]:
        if s == load and flash:
            rect(x - 2, y - 35, 24 * len(s) + 4, 47, "FFE899")
        x += label(x, y, s, 39, K, bold=(s == load), font="Liberation Mono")


def pencil(x, y, frac, rx=128, ry=48):
    pts = []
    for n in range(int(132 * ramp(frac)) + 1):
        f = n / 124
        u = f * 2 * pi + 2.4
        pts.append(
            (
                x + rx * cos(u) + 2 * sin(4 * u),
                y + ry * sin(u) - 0.054 * rx * cos(u) + 8 * f + sin(7 * u) * 0.5,
            )
        )
    rule(pts, "A52E10", 4)


def sample_at(ar, pos):
    q = min(160, max(0, pos / 5))
    i = int(q)
    return ar[i] + (ar[min(i + 1, 160)] - ar[i]) * (q - i)


def xx(p):
    return 232 + p * 1.88


def curve(y0, scale, arr, col, extent=800, w=7, dash=(), a=1):
    pts = [(xx(i * 5), y0 + scale * x) for i, x in enumerate(arr) if i * 5 < extent]
    pts.append((xx(extent), y0 + scale * sample_at(arr, extent)))
    rule(pts, col, w, a, dash)
    if extent < 800:
        dot(*pts[-1], 11, col)


def graph(y0, scale, title, compact=False):
    label(99, y0 - 57, title, 32, GRAY)
    for lev in (0, 0.5, 1):
        y = y0 + lev * scale
        rule([(xx(0), y), (xx(800), y)], "D7DFE7", 2)
        rule([(xx(0) - 10, y), (xx(0), y)], INK, 2)
        label(xx(0) - 24, y + 11, f"{lev:.1f}", 32, INK, 1)
    bot = y0 + scale * 1.17
    rule([(xx(0), y0 - 21), (xx(0), bot), (xx(800), bot)], INK, 2.3)
    for x in range(0, 801, 100):
        u = xx(x)
        rule([(u, bot), (u, bot + 11)], INK, 2)
        label(u, bot + 49, str(x), 31, INK, 0.5)
    if compact:
        label(1736, y0 - 57, "Position along the scan (nm)", 32, GRAY, 1)
    else:
        label(xx(400), bot + 96, "Position along the scan (nm)", 34, INK, 0.5)


def measure(arr, pos, y0, dy, col):
    ix = round(pos / 5)
    m = fmean(arr[ix - 8 : ix + 9])
    b = m * dy
    bracket(xx(pos) - 93, y0, y0 + b, col)
    label(xx(pos) + 27, y0 + b / 2 + 12, f"{m:.3f} nm", 36, col, 0.5, bold=True)


def scan(i, t):
    heading(
        "AFM digital twin in Python" if i == 1 else "Contact-mode AFM simulation",
        "Gabe Graves" if i < 2 else "24 periods per pixel · both passes",
    )
    y = 390
    dy = 325
    code(217, "high", "1.0", BLUE)
    if i >= 4:
        code(283, "low ", "0.125", RED, i == 4 and t >= 4.2)
    else:
        label(221, 285, "1 nN applied load, 24 cycles at each position", 36, GRAY)
    graph(y, dy, "Depth relative to the left rim (nm)")
    curve(y, dy, hi, BLUE, w=9 if i < 4 else 16)
    if i < 4:
        for pos, at in [(240, 4.92), (560, 6.54)]:
            if not i and t < at:
                continue
            measure(hi, pos, y, dy, BLUE)
            if not i and t < at + 1.55:
                pencil(xx(pos), y + dy - 3, (t - at) / 1.1, 143, 34)
        if i == 1 and t >= 7.92:
            label(1760, 252, "One pit in the sample", 36, INK, 1, bold=True)
        return
    end = 0
    if i == 4:
        end = ramp((t - 5.24) / 1.5) * 139
    if i == 5:
        end = 139 + ramp(t / 4.4) * 274
    if i == 6:
        end = 413 + 387 * ramp(t / 4.6)
    if end:
        rule([(xx(end), y - 26), (xx(end), y + dy * 1.15)], GRAY, 2, 0.72, (6, 7))
        curve(y, dy, lo, "FFFFFF", end, 9)
        curve(y, dy, lo, RED, end, 5.5)
    if end > 300:
        label(xx(240), y + 0.45 * dy, feature(lo, 240), 37, RED, 0.5, True)
        label(xx(240), y + 0.88 * dy, feature(hi, 240), 37, BLUE, 0.5, True)
    if end > 626:
        measure(lo, 560, y, dy, INK)
        label(xx(560) + 23, y + dy * 0.70, "Both loads", 30, INK, 0.5)
    if i == 6 and t >= 5.78:
        pencil(xx(560), y + dy, (t - 5.78) / 1.25, 163, 28)


def force(t):
    heading("Contact at two scan speeds", "Forward scans · 0.125 nN")
    label(232, 203, "Slow     cycles_per_pixel=24", 36, BLUE, font="Liberation Mono")
    label(232, 266, "Fast     cycles_per_pixel=1", 36, RED, font="Liberation Mono")
    label(960, 203, "300 µs", 36, BLUE)
    label(960, 266, "12.5 µs", 36, RED)
    label(112, 344, "Mean force (nN)", 33, GRAY)
    label(1736, 344, "Simulator diagnostic", 32, GRAY, 1)

    def px(x):
        return 232 + (x - 400) * 1504 / 180

    def py(f):
        return 734 - 2400 * f

    for val in (0, 0.05, 0.1, 0.125):
        y = py(val)
        rule([(232, y), (1736, y)], PALE if val else INK, 2)
        label(207, y + 11, f"{val:.3f}", 31, INK, 1)
    rule([(232, 380), (232, 734)], INK)
    for x in range(400, 581, 20):
        rule([(px(x), 734), (px(x), 746)], INK)
        label(px(x), 785, str(x), 31, INK, 0.5)
    label(984, 847, "Position along the scan (nm)", 34, INK, 0.5)
    rule([(px(x), py(slow)) for x, slow, _ in force_window], BLUE, 14)
    # Reach 480 nm on “zero”, then follow the twelve individual samples.
    if t < 2.74:
        return
    limit = 400 + 80 * ramp((t - 2.74) / 3.24) + 100 * ramp((t - 5.98) / 3.65)
    pts = [(px(x), py(fast)) for x, _, fast in force_window if x <= limit]
    rule(pts, "FFFFFF", 9)
    rule(pts, RED, 5)
    for x, y in pts:
        dot(x, y, 8 if y == py(0) else 5, RED)
    if limit >= loss[-1]:
        mid = px((loss[0] + loss[-1]) / 2)
        label(mid, 584, f"{len(loss)} pixels without contact", 36, RED, 0.5, True)
        label(mid, 649, f"{loss[0]:g}–{loss[-1]:g} nm", 32, INK, 0.5)
        rule(
            [
                (px(loss[0]), 693),
                (px(loss[0]), 676),
                (px(loss[-1]), 676),
                (px(loss[-1]), 693),
            ],
            RED,
            3,
        )
    if limit >= recovery:
        dot(px(recovery), py(resumed_force), 10, PLUM)
        label(1736, 681, f"Contact at {recovery:g} nm", 30, PLUM, 1, True)


# The cutaway's front face follows the simulated sample boundaries.
def profile(top, d, th, skew=88, back=62):
    x0, a, b, u, v, x1 = [xx(i) for i in (0, 160, 320, 480, 640, 800)]
    upper = [(x0, top), (u, top), (u, top + d), (v, top + d), (v, top), (x1, top)]
    for i in range(14, 0, -1):
        shape(
            [
                (x0 - i, top + th + i),
                (x1 + 2 * i, top + th + i),
                (x1 + skew + 2 * i, top + th - back),
                (x0, top + th - back),
            ],
            "10253B",
            0.008,
        )
    shape(
        upper + [(x1, top + th), (x0, top + th)],
        grad(0, top, 0, top + th, "C9D3DD", "9CA9B8"),
    )
    shape(
        [
            (x1, top),
            (x1 + skew, top - back),
            (x1 + skew, top + th - back),
            (x1, top + th),
        ],
        "8291A4",
    )
    for l, r, y, color1, color2 in [
        (x0, a, top, "FAFCFE", "E3EAF1"),
        (a, b, top, "A7DEF0", "76BED9"),
        (b, u, top, "FAFCFE", "E3EAF1"),
        (u, v, top + d, "BAC4D0", "8C99AA"),
        (v, x1, top, "FAFCFE", "E3EAF1"),
    ]:
        shape(
            [(l, y), (r, y), (r + skew, y - back), (l + skew, y - back)],
            grad(0, y - back, 0, y, color1, color2),
        )
        rule([(l + skew, y - back), (r + skew, y - back)], "68788B", 2)
    shape(
        [(u, top), (u + skew, top - back), (u + skew, top + d - back), (u, top + d)],
        "657588",
    )
    shape(
        [(v, top), (v + skew, top - back), (v + skew, top + d - back), (v, top + d)],
        "FFFFFF",
    )
    shape(
        [(v, top), (v + skew, top - back), (x1 + skew, top - back), (x1, top)],
        grad(0, top - back, 0, top, "FAFCFE", "E3EAF1"),
    )
    shape(
        [(v, top), (x1, top), (x1, top + th), (v, top + th)],
        grad(0, top, 0, top + th, "C9D3DD", "9CA9B8"),
    )
    shape(
        [(a, top), (b, top), (b, top + th), (a, top + th)],
        grad(0, top, 0, top + th, "51A6C2", "307C9E"),
    )
    rule(upper, "354860", 3.5)
    rule(
        [
            (x0, top),
            (x0 + skew, top - back),
            (u + skew, top - back),
            (u + skew, top + d - back),
            (v, top + d - back),
        ],
        "617489",
        1.8,
    )
    rule(
        [(v, top), (v + skew, top - back), (x1 + skew, top - back), (x1, top)],
        "617489",
        1.8,
    )


def specimen(i, t, prediction_pm):
    changed = i == 10 or (i == 9 and t >= 1.14)
    title = [
        "Model specimen and measured profiles",
        "Estimated depth at zero load",
        "Effect of tip adhesion",
        "Effect of tip adhesion",
    ][i - 7]
    if i == 10 and t >= 10.12:
        title = "Next measurement · pull-off force"
    heading(title, "Gabe Graves" if i == 10 else "Model input" if i == 7 else "")
    top = 309
    profile(top, 77, 135)
    if i < 9:
        label(xx(240) + 30, 211, "Flat insert", 37, INK, 0.5, True)
        label(xx(560) + 30, 211, "1 nm pit", 37, INK, 0.5, True)
        label(xx(0), 210, "Reduced modulus", 31, GRAY)
        for x, val in [(70, "1 GPa"), (240, "0.1 GPa"), (401, "1 GPa"), (737, "1 GPa")]:
            label(
                xx(x), top + 78, val, 33, INK if x != 240 else "FFFFFF", 0.5, x == 240
            )
    else:
        if i == 9 and t < 3.78:
            label(
                230,
                209,
                "line = [sample(x, adhesion_nn="
                + ("0.25" if changed else "0.0")
                + ") for x in X]",
                37,
                PLUM if changed else INK,
                font="Liberation Mono",
            )
        else:
            label(232, 204, "0.5 nN · maximum prediction error", 35)
            if i == 10 or t >= 8.2:
                label(985, 204, f"{prediction_pm:.1f} pm", 39, PLUM, 1, True)
            if i == 10 and t >= 2.12:
                label(1110, 204, "Maximum height error", 35)
                label(1736, 204, f"{max(map(abs, bias_pm)):.0f} pm", 39, RED, 1, True)
        label(xx(240), top + 78, "Flat insert", 33, "FFFFFF", 0.5, True)
        label(xx(560), top + 121, "Pit", 32, INK, 0.5)
    y, dy = 566, 178
    graph(y, dy, "Depth below left rim (nm)", compact=i == 10)
    if i == 7:
        curve(y, dy, hi, BLUE, w=16)
        curve(y, dy, lo, "FFFFFF", w=9)
        curve(y, dy, lo, RED, w=5)
        for pos in [160, 320, 480, 640]:
            rule([(xx(pos), top + 135), (xx(pos), y + dy)], GRAY, 1.6, 0.55, (6, 6))
        if t >= 2.88:
            label(xx(240), y + dy * 0.70, feature(lo, 240), 34, RED, 0.5, True)
            arrow(xx(240), 231, xx(240), top - 5, RED, 4)
        label(xx(560), y + dy * 0.64, feature(lo, 560), 34, INK, 0.5, True)
        if t >= 5.88:
            pencil(xx(240), top + 70, (t - 5.88) / 1.4, 137, 45)
        return

    if i == 8:
        label(1736, 509, "Two-load Hertz extrapolation", 32, PLUM, 1)
    elif i == 9:
        label(1736, 509, "Hertz fit assuming zero adhesion", 32, PLUM, 1)
    curve(y, dy, surface_depth, "ADB6BF", w=12)
    end = 800
    if i == 8:
        end = 800 * ramp((t - 1.56) / 4.6)
    elif i == 9 and changed:
        end = 800 * ramp((t - 1.14) / 3.0)
    curr = sticky if changed else z
    curve(y, dy, curr, PLUM, end, w=6)
    if end > 310:
        label(
            xx(240),
            y + dy * (0.78 if changed else 0.48),
            feature(curr, 240),
            38,
            PLUM,
            0.5,
            True,
        )
    if end > 613:
        label(xx(560), y + dy * 0.60, feature(curr, 560), 37, PLUM, 0.5, True)
    if i == 10:
        if t >= 2.12:
            label(234, 893, f"Insert  −{abs(insert_pm):.0f} pm", 37, INK, bold=True)
        if t >= 5.74:
            pencil(xx(240), y + dy * 0.30, (t - 5.74) / 1.55, 145, 31)
            label(814, 893, f"Rim  −{abs(rim_pm):.0f} pm", 37, INK, 0.5, True)
            label(
                1736,
                893,
                f"False dip  {rim_pm - insert_pm:.0f} pm below rim",
                37,
                PLUM,
                1,
                True,
            )


def mechanics(t):
    heading("How the tip follows the surface")
    # Cross into the insert as the narration describes the tip sinking in.
    position = 104 + 136 * ease((t - 4.65) / 3.6)
    a = sample_at(hi, position)
    tipx = 1060
    surf = 640

    indent = 32 + a * 100
    tipy = surf + indent
    start = tipy - 246
    # Profile of a locally elastic surface. This drawing is a section, not
    # a prediction of the lateral contact footprint.
    left, right = 175, 1760
    edge = tipx + (160 - position) * 6
    end = tipx + (320 - position) * 6

    def face(x):
        return surf + indent * exp(-(((x - tipx) / (58 + indent * 0.32)) ** 2))

    surface = [(x, face(x)) for x in range(left, right + 1, 3)]
    bot = 857
    shape(
        surface + [(right, bot), (left, bot)], grad(0, surf, 0, bot, "D9E1EA", "A7B4C2")
    )
    c.save()
    c.rectangle(edge, surf, end - edge, bot - surf)
    c.clip()
    shape(
        surface + [(right, bot), (left, bot)], grad(0, surf, 0, bot, "9FD7EA", "62A9C6")
    )
    c.restore()
    rule(surface, "354860", 4)
    rule([(left, surf), (right, surf)], "647994", 2, 0.8, (8, 9))
    # A deflected cantilever under a point load, with the free end drawn
    # above the undeformed tangent. The spring stiffness is from the probe.
    anchor = 254
    length = tipx - anchor + 128

    def beam(t):
        return anchor + length * t, start - 50 + 133 * t - 83 * (t * t * (3 - t) / 2)

    profile = [beam(q / 100) for q in range(101)]
    bx = tipx
    by = tipy
    # Silicon tip facets, highlighted apex, and reflective coating.
    shape(
        [
            (bx - 121, start + 19),
            (bx + 119, start + 19),
            (bx + 5, by - 4),
            (bx, by),
            (bx - 6, by - 4),
        ],
        grad(bx - 104, start, bx + 37, by, "3B4A62", "7387A2", "D1DAE7", "899AAF"),
    )
    shape(
        [(bx + 22, start + 19), (bx + 119, start + 19), (bx + 5, by - 4), (bx, by)],
        grad(bx + 63, start, bx + 6, by, "42556D", "172941", "73829A"),
    )
    shape(
        [
            (bx - 121, start + 19),
            (bx + 119, start + 19),
            (bx + 111, start + 43),
            (bx - 106, start + 43),
        ],
        "1B2E47",
        0.35,
    )
    dot(bx, by - 5, 5, "465872")
    shape(
        profile + [(x, r + 29) for x, r in profile[::-1]],
        grad(anchor, 0, tipx, 0, "5C6C85", "8B99AC", "54687F"),
    )
    shape(
        profile + [(x + 97, r - 58) for x, r in profile[::-1]],
        grad(anchor, 0, tipx, 0, "B67F2E", "E6B765", "FFEBC0", "DAA450", "FFE4A9"),
    )
    rule(profile, "9B681F", 4)
    rule([(x + 97, y - 58) for x, y in profile], "BC8638", 2)
    shape(
        [
            (anchor + length, start),
            (anchor + length + 97, start - 58),
            (anchor + length + 97, start - 29),
            (anchor + length, start + 29),
        ],
        "35445D",
    )
    # Probe mounting block.
    shape(
        [(125, start - 160), (348, start - 160), (348, start + 94), (125, start + 94)],
        grad(125, 0, 348, 0, "52647C", "8092AA"),
    )
    shape(
        [(348, start - 160), (440, start - 215), (440, start + 39), (348, start + 94)],
        "3F5067",
    )
    shape(
        [
            (125, start - 160),
            (217, start - 215),
            (440, start - 215),
            (348, start - 160),
        ],
        "CAD4DF",
    )
    label(654, 207, "Cantilever", 37, INK, 0.5, True)
    arrow(654, 230, 716, beam(0.46)[1] - 52)
    label(1409, tipy - 190, "Tip", 37, INK, 0, True)
    arrow(1375, tipy - 192, 1154, tipy - 177)
    label(1580, 238, "Load    1 nN", 39, BLUE, 1, True)
    if t >= 2.52:
        arrow(149, start + 210, 149, start + 123, BLUE, 4, 1.4)
        arrow(149, start + 210, 149, start + 297, BLUE, 4, 1.4)
        label(214, 729, "Scanner motion", 34, INK, bold=True)
    if t >= 6.22:
        bracket(1255, surf, tipy, BLUE)
        label(1291, (surf + tipy) / 2 + 10, "Indentation", 34, BLUE, bold=True)
    label(
        1760,
        900,
        "Schematic cross section. Vertical motion and contact width enlarged.",
        29,
        GRAY,
        1,
    )


def render(i, t, prediction_pm):
    global c
    img = ca.ImageSurface(ca.FORMAT_RGB24, W, H)
    c = ca.Context(img)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    c.set_line_cap(ca.LINE_CAP_ROUND)
    color("FFFFFF")
    c.paint()
    if i == 2:
        mechanics(t)
    elif i == 3:
        force(t)
    elif i >= 7:
        specimen(i, t, prediction_pm)
    else:
        scan(i, t)
    return img


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timings", type=Path, nargs="?", default=HERE / "timing.json")
    parser.add_argument(
        "--audio",
        type=Path,
        default=HERE / "afm.mp4",
        help="Original film or a synchronized WAV recording",
    )
    parser.add_argument("--out", type=Path, default=Path("replay.mp4"))
    parser.add_argument("--stills", type=Path)
    args = parser.parse_args()
    timing = json.loads(args.timings.read_text())
    cues, fps = timing["beats"], timing["fps"]
    ids = [
        "line",
        "cut",
        "bend",
        "read",
        "load",
        "first",
        "second",
        "truth",
        "zero",
        "adhere",
        "finish",
    ]
    if [beat["id"] for beat in cues] != ids:
        parser.error("Expected the eleven scan and specimen beats in narration order.")
    prediction_pm = verify(ROOT / "data")["sticky"]["max_third_scan_residual_nm"] * 1000
    if args.stills:
        args.stills.mkdir(parents=True, exist_ok=True)
        for i, t in enumerate([7.8, 9, 7.7, 9.6, 6, 5, 7.4, 8, 7, 10, 12]):
            render(i, t, prediction_pm).write_to_png(str(args.stills / f"{i:02}.png"))
        return
    duration = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                args.audio,
            ]
        )
    )
    if round(duration * fps) != timing["frames"]:
        parser.error("Recording length must match timing.json.")
    audio = (
        ["-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "256k"]
        if args.audio.suffix.lower() == ".wav"
        else ["-c:a", "copy"]
    )
    command = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "warning",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr0",
        "-s",
        f"{W}x{H}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-i",
        args.audio,
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "15",
        "-threads",
        "6",
        "-pix_fmt",
        "yuv420p",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        *audio,
        "-movflags",
        "+faststart",
        args.out,
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        # Hold the first and last frames through the lead-in and tail.
        for i, beat in enumerate(cues):
            start, end = (round(beat[key] * fps) for key in ("start", "end"))
            first = start if i else 0
            stop = end if i + 1 < len(cues) else timing["frames"]
            for frame in range(first, stop):
                t = max(0, min(frame, end - 1) - start) / fps
                image = render(i, t, prediction_pm)
                encoder.stdin.write(image.get_data())
    if encoder.returncode:
        raise subprocess.CalledProcessError(encoder.returncode, command)


if __name__ == "__main__":
    main()
