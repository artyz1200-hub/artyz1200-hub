/* The invented city. A train crosses the bridge and leaves the real share of lit windows behind it. */
(function () {
  "use strict";
  const D = DECK, N = D.night, { $, mix, clamp } = D, W = 480, TRAIN = 91;
  const canvas = $("#seoul"), ctx = canvas.getContext("2d");
  const el = $("#s6"), input = $("input", el), rail = $(".rail", el), mark = $(".rail i", el), real = $(".side.real", el), fake = $(".side.fake", el);
  let S, base, train, city, slots, roll = 0, frame = 0, p = 0, late = 0, run = null, timer = 0, front, back, top = 0, out, view = 0;

  D.seoul = { load, get picture() { return { city, front, back, p, lit: rolled(roll) }; } };        // the tests read this
  async function load() {
    if (S) return;
    const s = D.store.skyline, [a, b] = await Promise.all([N.picture(s.off), N.picture(s.train)]);
    base = N.pixels(a); train = N.pixels(b).data; city = new ImageData(W, base.height);
    const rgb = h => (255 << 24 | parseInt(h.slice(4, 6), 16) << 16 | parseInt(h.slice(2, 4), 16) << 8 | parseInt(h.slice(0, 2), 16)) >>> 0;
    // the windows that stay on get the colours of the real wall, in the real proportions
    const n = D.store.numbers.levels, sum = n[1] + n[2] + n[3] + n[4], L = D.store.wall.levels;
    const level = r => { let q = (r + .5) / s.real * sum, k = 1; while (k < 4 && q > n[k]) q -= n[k++]; return k; };
    front = s.front.map(([x, y, c, r]) => { const v = r < 0 ? null : L[level(r)]; return { x, i: (y + s.extra) * W + x, a: rgb(c.slice(0, 6)), b: rgb(c.slice(6)), real: v && [rgb(v[1].slice(1)), rgb(v[0].slice(1))] }; });
    back = s.back.map(([x, y, c, stay]) => ({ x, i: (y + s.extra) * W + x, a: rgb(c), stay }));
    slots = s.slots.map(([x, y, seed, mask]) => ({ x, y, seed, mask, i: (y + s.extra) * W + x }));
    S = { ...s, tones: s.colours.map(c => c.map(rgb)) };
  }

  /* The rule of neon/scene.py: some floors are dark, and a window has light if its number is below the density. n = 0 is the real picture. */
  function rolled(n) {
    return slots.map(w => { const seed = w.seed + n * 1009; return N.hash(w.y, 0, seed) >= .18 && N.hash(w.x, w.y, seed) < S.density ? { ...w, tone: S.tones[Math.floor(N.hash(w.x, w.y, seed + 1) * S.tones.length)] } : null; }).filter(Boolean);
  }
  let night = [];

  /* Everything above the water. The train is at `late` = 0 in its place, at 1 still outside the picture. */
  function paint(withTrain) {
    const o = new Uint32Array(city.data.buffer), edge = p * W, nose = Math.round(mix(60, W - 2, p) - 62 * late);
    o.set(new Uint32Array(base.data.buffer));
    if (roll) for (const w of night) { if (w.mask & 1) o[w.i] = w.tone[0]; if (w.mask & 2) o[w.i + 1] = w.tone[1]; }
    else for (const w of front) {
      if (w.x >= edge) { o[w.i] = w.a; o[w.i + 1] = w.b; }
      else if (w.real) { o[w.i] = w.real[0]; o[w.i + 1] = w.real[1]; }
    }
    for (const w of back) if (w.x >= edge || w.stay) o[w.i] = w.a;
    if (!withTrain) return nose;
    const t = new Uint32Array(train.buffer), h = t.length / TRAIN, y0 = S.deck + S.extra - h;
    for (let y = 0; y < h; y++) for (let x = 0; x < TRAIN; x++) { const X = nose - TRAIN + x, c = t[y * TRAIN + x]; if (c && X >= 0 && X < W) o[(y0 + y) * W + X] = c; }
    return nose;
  }
  /* The river: the same mirror as in neon/scene.py */
  function river(o, first, rows) {
    const s = city.data, water = S.water + S.extra, phase = frame / 3 * 2 * Math.PI, WET = [5, 3, 15], WET2 = [10, 6, 32];
    for (let d = 0; d < rows; d++) {
      const sy = water - 1 - Math.floor(d * .9), amp = .6 + d / 14, fade = .3 + Math.min(1, d / 59) * .45, drop = N.hash(d, frame, 5) < .12 + d / 59 * .2;
      for (let x = 0; x < W; x++) {
        const dx = Math.round(Math.sin(d * .85 + phase + x * .035) * amp + (N.hash(Math.floor(x / 7), d, frame) - .5)), i = (sy * W + clamp(x + dx, 0, W - 1)) * 4, j = ((first + d) * W + x) * 4;
        const lum = (s[i] + s[i + 1] + s[i + 2]) / 765, t = fade * (lum > .45 ? .55 : 1);
        for (let c = 0; c < 3; c++) { let v = mix(mix(s[i + c], WET[c], t), WET2[c], .25); if (drop && lum < .5) v = mix(v, WET[c], .6); o[j + c] = v; }
        o[j + 3] = 255;
      }
    }
  }
  function draw() {
    const ride = D.now.id === 6, nose = paint(ride), water = S.water + S.extra, above = water - top;
    out.data.set(city.data.subarray(top * W * 4, water * W * 4));
    river(out.data, above, out.height - above);
    ctx.putImageData(out, 0, 0);
    // a phone is narrower than the city: it looks at the big screen first, and then it rides along with the train
    const u = N.k / N.dpr, sw = N.w / N.dpr, wide = Math.min(W, sw / u); view = (W - wide) * (D.tall ? (ride ? p : .72) : .5);
    canvas.style.left = -view * u + "px";
    if (!ride) return;
    const mid = (nose - TRAIN / 2 - view) * u, y = (above + 7) * u, gap = 6 * u, wr = real.offsetWidth, wf = fake.offsetWidth;
    mark.style.transform = `translateX(${(nose - TRAIN - 2 - view) * u}px)`;
    const place = (e, x) => { e.style.transform = `translate(${x}px,${y}px)`; };
    if (D.tall) { place(real, gap); place(fake, sw - wf - gap); }
    else { const m = clamp(mid, wr * .1, sw - wf * .1); place(real, m - wr - gap); place(fake, m + gap); }
    real.classList.toggle("off", p < .04); fake.classList.toggle("off", p > .96);
  }
  function set(v) { p = v; input.value = Math.round(v * 100); draw(); }
  function size() {
    // on a phone the river takes more of the screen, because the labels stand on it
    const rows = N.rows, wet = Math.min(140, Math.round(rows * (D.tall ? .34 : .27)));
    top = Math.max(0, S.water + S.extra - (rows - wet));
    canvas.width = W; canvas.height = rows; N.fit(canvas); out = ctx.createImageData(W, rows);
    rail.style.top = (S.deck + S.extra - top - 13) * N.k / N.dpr + "px";
  }
  const base2 = {
    busy: () => !!run && run.running, finish() { if (run && run.running) run.finish(); },
    leave() { roll = 0; clearInterval(timer); if (run) run.stop(); run = null; },
    enter() {
      if (run) run.stop(); run = null;
      N.stage("seoul"); size(); late = 0; clearInterval(timer);
      if (!D.reduced && !D.paper) timer = setInterval(() => { if (document.hidden) return; frame = (frame + 1) % 3; if (!this.busy()) draw(); }, 400);
    },
    later() { load().then(() => { if (D.now === this) D.go(D.at, D.step, false); }); }
  };

  const again = n => { roll = n; night = n ? rolled(n) : []; draw(); };
  D.scene(5, { ...base2, steps: 2, thumb: 0,
    show(step, { animate, entering, prev }) {
      if (!S) return this.later();
      if (entering) this.enter(); else if (run) run.stop();
      p = 0;
      if (step === 0) { again(0); if (animate && prev === 4) run = D.tween(2200, t => N.wipe(t, true)); return; }
      if (animate && !entering) { let last = 0; run = D.tween(1500, t => { const n = 1 + Math.floor(t * 5); if (n !== last) again(last = n); }); } else again(6);
    },
    resize() { size(); draw(); }
  });

  // the conclusion comes after the ride
  const say = k => { for (const e of D.$$(".text", el)) { const off = +e.dataset.at !== k; if (e.classList.contains("off") !== off) e.classList.toggle("off", off); } };
  D.scene(6, { ...base2, steps: 2,
    show(step, { animate, entering, prev }) {
      if (!S) return this.later();
      if (entering) this.enter(); else if (run) run.stop();
      if (step === 0) { if (animate && prev === 5) { p = 0; run = D.tween(1100, t => { late = 1 - D.ease(t); set(0); }); } else set(0); return; }
      late = 0;
      if (animate && !entering) { const a = p; run = D.tween(5200 * (1 - a), t => { set(mix(a, 1, t)); say(t < .9 ? 0 : 1); }); } else set(1);
    },
    resize() { size(); draw(); }
  });
  $("#s5 .roll").addEventListener("click", () => { if (run && run.running) run.finish(); again(roll + 1); });
  input.addEventListener("input", () => { if (run) run.stop(); late = 0; p = input.value / 100; draw(); });
})();
