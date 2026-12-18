// Who this is. Colors are linear light (0 to 1, darker than they look on a palette); change them here, not in the shaders.
const LOOK = {
  coat: [.6, .3, .032], hat: [.022, .042, .085], boots: [.028, .04, .034],
  skin: [[.43, .255, .185], [.52, .335, .25]],          // two tones, mixed by a noise
  iris: [[.035, .075, .1], [.15, .225, .25]],           // dark ring, light fibres
  hair: [[.1, .08, .065], [.2, .17, .145], [.25, .225, .2], [.47, .445, .41]], // two dark tones, two light tones
  darkHair: .2,                                         // share of dark strands in the beard: 0 white, 1 dark
  beard: 1,                                             // length: .3 short, 1 full
  key: [-.72, .46, .6],                                 // where the lamp is, seen from the face
};
const V3 = (a) => `vec3(${a.map((x) => (+x).toFixed(4)).join(",")})`;
