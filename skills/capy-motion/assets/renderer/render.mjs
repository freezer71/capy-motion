#!/usr/bin/env node
// Deterministic rendering of an HTML page → video.
//
// Contract of the page:
//   window.renderAt(t)  sets the EXACT state of the frame at time t (seconds). A pure function: no real-time
//                       CSS animation, no Date.now(), no unseeded Math.random().
//   window.ready        (optional) promise resolved once fonts and images are loaded.
//
// Motion blur: each frame of the video is the average of N sub-frames spread over the time
// the shutter stays open (--shutter 0.5 = 180°), centered on the frame's time, as in After Effects.
// ffmpeg does the averaging (tmix).
//
// Examples:
//   node render.mjs --page src/index.html --out out/video.mp4 --fps 24 --frames 532 --samples 8 --audio out/audio.wav
//   node render.mjs --page src/index.html --stills 0,40,76,172 --out out/video.mp4      (still frames for checking)
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, rmSync, existsSync } from "node:fs";
import { dirname, resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import os from "node:os";

function parseArgs(argv) {
  const a = { fps: 24, width: 1920, height: 1080, samples: 8, shutter: 0.5, workers: Math.max(1, Math.min(6, os.cpus().length - 2)),
              crf: 15, quality: 95, from: 0 };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith("--")) continue;
    const key = k.slice(2);
    const v = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : "true";
    a[key] = /^-?\d+(\.\d+)?$/.test(v) ? Number(v) : v;
  }
  return a;
}

const args = parseArgs(process.argv);
if (!args.page || !args.out) {
  console.error("usage: node render.mjs --page page.html --out output.mp4 [--fps 24] [--frames N | --duration S] [--width 1920 --height 1080]\n" +
                "        [--samples 8] [--shutter 0.5] [--workers 6] [--from F --to F] [--audio sound.wav] [--stills f1,f2,…] [--crf 15] [--gpu]");
  process.exit(2);
}
const fps = args.fps;
const total = args.frames ?? Math.round((args.duration ?? 0) * fps);
if (!total && args.stills === undefined) { console.error("give --frames or --duration"); process.exit(2); }
const first = args.from ?? 0;
const last = args.to ?? total - 1;
const samples = Math.max(1, args.samples);
const outPath = resolve(String(args.out));
const outDir = dirname(outPath);
mkdirSync(outDir, { recursive: true });
const pageUrl = pathToFileURL(resolve(String(args.page))).href;

const { chromium } = await import("playwright");
async function launch() {
  const opts = { args: ["--force-color-profile=srgb", "--font-render-hinting=none", "--disable-lcd-text",
    // --gpu: WebGL on the graphics card; headless Chromium otherwise draws it on the processor, about ten times slower
    ...(args.gpu ? ["--use-gl=angle", ...(process.platform === "darwin" ? ["--use-angle=metal"] : []), "--enable-gpu", "--ignore-gpu-blocklist"] : [])] };
  if (process.env.CAPY_CHROME) return await chromium.launch({ ...opts, executablePath: process.env.CAPY_CHROME });
  try { return await chromium.launch(opts); }
  catch (e) { // Playwright's Chromium is missing: fall back to the system Chrome
    console.error("Playwright's Chromium is unavailable, trying Chrome…");
    return await chromium.launch({ ...opts, channel: "chrome" });
  }
}

async function openPage(browser) {
  const ctx = await browser.newContext({ viewport: { width: args.width, height: args.height }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(pageUrl);
  await page.evaluate(async () => { if (window.ready) await window.ready; if (document.fonts) await document.fonts.ready; });
  const ok = await page.evaluate(() => typeof window.renderAt === "function");
  if (!ok) throw new Error("the page does not expose window.renderAt(t)");
  return { page, errors };
}

const browser = await launch();

// ---- still frames for checking ----
if (args.stills !== undefined) {
  const { page, errors } = await openPage(browser);
  const dir = join(outDir, "stills");
  mkdirSync(dir, { recursive: true });
  for (const f of String(args.stills).split(",").map(Number)) {
    await page.evaluate(async (t) => { await window.renderAt(t); }, f / fps);
    const file = join(dir, `f${String(f).padStart(4, "0")}.png`);
    await page.screenshot({ path: file, type: "png" });
    console.log(file);
  }
  if (errors.length) console.error("page errors:\n  " + [...new Set(errors)].slice(0, 10).join("\n  "));
  await browser.close();
  process.exit(errors.length ? 1 : 0);
}

// ---- full render, split across several pages ----
const nFrames = last - first + 1;
const workers = Math.max(1, Math.min(args.workers, nFrames));
const chunk = Math.ceil(nFrames / workers);
const tmpDir = join(outDir, `.chunks-${process.pid}`);
rmSync(tmpDir, { recursive: true, force: true });
mkdirSync(tmpDir, { recursive: true });
let done = 0;
const t0 = Date.now();
const allErrors = [];

async function renderChunk(index, a, b) {
  const { page, errors } = await openPage(browser);
  const file = join(tmpDir, `chunk_${String(index).padStart(3, "0")}.mp4`);
  // average the sub-frames in groups of `samples`, then keep one frame per group; full range → BT.709 video range
  const vf = (samples > 1 ? `tmix=frames=${samples},select='eq(mod(n\\,${samples})\\,${samples - 1})',` : "") +
             `setpts=N/(${fps}*TB),scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p`;
  const ff = spawn("ffmpeg", ["-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", String(fps * samples),
    "-c:v", "mjpeg", "-i", "-", "-vf", vf, "-r", String(fps), "-c:v", "libx264", "-preset", "medium", "-crf", String(args.crf),
    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-g", "1", file],
    { stdio: ["pipe", "inherit", "inherit"] });
  const closed = new Promise((res, rej) => ff.on("close", (c) => (c === 0 ? res() : rej(new Error(`ffmpeg failed (${c})`)))));
  for (let f = a; f <= b; f++) {
    for (let k = 0; k < samples; k++) {
      // shutter centered on the frame's time: the sub-frames cover [f − aperture/2 ; f + aperture/2[
      const t = Math.max(0, (f + (samples > 1 ? ((k + 0.5) / samples - 0.5) * args.shutter : 0)) / fps);
      await page.evaluate(async (tt) => { await window.renderAt(tt); }, t);
      const buf = await page.screenshot({ type: "jpeg", quality: args.quality });
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
    }
    done++;
    if (done % 24 === 0 || done === nFrames) {
      const rate = done / ((Date.now() - t0) / 1000);
      process.stderr.write(`\r  ${done}/${nFrames} images · ${rate.toFixed(1)} images/s   `);
    }
  }
  ff.stdin.end();
  await closed;
  allErrors.push(...errors);
  await page.context().close();
  return file;
}

const jobs = [];
for (let i = 0; i < workers; i++) {
  const a = first + i * chunk;
  const b = Math.min(last, a + chunk - 1);
  if (a <= b) jobs.push(renderChunk(i, a, b));
}
const files = await Promise.all(jobs);
process.stderr.write("\n");
await browser.close();

function run(cmd, argv) {
  return new Promise((res, rej) => {
    const p = spawn(cmd, argv, { stdio: ["ignore", "inherit", "inherit"] });
    p.on("close", (c) => (c === 0 ? res() : rej(new Error(`${cmd} failed (${c})`))));
  });
}
const list = join(tmpDir, "list.txt");
writeFileSync(list, files.map((f) => `file '${f.replace(/'/g, "'\\''")}'`).join("\n") + "\n");
const hasAudio = args.audio && existsSync(String(args.audio));
const base = ["-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", list];
// final re-encode: one clean stream (normal GOP), sound in AAC when provided
await run("ffmpeg", [...base, ...(hasAudio ? ["-i", String(args.audio)] : []), "-map", "0:v:0", ...(hasAudio ? ["-map", "1:a:0"] : []),
  "-c:v", "libx264", "-preset", "slow", "-crf", String(args.crf), "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
  "-colorspace", "bt709", "-color_range", "tv", "-r", String(fps), ...(hasAudio ? ["-c:a", "aac", "-b:a", "192k"] : []),
  "-movflags", "+faststart", outPath]);
rmSync(tmpDir, { recursive: true, force: true });
console.log(`${outPath}  (${nFrames} frames, ${fps} fps, ${samples} sub-frame(s) per frame${hasAudio ? ", with sound" : ", without sound"})`);
if (args.audio && !hasAudio) console.error(`sound not found: ${args.audio}`);
if (allErrors.length) { console.error("page errors:\n  " + [...new Set(allErrors)].slice(0, 10).join("\n  ")); process.exit(1); }
