/* Backdrops and graphic props, as markup strings.  All randomness comes from Kit.rng(seed), so a seed
   always draws the same picture.  Each function returns HTML for an absolutely positioned layer. */
(function () {
  const px = (n) => Math.round(n * 10) / 10;

  /** Blurry out-of-focus lights (crowd, trees, streetlamps). cols: array of colours. */
  function bokeh(seed, w, h, n, cols, rmin = 10, rmax = 30, op = .85) {
    const r = Kit.rng(seed); let s = "";
    for (let i = 0; i < n; i++) {
      const rad = rmin + r() * (rmax - rmin), c = cols[Math.floor(r() * cols.length)];
      s += `<div style="position:absolute;left:${px(r() * w - rad)}px;top:${px(r() * h - rad)}px;width:${px(rad * 2)}px;height:${px(rad * 2)}px;border-radius:50%;background:radial-gradient(circle,${c} 0%,${c} 45%,transparent 72%);opacity:${px(op * (.4 + r() * .6))}"></div>`;
    }
    return s;
  }

  /** Stadium at night: dark sky, floodlights, crowd bokeh, pitch with stripes, ad boards. */
  function stadium(u, o) {
    o = Object.assign({ seed: 3, crowd: ["#e8956f", "#dcc3bd", "#6c83b0", "#f4c27a", "#aa633d"], pitch: "#3f7f55", h: 1920, sky: "linear-gradient(#10182e 0%,#1d2e48 35%,#2d4878 60%,#c9806a 100%)" }, o || {});
    const lights = [150, 420, 690, 960].map((x) => `<div style="position:absolute;left:${x - 70}px;top:60px;width:140px;height:140px;border-radius:50%;background:radial-gradient(circle,#fff6e0 0%,rgba(255,226,170,.7) 30%,transparent 70%)"></div>`).join("");
    // perspective mowing stripes + lines on the pitch (vanishing point above the horizon)
    let st = ""; const vx = 540, hy = -300, H0 = 1110;
    for (let i = -6; i < 7; i++) { const x0 = vx + i * 200, x1 = vx + i * 60; if (i % 2) st += `<path d="M${x0 - 100} ${H0} L${x0 + 100} ${H0} L${x1 + 30} 0 L${x1 - 30} 0Z" fill="rgba(0,0,0,.10)"/>`; }
    const stripes = `<svg width="1080" height="1110" viewBox="0 0 1080 1110" style="position:absolute;left:0;top:0">${st}<path d="M-200 520 L1280 520" stroke="rgba(255,255,255,.45)" stroke-width="8"/><path d="M-120 860 L1200 860" stroke="rgba(255,255,255,.35)" stroke-width="12"/><ellipse cx="540" cy="700" rx="360" ry="90" fill="none" stroke="rgba(255,255,255,.3)" stroke-width="8"/></svg>`;
    return `<div id="${u}-stadium" style="position:absolute;left:0;top:0;width:1080px;height:${o.h}px;overflow:hidden;background:${o.sky}">
      ${lights}
      <div id="${u}-crowd" style="position:absolute;left:0;top:240px;width:1080px;height:520px">${bokeh(o.seed, 1080, 520, 190, o.crowd, 12, 34, .9)}</div>
      <div style="position:absolute;left:0;right:0;top:720px;height:60px;background:#0a1030"></div>
      <div style="position:absolute;left:0;right:0;top:740px;height:70px;background:linear-gradient(#e8ecf5,#aab3c9);display:flex;align-items:center;justify-content:space-around;font:900 40px 'Archivo Black',sans-serif;color:#1c2b6e;letter-spacing:.06em"><span></span><span></span><span></span></div>
      <div id="${u}-pitch" style="position:absolute;left:0;right:0;top:810px;bottom:0;background:linear-gradient(${o.pitch},${Kit.shade(o.pitch, -.35)})">${stripes}</div>
    </div>`;
  }

  /** Living room wall + window. */
  function room(u, o) {
    o = Object.assign({ wall: "#d8cdb8", floor: "#7a5a3c", seed: 8, h: 1920 }, o || {});
    return `<div id="${u}-room" style="position:absolute;left:0;top:0;width:1080px;height:${o.h}px;overflow:hidden;background:${o.wall}">
      <div style="position:absolute;left:0;right:0;top:0;bottom:0;background:repeating-linear-gradient(90deg,rgba(0,0,0,.035) 0 3px,transparent 3px 40px)"></div>
      <div style="position:absolute;left:0;right:0;top:1240px;bottom:0;background:${o.floor}"></div>
      <div style="position:absolute;left:0;right:0;top:1210px;height:30px;background:${Kit.shade(o.wall, -.25)}"></div>
    </div>`;
  }

  /** Window with green out-of-focus garden. */
  function window_(u, x, y, w, h, sky) {
    return `<div id="${u}-win" style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;border:14px solid #f2efe8;border-radius:6px;overflow:hidden;background:linear-gradient(${sky || "#8fd0ff"},#cfeaff)">
      <div style="position:absolute;inset:0">${bokeh(21, w, h, 60, ["#3f9b3a", "#69c04a", "#2d7a32", "#9bd96b"], 20, 60, .8)}</div>
      <div style="position:absolute;left:${w / 2 - 6}px;top:0;width:12px;height:${h}px;background:#f2efe8"></div></div>`;
  }

  /** Brick wall for mural title cards. */
  function brick(u, o) {
    o = Object.assign({ base: "#8a4b3a", mortar: "#4b2a22" }, o || {});
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="240" height="160"><rect width="240" height="160" fill="${o.base}"/><rect x="6" y="6" width="108" height="68" fill="rgba(255,255,255,.07)"/><rect x="126" y="6" width="108" height="68" fill="rgba(0,0,0,.08)"/><rect x="66" y="86" width="108" height="68" fill="rgba(255,255,255,.05)"/><g stroke="${o.mortar}" stroke-width="8"><path d="M0 0H240M0 80H240M0 160H240M0 0V80M120 0V80M60 80V160M180 80V160"/></g></svg>`;
    return `<div id="${u}-brick" style="position:absolute;inset:0;background:url('data:image/svg+xml;utf8,${encodeURIComponent(svg)}')"></div>`;
  }

  /** Seeded paint splatter blobs (for mural / graffiti cards). Returns markup; ids u-sp0..n for animation. */
  function splatter(u, seed, cols, n, w, h) {
    const r = Kit.rng(seed); let s = "";
    for (let i = 0; i < n; i++) {
      const cx = r() * w, cy = r() * h, rad = 30 + r() * 120, c = cols[i % cols.length];
      let blobs = `<circle cx="${px(cx)}" cy="${px(cy)}" r="${px(rad)}"/>`;
      for (let k = 0; k < 7; k++) { const a = r() * 6.283, d = rad * (1 + r() * 1.1); blobs += `<circle cx="${px(cx + Math.cos(a) * d)}" cy="${px(cy + Math.sin(a) * d)}" r="${px(4 + r() * 18)}"/>`; }
      s += `<g id="${u}-sp${i}" fill="${c}" opacity=".85" style="transform-origin:${px(cx)}px ${px(cy)}px">${blobs}</g>`;
    }
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="position:absolute;left:0;top:0">${s}</svg>`;
  }

  /** Television set, inner area is a div id u-tvs. */
  function tv(u, x, y, w, h, inner) {
    return `<div id="${u}-tv" style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:#16161b;border-radius:18px;padding:18px;box-sizing:border-box;box-shadow:0 18px 0 #0a0a0e">
      <div id="${u}-tvs" style="position:relative;width:100%;height:100%;border-radius:8px;overflow:hidden;background:#0b3d1d">${inner || ""}</div></div>
      <div style="position:absolute;left:${x + w / 2 - 90}px;top:${y + h + 18}px;width:180px;height:26px;background:#0a0a0e;border-radius:0 0 12px 12px"></div>`;
  }

  /** Scoreboard bar: teams, score, minute. */
  function scorebar(u, x, y, w, a, b, sa, sb, min, ca, cb, k) {
    k = k || 1;
    const fs = Math.max(30, 34 * k), dot = 40 * k, nw = "white-space:nowrap;";
    return `<div id="${u}-sb" style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${150 * k}px;background:linear-gradient(#1d3fa8,#102a78);border:6px solid #fff;border-radius:18px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;column-gap:${16 * k}px;padding:0 ${22 * k}px;box-sizing:border-box;color:#fff;font-family:'Archivo Black',sans-serif;${nw}overflow:hidden">
      <div style="display:flex;align-items:center;gap:${10 * k}px;justify-content:flex-start;${nw}"><i style="flex:none;display:block;width:${dot}px;height:${dot}px;border-radius:50%;background:${ca}"></i><span style="font-size:${fs}px">${a}</span></div>
      <div style="text-align:center;${nw}"><div style="font-size:${58 * k}px;line-height:1;${nw}"><span id="${u}-sa">${sa}</span><span style="opacity:.7;padding:0 ${8 * k}px">-</span><span id="${u}-sbn">${sb}</span></div><div style="font:700 ${Math.max(26, 24 * k)}px Oswald,sans-serif;opacity:.85;margin-top:${4 * k}px;${nw}">${min}</div></div>
      <div style="display:flex;align-items:center;gap:${10 * k}px;justify-content:flex-end;${nw}"><span style="font-size:${fs}px">${b}</span><i style="flex:none;display:block;width:${dot}px;height:${dot}px;border-radius:50%;background:${cb}"></i></div></div>`;
  }


  /** Golden/blue-hour outdoor: sky, sun glow, hill silhouettes, tree masses, ground. */
  function dusk(u, o) {
    o = Object.assign({ seed: 4, sky: ["#1d2e48", "#6c83b0", "#f0a77c"], ground: "#34442c", sun: [740, 760], h: 1920 }, o || {});
    const r = Kit.rng(o.seed); let hills = "", trees = "";
    [["#3b4f6e", 880, 70], ["#2c3d57", 960, 90]].forEach(([c, y, a], k) => {
      let d = `M0 ${y}`; for (let x = 0; x <= 1080; x += 90) d += ` L${x} ${(y - r() * a).toFixed(0)}`; d += ` L1080 1100 L0 1100Z`;
      hills += `<path d="${d}" fill="${c}"/>`;
    });
    for (let i = 0; i < 16; i++) { const x = r() * 1080, y = 840 + r() * 130, rad = 50 + r() * 70; trees += `<ellipse cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" rx="${rad.toFixed(0)}" ry="${(rad * 1.2).toFixed(0)}" fill="${Kit.shade(o.ground, -.25 + r() * .3)}" opacity=".95"/>`; }
    return `<div id="${u}-dusk" style="position:absolute;left:0;top:0;width:1080px;height:${o.h}px;overflow:hidden;background:linear-gradient(${o.sky[0]} 0%,${o.sky[1]} 45%,${o.sky[2]} 62%,${o.ground} 62.1%,${Kit.shade(o.ground, -.4)} 100%)">
      <div style="position:absolute;left:${o.sun[0] - 300}px;top:${o.sun[1] - 300}px;width:600px;height:600px;border-radius:50%;background:radial-gradient(circle,rgba(255,236,190,.95),rgba(255,190,120,.5) 35%,transparent 70%)"></div>
      <svg width="1080" height="1200" viewBox="0 0 1080 1200" style="position:absolute;left:0;top:300px">${hills}${trees}</svg></div>`;
  }

  /** Interior at blue hour: wall, big warm window grid, floor. */
  function hall(u, o) {
    o = Object.assign({ wall: ["#2d4878", "#1d2e48"], glow: "#f4b27a", h: 1920 }, o || {});
    return `<div id="${u}-hall" style="position:absolute;left:0;top:0;width:1080px;height:${o.h}px;overflow:hidden;background:linear-gradient(${o.wall[0]},${o.wall[1]})">
      <div style="position:absolute;left:250px;top:150px;width:580px;height:820px;border-radius:290px 290px 8px 8px;background:radial-gradient(ellipse at 50% 70%,#fff0cf,${o.glow} 45%,${Kit.shade(o.glow, -.25)});border:16px solid #2c2024;box-shadow:0 0 260px 90px rgba(244,178,122,.5);overflow:hidden">
        <div style="position:absolute;left:274px;top:0;width:8px;height:100%;background:#2c2024"></div><div style="position:absolute;left:0;top:300px;width:100%;height:8px;background:#2c2024"></div>
        <div style="position:absolute;left:0;top:0;width:100%;height:100%;background:linear-gradient(100deg,transparent 55%,rgba(40,20,40,.35))"></div></div>
      <div style="position:absolute;left:0;right:0;top:1240px;bottom:0;background:linear-gradient(#3a2f3a,#1a1520)"></div>
      <div style="position:absolute;left:0;right:0;top:1226px;height:20px;background:#5a4650"></div></div>`;
  }

  Kit.sets = { dusk, hall, bokeh, stadium, room, window: window_, brick, splatter, tv, scorebar };
})();
