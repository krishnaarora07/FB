---
name: quote-card
purpose: a quote, a verdict, a reaction
energy: low
fields: quote (required), who
pitfalls: quote 18 words or fewer
---
```html
<template>
<style>
#root{position:absolute;inset:0;overflow:hidden;color:var(--ink);}
.{{id}}-wrap{position:absolute;left:140px;right:300px;top:372px;}
.{{id}}-mark{font-family:var(--font-display),serif;font-size:300px;line-height:.7;color:var(--accent);height:150px;}
.{{id}}-q{font-family:var(--font-body),sans-serif;font-weight:900;font-size:62px;line-height:1.12;}
.{{id}}-who{margin-top:30px;font-family:var(--font-body),sans-serif;font-weight:700;font-size:38px;color:var(--accent2);letter-spacing:.08em;text-transform:uppercase;}
.{{id}}-bar{position:absolute;left:96px;top:372px;width:12px;height:560px;background:var(--accent);transform-origin:top center;}
</style>
<div id="root" data-composition-id="{{id}}" data-width="1080" data-height="1920">
  <div class="clip" id="{{id}}-c1" data-start="0" data-duration="{{duration}}"><div class="{{id}}-bar" id="{{id}}-bar"></div></div>
  <div class="clip" id="{{id}}-c2" data-start="0" data-duration="{{duration}}">
    <div class="{{id}}-wrap" id="{{id}}-wrap">
      <div class="{{id}}-mark" id="{{id}}-mark">&ldquo;</div>
      <div class="{{id}}-q" id="{{id}}-q">{{quote}}</div>
      <div class="{{id}}-who" id="{{id}}-who">{{who}}</div>
    </div>
  </div>
</div>
<script>
const S = Kit.scene("{{id}}");
const tl = gsap.timeline({ paused: true });
tl.fromTo("#{{id}}-bar", { scaleY: 0 }, { scaleY: 1, duration: .7, ease: "power3.out" }, 0);
tl.fromTo("#{{id}}-mark", { scale: .4, opacity: 0 }, { scale: 1, opacity: 1, duration: .5, ease: "back.out(2)" }, .1);
tl.fromTo("#{{id}}-q", { y: 50, opacity: 0 }, { y: 0, opacity: 1, duration: .6, ease: "power3.out" }, .35);
tl.fromTo("#{{id}}-who", { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: .5 }, .9);
tl.to("#{{id}}-wrap", { y: -26, duration: S.duration, ease: "none" }, 0);
window.__timelines["{{id}}"] = tl;
</script>
</template>
```
