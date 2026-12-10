/* Seek-safe helpers shared by every scene.  Everything is a pure function of timeline time:
   no Date.now, no Math.random (use Kit.rng), no timers.  Loaded by index.html before scenes run. */
(function () {
  const V = () => window.__VIDEO || { beats: [], scenes: [] };

  function rng(seed) {                       // mulberry32: deterministic "random"
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /** Timing for one scene, in the scene's own clock: {start, duration, words:[{text,emph,start,end}], beats:[t]} */
  function scene(id) {
    const v = V();
    const s = v.scenes.find((x) => x.id === id) || { start: 0, duration: 4, words: [] };
    const beats = (v.beats || []).filter((b) => b >= s.start && b < s.start + s.duration).map((b) => +(b - s.start).toFixed(3));
    return {
      start: s.start, duration: s.duration, beats,
      words: (s.words || []).map((w) => ({ ...w, start: +(w.start - s.start).toFixed(3), end: +(w.end - s.start).toFixed(3) })),
      wordAt(i) { return this.words[Math.min(i, this.words.length - 1)] || { start: 0, end: 1, text: "" }; },
    };
  }

  /** Spring-ish pop on a target at time t. */
  function pop(tl, target, t, from = 0.6, dur = 0.45) {
    tl.fromTo(target, { scale: from, opacity: 0 }, { scale: 1, opacity: 1, duration: dur, ease: "back.out(2.2)" }, t);
  }

  /** A pulse on each beat in [t0, t1): scale up quickly, settle. */
  function beatPulse(tl, target, beats, amp = 0.06, t0 = 0, t1 = 1e9) {
    beats.filter((b) => b >= t0 && b < t1).forEach((b) => {
      tl.fromTo(target, { scale: 1 + amp }, { scale: 1, duration: 0.28, ease: "power2.out", immediateRender: false }, b);
    });
  }

  /** Deterministic camera shake (damped) on a target. */
  function shake(tl, target, t, amp = 18, dur = 0.5, seed = 7) {
    const r = rng(seed), n = Math.round(dur * 30);
    for (let i = 0; i < n; i++) {
      const k = 1 - i / n;
      tl.set(target, { x: (r() - 0.5) * 2 * amp * k, y: (r() - 0.5) * 2 * amp * k }, t + i / 30);
    }
    tl.set(target, { x: 0, y: 0 }, t + dur);
  }

  /** Count a number up; the text is set from the tween's own value so seeking is exact. */
  function countUp(tl, el, from, to, t, dur, fmt) {
    const o = { v: from }, node = typeof el === "string" ? document.querySelector(el) : el;
    const f = fmt || ((x) => Math.round(x).toLocaleString("en-US"));
    tl.fromTo(o, { v: from }, { v: to, duration: dur, ease: "power3.out", onUpdate: () => { node.textContent = f(o.v); } }, t);
    tl.set(node, {}, t);                      // keeps the tween anchored when the scene is re-seeked
  }

  /** Draw an SVG path/line on over dur seconds. */
  function drawOn(tl, target, t, dur = 0.8, ease = "power2.inOut") {
    const nodes = typeof target === "string" ? Array.from(document.querySelectorAll(target)) : [target];
    nodes.forEach((n) => {
      const len = n.getTotalLength ? n.getTotalLength() : 1000;
      tl.fromTo(n, { strokeDasharray: len, strokeDashoffset: len }, { strokeDashoffset: 0, duration: dur, ease }, t);
    });
  }

  /** Reveal text character by character (text is set from tween progress). */
  function typeOn(tl, el, text, t, dur) {
    const o = { n: 0 }, node = typeof el === "string" ? document.querySelector(el) : el;
    tl.fromTo(o, { n: 0 }, { n: text.length, duration: dur, ease: "none", onUpdate: () => { node.textContent = text.slice(0, Math.round(o.n)); } }, t);
  }

  /** A soccer pitch as SVG (portrait, centred).  Returns the markup string. */
  function pitchSVG(w = 760, h = 1100, line = "currentColor", sw = 5) {
    const m = 30, cx = w / 2, cy = h / 2;
    return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" fill="none" stroke="${line}" stroke-width="${sw}" stroke-linecap="round">
      <rect x="${m}" y="${m}" width="${w - 2 * m}" height="${h - 2 * m}"/><line x1="${m}" y1="${cy}" x2="${w - m}" y2="${cy}"/>
      <circle cx="${cx}" cy="${cy}" r="90"/><circle cx="${cx}" cy="${cy}" r="5" fill="${line}"/>
      <rect x="${cx - 190}" y="${m}" width="380" height="170"/><rect x="${cx - 95}" y="${m}" width="190" height="70"/>
      <rect x="${cx - 190}" y="${h - m - 170}" width="380" height="170"/><rect x="${cx - 95}" y="${h - m - 70}" width="190" height="70"/></svg>`;
  }

  window.Kit = { rng, scene, pop, beatPulse, shake, countUp, drawOn, typeOn, pitchSVG };
})();
