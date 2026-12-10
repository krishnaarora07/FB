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
    o = Object.assign({ seed: 3, crowd: ["#e5262b", "#ffffff", "#2b59d6", "#ffd23f"], pitch: "#2f9e44", h: 1920 }, o || {});
    const lights = [150, 420, 690, 960].map((x) => `<div style="position:absolute;left:${x - 70}px;top:60px;width:140px;height:140px;border-radius:50%;background:radial-gradient(circle,#fff 0%,rgba(255,255,255,.7) 30%,transparent 70%)"></div>`).join("");
    const stripes = Array.from({ length: 8 }, (_, i) => `<div style="position:absolute;left:0;right:0;top:${i * 60}px;height:30px;background:rgba(255,255,255,.05)"></div>`).join("");
    return `<div id="${u}-stadium" style="position:absolute;left:0;top:0;width:1080px;height:${o.h}px;overflow:hidden;background:linear-gradient(#070b1d 0%,#0e1740 45%,#16224f 70%)">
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
    return `<div id="${u}-sb" style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${130 * k}px;background:linear-gradient(#1d3fa8,#102a78);border:6px solid #fff;border-radius:16px;display:flex;align-items:center;justify-content:space-between;padding:0 ${28 * k}px;box-sizing:border-box;color:#fff;font-family:'Archivo Black',sans-serif">
      <div style="display:flex;align-items:center;gap:${14 * k}px"><i style="display:block;width:${44 * k}px;height:${44 * k}px;border-radius:50%;background:${ca}"></i><span style="font-size:${Math.max(28, 34 * k)}px">${a}</span></div>
      <div style="text-align:center"><div style="font-size:${62 * k}px;line-height:1"><span id="${u}-sa">${sa}</span> - <span id="${u}-sbn">${sb}</span></div><div style="font:700 ${Math.max(28, 26 * k)}px Oswald,sans-serif;opacity:.85">${min}</div></div>
      <div style="display:flex;align-items:center;gap:${14 * k}px"><span style="font-size:${Math.max(28, 34 * k)}px">${b}</span><i style="display:block;width:${44 * k}px;height:${44 * k}px;border-radius:50%;background:${cb}"></i></div></div>`;
  }

  Kit.sets = { bokeh, stadium, room, window: window_, brick, splatter, tv, scorebar };
})();
