// What happens. One line per beat; weight, anticipation, blinks and balance come with the verbs.
window.SCENE = {
  width: 1920, height: 1080, fps: 30, duration: 9, bubbles: true,
  back: (t) => `<rect width="1920" height="1080" fill="#FFD27A"/><circle cx="1500" cy="300" r="120" fill="#FFF0BE"/><rect y="800" width="1920" height="280" fill="#E67A33"/><rect x="200" y="860" width="700" height="40" rx="20" fill="#F08C45"/>`,
  actors: [
    { who: "dragon", x: 2350, y: 900, scale: 0.95, facing: "left", act: [{ t: 2.6, walk: 1500, enter: true }, { t: 5.8, roar: true }, { t: 7.4, mood: "happy", wag: true }] },
    { who: "prof", x: -150, y: 950, act: [{ t: 0, walk: 420, enter: true, mood: "happy" }, { t: 2.2, turn: "front", gesture: "wave", say: "Hello!" }, { t: 4.2, turn: "half-right", gesture: "point", at: 1500 }, { t: 5.9, gesture: "cheer", mood: "surprised" }] },
    { who: "cv", x: 860, y: 970, scale: 0.85, act: [{ t: 2.9, look: "left", mood: "happy" }, { t: 4.4, turn: "half-right", mood: "doubtful", gesture: "think" }, { t: 6, jump: 110, mood: "surprised", gesture: "cheer" }, { t: 7.4, turn: "front", gesture: "hips", mood: "happy", say: "Hired!" }] },
  ],
};
