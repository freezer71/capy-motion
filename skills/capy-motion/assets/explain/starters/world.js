// A bare stage, to see how the calls fit together. Keep none of its shapes, colours, light or journey: write WORLD.md first, then build the place of YOUR subject.
look({ bg: "#B8B4AC", ink: "#2A2826", accent: "#C2502E", font: "Avenir Next, Segoe UI, sans-serif" });
const { scene } = stage.open({ background: "#B8B4AC", light: { from: [6, 8, 5], power: 3.6, reach: 7 }, fill: { sky: "#C8D0E0", ground: "#8A7A6A", power: 1.1 } });
const grey = new THREE.MeshStandardMaterial({ color: "#A8A298", roughness: .9 }), red = new THREE.MeshStandardMaterial({ color: "#C2502E", roughness: .6 });
stage.add(scene, new THREE.CylinderGeometry(40, 40, .2, 64), grey, 0, -.1, 0);
const gate = stage.thing("gate", new THREE.Group()); scene.add(gate); for (const s of [-1, 1]) stage.add(gate, new THREE.BoxGeometry(.4, 2, .5), grey, 0, 1, s * 1.1); stage.add(gate, new THREE.BoxGeometry(.5, .4, 2.9), grey, 0, 2.15, 0);
const ball_ = stage.thing("ball", new THREE.Group()); scene.add(ball_); stage.add(ball_, new THREE.SphereGeometry(.5, 48, 32), red);
stage.camera = stage.path([[0, "side"], [1.2, "side"], [3.4, "behind"], [6, "behind"]], { side: (t) => ({ eye: V3(-1, 1.6, 8), look: V3(-1, .9, 0), fov: 38 }), behind: (t) => ({ eye: V3(ball_.position.x - 5, 1.5, .3), look: ball_.position.clone().add(V3(1, .4, 0)), fov: 44 }) });
sound(1, "whoosh", { d: 1.4, gain: .4 });
film(6, (t) => { const x = stage.track(t, [[0, -3], [.8, -3], [5, 4]]); ball_.position.set(x, .5, 0); ball_.rotation.z = -x / .5; stage.shoot(t); });
