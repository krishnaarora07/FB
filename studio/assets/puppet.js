/* Cartoon bust puppets: flat colour, thick outline, big expressive eyes (inspired by 2D football-story cartoons).
   Kit.char(u, spec) returns SVG markup (viewBox 400x520); Kit.mount puts it in a container.
   Rigging helpers (blink, look, express, bob) only add timeline tweens, so everything stays seek-safe. */
(function () {
  const OUT = "#241512";
  function shade(hex, k) {
    const n = parseInt(hex.slice(1), 16);
    let r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    const to = k < 0 ? 0 : 255, a = Math.abs(k);
    r = Math.round(r + (to - r) * a); g = Math.round(g + (to - g) * a); b = Math.round(b + (to - b) * a);
    return "#" + ((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1);
  }
  const PRESETS = {
    neutral: { mouth: "flat",  brow: [0, 0, 0] },
    happy:   { mouth: "smile", brow: [0, 0, -4] },
    joy:     { mouth: "grin",  brow: [0, 0, -14] },
    sad:     { mouth: "frown", brow: [-16, 16, 4] },
    worried: { mouth: "wob",   brow: [-14, 14, -2] },
    shock:   { mouth: "open",  brow: [0, 0, -18] },
    angry:   { mouth: "frown", brow: [16, -16, 8] },
  };
  const MOUTHS = ["flat", "smile", "grin", "frown", "wob", "open"];

  function hairPath(style, c, cap) {
    const top = `<path d="M82 222 C66 88 150 58 200 60 C262 58 338 92 318 222 C300 160 262 130 200 132 C140 130 100 160 82 222Z" fill="${c}" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/>`;
    if (style === "bald") return `<ellipse cx="160" cy="132" rx="34" ry="12" fill="#fff" opacity=".18"/>`;
    if (style === "curly") {
      const pts = [[92, 178], [122, 120], [172, 92], [232, 92], [282, 118], [312, 176], [200, 110]];
      return top + pts.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="40" fill="${c}" stroke="${OUT}" stroke-width="5"/>`).join("") + `<path d="M104 160 C140 128 260 128 296 160 C270 130 130 130 104 160Z" fill="${c}"/>`;
    }
    if (style === "cap") return top + `<path d="M78 206 C70 76 330 76 322 206 Z" fill="${cap}" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/><path d="M52 206 H348 Q362 222 338 228 H66 Q40 222 52 206Z" fill="${shade(cap, -.25)}" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/>`;
    return top;                                 // "short" and "long" share the crown
  }

  function char(u, spec) {
    const s = Object.assign({ skin: "#c68642", hair: "#1b1b1b", hairStyle: "short", shirt: "#d62828", collar: "#ffffff",
      eye: "#3b2417", glasses: false, beard: false, cap: "#2a6fdb", emotion: "neutral" }, spec || {});
    const skinD = shade(s.skin, -.14), p = PRESETS[s.emotion] || PRESETS.neutral;
    const back = s.hairStyle === "long" ? `<path d="M78 220 C40 330 56 440 120 450 L132 300Z M322 220 C360 330 344 440 280 450 L268 300Z" fill="${s.hair}" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/>` : "";
    const eye = (side, cx) => `
      <clipPath id="${u}-cl${side}"><ellipse cx="${cx}" cy="232" rx="34" ry="38"/></clipPath>
      <ellipse cx="${cx}" cy="232" rx="34" ry="38" fill="#fff" stroke="${OUT}" stroke-width="4"/>
      <g id="${u}-p${side}"><circle cx="${cx}" cy="234" r="17" fill="${s.eye}"/><circle cx="${cx}" cy="234" r="9" fill="#0d0907"/><circle cx="${cx + 6}" cy="226" r="5" fill="#fff"/></g>
      <g clip-path="url(#${u}-cl${side})"><g id="${u}-lid${side}" transform="translate(0,-90)"><rect x="${cx - 40}" y="188" width="80" height="90" fill="${s.skin}"/><path d="M${cx - 40} 270 H${cx + 40}" stroke="${OUT}" stroke-width="5"/></g></g>`;
    const brow = (side, cx, rot) => `<g id="${u}-b${side}"><rect x="${cx - 32}" y="170" width="64" height="13" rx="6.5" fill="${s.hair === "#ffffff" ? OUT : shade(s.hair, -.1)}" stroke="${OUT}" stroke-width="2.5" transform="rotate(${rot} ${cx} 176)"/></g>`;
    const mouths = `
      <g id="${u}-m-flat"><path d="M168 332 Q200 338 232 332" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/></g>
      <g id="${u}-m-smile"><path d="M158 322 Q200 358 242 322" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/></g>
      <g id="${u}-m-grin"><path d="M150 316 Q200 384 250 316 Q200 330 150 316Z" fill="#4a1414" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/><path d="M160 321 Q200 335 240 321 L236 331 Q200 342 164 331Z" fill="#fff"/></g>
      <g id="${u}-m-frown"><path d="M164 344 Q200 314 236 344" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/></g>
      <g id="${u}-m-wob"><path d="M164 340 Q182 324 200 338 Q218 352 236 334" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/></g>
      <g id="${u}-m-open"><ellipse cx="200" cy="342" rx="30" ry="36" fill="#4a1414" stroke="${OUT}" stroke-width="5"/><ellipse cx="200" cy="360" rx="18" ry="12" fill="#c8504f"/></g>`;
    const beard = s.beard ? `<path d="M92 262 C96 392 304 392 308 262 C292 330 108 330 92 262Z" fill="${s.hair}" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/>` : "";
    const glasses = s.glasses ? `<g fill="rgba(255,255,255,.12)" stroke="${OUT}" stroke-width="6"><circle cx="148" cy="232" r="46"/><circle cx="252" cy="232" r="46"/><path d="M194 228 H206" fill="none"/></g>` : "";
    return `<svg viewBox="0 0 400 520" width="400" height="520" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      ${back}
      <rect x="166" y="300" width="68" height="100" rx="22" fill="${skinD}" stroke="${OUT}" stroke-width="5"/>
      <path d="M8 520 C18 412 92 376 200 376 C308 376 382 412 392 520Z" fill="${s.shirt}" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/>
      <path d="M146 380 L200 440 L254 380 L236 376 L200 410 L164 376Z" fill="${s.collar}" stroke="${OUT}" stroke-width="4" stroke-linejoin="round"/>
      <g id="${u}-head">
        <circle cx="86" cy="248" r="25" fill="${s.skin}" stroke="${OUT}" stroke-width="5"/><circle cx="314" cy="248" r="25" fill="${s.skin}" stroke="${OUT}" stroke-width="5"/>
        <ellipse cx="200" cy="236" rx="118" ry="132" fill="${s.skin}" stroke="${OUT}" stroke-width="5"/>
        <ellipse cx="128" cy="290" rx="24" ry="13" fill="#e0524a" opacity=".22"/><ellipse cx="272" cy="290" rx="24" ry="13" fill="#e0524a" opacity=".22"/>
        ${hairPath(s.hairStyle, s.hair, s.cap)}
        ${beard}${s.beard ? `<ellipse cx="200" cy="332" rx="52" ry="28" fill="${s.skin}"/>` : ""}
        ${eye("L", 148)}${eye("R", 252)}${glasses}
        ${brow("L", 148, p.brow[0])}${brow("R", 252, p.brow[1])}
        <path d="M188 262 Q176 288 198 292 Q214 294 218 284" stroke="${OUT}" stroke-width="4.5" fill="none" stroke-linecap="round"/>
        ${mouths}
      </g></svg>`;
  }

  function mount(target, u, spec, opts) {
    const o = Object.assign({ x: 0, y: 0, scale: 1 }, opts || {});
    const node = typeof target === "string" ? document.querySelector(target) : target;
    node.innerHTML = char(u, spec);
    node.style.position = "absolute"; node.style.left = o.x + "px"; node.style.top = o.y + "px";
    node.style.width = "400px"; node.style.height = "520px"; node.style.transformOrigin = "0 0";
    if (o.scale !== 1) node.style.transform = `scale(${o.scale})`;
    // initial face: hide all mouths except the preset's
    const m = (PRESETS[(spec || {}).emotion] || PRESETS.neutral).mouth;
    MOUTHS.forEach((k) => { const g = document.getElementById(u + "-m-" + k); if (g) g.style.opacity = k === m ? 1 : 0; });
  }

  /** Switch expression at time t (instant, like a held pose in a cartoon). */
  function express(tl, u, t, name) {
    const p = PRESETS[name] || PRESETS.neutral;
    MOUTHS.forEach((k) => tl.set(`#${u}-m-${k}`, { opacity: k === p.mouth ? 1 : 0 }, t));
    tl.to(`#${u}-bL`, { rotation: p.brow[0], y: p.brow[2], svgOrigin: "148 176", duration: .12, ease: "power2.out" }, t);
    tl.to(`#${u}-bR`, { rotation: p.brow[1], y: p.brow[2], svgOrigin: "252 176", duration: .12, ease: "power2.out" }, t);
  }

  /** Pupils glance toward (x,y) in [-1,1] over dur seconds. */
  function look(tl, u, t, x, y, dur = .18) {
    ["L", "R"].forEach((s) => tl.to(`#${u}-p${s}`, { x: x * 13, y: y * 12, duration: dur, ease: "power2.out" }, t));
  }

  /** Deterministic blinks every ~2.4-4 s across [0, total]. */
  function blinks(tl, u, total, seed = 5) {
    const r = Kit.rng(seed); let t = 0.6 + r() * 1.2;
    while (t < total - .3) {
      ["L", "R"].forEach((s) => {
        tl.to(`#${u}-lid${s}`, { y: 0, duration: .07, ease: "none" }, t);
        tl.to(`#${u}-lid${s}`, { y: (window.Kit._open || {})[u] ?? -90, duration: .09, ease: "none" }, t + .09);
      });
      t += 2.4 + r() * 1.6;
    }
  }

  /** Gentle head tilt/bob on beats. */
  function bob(tl, u, beats, amp = 5) {
    beats.forEach((b, i) => {
      tl.fromTo(`#${u}-head`, { y: amp * .6, rotation: i % 2 ? 1.4 : -1.4, svgOrigin: "200 380" },
        { y: 0, rotation: 0, svgOrigin: "200 380", duration: .35, ease: "power2.out", immediateRender: false }, b);
    });
  }

  /** Slide-and-settle entrance for the whole container. */
  function enter(tl, target, t, from = 90, dur = .5) {
    tl.fromTo(target, { y: from, opacity: 0 }, { y: 0, opacity: 1, duration: dur, ease: "back.out(1.6)" }, t);
  }

  Object.assign(window.Kit, { char, mount, express, look, blinks, bob, enter, shade, PRESETS });
})();
