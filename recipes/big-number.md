---
name: big-number
purpose: a statistic, a record, a price, a score
energy: high
fields: number (required, digits only), label (required), kicker, prefix, suffix
pitfalls: number must be digits only; put units in prefix/suffix; label 8 words or fewer
---
```html
<template>
<style>
#root{position:absolute;inset:0;overflow:hidden;font-family:var(--font-display),sans-serif;color:var(--ink);}
.{{id}}-wrap{position:absolute;left:140px;right:300px;top:292px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:14px;}
.{{id}}-kicker{font-family:var(--font-body),sans-serif;font-weight:700;font-size:40px;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);}
.{{id}}-ringbox{position:relative;width:520px;height:520px;display:flex;align-items:center;justify-content:center;}
.{{id}}-ring{position:absolute;inset:0;}
.{{id}}-num{font-size:{{num_size}}px;line-height:1;color:var(--ink);}
.{{id}}-num small{font-size:120px;color:var(--accent);}
.{{id}}-label{font-family:var(--font-body),sans-serif;font-weight:800;font-size:50px;line-height:1.12;max-width:640px;}
</style>
<div id="root" data-composition-id="{{id}}" data-width="1080" data-height="1920">
  <div class="clip" id="{{id}}-c1" data-start="0" data-duration="{{duration}}">
    <div class="{{id}}-wrap" id="{{id}}-wrap">
      <div class="{{id}}-kicker" id="{{id}}-kicker">{{kicker}}</div>
      <div class="{{id}}-ringbox">
        <svg class="{{id}}-ring" viewBox="0 0 700 700" fill="none">
          <circle cx="350" cy="350" r="330" stroke="var(--muted)" stroke-opacity=".35" stroke-width="14"/>
          <circle id="{{id}}-arc" cx="350" cy="350" r="330" stroke="var(--accent)" stroke-width="22" stroke-linecap="round" transform="rotate(-90 350 350)"/>
        </svg>
        <div class="{{id}}-num" id="{{id}}-num">{{prefix}}0{{suffix}}</div>
      </div>
      <div class="{{id}}-label" id="{{id}}-label">{{label}}</div>
    </div>
  </div>
</div>
<script>
const S = Kit.scene("{{id}}");
const tl = gsap.timeline({ paused: true });
tl.fromTo("#{{id}}-kicker", { opacity: 0, y: -20 }, { opacity: 1, y: 0, duration: .4 }, 0);
Kit.drawOn(tl, "#{{id}}-arc", .1, Math.min(1.6, S.duration * .55));
Kit.countUp(tl, "#{{id}}-num", 0, {{number}}, .1, Math.min(1.6, S.duration * .55), v => "{{prefix}}" + Math.round(v).toLocaleString("en-US") + "{{suffix}}");
tl.fromTo("#{{id}}-label", { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: .5, ease: "power3.out" }, .9);
Kit.beatPulse(tl, "#{{id}}-num", S.beats, .045, 1.2);
window.__timelines["{{id}}"] = tl;
</script>
</template>
```
