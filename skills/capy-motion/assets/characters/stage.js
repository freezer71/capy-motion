// Stage: SCENE + CAST → one SVG frame. SCENE = { width, height, fps, duration, bubbles, actors: [{ who, x, y, scale, facing, mood, light, act: [...] }], back(t), front(t) }
(function (root) {
  const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  function build(S, cast) {
    const W = S.width || 1920, H = S.height || 1080, actors = S.actors.map((a, i) => { const c = cast[a.who]; if (!c) throw new Error(`scene: no "${a.who}" in cast.js (${Object.keys(cast).join(", ")})`); try { return { a, c, i, pose: Acting.role(c, a, a.act || []) }; } catch (e) { throw new Error(`${a.who}: ${e.message}`); } });
    const bubble = (o, at, t) => { const l = o.pose.plan.lines.find((q) => t >= q.t && t < q.t + Math.max(q.d, 1.1) + 0.5); if (!l) return ""; const k = VR.anim(t, l.t, l.t + 0.25, 0, 1, "easeOutBack"), w = l.text.length * 19 + 64, x = VR.clamp(at.head[0], w / 2 + 20, W - w / 2 - 20), y = Math.max(54, Math.min(at.head[1] - at.headR * 2.3, at.chest[1]) - 44), b = S.bubbles === true ? {} : S.bubbles; return `<g transform="translate(${x} ${y}) scale(${k})"><rect x="${-w / 2}" y="-38" width="${w}" height="76" rx="20" fill="${b.fill || "#2A1038"}"/><path d="M${at.head[0] - x - 18} 36h36l-18 24Z" fill="${b.fill || "#2A1038"}"/><text y="12" text-anchor="middle" font-family="${b.font || "Avenir Next, system-ui, sans-serif"}" font-weight="700" font-size="36" fill="${b.color || "#FFF3D6"}">${esc(l.text)}</text></g>`; };
    return { width: W, height: H, actors, frame: (t) => { let o = S.back ? S.back(t) : `<rect width="${W}" height="${H}" fill="#F6C56B"/>`, top = ""; for (const r of actors) { const d = Character.draw(r.c, r.pose(t)); o += d.svg; if (S.bubbles) top += bubble(r, d.at, t); } return o + (S.front ? S.front(t) : "") + top; } };
  }
  root.Stage = { build };
})(window);
