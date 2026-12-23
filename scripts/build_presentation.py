#!/usr/bin/env python3
"""Collect the data of docs/presentation/ from the project itself.

The deck shows nothing that was typed in by hand: the lit days are read back from the
pixels of the published contribution city, the skyline comes from neon/, the jobs and
certificates come from README.md.

    python scripts/build_presentation.py              # rebuild from the saved snapshot
    python scripts/build_presentation.py --refresh    # first take the newest city from origin/output
    python scripts/build_presentation.py --fonts DIR  # also rebuild the fonts (needs fontTools) and the QR code (segno)
    python scripts/build_presentation.py --pictures   # small pictures of all scenes and the README cover (Playwright, Edge)
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import subprocess
import zlib
from datetime import date, timedelta
from pathlib import Path

from neon import city, font, header, scene
from neon.font import draw_text
from neon.pixels import Canvas, hash01, hexc, mix, ramp
from neon.scene import P, SKY, W

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "presentation"
DATA = OUT / "data"
SKY_EXTRA = 120         # rows of night sky added above both pictures, so that they fill a screen
STREET_ROWS = 114       # rows of wet street under the wall (the original has 56)
REPO = "https://github.com/artyz1200-hub/artyz1200-hub"


# --- the published city -------------------------------------------------------------
def refresh() -> None:
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True).stdout
    day = git("log", "-1", "--format=%cs", "origin/output").decode().strip()
    for old in DATA.glob("contribution-city-*.svg"):
        old.unlink()
    (DATA / f"contribution-city-{day}.svg").write_bytes(git("show", "origin/output:contribution-city.svg"))


def snapshot() -> tuple[date, str]:
    path = max(DATA.glob("contribution-city-*.svg"))
    return date.fromisoformat(path.stem[-10:]), path.read_text(encoding="utf-8")


def read_png(data: bytes) -> list[list[tuple]]:
    """Decode a PNG written by Canvas.to_png (8 bit, no row filters)."""
    w, h, _, kind = struct.unpack(">IIBB", data[16:26])
    n, pos, raw = 3 if kind == 2 else 4, 8, b""
    while pos < len(data):
        size, tag = struct.unpack(">I4s", data[pos:pos + 8])
        if tag == b"IDAT":
            raw += data[pos + 8:pos + 8 + size]
        pos += size + 12
    raw, step = zlib.decompress(raw), w * n + 1
    assert all(raw[y * step] == 0 for y in range(h)), "this PNG uses row filters"
    return [[tuple(raw[y * step + 1 + x * n:y * step + 1 + x * n + n]) for x in range(w)] for y in range(h)]


def read_days(end: date, svg: str) -> list[dict]:
    """The level of every day, read back from the window colours."""
    px = read_png(base64.b64decode(re.search(r'<image class="px" x="0" y="0"[^>]*base64,([^"]+)"', svg)[1]))
    last = (end.weekday() + 1) % 7                       # the wall starts on a Sunday and ends today
    weeks = -(-(364 - last) // 7) + 1
    gx = (W - (weeks * city.PITCH - 1)) // 2 + 6
    days = []
    for i in range(365):
        d = end - timedelta(days=364 - i)
        col, row = divmod((weeks - 1) * 7 + last - 364 + i, 7)
        x, y = gx + col * city.PITCH, city.GY + row * city.PITCH
        level = 0
        for k, (base, hi, _) in city.LEVEL.items():
            inner = hi if k < 3 else mix(base, hi, .55)
            if k and px[y][x] == base and px[y + 1][x + 1] in (hi, inner):
                level = k
        days.append({"date": d.isoformat(), "level": level, "count": level, "x": x, "y": y})
    return days


# --- the wall -------------------------------------------------------------------------
def tall(c: Canvas, seed: int, top: float = 0) -> Canvas:
    """The same picture with more night sky above it."""
    out = Canvas(W, c.h + SKY_EXTRA)
    for y in range(SKY_EXTRA):
        for x in range(W):
            out.put(x, y, ramp(SKY, top * y / SKY_EXTRA, x, y))
    for i in range(110):
        x, y = int(hash01(i, 1, seed) * W), int(hash01(i, 2, seed) * SKY_EXTRA)
        out.put(x, y, P["star_hi"] if hash01(i, 3, seed) > .85 else P["star"])
    out.px[SKY_EXTRA:] = [row[:] for row in c.px]
    return out


def walls(days: list[dict]) -> tuple[Canvas, Canvas]:
    """The wall with all windows dark, and as it is. The neon header is left out: the deck says those numbers itself."""
    sign, height = scene.horizontal_sign, city.H
    scene.horizontal_sign = lambda x, y, text, colour, scale=1: sign(-900, y, text, colour, scale)
    city.H = city.STREET + STREET_ROWS
    try:
        dark = city.build([{**d, "level": 0, "count": 0} for d in days], 0)[1]
        lit = city.build(days, 0)[1]
    finally:
        scene.horizontal_sign, city.H = sign, height
    return tall(dark, 21, .1), tall(lit, 21, .1)


def wide(days: list[dict]) -> dict:
    dark, lit = walls(days)
    grid = max(d["x"] for d in days) + city.CELL + 4      # right edge of the facade, as in city.build
    size = 5 * city.PITCH + font.text_width("LESS") + font.text_width("MORE") + 6
    return {"dark": dark.data_uri(), "lit": lit.data_uri(), "w": W, "h": dark.h, "top": SKY_EXTRA + city.GY - 12,
            "street": SKY_EXTRA + city.STREET, "mirror": True, "legend": [grid - size, SKY_EXTRA + city.GY + 7 * city.PITCH + 7, size, 7],
            "pos": [[d["x"], d["y"] + SKY_EXTRA] for d in days]}


def tower(days: list[dict]) -> dict:
    """The same wall for a phone: the year is folded into three floors of 18 weeks."""
    width, per, floor, top = 180, 18, 70, 90
    x0, height = (width - per * city.PITCH) // 2, top + 3 * floor + 20
    first = (date.fromisoformat(days[0]["date"]).weekday() + 1) % 7
    place = lambda i: (x0 + (i // 7 % per) * city.PITCH, top + i // 7 // per * floor + 12 + i % 7 * city.PITCH)

    def paint(lights: bool) -> Canvas:
        c = Canvas(width, height + 60, fill=(0, 0, 0))
        scene.sky(c, horizon=height, stars=90, seed=21)
        c.rect(4, top, width - 8, height - top, P["mid"])
        c.hline(4, width - 5, top, P["mid_hi"]); c.vline(4, top, height, P["mid_rim"]); c.vline(width - 5, top, height, P["mid_rim2"])
        c.rect(0, height, width, 60, hexc("#05030f")); c.hline(0, width - 1, height, hexc("#2a1840"))
        for k in range(3):
            c.rect(x0 - 2, top + k * floor + 10, per * city.PITCH + 3, 7 * city.PITCH + 3, hexc("#07040e"))
        label, month = -9, None
        for week in range((len(days) + first + 6) // 7):
            start = week * 7 - first + (6 if week % per == 0 else 0)          # a floor is named after the end of its first week
            m = date.fromisoformat(days[max(0, start)]["date"])
            if week % per == 0:
                label, month = -9, None
            if m.month != month and week - label >= 4 and week % per < per - 2:
                draw_text(c, place(week * 7)[0], place(week * 7)[1] - 9, m.strftime("%b").upper(), hexc("#a89bd6"), hexc("#05030b"))
                label = week
            month = m.month
        cells = [(*place(i + first), d["level"] if lights else 0) for i, d in enumerate(days)]
        for x, y, level in cells:
            city._window(c, x, y, level, 5)
            if level >= 3:
                c.glow(x + 3, y + 3, 6 if level == 3 else 8, city.LEVEL[level][0], .22)
        for x, y, level in cells:
            if level:
                city._window(c, x, y, level, 5)
        x, y = legend[0], legend[1]
        draw_text(c, x, y + 1, "LESS", hexc("#8a7cc0"))
        for k in range(5):
            city._window(c, x + font.text_width("LESS") + 3 + k * city.PITCH, y, k, 1)
        draw_text(c, x + font.text_width("LESS") + 4 + 5 * city.PITCH, y + 1, "MORE", hexc("#8a7cc0"))
        return c

    size = 5 * city.PITCH + font.text_width("LESS") + font.text_width("MORE") + 6
    legend = [(width - size) // 2, top + 3 * floor + 6, size, 7]
    return {"dark": paint(False).data_uri(), "lit": paint(True).data_uri(), "w": width, "h": height + 60, "top": top, "street": height,
            "mirror": False, "legend": legend, "pos": [list(place(i + first)) for i in range(len(days))]}


# --- the skyline ----------------------------------------------------------------------
def skyline(share: float) -> dict:
    """The invented city, with every window as a separate switch."""
    paint, keep = scene.windows, dict(P)
    slots: dict = {}                                     # window -> the seed of its building
    rule: dict = {}

    def windows(mode):
        def run(c, x, y, w, h, seed, density, pal):
            rule.update(density=density, colours=pal)
            for wy in range(y + 3, y + h - 1, 3):
                floor = hash01(wy, 0, seed) < .18
                for wx in range(x + 2, x + w - 3, 3):
                    slots[wx, wy] = seed
                    r = hash01(wx, wy, seed)
                    if mode == "all":
                        c.put(wx, wy, (255, 255, 255)); c.put(wx + 1, wy, (255, 255, 255))
                    elif not floor and density <= r < density + .1:
                        c.put(wx, wy, P["win_dim"])
        return run

    def without(f, *names):                              # Canvas.put ignores the colour None
        def run(*a, **k):
            P.update({n: None for n in names})
            try:
                return f(*a, **k)
            finally:
                P.update({n: keep[n] for n in names})
        return run

    def picture() -> Canvas:
        base, signs, bb, _ = header._skyline()
        out = Canvas(W, header.WATER)
        out.px = [row[:] for row in base.px[:header.WATER]]
        for sg in signs:
            halo = header.neon(sg.w + 12, sg.h + 12, {(x + 6, y + 6) for x, y in sg.tubes}, sg.colour,
                               radius=5, strength=.6, core_mix=.6)
            scene.composite(out, halo, sg.x - 6, sg.y - 6)
        board = header._billboard_frames(bb["w"], bb["h"])[0]
        for y in range(bb["h"]):
            for x in range(bb["w"]):
                out.put(bb["x"] + x, bb["y"] + y, board.px[y][x])
        return out

    lit = picture()
    others = {n: getattr(scene, n) for n in ("far_city", "lotte", "near_block")}
    try:
        scene.windows = windows("all")
        full = picture()
        scene.windows = windows("none")
        half = picture()                                 # front windows off, the background still on
        scene.far_city = without(others["far_city"], "far_win", "far_win2")
        scene.lotte = without(others["lotte"], "win_cyan", "far_win2")
        scene.near_block = without(others["near_block"], "win_pink", "win_warm2")
        off = picture()
    finally:
        scene.windows = paint
        for n, f in others.items():
            setattr(scene, n, f)

    seen = sorted((x, y) for x, y in slots if full.get(x, y) != half.get(x, y) or full.get(x + 1, y) != half.get(x + 1, y))
    front = [(x, y) for x, y in seen if lit.get(x, y) != half.get(x, y) or lit.get(x + 1, y) != half.get(x + 1, y)]
    real = round(share * len(seen))
    rank = sorted(front, key=lambda p: hash01(p[0], p[1], 2026))
    stay = {p: i for i, p in enumerate(rank[:real])}
    back = [(x, y) for y in range(header.WATER) for x in range(W) if half.get(x, y) != off.get(x, y)]
    mask = lambda x, y: sum(k for k in (1, 2) if full.get(x + k - 1, y) != half.get(x + k - 1, y))
    hx = lambda *ps: "".join("%02x%02x%02x" % p[:3] for p in ps)
    return {
        "off": tall(off, 1).data_uri(), "seen": len(seen), "lit": len(front), "real": real,
        # x, y, colours, and the place among the windows that stay on (-1: goes out)
        "front": [[x, y, hx(lit.get(x, y), lit.get(x + 1, y)), stay.get((x, y), -1)] for x, y in front],
        "back": [[x, y, hx(half.get(x, y)), int(hash01(x, y, 2027) < real / len(front))] for x, y in back],
        # everything that is needed to roll the windows again: x, y, seed of the building, which of its two pixels can be seen
        "slots": [[x, y, slots[x, y], mask(x, y)] for x, y in seen], "density": rule["density"],
        "colours": [[hx(c), hx(mix(c, P["mid"], .35))] for c in rule["colours"]], "deck": header.DECK, "water": header.WATER,
        "train": sprite(header.TRAIN).data_uri(),
    }


def sprite(art) -> Canvas:
    c = Canvas(len(art[0]), len(art))
    c.blit(art, 0, 0)
    return c


# --- facts from the README ------------------------------------------------------------
def months(a: str, b: str) -> list[str]:
    (y, m), (y2, m2), out = map(int, a.split("-")), map(int, b.split("-")), []
    while (y, m) <= (y2, m2):
        out.append(f"{y}-{m:02d}")
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def readme_facts(end: date) -> dict:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    jobs = []
    for title, a, b in re.findall(r"^- .*?\*\*(.+?)\*\*.*?\*(\d\d/\d{4}) – (\d\d/\d{4}|present)\*", text, re.M):
        iso = lambda v: f"{end:%Y-%m}" if v == "present" else f"{v[3:]}-{v[:2]}"
        jobs.append({"title": title, "from": iso(a), "to": iso(b), "now": b == "present"})
    return {"jobs": jobs, "september_certificates": len(re.findall(r"^\|.*\| Sep 2026 \|$", text, re.M))}


def dark_runs(days: list[dict]) -> list[tuple]:
    runs, start = [], None
    for i, d in enumerate([*days, {"level": 1}]):
        if d["level"] == 0:
            start = i if start is None else start
        elif start is not None:
            runs.append((days[start]["date"], days[i - 1]["date"], i - start))
            start = None
    return runs


def numbers(days: list[dict], end: date, svg: str) -> dict:
    lit = [d for d in days if d["level"]]
    total, current, best = map(int, re.search(r"contributions: (\d+) in the last year, current streak (\d+), best (\d+)", svg).groups())
    assert (current, best) == city.streaks(days), "the decoded days do not give the published streaks"
    facts, year = readme_facts(end), months(days[0]["date"][:7], end.isoformat()[:7])
    worked = {m for j in facts["jobs"] for m in months(j["from"], j["to"])}
    june = [d for d in lit if d["date"][:7] == "2026-06"]
    new = next(j for j in facts["jobs"] if j["now"])      # the job that started in the dark weeks
    gap = next(g for g in dark_runs(days) if g[0] <= new["from"] + "-15" <= g[1])
    return {
        "snapshot": end.isoformat(), "first": days[0]["date"], "total": total, "days": len(days), "lit": len(lit),
        "dark": len(days) - len(lit), "share": 100 * len(lit) / len(days),
        "levels": [sum(d["level"] == k for d in days) for k in range(5)],
        "june": {"lit": len(june), "top": sum(d["level"] == 4 for d in june)},
        "gap": {"from": gap[0], "to": gap[1], "days": gap[2]},
        "window": {"date": lit[0]["date"], "leaves": (date.fromisoformat(lit[0]["date"]) + timedelta(days=365)).isoformat()},
        "code": {"lines": sum(len(f.read_text(encoding="utf-8").splitlines()) for f in (ROOT / "scripts").rglob("*.py") if not f.name.startswith("build_"))},
        "months": len(year), "months_with_work": len(worked & set(year)), **facts,
    }


# --- fonts ------------------------------------------------------------------------------
EXTRA = {"?": "##./..#/.#./.../.#.", "%": "#.#/..#/.#./#../#.#"}      # not in neon/font.py, drawn for the deck
SAME = {"’": "'", "–": "-"}


def build_fonts(source: Path) -> None:
    from fontTools import subset
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont
    art = {**font.SMALL, **{k: v.split("/") for k, v in EXTRA.items()}}
    art |= {k: art[v] for k, v in SAME.items()}
    art |= {ch.lower(): art[ch] for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    glyphs, widths, cmap = {".notdef": TTGlyphPen(None).glyph()}, {".notdef": (400, 0)}, {}
    for ch, rows in art.items():
        pen, name = TTGlyphPen(None), f"u{ord(ch):04X}"
        for gy, row in enumerate(rows):
            for run in re.finditer("#+", row):
                x0, x1, y1 = run.start() * 100, run.end() * 100, (5 - gy) * 100
                pen.moveTo((x0, y1 - 100)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y1 - 100)); pen.closePath()
        glyphs[name], widths[name], cmap[ord(ch)] = pen.glyph(), ((len(rows[0]) + 1) * 100, 0), name
    fb = FontBuilder(800, isTTF=True)
    fb.setupGlyphOrder(list(glyphs)); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs); fb.setupHorizontalMetrics(widths)
    fb.setupHorizontalHeader(ascent=600, descent=-200)
    fb.setupNameTable({"familyName": "Neon HUD", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=600, sTypoDescender=-200, usWinAscent=600, usWinDescent=200); fb.setupPost()
    fb.font.flavor = "woff"
    (OUT / "fonts").mkdir(exist_ok=True)
    fb.font.save(str(OUT / "fonts" / "neon-hud.woff"))
    for style in ("Regular", "Bold"):
        f = TTFont(str(source / f"B612-{style}.ttf"))
        s = subset.Subsetter(subset.Options())
        s.populate(unicodes=[*range(0x20, 0x7F), 0xA0, 0xA9, 0xB7, 0xD7, 0x2013, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026, 0x2190, 0x2192])
        s.subset(f)
        f.flavor = "woff"
        f.save(str(OUT / "fonts" / f"b612-{style.lower()}.woff"))
    (OUT / "fonts" / "OFL.txt").write_bytes((source / "OFL.txt").read_bytes())
    build_qr()


def build_qr() -> None:
    """One filled square per dark module, so that no thin lines appear between them on paper."""
    import segno
    rows = [list(r) for r in segno.make(REPO, error="m").matrix_iter(border=3)]
    dark = "".join(f"M{x} {y}h1v1h-1z" for y, r in enumerate(rows) for x, on in enumerate(r) if on)
    (OUT / "img").mkdir(exist_ok=True)
    (OUT / "img" / "qr.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="390" height="390" viewBox="0 0 {len(rows)} {len(rows)}" shape-rendering="crispEdges">'
        f'<path fill="#ffd23f" d="M0 0h{len(rows)}v{len(rows)}H0z"/><path fill="#07040e" d="{dark}"/></svg>\n', encoding="utf-8")


# --- pictures of the finished deck --------------------------------------------------------
def pictures() -> None:
    from playwright.sync_api import sync_playwright
    (OUT / "img" / "thumbs").mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        page = p.chromium.launch(channel="msedge").new_context(viewport={"width": 480, "height": 270}, device_scale_factor=1).new_page()
        page.goto((OUT / "index.html").as_uri())
        page.wait_for_function("window.DECK && DECK.ready")
        page.add_style_tag(content="#progress, #ask { display: none !important }")
        for i in page.evaluate("DECK.scenes.map(s => s.id)"):
            page.evaluate("i => DECK.go(i - 1, DECK.scenes[i - 1].thumb ?? 99, false)", i)
            page.wait_for_timeout(60)
            page.screenshot(path=str(OUT / "img" / "thumbs" / f"{i:02d}.png"))
        page.set_viewport_size({"width": 1440, "height": 720})
        page.evaluate("DECK.go(3, 0, false)")
        page.evaluate("""() => { const t = document.querySelector('#s4 .text'); t.querySelector('h2').textContent = '343 dark windows'; t.querySelector('p').textContent = 'One year of my GitHub, and what it does not show.'; }""")
        page.wait_for_timeout(100)
        page.screenshot(path=str(OUT / "img" / "cover.png"))


def write(name: str, value) -> None:
    path = DATA / f"{name}.js"
    path.write_text(f'DECK.data("{name}", {json.dumps(value, ensure_ascii=False, separators=(",", ":"))});\n', encoding="utf-8")
    print(f"Wrote {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--fonts", type=Path)
    parser.add_argument("--pictures", action="store_true")
    args = parser.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    if args.refresh:
        refresh()
    if args.fonts:
        build_fonts(args.fonts)
    end, svg = snapshot()
    days = read_days(end, svg)
    n = numbers(days, end, svg)
    sky = skyline(n["lit"] / n["days"])
    n["skyline"] = {"seen": sky["seen"], "lit": sky["lit"], "share": 100 * sky["lit"] / sky["seen"], "real": sky["real"], "density": sky["density"]}
    write("numbers", n)
    write("wall", {"days": [[d["date"], d["level"]] for d in days], "wide": wide(days), "tower": tower(days),
                   "levels": [["#%02x%02x%02x" % c for c in city.LEVEL[k]] for k in range(5)]})
    write("skyline", {**sky, "extra": SKY_EXTRA})
    write("rain", {"far": scene.rain(W, 200, 260, 4, (150, 170, 255), 70, 12).data_uri(),
                   "near": scene.rain(W, 200, 90, 7, (200, 215, 255), 110, 13).data_uri(), "h": 200})
    print(json.dumps(n, ensure_ascii=False))
    if args.pictures:
        pictures()


if __name__ == "__main__":
    main()
