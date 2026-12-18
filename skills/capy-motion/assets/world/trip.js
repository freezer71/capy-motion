// The journey: where it goes and what happens there. Every word shown on screen is here or in the scenes: write them in the viewer's language.
window.TRIP = {
  date: "2026-12-18",                       // the planets start from where they really are on that day
  fps: 60,
  // intro: false,                         // opens straight on the first scene, without the globe
  // music: false,                         // no score under the sky: only the wind of the moves
  // globe: { sea: [4 colors, deep to shore], land: [4, dark to light], sky: [6] },  // the palette of the film on the globe
  title: ["Around the world", "Animals, then the stars"],
  stops: [                                  // in order; `scene` is a file that gives frame(t) and TOTAL, `sound` its own wav (optional; made by scenes/<id>.py when there is one)
    { id: "savanna", lon: 37.3, lat: -2.65, scene: "scenes/savanna.js", sound: "scenes/savanna.wav" },
  ],
  retreat: {                                // remove it to end on the last scene. Views, always in this order: moon, inner, giants, solar, stars, inside, nebula
    views: ["moon", "solar", "nebula"],   // [] ends on the whole Earth
    earth: { hold: 2 },                     // per view: hold (seconds of stillness), title, sub; for earth also lon, lat: the place that faces us once away
    nebula: { hold: 5 },
  },
  names: {},                                // labels in the sky, e.g. { Moon: "Lune", Earth: "Terre", Sun: "Soleil", Saturn: "Saturne" }
};
