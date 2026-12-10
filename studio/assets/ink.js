/* Caricature "ink" characters: long noses, heavy lids, tiny pupils, stubble, rim light, cel shadow.
   Same rig ids as puppet.js (head, p/lid/b per side, m-* mouths) so Kit.express/look/blinks/bob/enter work unchanged. */
(function () {
  const OUT = "#1c1013";
  const HEAD = "M92 250 C78 118 140 60 200 60 C262 60 322 118 308 250 C302 330 262 398 200 402 C138 398 98 330 92 250Z";

  function hair(style, c, rim) {
    const hl = `<path d="M110 150 C130 100 170 80 200 80" fill="none" stroke="${rim}" stroke-width="6" stroke-linecap="round" opacity=".55"/>`;
    if (style === "bald") return `<ellipse cx="170" cy="120" rx="34" ry="12" fill="#fff" opacity=".16"/>`;
    if (style === "wig") {
      const r = Kit.rng(5); let s = "";
      for (let i = 0; i < 34; i++) {
        const a = Math.PI * (0.92 + r() * 1.16), rad = 150 + r() * 42, x = 200 + Math.cos(a) * rad * 0.78, y = 230 + Math.sin(a) * rad * 0.92;
        s += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(26 + r() * 20).toFixed(1)}" fill="${c}" stroke="${OUT}" stroke-width="4"/>`;
      }
      for (let i = 0; i < 12; i++) { const x = 70 + r() * 30, y = 300 + i * 20; s += `<circle cx="${x.toFixed(1)}" cy="${y}" r="${(24 + r() * 10).toFixed(1)}" fill="${c}" stroke="${OUT}" stroke-width="4"/><circle cx="${(400 - x).toFixed(1)}" cy="${y}" r="${(24 + r() * 10).toFixed(1)}" fill="${c}" stroke="${OUT}" stroke-width="4"/>`; }
      return `<g data-back>${s}</g>`;
    }
    if (style === "hat") return `<path d="M96 196 C90 100 150 70 200 70 C250 70 310 100 304 196 C270 150 130 150 96 196Z" fill="${c}" stroke="${OUT}" stroke-width="6"/><path d="M60 150 C120 128 280 128 340 150 C336 172 300 172 200 168 C100 172 64 172 60 150Z" fill="#111" stroke="${OUT}" stroke-width="6" stroke-linejoin="round"/><path d="M118 148 C124 40 276 40 282 148Z" fill="#161214" stroke="${OUT}" stroke-width="6"/>`;
    if (style === "slick") return `<path d="M94 236 C74 100 150 56 214 62 C282 66 330 120 306 236 C296 180 270 134 206 130 C150 128 108 166 94 236Z" fill="${c}" stroke="${OUT}" stroke-width="6" stroke-linejoin="round"/>${hl}`;
    // messy curls
    const r = Kit.rng(9); let s = "";
    for (let i = 0; i < 20; i++) { const a = Math.PI * (1 + r()), x = 200 + Math.cos(a) * 112, y = 150 + Math.sin(a) * 82; s += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(22 + r() * 18).toFixed(1)}" fill="${c}" stroke="${OUT}" stroke-width="4"/>`; }
    return s + `<path d="M104 186 C130 140 270 140 296 186 C270 150 130 150 104 186Z" fill="${c}"/>` + hl;
  }

  function char(u, spec) {
    const s = Object.assign({ skin: "#ee8f80", hair: "#1c1416", hairStyle: "messy", coat: "#c9a227", shirt: "#4a78b8", collar: "#f1ead8",
      eye: "#2a6fb0", droop: 14, beard: false, stubble: true, nose: 1, cheek: "#e8604a", rim: "#ffd6a0", emotion: "neutral", wrinkles: true }, spec || {});
    const skinD = Kit.shade(s.skin, -.2), skinN = Kit.shade(s.skin, -.08), r = Kit.rng(17);
    Kit._open = Kit._open || {}; Kit._open[u] = -96 + s.droop;
    const p = Kit.PRESETS[s.emotion] || Kit.PRESETS.neutral;
    const wig = s.hairStyle === "wig" ? hair("wig", s.hair, s.rim) : "";
    const nl = 30 * s.nose;                                   // nose length extra
    const eye = (side, cx) => `
      <clipPath id="${u}-cl${side}"><ellipse cx="${cx}" cy="234" rx="27" ry="24"/></clipPath>
      <ellipse cx="${cx}" cy="234" rx="27" ry="24" fill="#f6efe6" stroke="${OUT}" stroke-width="5"/>
      <g id="${u}-p${side}"><circle cx="${cx}" cy="236" r="9" fill="${s.eye}"/><circle cx="${cx}" cy="236" r="5" fill="#0b0708"/><circle cx="${cx + 3}" cy="232" r="2.6" fill="#fff"/></g>
      <g clip-path="url(#${u}-cl${side})"><g id="${u}-lid${side}" transform="translate(0,${-96 + s.droop})"><rect x="${cx - 32}" y="196" width="64" height="96" fill="${skinN}"/><path d="M${cx - 32} 290 H${cx + 32}" stroke="${OUT}" stroke-width="5"/></g></g>
      <path d="M${cx - 30} 226 Q${cx} ${208 - s.droop * .2} ${cx + 30} 226" fill="none" stroke="${OUT}" stroke-width="5" stroke-linecap="round"/>`;
    const brow = (side, cx, rot) => `<g id="${u}-b${side}"><path d="M${cx - 34} 200 Q${cx} ${186} ${cx + 34} 200" stroke="${OUT}" stroke-width="12" fill="none" stroke-linecap="round" transform="rotate(${rot} ${cx} 196)"/></g>`;
    const MO = (id, inner) => `<g id="${u}-m-${id}" transform="translate(0,${24 + nl * .5})">${inner}</g>`;
    const mouths = MO("flat", `<path d="M168 330 Q200 336 232 330" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/>`) +
      MO("smile", `<path d="M158 322 Q200 358 242 322" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/>`) +
      MO("grin", `<path d="M150 316 Q200 384 250 316 Q200 330 150 316Z" fill="#4a1414" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/><path d="M160 321 Q200 335 240 321 L236 331 Q200 342 164 331Z" fill="#f6efe6"/>`) +
      MO("frown", `<path d="M164 344 Q200 314 236 344" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/>`) +
      MO("wob", `<path d="M164 340 Q182 324 200 338 Q218 352 236 334" stroke="${OUT}" stroke-width="6" fill="none" stroke-linecap="round"/>`) +
      MO("open", `<ellipse cx="200" cy="338" rx="26" ry="32" fill="#4a1414" stroke="${OUT}" stroke-width="5"/><ellipse cx="200" cy="354" rx="15" ry="10" fill="#c8504f"/>`);
    let stub = "";
    if (s.stubble || s.beard) for (let i = 0; i < (s.beard ? 120 : 60); i++) {
      const x = 120 + r() * 160, y = 300 + r() * 96, inside = ((x - 200) / 108) ** 2 + ((y - 250) / 150) ** 2 < 1;
      if (inside && y > 292 + Math.abs(x - 200) * .1) stub += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(1.6 + r() * 1.4).toFixed(1)}" fill="${s.hair}" opacity=".6"/>`;
    }
    const beard = s.beard ? `<path d="M96 270 C102 400 298 400 304 270 C292 340 108 340 96 270Z" fill="${s.hair}" stroke="${OUT}" stroke-width="6" stroke-linejoin="round"/>` : "";
    const wr = s.wrinkles ? `<g fill="none" stroke="${OUT}" stroke-width="3" opacity=".55" stroke-linecap="round"><path d="M140 150 Q200 138 260 150"/><path d="M150 166 Q200 156 250 166"/><path d="M128 262 q-6 18 0 34"/><path d="M272 262 q6 18 0 34"/></g>` : "";
    return `<svg viewBox="0 0 400 520" width="400" height="520" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      ${wig}
      <path d="M170 330 L170 420 L230 420 L230 330Z" fill="${skinD}" stroke="${OUT}" stroke-width="6" stroke-linejoin="round"/>
      <path d="M0 520 C6 430 70 392 200 392 C330 392 394 430 400 520Z" fill="${s.coat}" stroke="${OUT}" stroke-width="6" stroke-linejoin="round"/>
      <path d="M150 396 L200 470 L250 396 L236 392 L200 430 L164 392Z" fill="${s.collar}" stroke="${OUT}" stroke-width="5" stroke-linejoin="round"/>
      <path d="M60 470 C90 440 120 428 150 424" fill="none" stroke="${s.rim}" stroke-width="6" opacity=".5" stroke-linecap="round"/>
      <g id="${u}-head">
        <ellipse cx="88" cy="252" rx="22" ry="36" fill="${s.skin}" stroke="${OUT}" stroke-width="6"/><ellipse cx="312" cy="252" rx="22" ry="36" fill="${s.skin}" stroke="${OUT}" stroke-width="6"/>
        <path d="${HEAD}" fill="${s.skin}" stroke="${OUT}" stroke-width="7" stroke-linejoin="round"/>
        <clipPath id="${u}-hc"><path d="${HEAD}"/></clipPath>
        <g clip-path="url(#${u}-hc)"><path d="M262 90 C340 200 330 340 230 420 L420 420 L420 90Z" fill="${skinD}" opacity=".38"/>
          <path d="M96 150 C80 220 92 320 136 380" fill="none" stroke="${s.rim}" stroke-width="9" opacity=".6" stroke-linecap="round"/></g>
        <ellipse cx="128" cy="288" rx="28" ry="16" fill="${s.cheek}" opacity=".5"/><ellipse cx="272" cy="288" rx="28" ry="16" fill="${s.cheek}" opacity=".5"/>
        ${stub}${wr}
        ${eye("L", 156)}${eye("R", 244)}
        ${brow("L", 156, p.brow[0])}${brow("R", 244, p.brow[1])}
        <path d="M194 218 C186 262 182 292 168 ${312 + nl} C180 ${328 + nl} 214 ${330 + nl} 232 ${312 + nl} C218 ${300 + nl} 212 262 208 218Z" fill="${skinN}" stroke="${OUT}" stroke-width="6" stroke-linejoin="round"/>
        <ellipse cx="190" cy="${318 + nl}" rx="7" ry="4" fill="${OUT}" opacity=".7"/><ellipse cx="216" cy="${318 + nl}" rx="7" ry="4" fill="${OUT}" opacity=".7"/>
        ${beard}${mouths}
        ${s.hairStyle === "wig" ? "" : hair(s.hairStyle, s.hair, s.rim)}
      </g></svg>`;
  }

  function mount(target, u, spec, opts) {
    const o = Object.assign({ x: 0, y: 0, scale: 1 }, opts || {});
    const node = typeof target === "string" ? document.querySelector(target) : target;
    node.innerHTML = char(u, spec);
    node.style.position = "absolute"; node.style.left = o.x + "px"; node.style.top = o.y + "px";
    node.style.width = "400px"; node.style.height = "520px"; node.style.transformOrigin = "0 0";
    if (o.scale !== 1) node.style.transform = `scale(${o.scale})`;
    const m = (Kit.PRESETS[(spec || {}).emotion] || Kit.PRESETS.neutral).mouth;
    ["flat", "smile", "grin", "frown", "wob", "open"].forEach((k) => { const g = document.getElementById(u + "-m-" + k); if (g) g.style.opacity = k === m ? 1 : 0; });
  }
  Kit.inkChar = char; Kit.mountInk = mount;
})();
