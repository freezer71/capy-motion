import sys, os; src = open("scene.py").read().split('if __name__ == "__main__":')[0]; __file__ = os.path.abspath("scene.py"); exec(src)
me, X, W = next(z for z in SKINNED if z[0].materials[0].name == "skin"); ed = np.empty(len(me.edges) * 2, int); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2); L0 = np.linalg.norm(X[ed[:, 0]] - X[ed[:, 1]], axis=1); ok = L0 > .012; ed, L0 = ed[ok], L0[ok]
mouth = lambda *a: []; SKINNED[:] = [(me, X, W)]; diff, worst = [], []
for fr in range(FIRST, STEP):
    R = []
    for LEGACY in (True, False): set_pose(pose_at(fr / FPS)); c = np.empty(len(X) * 3); me.vertices.foreach_get("co", c); R.append(c.reshape(-1, 3))
    e = [np.percentile(np.linalg.norm(r[ed[:, 0]] - r[ed[:, 1]], axis=1) / L0, 99.99) for r in R]; worst.append((fr, round(float(e[0]), 1), round(float(e[1]), 1)))
    if abs(R[0] - R[1]).max() > .002: diff.append(fr)
print("DIFF", diff); print("WORST before", max(worst, key=lambda x: x[1]), "after", max(worst, key=lambda x: x[2]), "median after", np.median([p[2] for p in worst]))
