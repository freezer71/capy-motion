// Who plays. Three families, one style: humans (Bricks), creatures (Creature), objects (Prop). `capy character bricks` lists the choices.
window.CAST = {
  prof: Bricks.character({ body: "adult", temper: "energetic", hair: "bun", extras: ["round-glasses", "earrings", "pencil-in-hair"], top: "coat", pattern: "pills",
    colors: { skin: "#B5542F", hair: "#43142F", hairLight: "#EBD9CF", top: "#F6E3C4", under: "#F2A11F", bottom: "#1F5C63", shoes: "#E8502A", accent: "#FFC23D" } }),
  dragon: Creature.create({ plan: "quadruped", build: { neck: 1.35, tail: 1.5 }, snout: "broad", horns: "curved", back: "spikes", wings: "membrane", feet: "claw", tailTip: "arrow", teeth: true, pattern: "pills",
    colors: { skin: "#2E9C7B", belly: "#F7D98B", accent: "#F2743A" } }),
  cv: Prop.create({ shape: "sheet", label: "CV", temper: "confident", colors: { main: "#FFF6E4", accent: "#2E6FD0" } }),
};
