"""Wire routes inside the fencer box, checked against the case and all parts.

Run:  python wiring.py <output folder>     (after case.py; writes <output>/wires/*.stl)
The routes show that there is room. Real wires bend, so follow the order and
sides, not the exact curves.
"""

import sys
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh

import case as c

OUT = Path(sys.argv[1])
P, S = 0.6, 0.4  # wire radius: 28 AWG silicone for power, 30 AWG for signals

tp, esp, rp = c.TP_Z + c.TP[2], c.ESP_Z + 1.0, c.RP_Z + 1.0  # top of each board
pin = 2.54


def esp_left(i):  # from the USB end: 5V G 3.3 4 3 2 1 0
    return c.ESP_X + 1.4, c.ESP_Y + 1.6 + pin * i


def esp_right(i):  # from the USB end: 5 6 7 8 9 10 20 21
    return c.ESP_X + c.ESP[0] - 1.4, c.ESP_Y + 1.6 + pin * i


def rp_left(i):  # from the USB end: 5V GND 3V3 29 28 27 26 15 14
    return c.RP_X + 1.38, c.RP_Y + c.RP[1] - 1.59 - pin * i


def rp_right(i):  # from the USB end: 0 1 2 ... 8
    return c.RP_X + c.RP[0] - 1.38, c.RP_Y + c.RP[1] - 1.59 - pin * i


tx = c.TP_X + c.TP[0] - 1.0  # charger output pads, read the labels on the real board
OUT_P, B_P, B_M, OUT_M = (tx, 40.2), (tx, 36.0), (tx, 30.2), (tx, 26.2)
sw = c.SW_Z + 0.3 + P
leg = c.BTN[0] - 3.7
fe = 8.0  # top of the small front-end board
gap = 22.85  # drop between the lid rib and the tray

WIRES = {
    # name: (colour, radius, points)
    "battery_plus": (
        "#e02020",
        P,
        [(2, 49.5, 5), (2, 49.5, 13), (4.2, 47, 13.6), (5.4, 40.8, 13.9), (25, 40.8, 13.9), (*B_P, tp + P)],
    ),
    "battery_minus": (
        "#202020",
        P,
        [(2, 46.5, 5), (2, 46.5, 13), (3.2, 41, 13.6), (4.6, 39.2, 13.9), (23.4, 39.2, 13.9), (24.4, 31.2, 13.9), (26.4, 30.4, 13.9), (*B_M, tp + P)],
    ),
    "charger_to_switch": (
        "#e02020",
        P,
        [(*OUT_P, tp + P), (27.9, 43.6, 12.8), (28.3, 49.2, 12.6), (28.5, 51, 10.9), (28.6, 58, 10.9), (30.8, 60.0, 12.2), (c.SW_X - pin, 60.3, sw)],
    ),
    "switch_to_sensing_5V": (
        "#ff7a1a",
        P,
        [(c.SW_X, 60.3, sw), (34.2, 59.4, 12.4), (32.4, 57, 10.9), (30.7, 51.4, 10.9), (30.7, 49.2, 13.1), (*rp_left(0), rp + P)],
    ),
    "sensing_to_radio_5V": (
        "#ff7a1a",
        P,
        [
            (*rp_left(0), rp + P),
            (29.8, 46.0, 14.5),
            (27, 44.8, 14.5),
            (24.6, 42.1, 12.8),
            (11.2, 42.1, 12.8),
            (*esp_left(0), esp + P),
        ],
    ),
    "ground_sensing": (
        "#202020",
        P,
        [(*OUT_M, tp + P), (29.0, 28, 12.6), (29.0, 41.2, 13.1), (*rp_left(1), rp + P)],
    ),
    "ground_radio": (
        "#202020",
        P,
        [(*OUT_M, tp + P), (24, 25.8, 12.1), (8.6, 25.8, 12.1), (8.6, 38, 12.1), (6.5, 41.4, 12.6), (6.4, 47, 12.8), (*esp_left(1), esp + P)],
    ),
    "lame_A": (
        "#1f8f4d",
        P,
        [(7, 20, 9.6), (11.2, 20, 9.4), (12.6, 19.5, 5.5), (25, 18, 5.5), (27.6, 16, 6)],
    ),
    "blade_B": ("#8a3fd1", P, [(22, 20, 9.6), (26, 19, 9.6), (28.6, 18, fe + P)]),
    "blade_C": ("#8a3fd1", P, [(42, 20, 9.6), (38, 19, 9.6), (35.4, 18, fe + P)]),
    "drive_GP14": (
        "#3aa0ff",
        S,
        [
            (33.2, 17, fe + S),
            (33.0, gap, 9.5),
            (33.0, gap, 12.9),
            (*rp_left(8), rp + S),
        ],
    ),
    "sense_GP26": (
        "#3aa0ff",
        S,
        [
            (31.8, 17, fe + S),
            (31.7, gap, 9.5),
            (31.7, gap, 13.4),
            (31.8, 27, 14.0),
            (*rp_left(6), rp + S),
        ],
    ),
    "bias_3V3": (
        "#e58ac0",
        S,
        [
            (30.4, 17, fe + S),
            (30.3, gap, 9.5),
            (30.3, gap, 12.7),
            (30.2, 38, 13.2),
            (*rp_left(2), rp + S),
        ],
    ),
    "front_end_ground": (
        "#202020",
        S,
        [(29.0, 15, fe + S), (29.0, gap, 9.5), (29.0, gap, 13.4), (29.2, 30, 14.3), (29.4, 42.6, 14.6), (*rp_left(1), rp + S)],
    ),
    "data_RP_to_ESP": (
        "#e8c21a",
        S,
        [
            (*rp_right(0), rp + S),
            (46.0, 49.6, 12.7),
            (33.5, 49.6, 12.7),
            (31, 49.8, 14.2),
            (27.2, 50.4, 13.6),
            (*esp_right(2), esp + S),
        ],
    ),
    "data_ESP_to_RP": (
        "#e8c21a",
        S,
        [
            (*rp_right(1), rp + S),
            (47.6, 46, 13.4),
            (46.6, 49.6, 13.6),
            (33.5, 49.6, 13.6),
            (31, 48.9, 15.0),
            (27.2, 48.2, 13.6),
            (*esp_right(1), esp + S),
        ],
    ),
    "button_1": (
        "#b0b0b0",
        S,
        [
            (leg, 52.75, 11.0),
            (32.8, 53, 12.6),
            (29, 56, 12.6),
            (*esp_right(5), esp + S),
        ],
    ),
    "button_2": (
        "#b0b0b0",
        S,
        [
            (leg, 57.25, 11.0),
            (33.4, 58, 12.8),
            (29, 59.6, 13.2),
            (*esp_right(6), esp + S),
        ],
    ),
}


def tube(points, r):
    ball = Manifold.sphere(r, 16)
    pts = [np.asarray(p, float) for p in points]
    seg = [
        Manifold.batch_hull([ball.translate(tuple(a)), ball.translate(tuple(b))])
        for a, b in zip(pts, pts[1:])
    ]
    return Manifold.batch_boolean(seg, __import__("manifold3d").OpType.Add)


def load(f):
    m = trimesh.load(f)
    s = Manifold(
        Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32))
    )
    assert not s.is_empty(), f
    return s


if __name__ == "__main__":
    parts = {f.stem: load(f) for f in (OUT / "assembled").glob("*.stl")}
    tubes = {n: tube(p, r) for n, (_, r, p) in WIRES.items()}
    (OUT / "wires").mkdir(exist_ok=True)
    problems = []

    def clash(a, b, ends):
        v = a ^ b
        for e in ends:  # solder joints: touching is wanted there
            v -= Manifold.sphere(1.5, 24).translate(tuple(map(float, e)))
        return v

    names = list(tubes)
    for i, n in enumerate(names):
        ends = [WIRES[n][2][0], WIRES[n][2][-1]]
        for q, s in parts.items():
            v = clash(tubes[n], s, ends)
            if v.volume() > 0.02:
                b = np.round(v.bounding_box(), 1)
                problems.append(
                    f"{n} hits {q}: {v.volume():.2f} mm3 at x {b[0]}..{b[3]} y {b[1]}..{b[4]} z {b[2]}..{b[5]}"
                )
        for k in names[i + 1 :]:
            v = clash(tubes[n], tubes[k], ends + [WIRES[k][2][0], WIRES[k][2][-1]])
            if v.volume() > 0.02:
                b = np.round(v.bounding_box(), 1)
                problems.append(
                    f"{n} crosses {k}: at x {b[0]}..{b[3]} y {b[1]}..{b[4]} z {b[2]}..{b[5]}"
                )
        m = tubes[n].to_mesh()
        trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts).export(
            OUT / "wires" / f"{n}.stl"
        )
        length = sum(
            np.linalg.norm(np.subtract(a, b))
            for a, b in zip(WIRES[n][2], WIRES[n][2][1:])
        )
        print(f"{n:22s} {length:5.0f} mm")
    print(
        "\n".join("FAIL " + p for p in problems)
        or f"PASS {len(names)} wires fit: no clash with parts, case or each other"
    )
    sys.exit(bool(problems))
