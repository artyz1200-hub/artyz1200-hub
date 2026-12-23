#!/usr/bin/env python3
"""Paint the pictures of the README into assets/street/: the button, the cinema posters, the hackathon and the signs.

Run it by hand and commit the output:

    python scripts/build_readme_art.py

The two walls of windows use the days saved in docs/presentation/data/wall.js.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from neon import scene
from neon.city import LEVEL
from neon.font import SMALL, draw_text, text_bits, text_width
from neon.header import _rain_layers
from neon.pixels import Canvas, bayer, hash01, hexc, mix
from neon.scene import P
from neon.svgkit import cycle, discrete, flicker, img, linear, neon, svg, tubes_off, wrap

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "street"
WHITE, WARM, INK = (255, 255, 255), P["yellow"], hexc("#f3eaff")
PANEL = hexc("#0a0614")
# in big letters the V of the small font looks like a U, and the Q like an O
SMALL.update({"V": ["#.#", "#.#", "#.#", ".#.", ".#."], "Q": [".##.", "#..#", "#..#", "#.#.", ".#.#"]})


def days() -> list[int]:
    text = (ROOT / "docs" / "presentation" / "data" / "wall.js").read_text(encoding="utf-8")
    return [level for _, level in json.loads(re.search(r"\((?:\"wall\"), (.*)\);", text).group(1))["days"]]


# --- small tools -------------------------------------------------------------------
def write(c: Canvas, x: int, y: int, text: str, colour, k: int = 2, shadow=None) -> None:
    for gx, gy in text_bits(text):
        if shadow:
            c.rect(x + gx * k + 1, y + gy * k + 1, k, k, shadow)
    for gx, gy in text_bits(text):
        c.rect(x + gx * k, y + gy * k, k, k, colour)


def centred(c: Canvas, y: int, text: str, colour, k: int = 2) -> None:
    write(c, (c.w - text_width(text) * k) // 2, y, text, colour, k)


def line(c: Canvas, x0: float, y0: float, x1: float, y1: float, colour, thick: int = 1) -> None:
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for i in range(n + 1):
        c.rect(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), thick, thick, colour)


def disc(c: Canvas, cx: float, cy: float, r: float, colour) -> None:
    for y in range(int(cy - r), int(cy + r) + 2):
        for x in range(int(cx - r), int(cx + r) + 2):
            if math.hypot(x - cx, y - cy) <= r:
                c.put(x, y, colour)


def window(c: Canvas, x: int, y: int, s: int, level: int) -> None:
    """One day: dark glass, or a light with a bright middle."""
    base, high, low = LEVEL[level]
    c.rect(x, y, s, s, base)
    if level:
        c.hline(x, x + s - 1, y + s - 1, low); c.vline(x + s - 1, y, y + s - 1, low)
        c.rect(x + 2, y + 2, s - 4, s - 4, high)
    else:
        c.hline(x, x + s - 1, y, high)


def blinds(c: Canvas, x: int, y: int, s: int) -> None:
    c.rect(x, y, s, s, hexc("#3a1f1a"))
    for yy in range(y + 1, y + s - 1, 2):
        c.hline(x + 1, x + s - 2, yy, WARM)


# --- the button ---------------------------------------------------------------------
def button() -> str:
    w, h, lip, text, k = 338, 62, 6, "Open the presentation", 3
    c = Canvas(w, h, fill=P["near"])
    face = h - lip
    c.rect(2, 4, w - 4, h - 4, hexc("#7a1346"))                       # the side of the key
    c.rect(2, 2, w - 4, face - 2, hexc("#1a0b2e"))
    for y in range(2, face):
        for x in range(2, w - 2):
            if bayer(x, y) < .5 * (1 - (y - 2) / face):
                c.put(x, y, hexc("#2a0f45"))
    tile = face - 12
    c.rect(8, 7, tile, tile, P["pink"])
    c.hline(8, 7 + tile, 7, mix(P["pink"], WHITE, .5)); c.vline(8, 7, 6 + tile, mix(P["pink"], WHITE, .35))
    arrow = Canvas(w, h)
    for i in range(13):
        arrow.rect(8 + tile // 2 - 6 + i, 7 + tile // 2 - 12 + i, 1, 25 - 2 * i, WHITE)
    x0 = 8 + tile + 12
    write(c, x0, 12, text, INK, k, shadow=hexc("#5b1f63"))
    # one small window for every week of the year, as bright as its best day
    level, weeks = days(), []
    for i in range(0, len(level), 7):
        weeks.append(max(level[i:i + 7]))
    lights, warm = Canvas(w, h), Canvas(w, h)
    for i, best in enumerate(weeks):
        x = x0 + i * 5
        if x + 4 > w - 6:
            break
        c.rect(x, 38, 4, 7, hexc("#0c0618"))
        if best:
            lights.rect(x, 38, 4, 7, LEVEL[best][0]); lights.rect(x + 1, 40, 2, 3, LEVEL[best][1])
        else:
            for y in (39, 41, 43):
                warm.hline(x, x + 3, y, WARM)
    edge = {(x, y) for x in range(2, w - 2) for y in (1, h - 2)} | {(x, y) for x in (1, w - 2) for y in range(2, h - 2)}
    glow = Canvas(w, h)
    for x, y in edge:
        glow.put(x, y, P["cyan"])
    for x, y in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2)):
        glow.put(x, y, None)
    return svg(w, h, "Open the presentation: 343 Dark Windows", [
        img(c), img(lights),
        wrap(img(warm, extra=' opacity="1"'), discrete("opacity", (0, .5, 0, 1, 0), (0, .5, .52, .55, .96), 7)),
        wrap(img(glow), discrete("opacity", (1, .55), (0, .5), 1.6)),
        wrap(img(arrow), linear("transform", ("0 0", "3 0", "0 0"), (0, .5, 1), 1.6, "translate"))])


# --- cinema posters --------------------------------------------------------------------
PW, PH, AX, AY, AW, AH = 164, 122, 6, 6, 152, 76


def poster(label: str, lines: tuple[str, str], colour, art: Canvas, layers: list[str]) -> str:
    c = Canvas(PW, PH, fill=PANEL)
    for y in range(AH):
        for x in range(AW):
            c.put(AX + x, AY + y, art.get(x, y))
    c.hline(AX, AX + AW - 1, AY + AH, mix(colour, PANEL, .4))
    centred(c, 89, lines[0], INK)
    centred(c, 104, lines[1], INK)
    bulbs = [Canvas(PW, PH), Canvas(PW, PH)]                     # the running lights around a poster
    ring = [(x, 1) for x in range(1, PW - 2, 7)] + [(PW - 3, y) for y in range(8, PH - 3, 7)]
    ring += [(x, PH - 3) for x in range(PW - 10, 0, -7)] + [(1, y) for y in range(PH - 10, 6, -7)]
    for i, (x, y) in enumerate(ring):
        c.rect(x, y, 2, 2, mix(colour, PANEL, .65))
        bulbs[i % 2].rect(x, y, 2, 2, mix(colour, WHITE, .45))
    picture = svg(PW, PH, label, [
        img(c), f'<svg x="{AX}" y="{AY}" width="{AW}" height="{AH}" viewBox="0 0 {AW} {AH}">{"".join(layers)}</svg>',
        wrap(img(bulbs[0]), discrete("opacity", (1, 0), (0, .5), 1.4)),
        wrap(img(bulbs[1], extra=' opacity="0"'), discrete("opacity", (0, 1), (0, .5), 1.4))])
    # a small empty edge, so that two posters do not touch
    return re.sub(r'viewBox="[^"]*" width="\d+" height="\d+"', f'viewBox="-3 -3 {PW + 6} {PH + 6}" width="{(PW + 6) * 5 // 2}" height="{(PH + 6) * 5 // 2}"', picture, count=1)


def poster_wall() -> str:
    c, warm, level = Canvas(AW, AH, fill=P["near"]), Canvas(AW, AH), days()
    first = 22 * 7                                             # sixteen weeks: a loud June and the dark weeks after it
    lead = 3                                                   # the wall starts on a Wednesday
    for i in range(16 * 7):
        col, row = divmod(i, 7)
        n = first + i - lead
        x, y = 5 + col * 9, 7 + row * 9
        window(c, x, y, 8, level[n])
        if not level[n] and col > 9:
            blinds(warm, x, y, 8)
    return poster("343 Dark Windows. One year of my GitHub, and what it does not show", ("343 dark", "windows"), P["yellow"], c,
                  [wrap(img(warm, extra=' opacity="1"'), discrete("opacity", (0, .4, 0, 1, 0), (0, .3, .32, .36, .95), 6))])


def street(mask: bool) -> Canvas:
    """One street twice: as a photo at night, and as the flat colours that a model paints over it."""
    sky, house, house2, road, tree, car = (("#7fd4ff", "#e8c48a", "#d9b276", "#5a5668", "#3ddc84", "#ff5fa8") if mask
                                           else ("#1a0b33", "#2b1a45", "#22123b", "#120c1f", "#173f35", "#8a2a6c"))
    c = Canvas(AW, AH, fill=hexc(sky))
    if not mask:
        for i in range(24):
            c.put(int(hash01(i, 1, 4) * AW), int(hash01(i, 2, 4) * 30), P["star"])
        c.glow(76, 40, 34, P["moon_glow"], .5)
    c.rect(0, 42, AW, AH - 42, hexc(road))
    for x in range(64):
        t = x / 64
        for side in (0, 1):
            top = int((2 if side else 10) + t * (28 if side else 22)); low = int(70 - t * 27)
            xx = AW - 1 - x if side else x
            c.vline(xx, top, low, hexc(house2 if side else house))
            if not mask:
                for f in range(5):
                    y = int(top + (low - top) * (f + .5) / 5.5)
                    if (x // 5) % 2 and hash01(x // 10, f, side) < .5:
                        c.vline(xx, y, y + max(1, int(4 * (1 - t))), P["win_warm"] if f % 2 else P["win_cyan"])
    for cx, cy, r in ((34, 40, 12), (52, 40, 7), (122, 42, 10)):
        c.rect(cx - 1, cy, 2, int(r * 1.7), hexc(tree if mask else "#0d0719"))
        disc(c, cx, cy, r, hexc(tree))
        if not mask:
            for i in range(int(r * 4)):
                a, d = hash01(i, cx, 1) * 6.28, hash01(i, cx, 2) * r
                c.put(int(cx + math.cos(a) * d), int(cy + math.sin(a) * d), hexc("#23604a"))
    if not mask:
        for y in range(46, AH, 7):
            c.rect(75 - (y - 46) // 12, y, 2 + (y - 46) // 12, 3, P["win_dim"])
    c.rect(84, 50, 24, 9, hexc(car)); c.rect(88, 45, 15, 6, hexc(car if mask else "#651c66"))
    c.rect(86, 59, 5, 3, hexc(car if mask else "#07040f")); c.rect(100, 59, 5, 3, hexc(car if mask else "#07040f"))
    if not mask:
        c.rect(90, 46, 11, 4, P["win_cyan"]); c.rect(84, 52, 3, 2, P["red"]); c.rect(105, 52, 3, 2, P["red"])
    return c


def poster_street() -> str:
    a, b, keys, dur = street(False), street(True), (0, .45, .55, 1), 8
    move = ("20", "128", "128", "20")
    return poster("Same street. Different eyes. Street photos and segmentation models compared", ("Same street.", "Different eyes."), P["cyan"], a, [
        f'<clipPath id="eye"><rect x="0" y="0" width="76" height="{AH}">{linear("width", move, keys, dur)}</rect></clipPath>',
        f'<g clip-path="url(#eye)">{img(b)}</g>',
        wrap(f'<rect x="76" y="0" width="2" height="{AH}" fill="#ffffff"/>', linear("x", move, keys, dur))])


def poster_bottle() -> str:
    c, hot = Canvas(AW, AH, fill=hexc("#0b0719")), Canvas(AW, AH)
    for x in range(0, AW, 8):
        c.vline(x, 0, AH - 1, hexc("#170e2b"))
    for y in range(2, AH, 8):
        c.hline(0, AW - 1, y, hexc("#170e2b"))
    half = lambda y: 6 if 10 <= y < 24 else int(6 + (y - 24) * 1.3) if 24 <= y < 34 else 19 if 34 <= y < 72 else 0
    for y in range(8, 73):
        r = 8 if y < 11 else half(y)
        if r:
            c.hline(96 - r, 96 + r, y, hexc("#12343f")); c.put(96 - r, y, P["cyan"]); c.put(96 + r, y, P["cyan"])
            if y > 24:
                c.rect(96 - r + 4, y, 2, 1, hexc("#2f7f8d"))
    c.hline(88, 104, 7, P["cyan"]); c.hline(77, 115, 72, P["cyan"])
    for i in range(60):                                          # a cord that should not be there
        t = i / 59
        c.rect(int(99 + 6 * math.sin(t * 9)), int(44 + t * 20), 2, 2, hexc("#ffb0d5"))
    for x, y in ((96, 42), (104, 42), (96, 50), (104, 50), (96, 58)):
        hot.rect(x + 1, y + 1, 7, 7, (*P["pink"], 150))
        for k in range(8):
            for px, py in ((x + k, y), (x + k, y + 7), (x, y + k), (x + 7, y + k)):
                hot.put(px, py, hexc("#ff8fc2"))
    eye, lid = (Canvas(AW, AH) for _ in range(2))
    for x in range(-22, 23):
        e = int(11 * math.sqrt(max(0, 1 - (x / 22) ** 2)))
        c.vline(38 + x, 38 - e, 38 + e, INK); c.put(38 + x, 38 - e - 1, P["violet"]); c.put(38 + x, 38 + e + 1, P["violet"])
        lid.vline(38 + x, 38 - e, 38 + e, hexc("#5b2f8a"))
    disc(eye, 42, 38, 9, P["violet"]); disc(eye, 42, 38, 5, P["near"]); eye.rect(44, 33, 3, 3, WHITE)
    return poster("Inspect the Inspector. Finding damaged products in photos", ("Inspect the", "inspector"), P["pink"], c, [
        wrap(img(hot), discrete("opacity", (1, .25), (0, .5), 1.8)),
        wrap(img(eye), linear("transform", ("0 0", "5 1", "5 1", "-6 0", "-6 0", "0 0"), (0, .15, .5, .6, .85, 1), 7, "translate")),
        wrap(img(lid, extra=' opacity="0"'), discrete("opacity", (0, 1, 0), (0, .55, .57), 7))])


def poster_digit() -> str:
    def seven(x: int, y: int) -> float:
        bar = 1.0 if 7 <= x <= 20 and 6 <= y <= 8 else 0
        d = abs((x - 20) * 15 + (y - 8) * 8) / 17                # distance to the leaning stroke
        return max(bar, 1.0 if d < 1.3 and 8 <= y <= 23 else .45 if d < 2.1 and 8 <= y <= 23 else 0)

    def grid(c: Canvas, x0: int, frame: int | None) -> None:
        for y in range(28):
            for x in range(28):
                v = seven(x, y)
                if frame is not None:
                    v = max(0, min(1, v * .8 + (hash01(x, y, frame + 30) - .35) * .9))
                c.rect(x0 + x * 2, 10 + y * 2, 2, 2, mix(hexc("#120a24"), WARM, v))
        for i in range(-1, 57):
            for px, py in ((x0 + i, 9), (x0 + i, 66), (x0 - 1, 10 + i), (x0 + 56, 10 + i)):
                c.put(px, py, P["win_dim"])

    c, frames = Canvas(AW, AH, fill=hexc("#0b0719")), []
    grid(c, 88, None)
    for f in range(4):
        n = Canvas(AW, AH); grid(n, 8, f); frames.append(n)
    arrow = Canvas(AW, AH)
    for i in range(6):
        arrow.rect(73 + i, 32 + i, 1, 11 - 2 * i, P["cyan"])
    return poster("784 pixels. Small machine learning projects", ("784", "pixels"), P["yellow"], c, [
        cycle(frames, .8), wrap(img(arrow), linear("transform", ("-2 0", "3 0", "-2 0"), (0, .5, 1), 1.6, "translate"))])


def poster_cards() -> str:
    c, wrong = Canvas(AW, AH, fill=hexc("#0b0719")), Canvas(AW, AH)

    def card(t: Canvas, x: int, bad: bool) -> None:
        y = 16
        t.rect(x, y, 32, 46, P["pink"] if bad else hexc("#8f86b8")); t.rect(x + 1, y + 1, 30, 44, hexc("#efe9ff"))
        draw_text(t, x + 8, y + 5, "bank", hexc("#1a0b2e"))
        if bad:
            for r in range(4):
                for i in range(22):
                    t.rect(x + 5 + i, int(y + 19 + r * 6 + 1.6 * math.sin(i * .7 + r)), 1, 2, hexc("#1497c4"))
        else:
            for k in (2, 1, 0):
                disc(t, x + 15.5, y + 24 + k * 5, 7, hexc("#a86f12")); disc(t, x + 15.5, y + 23 + k * 5, 7, WARM)
            t.rect(x + 15, y + 19, 2, 8, hexc("#a86f12"))

    for i in range(4):
        x = 5 + i * 37
        c.rect(x + 2, 60, 32, 5, P["near"])
        card(wrong if i == 2 else c, x, i == 2)
    return poster("One of these cards is wrong. A vocabulary app that makes flashcards", ("One of these", "cards is wrong"), P["violet"], c, [
        wrap(img(wrong), linear("transform", ("0 0", "0 0", "0 -9", "0 -9", "0 0"), (0, .3, .4, .9, 1), 5, "translate"))])


def poster_map() -> str:
    c, a, b = Canvas(AW, AH, fill=hexc("#120a24")), Canvas(AW, AH), Canvas(AW, AH)
    for x in range(AW):
        c.vline(x, 0, int(9 + 4 * math.sin(x / 17) + 3 * math.sin(x / 7)), hexc("#0b2f45"))     # the sea in the north
    disc(c, 112, 50, 12, hexc("#12332c"))                                                         # a hill with no roads
    roads = ((0, 30, 152, 22), (0, 52, 96, 40), (96, 40, 152, 34), (20, 76, 52, 14), (62, 76, 74, 16), (88, 16, 98, 76), (0, 68, 90, 60),
             (120, 14, 140, 76), (30, 20, 100, 70), (90, 60, 152, 66), (44, 48, 62, 76), (8, 24, 24, 76))
    for i, r in enumerate(roads):
        line(c, *r, hexc("#3a2a63") if i > 3 else hexc("#5b4691"), 1 if i > 3 else 2)
    for i in range(70):
        x0, y0, x1, y1 = roads[int(hash01(i, 1, 8) * len(roads))]
        t = hash01(i, 2, 8)
        x, y = int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t)
        if y > 14:
            (a if i % 2 else b).rect(x, y, 2, 2, P["pink"] if hash01(i, 3, 8) < .8 else WARM)
    for t, (x, y) in ((a, (66, 45)), (b, (92, 38))):
        t.glow(x, y, 9, P["pink"], .9)
        disc(t, x, y, 3, hexc("#ffb0d5"))
    return poster("Road accidents in Edinburgh. An interactive report with maps", ("Road accidents", "in Edinburgh"), P["cyan"], c, [
        wrap(img(a), discrete("opacity", (1, .35), (0, .5), 2.2)), wrap(img(b), discrete("opacity", (.35, 1), (0, .5), 2.2))])


# --- the hackathon ------------------------------------------------------------------------
def hackathon() -> str:
    w, h = 480, 124
    c = Canvas(w, h, fill=hexc("#120a22"))
    for y in range(h):                                            # a hotel corridor at night
        for x in range(w):
            if y < 96 and (x // 6 + y // 30) % 2 == 0:
                c.put(x, y, hexc("#160d2a"))
    c.rect(0, 96, w, 28, hexc("#2a0f33")); c.hline(0, w - 1, 95, hexc("#4a2a5e"))
    for x in range(0, w, 12):
        c.rect(x + 3, 104, 6, 2, hexc("#4a1746")); c.rect(x + 9, 113, 6, 2, hexc("#4a1746"))
    c.rect(18, 14, 46, 52, hexc("#4a2a5e"))                                  # the window
    sky = Canvas(40, 46, fill=P["sky1"]); scene.sky(sky, horizon=60, stars=14, seed=9)
    for y in range(46):
        for x in range(40):
            c.put(21 + x, 17 + y, sky.get(x, y))
    c.glow(48, 32, 16, P["moon_glow"], .4); disc(c, 48, 32, 6, P["moon"])
    c.vline(41, 17, 62, hexc("#4a2a5e"))
    dx, dy = 158, 18                                              # the door and its lock
    c.rect(dx - 4, dy - 4, 56, 82, hexc("#5b2f56")); c.rect(dx, dy, 48, 78, hexc("#3a1c3f"))
    for y in (dy + 7, dy + 43):
        c.rect(dx + 7, y, 34, 28, hexc("#2c1430")); c.hline(dx + 7, dx + 40, y, hexc("#5b2f56"))
    c.rect(dx + 14, dy + 16, 20, 9, P["near"]); draw_text(c, dx + 17, dy + 18, "204", WARM)
    c.rect(dx + 40, dy + 38, 4, 3, WARM)
    c.rect(dx + 58, dy + 30, 12, 20, hexc("#0a0614")); c.rect(dx + 60, dy + 40, 8, 1, P["win_dim"]); c.rect(dx + 60, dy + 44, 8, 1, P["win_dim"])
    red, green = Canvas(w, h), Canvas(w, h)
    for t, colour in ((red, P["red"]), (green, hexc("#3dff9a"))):
        t.glow(dx + 64, dy + 35, 9, colour, .9); t.rect(dx + 62, dy + 33, 4, 4, colour)
    # behind the opened door there is light
    room = Canvas(w, h)
    room.rect(dx, dy, 48, 78, hexc("#ffcf6b")); room.rect(dx, dy, 9, 78, hexc("#5b2f56")); room.rect(dx + 8, dy, 2, 78, hexc("#7a4570"))
    room.rect(dx + 20, dy + 46, 28, 18, hexc("#c4704a")); room.rect(dx + 20, dy + 41, 28, 7, hexc("#fff4d6")); room.rect(dx + 18, dy + 34, 2, 34, hexc("#8a4a3a"))
    for y in range(28):
        for x in range(dx - y // 2 + 9, dx + 50 + y):
            if bayer(x, y) < .75 - y / 45:
                room.put(x, 96 + y, hexc("#8a5230"))
    gx = 112                                                       # the guest with a card that does not work
    disc(c, gx, 47, 6, hexc("#ffcfb0")); c.rect(gx - 6, 40, 13, 5, hexc("#4b2b20")); c.rect(gx - 7, 54, 15, 24, P["cyan"])
    c.rect(gx - 7, 54, 15, 2, mix(P["cyan"], WHITE, .5)); c.rect(gx - 6, 78, 5, 22, hexc("#2b2350")); c.rect(gx + 2, 78, 5, 22, hexc("#2b2350"))
    c.rect(gx + 8, 58, 14, 4, P["cyan"]); c.rect(gx + 22, 57, 4, 5, hexc("#ffcfb0")); c.rect(gx + 25, 52, 9, 6, INK); c.rect(gx + 25, 54, 9, 1, P["pink"])
    talk = []
    for i in range(3):                                              # the concierge answers
        b = Canvas(w, h)
        b.rect(76, 8, 44, 20, P["cyan"]); b.rect(77, 9, 42, 18, hexc("#06202a")); b.rect(104, 28, 5, 2, P["cyan"]); b.rect(107, 30, 2, 2, P["cyan"])
        for k in range(3):
            b.rect(86 + k * 10, 16 if k == i else 17, 5, 4, WHITE if k == i else hexc("#2f7f8d"))
        talk.append(b)
    tx = 248
    solid = {(tx + gx_ * 4 + a, 20 + gy * 4 + b_) for gx_, gy in text_bits("Night") for a in range(4) for b_ in range(4)}
    solid |= {(tx + gx_ * 4 + a, 47 + gy * 4 + b_) for gx_, gy in text_bits("concierge") for a in range(4) for b_ in range(4)}
    tubes_off(c, solid, P["pink"])
    sign = neon(w, h, solid, P["pink"], radius=7, strength=.6, core_mix=.75)
    write(c, tx, 76, "Hack Apertus", INK, 2); write(c, tx + text_width("Hack Apertus ") * 2 + 2, 76, "Basel", P["cyan"], 2)
    keys = (0, .55, .93)
    return svg(w, h, "Night concierge, our project at Hack Apertus in Basel: a guest is locked out at night, the assistant talks, "
               "the lock turns green and the door opens", [
        img(c), cycle(talk, 1.2),
        wrap(img(room, extra=' opacity="0"'), discrete("opacity", (0, 1, 0), (0, .6, .93), 9)),
        wrap(img(red), discrete("opacity", (1, 0, 1), keys, 9)), wrap(img(green, extra=' opacity="0"'), discrete("opacity", (0, 1, 0), keys, 9)),
        wrap(img(sign), flicker(8, .4))])


# --- signs --------------------------------------------------------------------------------
STACK = (("cyan", ("Python", "R", "SQL", "LaTeX")),
         ("pink", ("Claude", "Transformers", "LLM APIs", "RAG", "FAISS", "Neo4j", "Copilot")),
         ("violet", ("PyTorch", "scikit-learn", "YOLO", "OpenCV", "pandas")),
         ("yellow", ("Docker", "AWS", "Google Cloud", "Gradio", "Streamlit", "Git", "Colab", "Power BI", "Quarto")))


def stack(w: int) -> str:
    """Every tool is a sign on the wall. The signs fill the rows from left to right."""
    rows, row, x = [], [], 0
    for colour, words in STACK:
        for word in words:
            sw = text_width(word) * 2 + 8
            if x + sw > w - 16:
                rows.append((row, x)); row, x = [], 0
            row.append((word, colour, x)); x += sw + 6
    rows.append((row, x))
    h = len(rows) * 25 + 15
    c = Canvas(w, h, fill=hexc("#0b0618"))
    for y in range(h):
        for xx in range(w):
            if y % 6 == 0 or (xx + (y // 6 % 2) * 6) % 12 == 0:
                c.put(xx, y, hexc("#120a22"))
    lights, n = [], 0
    for r, (row, used) in enumerate(rows):
        left = (w - used + 6) // 2
        for word, colour, x in row:
            s = scene.horizontal_sign(left + x, 10 + r * 25, word, P[colour], 2)
            s.paint_panel(c)
            lit = neon(s.w + 8, s.h + 8, {(a + 4, b + 4) for a, b in s.tubes}, s.colour, radius=4, strength=.45, core_mix=.6)
            n += 1
            if n % 6 == 0:                                        # some of them are old and flicker
                lights.append(wrap(img(lit, s.x - 4, s.y - 4), flicker(6 + n % 5, n * .37)))
            else:
                scene.composite(c, lit, s.x - 4, s.y - 4)
    words = "; ".join(", ".join(words) for _, words in STACK)
    return svg(w, h, f"Neon signs with my tools: {words}", [img(c), *lights, _rain_layers(w, h, 21, heavy=False)])


def heading(text: str, colour: str, old: bool = False) -> str:
    s = scene.horizontal_sign(3, 3, text, P[colour], 2)
    c = Canvas(s.w + 6, s.h + 6, fill=PANEL)
    s.paint_panel(c)
    lit = neon(c.w, c.h, {(a + 3, b + 3) for a, b in s.tubes}, s.colour, radius=4, strength=.5, core_mix=.65)
    return svg(c.w, c.h, text, [img(c), wrap(img(lit), flicker(9, len(text) * .37)) if old else img(lit)])


PICTURES = {
    "button-presentation": button, "poster-dark-windows": poster_wall, "poster-same-street": poster_street,
    "poster-inspector": poster_bottle, "poster-784-pixels": poster_digit, "poster-cards": poster_cards, "poster-edinburgh": poster_map,
    "hackathon": hackathon, "stack": lambda: stack(480), "stack-phone": lambda: stack(236),
    "sign-linkedin": lambda: heading("LinkedIn", "cyan"), "sign-now-showing": lambda: heading("Now showing", "yellow", True),
    "sign-hackathon": lambda: heading("Hackathon", "pink"), "sign-projects": lambda: heading("Projects", "cyan"),
    "sign-work": lambda: heading("Work", "violet"), "sign-certificates": lambda: heading("Certificates", "yellow"),
    "sign-tools": lambda: heading("Tools", "pink", True), "sign-my-year": lambda: heading("My year", "cyan"),
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, make in PICTURES.items():
        path = OUT / f"{name}.svg"
        path.write_text(make(), encoding="utf-8", newline="\n")
        print(f"Wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
