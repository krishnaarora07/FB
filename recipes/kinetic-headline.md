---
name: kinetic-headline
purpose: hook, stakes, one bold claim
energy: high
fields: headline (required), kicker
pitfalls: keep headline to 6 words or fewer; words must stay inside x 120-888 and y 288-1248
---
```html
<template>
<style>
#root{position:absolute;inset:0;overflow:hidden;font-family:var(--font-display),sans-serif;color:var(--ink);}
.{{id}}-bg{position:absolute;inset:0;background:radial-gradient(circle at 50% 38%,var(--accent2) 0,transparent 62%),var(--bg);opacity:.55;}
.{{id}}-blob{position:absolute;border-radius:50%;background:var(--accent);opacity:.16;}
.{{id}}-stack{position:absolute;left:140px;right:300px;top:430px;display:flex;flex-direction:column;gap:6px;}
.{{id}}-kicker{font-family:var(--font-body),sans-serif;font-weight:700;font-size:44px;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);}
.{{id}}-word{font-size:104px;line-height:1;text-transform:uppercase;display:block;}
.{{id}}-word.em{color:var(--accent);}
.{{id}}-rule{margin-top:26px;height:14px;width:520px;background:var(--accent);transform-origin:left center;}
</style>
<div id="root" data-composition-id="{{id}}" data-width="1080" data-height="1920">
  <div class="clip" id="{{id}}-c1" data-start="0" data-duration="{{duration}}"><div class="{{id}}-bg" id="{{id}}-bg"></div></div>
  <div class="clip" id="{{id}}-c2" data-start="0" data-duration="{{duration}}"><div class="{{id}}-blob" id="{{id}}-b1" style="width:620px;height:620px;left:-160px;top:1130px"></div><div class="{{id}}-blob" id="{{id}}-b2" style="width:380px;height:380px;right:-90px;top:250px"></div></div>
  <div class="clip" id="{{id}}-c3" data-start="0" data-duration="{{duration}}">
    <div class="{{id}}-stack" id="{{id}}-stack">
      <div class="{{id}}-kicker" id="{{id}}-kicker">{{kicker}}</div>
      {{words_html}}
      <div class="{{id}}-rule" id="{{id}}-rule"></div>
    </div>
  </div>
</div>
<script>
const S = Kit.scene("{{id}}");
const opening = S.start === 0;   // frame 0 is the thumbnail: the hook must already be on screen
const tl = gsap.timeline({ paused: true });
if (!opening) tl.fromTo("#{{id}}-bg", { opacity: 0 }, { opacity: .55, duration: .4 }, 0);
tl.fromTo("#{{id}}-b1", { scale: .6, opacity: 0 }, { scale: 1, opacity: .16, duration: 1.2, ease: "power2.out" }, 0);
tl.fromTo("#{{id}}-b2", { scale: .5, opacity: 0 }, { scale: 1, opacity: .16, duration: 1.2, ease: "power2.out" }, .15);
if (!opening) tl.fromTo("#{{id}}-kicker", { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: .4, ease: "power3.out" }, .1);
const n = {{word_count}};
for (let i = 0; i < n; i++) {
  if (opening) { tl.fromTo("#{{id}}-w" + i, { scale: 1.06 }, { scale: 1, duration: .4, ease: "power2.out" }, i * .1); continue; }
  const at = .2 + i * Math.min(.34, (S.duration * .5) / n);
  tl.fromTo("#{{id}}-w" + i, { y: 90, opacity: 0, rotation: i % 2 ? 4 : -4 }, { y: 0, opacity: 1, rotation: 0, duration: .5, ease: "back.out(1.8)" }, at);
}
tl.fromTo("#{{id}}-rule", { scaleX: 0 }, { scaleX: 1, duration: .6, ease: "power3.out" }, .2 + n * .3);
Kit.beatPulse(tl, "#{{id}}-stack", S.beats, .025, .8);
tl.to("#{{id}}-stack", { scale: 1.04, duration: S.duration - .8, ease: "none" }, .6);
window.__timelines["{{id}}"] = tl;
</script>
</template>
```
