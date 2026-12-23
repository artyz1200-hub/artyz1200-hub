/* The shared night: pixel size, rain, and the wall of windows with a camera. */
(function () {
  "use strict";
  const D = DECK, { $ } = D, W = 480;
  const wall = $("#wall"), seoul = $("#seoul"), rain = $("#rain"), ctx = wall.getContext("2d"), rtx = rain.getContext("2d");
  const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
  const pics = {}, glows = {};
  let timer = 0, wiping = null;
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));

  const N = D.night = {
    W, k: 4, dpr: 1, w: 1920, h: 1080, cols: 480, rows: 270, cam: { x: 240, y: 200, s: 4 }, days: [], L: null, near: 96,
    bayer: (x, y) => (BAYER[(y & 3) * 4 + (x & 3)] + .5) / 16,
    /* the same noise as neon/pixels.py */
    hash(x, y, seed) {
      let h = (Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(seed, 982451653)) | 0;
      h = Math.imul(h ^ (h >>> 13), 1274126177);
      return ((h ^ (h >>> 16)) & 0xFFFFFF) / 0x1000000;
    },
    pixels(img) { const c = document.createElement("canvas"); c.width = img.width; c.height = img.height; const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(img, 0, 0); return x.getImageData(0, 0, c.width, c.height); },
    async picture(uri) { const i = new Image(); i.src = uri; await i.decode(); return i; },

    async load() {
      const w = D.store.wall, r = D.store.rain;
      [pics.far, pics.near] = await Promise.all([r.far, r.near].map(N.picture));
      N.colours = w.levels.map(l => l.map(rgb));
      N.layouts = {};
      for (const name of ["wide", "tower"]) {
        const l = w[name], [dark, lit] = await Promise.all([l.dark, l.lit].map(N.picture));
        const art = document.createElement("canvas"); art.width = l.w; art.height = l.h;
        const L = N.layouts[name] = { ...l, name, art, dark: N.pixels(dark), lit: N.pixels(lit), days: w.days.map(([date, level], i) => ({ date, level, i, x: l.pos[i][0], y: l.pos[i][1] })) };
        L.owner = owners(L);
      }
      N.size();
    },

    /* One picture pixel is always a whole number of screen pixels */
    size() {
      const p = D.paper, d = N.dpr = p ? 1 : devicePixelRatio || 1, w = p ? p.w : Math.round(innerWidth * d), h = p ? p.h : Math.round(innerHeight * d);
      N.L = N.layouts[D.tall ? "tower" : "wide"]; N.days = N.L.days;
      N.k = D.tall ? Math.max(1, Math.round(w / 195)) : Math.max(1, Math.ceil(w / W));
      N.w = w; N.h = h; N.cols = Math.ceil(w / N.k); N.rows = Math.ceil(h / N.k);
      document.documentElement.style.setProperty("--u", N.k / d + "px");
      wall.width = w; wall.height = h; wall.style.width = w / d + "px"; wall.style.height = h / d + "px";
      rain.width = N.cols; rain.height = N.rows; N.fit(rain); for (const k in glows) delete glows[k];
      pour();
    },
    fit(c) { c.style.width = c.width * N.k / N.dpr + "px"; c.style.height = c.height * N.k / N.dpr + "px"; },

    /* Which picture is on */
    stage(name) {
      wiping = null; seoul.style.clipPath = "";
      wall.classList.toggle("on", name === "wall"); seoul.classList.toggle("on", name === "seoul"); rain.classList.add("on");
      clearInterval(timer); pour();
      if (!D.reduced && !D.paper) timer = setInterval(() => { if (!document.hidden) pour(); }, 40);
    },
    /* One picture is painted over the other from the top, row by row, as a picture file is written */
    wipe(t, city) {
      if (!wiping) { wiping = true; wall.classList.add("on"); seoul.classList.add("on"); }
      const cut = Math.round(N.rows * (city ? 1 - t : t)) * N.k / N.dpr;
      seoul.style.clipPath = city ? `inset(0 0 ${cut}px 0)` : `inset(${cut}px 0 0 0)`;
      if (t >= 1) { wiping = null; seoul.style.clipPath = ""; wall.classList.toggle("on", !city); seoul.classList.toggle("on", !!city); }
    },

    /* Paint the wall. on(day): its real light. warm(day): light behind the blinds. guess(day): an empty frame. own(day): 1 neon, 2 warm */
    paint({ on = () => true, warm, guess, own } = {}) {
      const L = N.L, out = new ImageData(new Uint8ClampedArray(L.dark.data), L.w, L.h), o = new Uint32Array(out.data.buffer), l = new Uint32Array(L.lit.data.buffer);
      const shine = L.days.map(d => !own && d.level > 0 && on(d));
      for (let i = 0; i < L.owner.length; i++) if (L.owner[i] >= 0 && shine[L.owner[i]]) o[i] = l[i];
      for (const d of L.days) {
        if (own) { const v = own(d); if (v) pane(out, d.x, d.y, v === 1 ? 4 : "warm", L); }
        else if (guess && guess(d)) pane(out, d.x, d.y, "guess", L);
        else if (warm && !d.level && warm(d)) pane(out, d.x, d.y, "warm", L);
      }
      L.art.getContext("2d").putImageData(out, 0, 0);
      return L.art;
    },
    pane: (...a) => pane(...a),

    /* Draw a picture through the camera: its point (x, y) in the middle of the screen, s screen pixels per picture pixel */
    look({ x, y, s, glow = 0, colour = [176, 92, 240], day, floor = 0, roof, shade = 0, art = N.L.art }) {
      Object.assign(N.cam, { x, y, s });
      const { w, h } = N, x0 = Math.floor(x - w / 2 / s), y0 = Math.floor(y - h / 2 / s), nw = Math.ceil(w / s) + 2, nh = Math.ceil(h / s) + 2;
      ctx.imageSmoothingEnabled = false; ctx.fillStyle = "#04020a"; ctx.fillRect(0, 0, w, h);
      ctx.drawImage(art, x0, y0, nw, nh, Math.round((x0 - x) * s + w / 2), Math.round((y0 - y) * s + h / 2), nw * s, nh * s);
      if (floor > 0) {                                             // a calm place for the text under the windows
        const f = (N.boxOf(N.days).y1 + 3 - y) * s + h / 2;
        ctx.globalAlpha = Math.min(1, floor); ctx.fillStyle = "#0d0719"; ctx.fillRect(0, f, w, h - f); ctx.globalAlpha = 1;
      }
      if (roof !== undefined && N.L.name === "tower") { ctx.fillStyle = "#07040e"; ctx.fillRect(0, 0, w, (roof - y) * s + h / 2); }
      if (shade > 0) { ctx.fillStyle = `rgba(7,4,14,${.72 * shade})`; ctx.fillRect(0, 0, Math.round(w * .44 / N.k) * N.k, h); }
      if (glow > 0 && day) halo(day, glow, colour);
    },
    toScreen: (x, y) => [((x - N.cam.x) * N.cam.s + N.w / 2) / N.dpr, ((y - N.cam.y) * N.cam.s + N.h / 2) / N.dpr],
    range: (from, to) => N.days.filter(d => d.date >= from && d.date <= to),
    boxOf(days) { const xs = days.map(d => d.x), ys = days.map(d => d.y); return { x0: Math.min(...xs), x1: Math.max(...xs) + 7, y0: Math.min(...ys), y1: Math.max(...ys) + 7 }; },
    /* Put an element over a box of the picture */
    over(el, b, pad = 0) { const [l, t] = N.toScreen(b.x0 - pad, b.y0 - pad), [r, q] = N.toScreen(b.x1 + pad, b.y1 + pad); el.style.cssText = `left:${l}px;top:${t}px;width:${r - l}px;height:${q - t}px`; },
    /* The first zoom is not smooth if the browser meets the picture only then, so show it to the browser before */
    warmUp() { const c = { ...N.cam }; for (const s of [N.near, 40, 12, 5]) N.look({ ...c, s, day: N.days[6], glow: .5, floor: .5, shade: .5 }); }
  };

  /* Every pixel that differs between the dark and the lit wall belongs to the nearest lit window (or its mirror image) */
  function owners(L) {
    const a = new Uint32Array(L.dark.data.buffer), b = new Uint32Array(L.lit.data.buffer), owner = new Int16Array(a.length).fill(-1);
    const on = L.days.filter(d => d.level).map(d => [d.i, d.x + 3, d.y + 3, L.street + (L.street - 1 - d.y - 3) / .9]);
    for (let i = 0; i < a.length; i++) {
      if (a[i] === b[i]) continue;
      const x = i % L.w, y = (i / L.w) | 0; let best = 1e9;
      for (const v of on) { const dy = y - (y < L.street ? v[2] : v[3]), d = (x - v[1]) ** 2 + dy * dy; if (d < best) { best = d; owner[i] = v[0]; } }
    }
    return owner;
  }

  /* One window, 7 x 7 pixels. kind: 0 to 4 as neon/city.py paints them, or
     warm: the day stays dark, but there is light behind the blinds (the same for a whole month, only the month is known),
     guess: an empty frame, unknown: a pattern of dots with a question mark */
  const WARM = [255, 210, 63], SLAT = [74, 40, 30], PALE = [185, 168, 232], ASK = ["##.", "..#", ".#.", "...", ".#."];
  function pane(im, X, Y, kind, L) {
    const p = im.data, w = im.width;
    const put = (x, y, c, t = 1) => { if (y < 0 || y >= im.height || x < 0 || x >= w) return; const i = (y * w + x) * 4; for (let k = 0; k < 3; k++) p[i + k] = D.mix(p[i + k], c[k], t); p[i + 3] = 255; };
    for (let y = -1; y < 8; y++) for (let x = -1; x < 8; x++) {
      const inside = x >= 0 && y >= 0 && x < 7 && y < 7, edge = x === 0 || y === 0 || x === 6 || y === 6; let c, t = 1;
      if (kind === "warm") { const gap = inside && y % 2 === 1 && !(x === 0 || x === 6); c = gap ? WARM : SLAT; t = gap ? .92 : inside ? .75 : .3; }
      else if (!inside) continue;
      else if (kind === "guess") { if (!edge) continue; c = PALE; t = .85; }
      else if (kind === "unknown") { const q = ASK[y - 1] && ASK[y - 1][x - 2] === "#"; c = q ? PALE : (x + y) % 2 ? [58, 44, 92] : [20, 12, 38]; }
      else {
        const [base, hi, lo] = N.colours[kind];
        c = kind === 0 ? (y === 0 ? hi : base) : x >= 2 && x <= 4 && y >= 2 && y <= 4 ? hi
          : kind >= 3 && x >= 1 && x <= 5 && y >= 1 && y <= 5 ? base.map((v, k) => D.mix(v, hi[k], .55)) : kind < 3 && x === 1 && y === 1 ? hi : x === 6 || y === 6 ? lo : base;
      }
      put(X + x, Y + y, c, t);
      if (inside && L && L.mirror) put(X + x, L.street + Math.round((L.street - 1 - Y - y) / .9), c, t * .32);     // on the wet street
    }
  }

  /* Close to the glass the light gets a finer grain than the picture has. Made for the deck. */
  function halo(day, a, colour) {
    const n = Math.max(2, Math.round(N.near / N.k)), pad = 5, size = (7 + 2 * pad) * n, key = colour.join();
    let glow = glows[key];
    if (!glow) {
      glow = glows[key] = document.createElement("canvas"); glow.width = glow.height = size;
      const g = glow.getContext("2d"), im = g.createImageData(size, size);
      for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
        const wx = (x + .5) / n - pad - 3.5, wy = (y + .5) / n - pad - 3.5, inside = Math.max(Math.abs(wx), Math.abs(wy)) < 3.5;
        const out = Math.hypot(Math.max(0, Math.abs(wx) - 3.5), Math.max(0, Math.abs(wy) - 3.5));
        let t = inside ? .95 * Math.max(0, 1 - Math.hypot(wx, wy + .8) / 5.4) : .42 * Math.max(0, 1 - out / pad) ** 2;
        t = Math.floor(t * 7 + N.bayer(x, y)) / 7;
        im.data.set([...colour, 255 * Math.min(1, t) * .62], (y * size + x) * 4);
      }
      g.putImageData(im, 0, 0);
    }
    const s = N.cam.s, x = (day.x - pad - N.cam.x) * s + N.w / 2, y = (day.y - pad - N.cam.y) * s + N.h / 2;
    ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = a;
    ctx.drawImage(glow, x, y, (7 + 2 * pad) * s, (7 + 2 * pad) * s);
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
  }

  /* The rain is the one of the project: two tiles that loop, 200 rows in 0.9 and 0.55 s */
  function pour() {
    if (!pics.near) return;
    const t = D.reduced || D.paper ? 0 : D.clock() / 1000, h = D.store.rain.h;
    rtx.clearRect(0, 0, rain.width, rain.height);
    for (const [name, dur] of [["far", .9], ["near", .55]]) {
      const off = Math.floor(t / dur * h) % h;
      for (let y = off - h; y < rain.height; y += h) rtx.drawImage(pics[name], 0, y);
    }
  }

  /* The whole picture on the screen as one image, for the printer */
  N.still = () => {
    const c = document.createElement("canvas"); c.width = N.w; c.height = N.h;
    const g = c.getContext("2d"); g.imageSmoothingEnabled = false;
    if (seoul.classList.contains("on")) g.drawImage(seoul, 0, 0, seoul.width * N.k, seoul.height * N.k); else g.drawImage(wall, 0, 0);
    g.drawImage(rain, 0, 0, rain.width * N.k, rain.height * N.k);
    return c.toDataURL("image/png");
  };
})();
