/* The deck: scenes, steps, keys, notes, print. No libraries. The mechanics follow open-streetview-bench/docs/presentation. */
(function () {
  "use strict";
  const store = {}, scenes = [];
  const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let at = -1, step = 0, second = null, began = 0;

  const day = (v, year) => new Date(v + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", ...(year && { year: "numeric" }), timeZone: "UTC" });
  const FORMATS = {
    "0": v => v.toFixed(0), int: v => v.toLocaleString("en-US"), date: v => day(v, true), day: v => day(v, false), "2": v => v.toFixed(2),
    word: v => ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"][v] ?? String(v)
  };

  const D = window.DECK = {
    $, $$, scenes, store, paper: null,                     // paper: the size of a page while the deck is printed
    clock: () => performance.now(),                        // tests replace this to stop in the middle of an animation
    get reduced() { return still.matches; },
    get at() { return at; }, get step() { return step; }, get now() { return scenes[at]; },
    get tall() { return !D.paper && innerWidth < innerHeight; },
    data(name, value) { store[name] = value; },            // data files are plain scripts, so they work from file://

    /* One running animation. finish() jumps to the end, so every key press can cut it short. */
    tween(ms, draw, done) {
      const t0 = D.clock(); let raf = 0, over = false;
      const end = () => { if (over) return; over = true; cancelAnimationFrame(raf); draw(1); if (done) done(); };
      const tick = () => { if (over) return; const t = (D.clock() - t0) / ms; if (t >= 1) return end(); draw(Math.max(0, t)); raf = requestAnimationFrame(tick); };
      const o = { finish: end, stop() { over = true; cancelAnimationFrame(raf); }, get running() { return !over; } };
      if (ms <= 0 || D.reduced) end(); else { draw(0); raf = requestAnimationFrame(tick); }
      return o;
    },
    ease: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
    mix: (a, b, t) => a + (b - a) * t,
    clamp: (v, a, b) => Math.max(a, Math.min(b, v)),
    num: (path, f) => FORMATS[f](path.split(".").reduce((o, k) => o[k], store.numbers)),
    scene(id, def) { scenes.push(Object.assign({ id, el: $("#s" + id), steps: 1 }, def)); },

    /* Show scene i at a step. animate = false puts it straight into its final state. */
    go(i, s, animate) {
      if (i < 0 || i >= scenes.length) return;
      const next = scenes[i], old = scenes[at], entering = old !== next;
      s = D.clamp(s, 0, next.steps - 1);
      const from = entering ? -1 : step, prev = entering && old ? old.id : 0;
      if (old && entering) { old.finish(); old.leave(); old.el.classList.remove("on"); }
      at = i; step = s;
      next.el.classList.toggle("jump", !animate);
      $$("[data-at]", next.el).forEach(e => e.classList.toggle("off", +e.dataset.at !== s));
      next.el.classList.add("on");
      next.show(s, { animate: !!animate, entering, from, prev });
      if (D.paper) return;
      $$("#progress a").forEach((a, k) => { a.classList.toggle("done", k < i); k === i ? a.setAttribute("aria-current", "step") : a.removeAttribute("aria-current"); });
      const hash = `#${next.id}` + (next.steps > 1 ? `.${s}` : "");
      if (location.hash !== hash) history.replaceState(null, "", hash);
      $("#live").textContent = `Scene ${next.id} of ${scenes.length}`;
      notes();
    },
    next() {
      const c = scenes[at];
      if (c.busy()) return c.finish();
      if (step < c.steps - 1) return D.go(at, step + 1, true);
      if (at < scenes.length - 1) D.go(at + 1, 0, true);
    },
    prev() {
      scenes[at].finish();
      if (step > 0) return D.go(at, step - 1, false);
      if (at > 0) D.go(at - 1, scenes[at - 1].steps - 1, false);
    },
    /* #5 opens the finished scene, #5.0 its first step */
    fromHash() {
      const m = /^#(\d+)(?:\.(\d+))?$/.exec(location.hash), i = m ? scenes.findIndex(s => s.id === +m[1]) : -1;
      if (i < 0) return D.go(0, 0, false);
      D.go(i, m[2] ? +m[2] : scenes[i].steps - 1, false);
    },
    async start() {
      $$("[data-n]").forEach(el => { el.textContent = D.num(...el.dataset.n.split("|")); });
      await Promise.all([document.fonts.load('20px "Neon HUD"'), document.fonts.load("20px B612"), document.fonts.load("700 20px B612")]).catch(console.warn);
      await D.night.load();
      scenes.sort((a, b) => a.id - b.id);
      scenes.forEach((s, i) => {
        const name = s.el.getAttribute("aria-label"), a = document.createElement("a"), b = document.createElement("button"), pic = document.createElement("img");
        a.href = "#" + s.id; a.setAttribute("aria-label", `Scene ${s.id}: ${name}`); a.onclick = e => { e.preventDefault(); D.go(i, 0, true); };
        b.type = "button"; pic.alt = ""; pic.dataset.src = `img/thumbs/${String(s.id).padStart(2, "0")}.png`;
        b.append(pic, `${s.id}. ${name}`); b.onclick = () => { sheet(); D.go(i, 0, true); };
        $("#progress").append(a); $("#overview").append(b);
      });
      addEventListener("hashchange", D.fromHash);
      let wait = 0;
      addEventListener("resize", () => { if (D.paper) return; cancelAnimationFrame(wait); wait = requestAnimationFrame(() => { scenes[at].finish(); D.night.size(); scenes[at].resize(); }); });
      keys(); pointer(); printing(); D.fromHash();
      await D.seoul.load();
      D.night.warmUp(); scenes[at].finish(); scenes[at].resize();
      D.ready = true;
    }
  };

  /* ------------------------------------------------------------ keys and pointer */
  function sheet(id) {
    for (const s of $$(".sheet")) s.hidden = s.id !== id || !s.hidden;
    const open = $(".sheet:not([hidden])");
    if (!open) return;
    if (open.id === "overview") { $$("img", open).forEach(i => { i.src = i.dataset.src; }); $$("button", open)[at].focus(); }
    if (open.id === "credits") { open.scrollTop = 0; $(".close", open).focus({ preventScroll: true }); }
  }
  function press(e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target, own = s => t.matches && t.matches(s), open = $(".sheet:not([hidden])"), k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (k === "Escape") return void (open ? sheet() : document.activeElement && document.activeElement.blur());
    if (k === "o") return void sheet("overview");
    if (k === "c") return void sheet("credits");
    if (k === "?") return void sheet("help");
    if (open) {
      const b = $$("button", open), i = b.indexOf(document.activeElement), row = open.id === "overview" ? getComputedStyle(open).gridTemplateColumns.split(" ").length : 0, d = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: row, ArrowUp: -row }[k];
      if (row && d && b[i + d]) { e.preventDefault(); b[i + d].focus(); }
      return;
    }
    if (own("input[type=range], [data-own]") && /^(Arrow|Home|End|Enter)/.test(k)) return;
    if (k === " " && own("button, a")) return;
    if (["ArrowRight", "PageDown", " "].includes(k)) { e.preventDefault(); if (!e.repeat) D.next(); }
    else if (["ArrowLeft", "PageUp"].includes(k)) { e.preventDefault(); if (!e.repeat) D.prev(); }
    else if (k === "f") document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {});
    else if (k === "n") { $("#notes").hidden = !$("#notes").hidden; notes(); }
    else if (k === "p") speaker();
  }
  function keys() {
    addEventListener("keydown", press);
    $("#ask").onclick = () => sheet("help");
    $("#help").onclick = () => sheet();
    $("#open-credits").onclick = () => sheet("credits");
    $("#credits .close").onclick = () => sheet();
  }
  /* A click goes on, a drag does not. A swipe changes the scene, except on a control. */
  function pointer() {
    let p = null;
    addEventListener("pointerdown", e => { p = e.isPrimary && e.button === 0 && !e.target.closest("a, button, input, [data-own], .sheet, #notes") ? { x: e.clientX, y: e.clientY } : null; });
    addEventListener("pointercancel", () => { p = null; });
    addEventListener("pointerup", e => {
      if (!p || !e.isPrimary) return;
      const dx = e.clientX - p.x, dy = e.clientY - p.y; p = null;
      if (Math.hypot(dx, dy) < 8) return e.clientX < innerWidth * .12 ? D.prev() : D.next();
      if (e.pointerType === "touch" && Math.abs(dx) > 50 && Math.abs(dx) > 1.5 * Math.abs(dy)) dx < 0 ? D.next() : D.prev();
    });
    // after a mouse drag the control must not keep the arrow keys: a clicker would move the train and not the talk
    addEventListener("pointerup", () => setTimeout(() => { const a = document.activeElement; if (a && a.matches("input[type=range], [data-own]")) a.blur(); }));
  }

  /* ------------------------------------------------------------ speaker notes: a panel, or a second window for the laptop screen */
  const mmss = s => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
  function notes() {
    const c = scenes[at], sec = s => +$(".note", s.el).dataset.sec, sum = scenes.slice(0, at + 1).reduce((a, s) => a + sec(s), 0), next = scenes[at + 1];
    const text = $(".note", c.el).textContent, head = `${c.id} of ${scenes.length}. About ${sec(c)} s, finish by ${mmss(sum)}` + (c.steps > 1 ? `. Step ${step + 1} of ${c.steps}` : ""), box = $("#notes");
    if (!box.hidden) { const h = document.createElement("p"), t = document.createElement("p"); h.className = "cap"; h.textContent = head; t.textContent = text; box.replaceChildren(h, t); }
    if (second && !second.closed) { const set = (id, v) => { second.document.getElementById(id).textContent = v; }; set("head", head); set("text", text); set("next", next ? "Next: " + next.el.getAttribute("aria-label") : "The end"); }
  }
  function speaker() {
    second = open("", "dark-windows-notes", "width=760,height=560");
    if (!second) { $("#notes").hidden = false; return notes(); }
    began = Date.now();
    second.document.body.innerHTML = `<title>Speaker notes</title><style>body{margin:0;padding:32px;background:#07040e;color:#f3eaff;font:28px/1.45 "Segoe UI",sans-serif}#head,#next{color:#b9a8e8;font-size:18px}#time{font-size:44px;font-weight:700}</style><div id="time"></div><p id="head"></p><p id="text"></p><p id="next"></p>`;
    second.onkeydown = e => { e.preventDefault(); press(e); };
    const tick = setInterval(() => { if (second.closed) return clearInterval(tick); second.document.getElementById("time").textContent = mmss((Date.now() - began) / 1000); }, 500);
    notes();
  }

  /* ------------------------------------------------------------ print: every step on its own page, finished, and the credits */
  function printing() {
    let was = null;
    addEventListener("beforeprint", () => {
      if (was) return;
      scenes[at].finish(); was = [at, step];
      const book = document.createElement("div"); book.id = "book";
      D.paper = { w: 1920, h: 1080 }; document.documentElement.classList.add("printing"); D.night.size();
      scenes.forEach((s, i) => {
        for (let k = 0; k < s.steps; k++) {
          at = -1; D.go(i, k, false); s.el.classList.remove("on");
          const page = s.el.cloneNode(true), pic = new Image();
          page.removeAttribute("id"); page.classList.add("on", "jump"); pic.className = "shot"; pic.src = D.night.still();
          $$("input, .note, .off, .grid, button", page).forEach(e => e.remove()); page.prepend(pic); book.append(page);
        }
      });
      const c = $("#credits").cloneNode(true); c.removeAttribute("id"); c.hidden = false; c.className = "scene on credits"; $("button", c).remove(); book.append(c);
      document.body.append(book);
    });
    addEventListener("afterprint", () => {
      if (!was) return;
      $("#book").remove(); D.paper = null; document.documentElement.classList.remove("printing"); D.night.size();
      const [i, s] = was; was = null; at = -1; D.go(i, s, false);
    });
  }
})();
