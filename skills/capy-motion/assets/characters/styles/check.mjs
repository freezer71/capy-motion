// node check.mjs : draws each style at several moments, outside a browser; fails on an error or a number that is not one.
import { readFileSync } from "node:fs";
import vm from "node:vm";
const here = new URL(".", import.meta.url), read = (f) => { for (const d of ["", "../../world/engine/", "../../world/examples/"]) try { return readFileSync(new URL(d + f, here), "utf8"); } catch {} throw new Error(f + " is missing"); };
const page = read("page.html"), files = [...page.matchAll(/src="([^"]+)"/g)].map((m) => m[1]), ctx = vm.createContext({ console }); ctx.window = ctx; ctx.FIRE_L = 450; ctx.AIM = 17;
vm.runInContext(files.map(read).join("\n") + "\nwindow.SC = { flat: dunk, ink, riso, paper, pixel };", ctx);
let bad = 0; for (const [k, f] of Object.entries(ctx.SC)) for (const t of [0, 0.4, 0.8, 1.2, 1.7, 2.3, 2.9]) { const s = f(t); if (s.length < 5000 || /NaN|undefined|Infinity/.test(s)) { bad++; console.log(`${k} at ${t} s: ${(s.match(/.{60}(NaN|undefined|Infinity)/) || ["empty"])[0]}`); } }
console.log(bad ? `${bad} frame(s) broken` : `${Object.keys(ctx.SC).length} styles, every frame drawn`); process.exit(bad ? 1 : 0);
