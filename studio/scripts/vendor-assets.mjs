// Copy GSAP out of node_modules into assets/vendor so renders never need the network.
import { cpSync, mkdirSync, existsSync } from "node:fs";
const src = "node_modules/gsap/dist";
if (!existsSync(src)) { console.error("Run `npm install` first."); process.exit(1); }
mkdirSync("assets/vendor", { recursive: true });
for (const f of ["gsap.min.js", "MotionPathPlugin.min.js", "CustomEase.min.js"]) cpSync(`${src}/${f}`, `assets/vendor/${f}`);
console.log("vendored GSAP 3.13.0 into assets/vendor/");
