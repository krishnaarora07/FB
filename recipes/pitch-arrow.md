---
name: pitch-arrow
purpose: tactics, a goal, a pass, where the action happened
energy: medium
fields: title, from_x, from_y, to_x, to_y (0-100 percent of the pitch, y=0 is the far goal)
pitfalls: keep from/to at least 20 percent apart; the pitch occupies x 160-920, y 330-1230
---
```html
<template>
<style>
#root{position:absolute;inset:0;overflow:hidden;color:var(--ink);}
.{{id}}-title{position:absolute;left:140px;right:300px;top:292px;text-align:center;font-family:var(--font-display),sans-serif;font-size:56px;text-transform:uppercase;}
.{{id}}-pitch{position:absolute;left:160px;top:380px;width:760px;height:850px;color:var(--ink);opacity:.9;}
.{{id}}-pitchbg{position:absolute;left:160px;top:380px;width:760px;height:850px;background:var(--accent2);opacity:.18;border-radius:18px;}
.{{id}}-svg{position:absolute;left:160px;top:380px;width:760px;height:850px;}
.{{id}}-ball{position:absolute;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;background:#fff;border:6px solid #111;}
</style>
<div id="root" data-composition-id="{{id}}" data-width="1080" data-height="1920">
  <div class="clip" id="{{id}}-c1" data-start="0" data-duration="{{duration}}"><div class="{{id}}-pitchbg" id="{{id}}-pbg"></div></div>
  <div class="clip" id="{{id}}-c2" data-start="0" data-duration="{{duration}}"><div class="{{id}}-title" id="{{id}}-title">{{title}}</div></div>
  <div class="clip" id="{{id}}-c3" data-start="0" data-duration="{{duration}}">
    <div class="{{id}}-pitch" id="{{id}}-pitch"></div>
    <svg class="{{id}}-svg" viewBox="0 0 760 850" fill="none">
      <path id="{{id}}-path" d="M {{fx}} {{fy}} Q {{cx}} {{cy}} {{tx}} {{ty}}" stroke="var(--accent)" stroke-width="12" stroke-linecap="round" stroke-dasharray="26 18"/>
      <circle id="{{id}}-from" cx="{{fx}}" cy="{{fy}}" r="22" fill="var(--accent2)" stroke="var(--ink)" stroke-width="6"/>
      <circle id="{{id}}-to" cx="{{tx}}" cy="{{ty}}" r="22" fill="var(--accent)" stroke="var(--ink)" stroke-width="6"/>
    </svg>
    <div class="{{id}}-ball" id="{{id}}-ball" style="left:{{fx_px}}px;top:{{fy_px}}px"></div>
  </div>
</div>
<script>
const S = Kit.scene("{{id}}");
document.getElementById("{{id}}-pitch").innerHTML = Kit.pitchSVG(760, 850, "currentColor", 5);
const tl = gsap.timeline({ paused: true });
tl.fromTo("#{{id}}-pbg", { opacity: 0, scale: .92 }, { opacity: .18, scale: 1, duration: .5, ease: "power2.out" }, 0);
tl.fromTo("#{{id}}-title", { opacity: 0, y: -30 }, { opacity: 1, y: 0, duration: .45 }, .1);
tl.fromTo("#{{id}}-pitch", { opacity: 0 }, { opacity: .9, duration: .5 }, .1);
tl.fromTo(["#{{id}}-from", "#{{id}}-to"], { scale: 0, transformOrigin: "50% 50%" }, { scale: 1, duration: .4, ease: "back.out(3)", stagger: .6 }, .4);
Kit.drawOn(tl, "#{{id}}-path", .6, Math.min(1.4, S.duration * .5), "power2.inOut");
tl.fromTo("#{{id}}-ball", { x: 0, y: 0 }, { x: {{dx}}, y: {{dy}}, duration: Math.min(1.4, S.duration * .5), ease: "power2.inOut" }, .6);
Kit.beatPulse(tl, "#{{id}}-to", S.beats, .25, 1.2);
window.__timelines["{{id}}"] = tl;
</script>
</template>
```
