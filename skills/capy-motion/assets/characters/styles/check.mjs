// node check.mjs : draws each style at several moments, outside a browser; fails on an error or a number that is not one.
import { readFileSync } from "node:fs";
import vm from "node:vm";
const here = new URL(".", import.meta.url), read = (f) => { for (const d of ["", "../../world/engine/", "../../world/examples/"]) try { return readFileSync(new URL(d + f, here), "utf8"); } catch {} throw new Error(f + " is missing"); };
const page = read("page.html"), files = [...page.matchAll(/src="([^"]+)"/g)].map((m) => m[1]), ctx = vm.createContext({ console }); ctx.window = ctx; ctx.FIRE_L = 450; ctx.AIM = 17;
vm.runInContext(files.map(read).join("\n") + "\nwindow.SC = { flat: dunk, ink, riso, paper, pixel };", ctx);
let bad = 0; for (const [k, f] of Object.entries(ctx.SC)) for (const t of [0, 0.4, 0.8, 1.2, 1.7, 2.3, 2.9]) { const s = f(t); if (s.length < 5000 || /NaN|undefined|Infinity/.test(s)) { bad++; console.log(`${k} at ${t} s: ${(s.match(/.{60}(NaN|undefined|Infinity)/) || ["empty"])[0]}`); } }
// the realistic sailor is drawn by the graphics card: here, only his acting (every number is one, no arm stretches)
const real = vm.createContext({}); vm.runInContext(["real-look.js", "real-act.js"].map((f) => readFileSync(new URL("real/" + f, here), "utf8")).join("\n") + "\nthis.A = act; this.D = DUR;", real);
for (let t = 0; t <= real.D; t += 0.05) { const a = real.A(t), all = [], walk = (v) => (typeof v === "object" ? Object.values(v).forEach(walk) : all.push(v)); walk(a);
  const d = (p, q) => Math.hypot(...p.map((x, i) => x - q[i])), ok = [a.R, a.L].every((m) => Math.abs(d(m.S, m.E) - 2.95) < 0.02 && Math.abs(d(m.E, m.W) - 2.6) < 0.02);
  if (!all.every(Number.isFinite) || !ok) { bad++; console.log(`real at ${t.toFixed(2)} s: acting broken`); } }
console.log(bad ? `${bad} frame(s) broken` : `${Object.keys(ctx.SC).length + 1} styles, every frame drawn`); process.exit(bad ? 1 : 0);
