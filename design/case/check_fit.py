"""Fit and assembly checks on the meshes written by case.py.

Run:  python check_fit.py <output folder>      (exit code 1 if anything fails)
"""

import sys
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh

import case as c

OUT = Path(sys.argv[1]) / "assembled"
TOL = 0.05  # mm3: below this, two parts only touch
failed = []


def man(m):
    s = Manifold(Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
    if s.is_empty():  # a broken mesh becomes empty and would pass every overlap test
        sys.exit(f"mesh cannot be used: {s.status()}")
    return s


def block(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def rod_y(x, z, y0, y1, r):
    return Manifold.cylinder(y1 - y0, r, r, 48).rotate((-90, 0, 0)).translate((x, y0, z))


def hit(a, b):
    return (a ^ b).volume()


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{info}]" if info else ""))
    if not ok:
        failed.append(name)


parts = {}
for f in sorted(OUT.glob("*.stl")):
    m = trimesh.load(f)
    check(f"watertight: {f.stem}", m.is_watertight and m.volume > 0)
    parts[f.stem] = man(m)
printed = ("base", "tray", "lid", "button", "window")

print("\n-- 1. Nothing overlaps when assembled")
names = list(parts)
bad = []
for i, a in enumerate(names):
    for b in names[i + 1 :]:
        v = hit(parts[a], parts[b])
        if v <= TOL:
            continue
        screw_thread = a.startswith("bought_screw") and b in printed or b.startswith("bought_screw") and a in printed
        if screw_thread and {a, b} & {"base"}:
            continue  # the screw cuts its thread in the base
        bad.append(f"{a}/{b} {v:.2f} mm3")
check("no overlaps", not bad, "; ".join(bad) or f"{len(names)} parts, every pair")

# Nothing but the strap ears, sockets and switch lever may poke out of the rounded outline
r = 4.0
x0, x1, y0, y1 = -c.WALL + r, c.W + c.WALL - r, -c.SOCKET_WALL + r, c.L + c.WALL - r
posts = [Manifold.cylinder(40, r, r, 256).translate((x, y, -5)) for x in (x0, x1) for y in (y0, y1)]
hull = Manifold.batch_hull(posts)
ears = block(-30, 80, c.EAR_Y[0], c.EAR_Y[1], -1, c.EAR_T + 0.01)
poke = (parts["base"] - hull - ears).volume() + (parts["lid"] - hull).volume()
check("no slivers outside the rounded outline", poke < 0.5, f"{poke:.2f} mm3")

print("\n-- 2. It can be put together: each part lowered in 0.25 mm steps")
tray_set = ["tray", "bought_sensing_board", "bought_led", "bought_radio_board", "bought_antenna", "bought_charger", "bought_tact", "bought_power_switch"]
fixed = ["base"] + [n for n in names if "socket" in n or "nut" in n]
lid_set = ["lid", "window"]


def sweep(moving, still, height):
    worst = (0, 0)
    for dz in np.arange(0, height, 0.25):
        for m in moving:
            up = parts[m].translate((0, 0, float(dz)))
            for s in still:
                worst = max(worst, (hit(up, parts[s]), float(dz)))
    return worst


for label, mv, st, h in (
    ("battery into base", ["bought_battery"], fixed, 16),
    ("loaded tray into base", tray_set, fixed + ["bought_battery"], 12),
    ("button cap onto switch", ["button"], ["bought_tact", "tray"], 6),
    ("lid onto base", lid_set, fixed + tray_set + ["button"], 8),
):
    v, dz = sweep(mv, st, h)
    check(label, v <= TOL, f"worst overlap {v:.2f} mm3 at {dz:.2f} mm above final")

print("\n-- 3. Cables plug in")
everything = Manifold()
for n in names:
    if not n.startswith("bought_socket"):
        everything += parts[n]
face = -c.SOCKET_WALL - c.SOCKET_FLANGE[1]
pins = Manifold()
for x in c.PIN_X:
    pins += rod_y(x, c.SOCKET_Z, face, face + 18, 1.95)
sockets = parts["bought_socket_A"] + parts["bought_socket_B"] + parts["bought_socket_C"]
check("body cord pins enter all three sockets", hit(pins, sockets + everything) <= TOL)
flipped = Manifold()
for x in c.PIN_X:
    flipped += rod_y(c.PIN_X[0] + c.PIN_X[2] - x, c.SOCKET_Z, face, face + 18, 1.95)
check("cord plugged in backwards is blocked", hit(flipped, sockets) > 5)
# USB-C plug: 12.35 x 6.5 mm is the largest plug body the USB-C standard allows
xf = float(parts["bought_charger"].bounding_box()[0])
plug_body = block(-30, xf - 0.15, c.USB_Y - 6.175, c.USB_Y + 6.175, c.USB_Z - 3.25, c.USB_Z + 3.25)
check("largest USB-C plug reaches the charger", hit(plug_body, everything) <= TOL, f"socket face at x={xf:.2f}")
strap = block(-c.WALL - 1.5 - 3.5, -c.WALL - 1.5 - 0.5, sum(c.EAR_Y) / 2 - 12.5, sum(c.EAR_Y) / 2 + 12.5, -5, 9)
check("25 mm strap passes the ear", hit(strap, everything) <= TOL)
check("charging cable clears a 3 mm strap on the ear", c.USB_Z - 3.25 - c.EAR_T >= 3, f"{c.USB_Z - 3.25 - c.EAR_T:.1f} mm")

print("\n-- 4. Pairing button")
others = parts["lid"] + parts["tray"]
check("travels 0.5 mm down freely (needs 0.25)", hit(parts["button"].translate((0, 0, -0.5)), others) <= TOL)
check("cannot fall out of the lid", hit(parts["button"].translate((0, 0, 1.0)), parts["lid"]) > 5)
b_top = parts["button"].bounding_box()[5]
check("sits below the lid face", c.RIM + c.LID - b_top >= 0.5, f"{c.RIM + c.LID - b_top:.2f} mm")
flat = block(c.BTN[0] - 20, c.BTN[0] + 11, c.BTN[1] - 15, c.BTN[1] + 15, c.RIM + c.LID, 40)
check("a flat object pressed on the lid does not press it", hit(flat, parts["button"]) <= TOL)
lever_tip = parts["bought_power_switch"].bounding_box()[4]
check("power lever does not stick out", lever_tip <= c.L + c.WALL + 0.3, f"{lever_tip - c.L - c.WALL:+.2f} mm")
lever_other = block(c.SW_X + 0.25, c.SW_X + 1.75, c.SW_FACE, lever_tip, c.SW_Z - 0.75, c.SW_Z + 0.75)
check("power lever has room for both positions", hit(lever_other, others + parts["base"]) <= TOL)

print("\n-- 5. Battery and antenna")
bat = parts["bought_battery"].bounding_box()
above = block(bat[0], bat[3], bat[1], bat[4], c.TRAY_Z, c.DECK)
cover = hit(above, parts["tray"]) / above.volume()
check("tray covers the battery (no solder can reach it)", cover > 0.95, f"{cover:.1%}")
swollen = block(bat[0], bat[3], bat[1], bat[4], bat[2], bat[5] + 0.9)
check("battery can swell 0.9 mm (15%)", hit(swollen, everything - parts["bought_battery"]) <= TOL)
big = block((c.W - 43) / 2, (c.W + 43) / 2, 24.6, 55.1, c.FLOOR, c.FLOOR + 6)
check("longest 603040 on sale (43 x 30.5) fits", hit(big, everything - parts["bought_battery"]) <= TOL)
ant = parts["bought_antenna"].bounding_box()
metal = Manifold()
for n in names:
    if n.startswith("bought_") and n not in ("bought_antenna", "bought_radio_board"):
        metal += parts[n]
gap = parts["bought_antenna"].min_gap(metal, 30.0)
check("antenna at least 5 mm from other metal", gap >= 5, f"{gap:.1f} mm")

print("\n" + (f"{len(failed)} FAILED: {failed}" if failed else "ALL FIT CHECKS PASSED"))
sys.exit(bool(failed))
