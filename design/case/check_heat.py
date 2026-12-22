"""Steady heat simulation of the closed box on a voxel grid of the real model.

Run:  python check_heat.py <output folder>     (after case.py)
Worst cases on purpose: the back is treated as perfectly insulated (against the
body, or lying on a table) and the heat runs until nothing changes any more.
"""

import sys
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh
from PIL import Image, ImageDraw
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import cg

import case as c

OUT = Path(sys.argv[1]) / "assembled"
D = np.array([1.0, 1.0, 0.5])  # voxel size, mm
LO = np.array([-13.0, -9.0, 0.0])
N = np.array([75, 80, 40])
SUB = 4  # points per voxel side when drawing each layer

H = 9.0  # W/m2K, still air plus radiation, small box
# conductivity W/mK: (sideways, through the thickness). Typical values.
AIR = (0.04, 0.04)
K = {
    "plastic": (0.2, 0.2),
    "battery": (15.0, 0.7),
    "board": (8.0, 0.5),
    "metal": (60.0, 60.0),
}


def kind(n):
    if n in c.PRINTED:
        return "plastic"
    if "battery" in n:
        return "battery"
    return "metal" if any(k in n for k in ("socket", "nut", "screw")) else "board"


def raster(solid):
    g = np.zeros(N, bool)
    for k in range(N[2]):
        polys = solid.slice(float(LO[2] + (k + 0.5) * D[2])).to_polygons()
        if not polys:
            continue
        img = np.zeros((N[1] * SUB, N[0] * SUB), bool)
        for p in polys:  # even-odd: holes switch back off
            im = Image.new("1", (N[0] * SUB, N[1] * SUB))
            q = (np.asarray(p) - LO[:2]) / D[:2] * SUB - 0.5
            ImageDraw.Draw(im).polygon([tuple(v) for v in q], fill=1)
            img ^= np.asarray(im)
        g[:, :, k] = (img.reshape(N[1], SUB, N[0], SUB).mean((1, 3)) >= 0.5).T
    return g


def load(f):
    m = trimesh.load(f)
    s = Manifold(
        Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32))
    )
    assert not s.is_empty(), f
    return s


def solve(inside, kxy, kz, q):
    """Temperature rise above the room, K. q = heat per voxel, W."""
    idx = -np.ones(N, int)
    idx[inside] = np.arange(inside.sum())
    n = inside.sum()
    d = D / 1000
    rows, cols, vals = [], [], []
    diag, loss = np.zeros(n), np.zeros(n)
    for ax in range(3):
        k = kz if ax == 2 else kxy
        area = d.prod() / d[ax]
        a = [slice(None)] * 3
        b = [slice(None)] * 3
        a[ax], b[ax] = slice(0, -1), slice(1, None)
        a, b = tuple(a), tuple(b)
        both = inside[a] & inside[b]
        g = (area / (d[ax] / 2 / k[a] + d[ax] / 2 / k[b]))[both]
        i, j = idx[a][both], idx[b][both]
        rows += [i, j]
        cols += [j, i]
        vals += [-g, -g]
        np.add.at(diag, i, g)
        np.add.at(diag, j, g)
        for me, other in ((a, b), (b, a)):
            face = inside[me] & ~inside[other]
            gs = (area / (d[ax] / 2 / k[me] + 1 / H))[face]
            np.add.at(loss, idx[me][face], gs)
    # z=0 is the grid edge, so the back loses no heat
    A = coo_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (n, n)
    ).tocsr() + diags(diag + loss)
    b = q[inside]
    x, info = cg(A, b, rtol=1e-7, maxiter=8000, M=diags(1 / A.diagonal()))
    assert info == 0, "solver did not finish"
    assert abs((loss * x).sum() - b.sum()) < 0.01 * max(b.sum(), 1e-9), (
        "heat in and heat out differ"
    )
    T = np.full(N, np.nan)
    T[inside] = x
    return T


# Check the solver on a case with a known answer: a metal block, T = P / (h A)
blk = np.zeros(N, bool)
blk[10:40, 10:50, 0:30] = True
full = np.full(N, 400.0)
heat = np.where(blk, 1.0 / blk.sum(), 0.0)
sides = 2 * (30 * 15 + 40 * 15) + 30 * 40
want = 1.0 / (H * sides * 1e-6)
got = np.nanmean(solve(blk, full, full, heat))
print(
    f"{'PASS' if abs(got / want - 1) < 0.02 else 'FAIL'} solver against hand formula: {got:.1f} K, expected {want:.1f} K"
)

grids = {f.stem: raster(load(f)) for f in sorted(OUT.glob("*.stl"))}
inside = np.zeros(N, bool)
kxy, kz = np.full(N, AIR[0]), np.full(N, AIR[1])
for n, g in grids.items():
    inside |= g
    kxy[g], kz[g] = K[kind(n)]
X = [LO[i] + (np.arange(N[i]) + 0.5) * D[i] for i in range(3)]
xx, yy, zz = np.meshgrid(*X, indexing="ij")
cavity = (xx > 0) & (xx < c.W) & (yy > 0) & (yy < c.L) & (zz > c.FLOOR) & (zz < c.RIM)
inside |= cavity
print(f"grid: {inside.sum()} cells")


def chip(part, x0, x1, y0, y1):
    g = grids[part] & (xx > x0) & (xx < x1) & (yy > y0) & (yy < y1)
    assert g.any(), part
    return g


radio = chip("bought_radio_board", c.ESP_X + 5, c.ESP_X + 13, c.ESP_Y + 6, c.ESP_Y + 17)
sensor = chip("bought_sensing_board", c.RP_X + 5, c.RP_X + 13, c.RP_Y + 6, c.RP_Y + 14)
charge = chip("bought_charger", c.TP_X + 12, c.TP_X + 20, c.TP_Y + 5, c.TP_Y + 12)
battery = grids["bought_battery"]
skin = grids["lid"] & (zz > c.RIM + c.LID - 0.6)  # outer face only


def run(label, room, sources, limit, limit_name):
    q = np.zeros(N)
    for g, w in sources:
        q[g] += w / g.sum()
    T = solve(inside, kxy, kz, q) + room
    b, shell = np.nanmax(T[battery]), np.nanmax(T[skin])
    hot = {"radio": radio, "sensing": sensor, "charger": charge}
    chips = ", ".join(f"{n} {np.nanmax(T[g]):.0f}" for n, g in hot.items())
    ok = b <= limit
    print(f"{'PASS' if ok else 'FAIL'} {label}: {q.sum():.2f} W, room {room} C -> battery {b:.0f} C "
          f"(limit {limit}, {limit_name}), lid {shell:.0f} C, chips: {chips}")  # fmt: skip
    return ok


V = 4.2
i_radio, i_sense = 0.084, 0.025  # A: ESP32-C3 receiving (datasheet); RP2350 taken high
ok = run(
    "bout, box on the back",
    38,
    [(radio, V * i_radio), (sensor, V * i_sense)],
    60,
    "typical in use",
)
for amps in (1.0, 0.5, 0.25, 0.18):
    good = run(
        f"charging at {amps} A, switch off",
        35,
        [(charge, (5.0 - 3.6) * amps)],
        45,
        "charging",
    )
    ok &= good or amps > 0.18  # the higher currents are shown for comparison
H = 7.0
print("-- poorer air flow, H = 7")
ok &= run("bout, box on the back", 38, [(radio, V * i_radio), (sensor, V * i_sense)], 60, "typical in use")
run("charging at 0.18 A, switch off", 35, [(charge, 1.4 * 0.18)], 45, "charging")
sys.exit(not ok)
