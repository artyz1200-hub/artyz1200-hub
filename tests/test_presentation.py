"""The slides must say exactly what the project says.   python -m pytest tests

The numbers are computed here again, not with scripts/build_presentation.py.
The tests that open the page need Playwright and Microsoft Edge and are skipped without them.
"""
import base64
import json
import re
import struct
import sys
import zlib
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DECK = ROOT / "docs" / "presentation"
sys.path.insert(0, str(ROOT / "scripts"))
from neon import city, header  # noqa: E402
from neon.pixels import hash01  # noqa: E402

HTML = (DECK / "index.html").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
SVG = next(DECK.glob("data/contribution-city-*.svg"))


def data(name):
    return json.loads(re.search(r"\{.*\}", (DECK / "data" / f"{name}.js").read_text(encoding="utf-8"), re.S)[0])


N, WALL, SEOUL = data("numbers"), data("wall"), data("skyline")
DAYS = [{"date": d, "level": level, "count": level} for d, level in WALL["days"]]
LIT = [d for d in DAYS if d["level"]]


def pictures(svg):
    """Size and raw pixels of every picture inside an SVG."""
    out = []
    for text in re.findall(r'base64,([^"]+)"', svg):
        b, pos, raw = base64.b64decode(text), 8, b""
        while pos < len(b):
            n, tag = struct.unpack(">I4s", b[pos:pos + 8])
            raw += b[pos + 8:pos + 8 + n] if tag == b"IDAT" else b""
            pos += n + 12
        out.append((b[16:24], zlib.decompress(raw)))
    return out


def long_date(v, year=True):
    d = date.fromisoformat(v)
    return f"{d.day} {d:%B}" + (f" {d.year}" if year else "")


def test_the_days_rebuild_the_published_city():
    svg = SVG.read_text(encoding="utf-8")
    total, current, best = map(int, re.search(r"contributions: (\d+) in the last year, current streak (\d+), best (\d+)", svg).groups())
    assert pictures(city.build(DAYS, total)[0]) == pictures(svg)
    assert city.streaks(DAYS) == (current, best) and N["total"] == total
    assert N["snapshot"] == SVG.stem[-10:] == DAYS[-1]["date"]
    assert [date.fromisoformat(d["date"]) for d in DAYS] == [date.fromisoformat(DAYS[0]["date"]) + timedelta(days=i) for i in range(365)]


def expected():
    june = [d for d in LIT if d["date"].startswith("2026-06")]
    middle = next(i for i, d in enumerate(DAYS) if d["date"] == "2026-10-01")
    a = b = middle
    while not DAYS[a - 1]["level"]:
        a -= 1
    while not DAYS[b + 1]["level"]:
        b += 1
    slots = {(x, y): seed for x, y, seed, _ in SEOUL["slots"]}
    on = [p for p, seed in slots.items() if hash01(p[1], 0, seed) >= .18 and hash01(*p, seed) < .32]
    lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in (ROOT / "scripts").rglob("*.py") if p.name != "build_presentation.py")
    return {
        "days|0": "365", "lit|0": str(len(LIT)), "dark|0": str(365 - len(LIT)), "share|0": f"{100 * len(LIT) / 365:.0f}", "total|0": str(N["total"]),
        "levels.4|0": str(sum(d["level"] == 4 for d in DAYS)), "june.lit|0": str(len(june)), "june.top|0": str(sum(d["level"] == 4 for d in june)),
        "gap.days|0": str(b - a + 1), "gap.from|day": long_date(DAYS[a]["date"], False), "gap.to|day": long_date(DAYS[b]["date"], False),
        "window.date|date": long_date(LIT[0]["date"]), "window.leaves|date": long_date((date.fromisoformat(LIT[0]["date"]) + timedelta(days=365)).isoformat()),
        "snapshot|date": long_date(DAYS[-1]["date"]), "code.lines|int": f"{lines:,}",
        "september_certificates|word": ["zero", "one", "two", "three", "four", "five", "six", "seven"][README.count("| Sep 2026 |")],
        "skyline.seen|int": f"{len(slots):,}", "skyline.lit|0": str(len(on)), "skyline.share|0": f"{100 * len(on) / len(slots):.0f}", "skyline.density|2": "0.32",
    }


def test_the_first_light_really_leaves():
    """github.py asks for the 365 days that end today."""
    first, leaves = (date.fromisoformat(N["window"][k]) for k in ("date", "leaves"))
    assert leaves - timedelta(days=364) > first >= leaves - timedelta(days=1) - timedelta(days=364)
    assert "timedelta(days=364)" in (ROOT / "scripts/neon/github.py").read_text(encoding="utf-8")


def test_there_was_a_job_or_a_team_in_every_month():
    spans = [(b + a, d + c) for a, b, c, d in re.findall(r"\*(\d\d)/(\d{4}) – (?:(\d\d)/(\d{4})|present)\*", README)]
    months = {d["date"][:7].replace("-", "") for d in DAYS}
    assert all(any(a <= m <= (b or "999999") for a, b in spans) for m in months)
    started = [a for a, b in spans if not b]
    assert started == ["202609"], "the new job started in September 2026"
    assert not any(d["level"] for d in DAYS if d["date"][:7] in ("2026-09", "2026-10"))


def test_no_result_is_typed_into_the_page():
    body = re.sub(r"<script.*?</script>", "", HTML[HTML.index("<main"):], flags=re.S)
    for text in re.findall(r">([^<>]*\d[^<>]*)<", body):
        left = re.sub(r"artyz1200|B612|© 2012|1\.1|between 0 and 1", "", text)
        assert not re.search(r"\d", left), text


def test_the_page_is_closed_small_and_clean():
    files = [p for p in DECK.rglob("*") if p.is_file()]
    assert sum(p.stat().st_size for p in files) < 15e6
    for f in [p for p in files if p.suffix in (".html", ".css", ".js", ".svg")]:
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"""(<script[^>]+src|<link[^>]+stylesheet[^>]+href|<img[^>]+src|@import|url\()\s*=?\s*["']?\s*(https?:)?//""", t), f.name
        assert not re.search(r"[A-Z]:[\\/]|file:///|/Users/|gh[pousr]_\w{20}|[\w.]+@[\w-]+\.\w+", re.sub(r"base64,[\w+/=]+", "", t)), f.name


@pytest.fixture(scope="module")
def page():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge")
        except api.Error:
            pytest.skip("Microsoft Edge is not installed")
        page = browser.new_context(offline=True, viewport={"width": 1366, "height": 768}).new_page()
        page.problems = []
        page.on("console", lambda m: page.problems.append(m.text))
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.on("request", lambda r: page.problems.append(r.url) if r.url.startswith("http") else None)
        page.goto((DECK / "index.html").as_uri())
        page.wait_for_function("window.DECK && DECK.ready", timeout=30000)
        yield page
        browser.close()


def test_the_numbers_on_the_screen(page):
    want = expected()
    got = page.evaluate("[...document.querySelectorAll('[data-n]')].map(e => [e.dataset.n, e.textContent])")
    assert {k for k, _ in got} == set(want)
    for key, text in got:
        assert text == want[key], key


def test_the_invented_city_is_the_one_of_the_project(page):
    """Without the train, the canvas shows the picture that neon/header.py paints (above the fountain)."""
    header.skyline_svg()
    page.evaluate("location.hash = '5.0'")
    page.wait_for_function("DECK.now.id === 5 && !DECK.now.busy()")
    px = base64.b64decode(page.evaluate("(() => { const d = DECK.seoul.picture.city.data; let s = ''; for (let i = 0; i < d.length; i += 4) s += String.fromCharCode(d[i], d[i + 1], d[i + 2]); return btoa(s); })()"))
    real, extra = header.PREVIEW["skyline"].px, SEOUL["extra"]
    for y in range(header.DECK + 5):
        assert px[(y + extra) * 1440:(y + extra + 1) * 1440] == bytes(v for p in real[y] for v in p[:3]), y
    assert page.evaluate("DECK.seoul.picture.lit.length") == N["skyline"]["lit"]


def test_the_train_leaves_the_real_share(page):
    page.evaluate("location.hash = '6.1'")
    page.wait_for_function("DECK.now.id === 6 && DECK.step === 1 && !DECK.now.busy()")
    stay = page.evaluate("DECK.seoul.picture.front.filter(w => w.real).length")
    assert stay == round(len(LIT) / 365 * len(SEOUL["slots"]))


def test_keys_go_through_the_whole_deck_and_back(page):
    page.evaluate("location.hash = '1'")
    page.wait_for_function("DECK.now.id === 1")
    steps = page.evaluate("DECK.scenes.flatMap(s => Array.from({ length: s.steps }, (_, k) => `${s.id}.${k}`))")
    seen = []
    for _ in range(3 * len(steps)):                      # two presses per step at most: finish the animation, go on
        seen.append(page.evaluate("`${DECK.now.id}.${DECK.step}`"))
        page.keyboard.press("ArrowRight")
    assert list(dict.fromkeys(seen)) == steps
    page.evaluate("DECK.now.finish()")
    back = []
    for _ in steps:
        back.append(page.evaluate("`${DECK.now.id}.${DECK.step}`"))
        page.keyboard.press("ArrowLeft")
    assert back == steps[::-1]


def test_nothing_was_reported(page):
    assert page.problems == []
