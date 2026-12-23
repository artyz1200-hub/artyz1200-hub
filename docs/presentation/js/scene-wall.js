/* All scenes in front of the wall of windows. */
(function () {
  "use strict";
  const D = DECK, N = D.night, { $, $$, mix, ease, clamp } = D;
  const F = () => D.store.numbers;

  /* ------------------------------------------------------------ camera places */
  const first = () => N.days.find(d => d.date === F().window.date);
  const month = m => N.range(m + "-01", m + "-31");
  const close = () => {
    const d = first(), s = N.near = Math.round((D.tall ? Math.min(N.w * .72, N.h * .36) : N.h * .62) / 7);
    return D.tall ? { x: d.x + 3.5, y: d.y + 3.5 + N.h * .2 / s, s } : { x: d.x + 3.5 - N.w * .19 / s, y: d.y + 3.5, s };
  };
  const whole = () => {
    const L = N.L;
    if (!D.tall) {        // the names of the days and the last week are both on the screen, at any width
      const s = Math.min(N.k, N.w / 454);
      return { x: Math.min(240, 9 + N.w / 2 / s), y: L.top + (N.rows / 2 - 72) * N.k / s, s };
    }
    const s = Math.max(1, Math.min(Math.floor(N.w / 146), Math.floor(N.h * .69 / 226)));
    return { x: L.w / 2, y: L.top + N.h * .29 / s, s };       // the text gets the first fifth of a phone
  };
  const legend = () => {
    const [x, y, w] = N.L.legend, s = Math.floor(N.w * (D.tall ? .9 : .76) / w);
    return { x: x + w / 2, y: y + 3.5 - N.h * (D.tall ? .02 : .06) / s, s, roof: y - 34 };
  };
  const june = () => {
    const b = N.boxOf(month("2026-06")), s = Math.floor(D.tall ? N.w / (b.x1 - b.x0 + 18) : .84 * N.h / 72);
    return { x: (b.x0 + b.x1) / 2 - (D.tall ? 0 : N.w * .22 / s), y: (b.y0 + b.y1) / 2 - 5 - (D.tall ? N.h * .1 / s : 0), s, roof: b.y0 - 12, shade: D.tall ? 0 : 1 };
  };
  const autumn = () => {
    const b = N.boxOf(N.range("2026-09-01", "2026-10-31")), s = Math.floor(D.tall ? N.w / (b.x1 - b.x0 + 10) : .72 * N.h / 72);
    return { x: (b.x0 + b.x1) / 2, y: b.y0 - 13 + N.h / 2 / s - (D.tall ? .14 * N.h / s : 0), s, roof: b.y0 - 12, floor: 1 };
  };
  /* A zoom that feels even: the size changes by the same factor every moment */
  function between(a, b, t) {
    const s = a.s * Math.pow(b.s / a.s, t), q = a.s === b.s ? t : (1 / a.s - 1 / s) / (1 / a.s - 1 / b.s);
    return { x: mix(a.x, b.x, q), y: mix(a.y, b.y, q), s };
  }

  /* ------------------------------------------------------------ one running animation */
  let run = null;
  const play = (yes, ms, draw) => { if (run) run.stop(); run = null; if (yes) run = D.tween(ms, draw); else draw(1); };
  const busy = () => !!run && run.running;
  const base = {
    busy, finish() { if (busy()) run.finish(); }, leave() { if (run) run.stop(); run = null; },
    resize() { this.show(D.step, { animate: false, entering: true, from: -1, prev: 0 }); }
  };
  /* The headline waits until the camera has almost stopped, because it stands where the camera passes */
  const hide = (el, on) => { if (el && el.classList.contains("off") !== on) el.classList.toggle("off", on); };
  const text = (el, step) => $(`.text[data-at="${step}"]`, el);

  D.scene(1, { ...base,
    show(step, { entering }) {
      const c = close(), d = first();
      if (entering) N.stage("wall");
      N.paint({ on: x => x === d });
      play(false, 0, () => N.look({ ...c, day: d, glow: 1 }));
    }
  });

  D.scene(2, { ...base, steps: 2, thumb: 0,
    show(step, { animate, entering, prev }) {
      const d = first(), a = close(), b = whole(), c = legend();
      if (entering) N.stage("wall");
      N.paint({ on: x => x === d });
      if (step === 0) return play(animate && prev === 1, 3200, t => {
        const e = ease(t); N.look({ ...between(a, b, e), day: d, glow: Math.max(0, 1 - e * 1.6) }); hide(text(this.el, 0), t < .8);
      });
      play(animate && !entering, 1500, t => { N.look({ ...between(b, c, ease(t)), roof: t < .75 ? undefined : c.roof }); hide(text(this.el, 1), t < .75); });
    }
  });

  /* ------------------------------------------------------------ the guess: windows without light, in a fixed random order */
  let guess = null, order = null;
  const rank = i => { if (!order) { order = []; N.days.map(d => [N.hash(d.i, 3, 99), d.i]).sort((a, b) => a[0] - b[0]).forEach(([, i], k) => { order[i] = k; }); } return order[i]; };
  const slider = $("#s3 input"), shown = $("#s3 .guess b");
  const drawGuess = () => { shown.textContent = guess === null ? "?" : guess; N.paint({ on: () => false, guess: d => rank(d.i) < (guess || 0) }); };
  slider.addEventListener("input", () => { if (busy()) run.finish(); guess = +slider.value; drawGuess(); N.look(whole()); });

  D.scene(3, { ...base,
    show(step, { animate, entering, prev }) {
      const a = legend(), b = whole();
      if (entering) N.stage("wall");
      drawGuess(); slider.style.visibility = "hidden";
      play(animate && prev === 2, 1200, t => { N.look(between(a, b, ease(t))); hide(text(this.el, 0), t < .8); hide($(".guess", this.el), t < .8); if (t >= 1) N.over(slider, N.boxOf(N.days), 3); });
    }
  });

  D.scene(4, { ...base,
    show(step, { animate, entering, prev }) {
      const lit = N.days.filter(d => d.level), b = whole(); let last = -2;
      if (entering) N.stage("wall");
      $(".guessed", this.el).textContent = guess === null ? "" : ` You guessed ${guess}.`;
      // the lights come on in the order of the year, after a moment of darkness
      play(animate && prev === 3, 4200, t => {
        const n = Math.floor(clamp((t - .14) / .72, 0, 1) * lit.length);
        if (n !== last) { last = n; const on = new Set(lit.slice(0, n)); N.paint({ on: d => on.has(d) }); N.look(b); }
        hide(text(this.el, 0), t < .9);
      });
    }
  });

  D.scene(7, { ...base,
    show(step, { animate, entering, prev }) {
      const c = june(), days = month("2026-06").filter(d => d.level); let last = -1;
      if (entering) N.stage("wall");
      play(animate && prev === 6, 2600, t => {
        const n = Math.floor(clamp((t - .4) / .55, 0, 1) * days.length);
        if (n !== last) { last = n; const off = new Set(days.slice(n)); N.paint({ on: d => !off.has(d) }); N.look(c); }
        if (animate && prev === 6) N.wipe(Math.min(1, t / .35), false);
        hide(text(this.el, 0), t < .36);
      });
    }
  });

  D.scene(8, { ...base, steps: 2, thumb: 0,
    show(step, { animate, entering, prev }) {
      const a = june(), b = autumn();
      if (entering) N.stage("wall");
      N.paint();
      play(animate && prev === 7, 6000, t => {                 // slow on purpose: nothing happens for a long time
        const e = t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
        N.look({ ...between(a, b, e), roof: D.tall && t > .5 ? b.roof : D.tall ? undefined : b.roof, shade: a.shade * Math.max(0, 1 - e * 4), floor: Math.min(1, e * 4) });
        hide(text(this.el, 0), step !== 0 || t < .94);
      });
    }
  });

  /* Weeks light up one after another. The light is the same for all days of a month, because only the month is known. */
  const autumnDay = d => d.date >= "2026-09-01" && d.date <= "2026-10-31";
  D.scene(9, { ...base, steps: 2,
    show(step, { animate, entering, prev }) {
      const a = autumn(), b = whole(), days = N.days.filter(autumnDay), i0 = days[0].i, i1 = days[days.length - 1].i, jobs = $(".jobs", this.el); let last = -1;
      if (entering) N.stage("wall");
      if (step === 0) return play(animate && prev === 8, 1700, t => {
        const n = Math.floor(t * 10); if (n === last) return; last = n;
        N.paint({ warm: d => autumnDay(d) && (d.i - i0) / 7 < n }); N.look(a);
      });
      play(animate && !entering, 3600, t => {
        const e = ease(Math.min(1, t * 1.35)), n = Math.floor(clamp((t - .35) / .6, 0, 1) * 40);
        if (n !== last) { last = n; N.paint({ warm: d => autumnDay(d) || Math.max(i0 - d.i, d.i - i1) / 7 < n }); }
        N.look({ ...between(a, b, e), floor: 1 - e * 3 });
        hide(text(this.el, 1), t < .62); hide(jobs, t < 1);
        if (t >= 1) labels(jobs);
      });
    }
  });
  /* One line per job, under the days it covers. Company names stay out. */
  const NAMES = [[/^Student Assistant/, "Student assistant"], [/Autonomous/, "Racing team"], [/^Working Student/, "New job"]];
  function labels(ul) {
    ul.replaceChildren(...(D.tall ? [] : NAMES.map(([re, name], i) => {
      const j = F().jobs.find(j => re.test(j.title)), b = N.boxOf(N.range(j.from + "-01", j.to + "-31")), li = document.createElement("li"), s = document.createElement("span");
      const [l, t] = N.toScreen(b.x0, N.L.street + 9 + i * 15), [r] = N.toScreen(b.x1, 0);
      li.style.cssText = `left:${l}px;top:${t}px;width:${r - l}px`; s.textContent = name; li.append(s);
      return li;
    })));
  }

  /* ------------------------------------------------------------ three kinds of windows, very close */
  D.scene(10, { ...base,
    show(step, { entering }) {
      if (entering) N.stage("wall");
      const tall = D.tall, c = document.createElement("canvas"), g = c.getContext("2d"); c.width = c.height = 48;
      g.fillStyle = "#0d0719"; g.fillRect(0, 0, 48, 48); g.fillStyle = "#07040e";
      if (tall) g.fillRect(6, 0, 11, 48); else g.fillRect(0, 14, 48, 11);
      const im = g.getImageData(0, 0, 48, 48), at = i => tall ? [8, 8 + 8 * i] : [8 + 8 * i, 16];
      [0, 4, "warm", "unknown", 0].forEach((k, i) => { const [x, y] = at(i); N.pane(im, tall ? x : x - 4, tall ? y - 4 : y, k); });
      g.putImageData(im, 0, 0);
      const s = Math.floor(tall ? N.h * .165 / 8 : Math.min(N.w * .27 / 8, N.h * .37 / 7)), left = N.w * .06;
      play(false, 0, () => N.look(tall ? { x: 8 + (N.w / 2 - left) / s, y: 24 - N.h * .01 / s, s, art: c } : { x: 12 + 8 + 3.5, y: 16 + 3.5 + N.h * .085 / s, s, art: c }));
      $$("li", this.el).forEach((li, i) => {
        const [x, y] = [tall ? 8 : 12 + 8 * i, tall ? 12 + 8 * i : 16], [l, t] = N.toScreen(tall ? x + 9 : x, tall ? y : y + 9.6), [r] = N.toScreen(x + 7, 0);
        li.style.cssText = `left:${l}px;top:${t}px;width:${tall ? N.w / N.dpr - l - left / N.dpr : r - l}px`;
      });
    }
  });

  /* ------------------------------------------------------------ the year of the viewer */
  const mine = new Uint8Array(400), grid = $("#s11 .grid"), mark = $("i", grid), count = $("#s11 .count");
  let cursor = 178, brush = null;
  function drawMine() {
    const n = [0, 0, 0]; N.days.forEach(d => n[mine[d.i]]++);
    N.paint({ own: d => mine[d.i] }); N.look(whole());
    count.textContent = n[1] + n[2] ? `${n[1]} seen, ${n[2]} not seen.` : "";
    const d = N.days[cursor], [x, y] = N.toScreen(d.x, d.y), s = N.cam.s / N.dpr, r = grid.getBoundingClientRect();
    mark.style.cssText = `left:${x - r.left}px;top:${y - r.top}px;width:${7 * s}px;height:${7 * s}px`;
  }
  const under = e => { const s = N.cam.s / N.dpr; let best = null, near = 7 * s; for (const d of N.days) { const [x, y] = N.toScreen(d.x + 3.5, d.y + 3.5), q = Math.hypot(x - e.clientX, y - e.clientY); if (q < near) { near = q; best = d; } } return best; };
  grid.addEventListener("pointerdown", e => { const d = under(e); if (!d || e.button) return; cursor = d.i; brush = mine[d.i] = (mine[d.i] + 1) % 3; try { grid.setPointerCapture(e.pointerId); } catch { /* a synthetic event */ } drawMine(); });
  grid.addEventListener("pointermove", e => { if (brush === null) return; const d = under(e); if (d && (mine[d.i] !== brush || cursor !== d.i)) { cursor = d.i; mine[d.i] = brush; drawMine(); } });
  for (const k of ["pointerup", "pointercancel"]) grid.addEventListener(k, () => { brush = null; });
  grid.addEventListener("keydown", e => {
    const step = { ArrowRight: 7, ArrowLeft: -7, ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (e.key === "Enter") mine[cursor] = (mine[cursor] + 1) % 3; else if (step) cursor = clamp(cursor + step, 0, N.days.length - 1); else return;
    e.preventDefault(); drawMine();
  });

  D.scene(11, { ...base, steps: 2,
    show(step, { entering }) {
      if (entering) N.stage("wall");
      play(false, 0, () => N.look(whole()));
      N.over(grid, N.boxOf(N.days), 2);
      if (step === 0 || mine.some(v => v)) drawMine(); else { N.paint(); N.look(whole()); }        // nobody painted: my wall comes back
    }
  });

  /* ------------------------------------------------------------ the first window again */
  D.scene(12, { ...base, steps: 2,
    show(step, { animate, entering, prev }) {
      const d = first(), a = whole(), b = close();
      if (entering) N.stage("wall");
      if (step === 0) {
        N.paint();
        return play(animate && prev === 11, 2600, t => { const e = ease(t); N.look({ ...between(a, b, e), day: d, glow: Math.max(0, e * 2.6 - 1.6) }); hide(text(this.el, 0), t < .85); });
      }
      let last = -1;
      play(animate && !entering, 2600, t => {                  // the neon stutters and dies, then somebody turns on a lamp
        const state = t < .06 || (t > .12 && t < .17) || (t > .2 && t < .23) ? 1 : t < .6 ? 0 : 2;
        if (state === last) return; last = state;
        N.paint(state === 1 ? { on: x => x === d } : { own: x => x === d ? state : 0 });
        N.look({ ...b, day: d, glow: state ? 1 : 0, colour: state === 2 ? [150, 66, 8] : [176, 92, 240] });
        hide(text(this.el, 1), t < .6);
      });
    }
  });
})();
