---
name: versus-split
purpose: comparison, rivalry, head to head
energy: medium
fields: a (required), b (required), a_value, b_value, kicker
pitfalls: names 12 characters or fewer; values are short text such as 5-0 or 42
---
```html
<template>
<style>
#root{position:absolute;inset:0;overflow:hidden;font-family:var(--font-display),sans-serif;color:var(--ink);}
.{{id}}-top{position:absolute;left:0;right:0;top:0;height:640px;background:var(--accent);color:var(--bg);display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:6px;padding-bottom:96px;}
.{{id}}-bot{position:absolute;left:0;right:0;top:640px;bottom:0;background:var(--accent2);color:var(--bg);display:flex;flex-direction:column;align-items:center;justify-content:flex-start;gap:6px;padding-top:96px;}
.{{id}}-name{font-size:112px;text-transform:uppercase;line-height:1;}
.{{id}}-val{font-family:var(--font-body),sans-serif;font-weight:900;font-size:64px;opacity:.85;}
.{{id}}-vs{position:absolute;left:0;right:0;top:640px;display:flex;justify-content:center;}
.{{id}}-vsb{width:170px;height:170px;margin-top:-85px;border-radius:50%;background:var(--bg);color:var(--ink);display:flex;align-items:center;justify-content:center;font-size:70px;border:10px solid var(--ink);}
.{{id}}-kicker{position:absolute;left:140px;right:300px;top:296px;text-align:center;font-family:var(--font-body),sans-serif;font-weight:800;font-size:38px;letter-spacing:.14em;text-transform:uppercase;color:var(--bg);}
</style>
<div id="root" data-composition-id="{{id}}" data-width="1080" data-height="1920">
  <div class="clip" id="{{id}}-c1" data-start="0" data-duration="{{duration}}"><div class="{{id}}-half {{id}}-top" id="{{id}}-top"><div class="{{id}}-name" id="{{id}}-na">{{a}}</div><div class="{{id}}-val" id="{{id}}-va">{{a_value}}</div></div></div>
  <div class="clip" id="{{id}}-c2" data-start="0" data-duration="{{duration}}"><div class="{{id}}-half {{id}}-bot" id="{{id}}-bot"><div class="{{id}}-name" id="{{id}}-nb">{{b}}</div><div class="{{id}}-val" id="{{id}}-vb">{{b_value}}</div></div></div>
  <div class="clip" id="{{id}}-c3" data-start="0" data-duration="{{duration}}"><div class="{{id}}-vs"><div class="{{id}}-vsb" id="{{id}}-vs">VS</div></div></div>
  <div class="clip" id="{{id}}-c4" data-start="0" data-duration="{{duration}}"><div class="{{id}}-kicker" id="{{id}}-kicker">{{kicker}}</div></div>
</div>
<script>
const S = Kit.scene("{{id}}");
const tl = gsap.timeline({ paused: true });
tl.fromTo("#{{id}}-top", { y: -640 }, { y: 0, duration: .55, ease: "power4.out" }, 0);
tl.fromTo("#{{id}}-bot", { y: 1280 }, { y: 0, duration: .55, ease: "power4.out" }, .08);
tl.fromTo("#{{id}}-vs", { scale: 0, rotation: -120 }, { scale: 1, rotation: 0, duration: .55, ease: "back.out(2.4)" }, .5);
tl.fromTo(["#{{id}}-na", "#{{id}}-nb"], { opacity: 0, scale: .8 }, { opacity: 1, scale: 1, duration: .4, ease: "back.out(2)", stagger: .12 }, .45);
tl.fromTo(["#{{id}}-va", "#{{id}}-vb"], { opacity: 0 }, { opacity: .85, duration: .4, stagger: .12 }, .9);
tl.fromTo("#{{id}}-kicker", { opacity: 0 }, { opacity: 1, duration: .4 }, .6);
Kit.beatPulse(tl, "#{{id}}-vs", S.beats, .12, 1);
window.__timelines["{{id}}"] = tl;
</script>
</template>
```
