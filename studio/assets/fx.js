/* Film-look layers and camera helpers.  Pure markup + timeline tweens (seek-safe). */
(function () {
  /** Grain + vignette + warm/cool grade as one overlay string. Put it last, above everything but captions. */
  function film(u, o) {
    o = Object.assign({ grain: .16, vignette: .55, tint: "rgba(255,170,90,.10)" }, o || {});
    const noise = encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="260" height="260"><filter id="n"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="3"/><feColorMatrix values="0 0 0 0 .5  0 0 0 0 .5  0 0 0 0 .5  0 0 0 1.4 -.2"/></filter><rect width="260" height="260" filter="url(#n)"/></svg>`);
    return `<div id="${u}-film" style="position:absolute;inset:0;pointer-events:none">
      <div id="${u}-grain" style="position:absolute;inset:-60px;background:url('data:image/svg+xml;utf8,${noise}');mix-blend-mode:overlay;opacity:${o.grain}"></div>
      <div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 45%,rgba(4,6,18,${o.vignette}) 100%)"></div>
      <div style="position:absolute;inset:0;background:${o.tint};mix-blend-mode:soft-light"></div></div>`;
  }
  /** Make the grain jitter 12 times a second (deterministic). */
  function grainBoil(tl, u, dur) {
    const r = Kit.rng(41);
    for (let t = 0; t < dur; t += 1 / 12) tl.set(`#${u}-grain`, { x: Math.round((r() - .5) * 90), y: Math.round((r() - .5) * 90) }, t);
  }
  /** Soft god-rays: n diagonal bands screening over the picture. */
  function rays(u, o) {
    o = Object.assign({ n: 4, color: "255,214,150", angle: -24, op: .5, seed: 6, w: 1080, h: 1920 }, o || {});
    const r = Kit.rng(o.seed); let s = "";
    for (let i = 0; i < o.n; i++) {
      const x = r() * o.w * .9, wd = 120 + r() * 220;
      s += `<div class="${u}-ray" style="position:absolute;left:${x.toFixed(0)}px;top:-200px;width:${wd.toFixed(0)}px;height:${o.h + 600}px;background:linear-gradient(90deg,transparent,rgba(${o.color},${(.25 + r() * .35).toFixed(2)}),transparent);transform:rotate(${o.angle + r() * 8}deg);transform-origin:50% 0"></div>`;
    }
    return `<div id="${u}-rays" style="position:absolute;inset:0;overflow:hidden;mix-blend-mode:screen;opacity:${o.op};pointer-events:none">${s}</div>`;
  }
  /** Slow push-in / drift on a camera wrapper. */
  function push(tl, target, t, dur, to = 1.07, origin = "50% 45%", dx = 0, dy = 0) {
    tl.fromTo(target, { scale: 1, x: 0, y: 0, transformOrigin: origin }, { scale: to, x: dx, y: dy, duration: dur, ease: "none" }, t);
  }
  /** Hand-held micro shake (deterministic). */
  function handheld(tl, target, t, dur, amp = 5, seed = 2) {
    const r = Kit.rng(seed);
    for (let i = 0; i < Math.round(dur * 8); i++) tl.to(target, { x: (r() - .5) * 2 * amp, y: (r() - .5) * 2 * amp, duration: .125, ease: "sine.inOut" }, t + i * .125);
  }
  /** Whip pan: the layer slides out fast with horizontal blur. dir = -1 left, 1 right. */
  function whipOut(tl, target, t, dir = -1) {
    tl.to(target, { x: dir * 700, filter: "blur(26px)", duration: .22, ease: "power3.in" }, t);
  }
  function whipIn(tl, target, t, dir = 1) {
    tl.fromTo(target, { x: dir * 700, filter: "blur(26px)" }, { x: 0, filter: "blur(0px)", duration: .26, ease: "power3.out" }, t);
  }
  /** Hand-drawn line boil: SVG displacement filter whose seed steps 8 times a second. Returns filter markup; apply style="filter:url(#id)". */
  function boilDef(id, scale = 5) {
    return `<svg width="0" height="0" style="position:absolute"><filter id="${id}" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence id="${id}-t" type="fractalNoise" baseFrequency=".018" numOctaves="2" seed="1"/><feDisplacementMap in="SourceGraphic" scale="${scale}"/></filter></svg>`;
  }
  function boil(tl, id, dur, fps = 8) {
    for (let i = 0, t = 0; t < dur; i++, t += 1 / fps) tl.set(`#${id}-t`, { attr: { seed: (i % 6) + 1 } }, t);
  }
  /** Show a shot layer over [a,b): optional push-in, optional whip-in at a. */
  function shot(tl, sel, a, b, o) {
    o = Object.assign({ push: 1.07, origin: "50% 45%", whip: 0 }, o || {});
    tl.set(sel, { opacity: 0 }, 0); tl.set(sel, { opacity: 1 }, a); tl.set(sel, { opacity: 0 }, b);
    if (o.push) tl.fromTo(sel, { scale: 1, transformOrigin: o.origin }, { scale: o.push, duration: b - a, ease: "none", immediateRender: false }, a);
    if (o.whip) tl.fromTo(sel, { x: o.whip * 600 }, { x: 0, duration: .24, ease: "power3.out", immediateRender: false }, a);
  }
  Kit.fx = { shot, film, grainBoil, rays, push, handheld, whipOut, whipIn, boilDef, boil };
})();
