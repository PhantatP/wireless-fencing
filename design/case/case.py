"""Fencer back box: parametric case and stand-ins for the parts inside.

Run:  python case.py <output folder>
Units mm. x = across the back, y = up the back, z = away from the body.
x=0, y=0 is the inside corner next to the body cord sockets; z=0 is the face
against the fencer.

Each part size is marked D (from a drawing or listing) or M (typical value:
measure the real part and correct it here before the final print).
"""

import sys
from pathlib import Path

from build123d import *

# ---- parts bought -------------------------------------------------------
PIN_X = (7, 22, 42)  # D: FIE plug, outer pins 15 and 20 mm from the middle pin
SOCKET_D = 8.0  # D: RS PRO 0205394, M8x1 thread with a flat
SOCKET_FLANGE = (11.0, 4.0)  # D
SOCKET_LEN = 29.5  # D: whole length including flange and solder tab
NUT_AF, NUT_T = 10.0, 3.0  # M
BATT = (40.0, 30.0, 6.0)  # D: 603040 cell (one listing is 43 x 30.5)
RP = (18.0, 23.5, 1.0)  # D outline, M thickness
RP_LED_FROM_USB = 15.2  # D: scaled from the Waveshare drawing
ESP = (18.0, 22.5, 1.0)  # D outline, M thickness
TP = (28.0, 17.0, 1.2)  # D outline, M thickness
USB = (8.94, 3.2, 7.3)  # M: width, height, depth of a USB-C socket
TACT = (6.0, 3.5, 4.3)  # M: 6x6 button, body height, total height
SLIDE = (8.6, 3.5, 3.7, 3.0)  # M: SS12D00G3 x, y, z, lever length

# ---- case ---------------------------------------------------------------
W, L = 49.0, 67.0  # inside
WALL, SOCKET_WALL, FLOOR = 2.0, 3.0, 2.0
RIM = 16.6  # top of the base
LID = 3.0
TRAY_Z, TRAY_T = 9.0, 1.2  # tray between battery and boards
DECK = TRAY_Z + TRAY_T
SOCKET_Z = 8.5
BOSSES = ((3.3, 63.7), (W - 3.3, 63.7), (32.0, 3.3))
BOSS_R, BOSS_TOP = 3.3, 15.0
EAR_Y, EAR_OUT, EAR_T = (15.0, 54.0), 9.0, 6.0
STRAP_SLOT = (4.0, 27.0)  # for 25 mm elastic

RP_X, RP_Y, RP_Z = 29.7, 24.5, DECK + 1.2  # chip is under the board
ESP_X, ESP_Y, ESP_Z = 8.5, 43.9, DECK + 0.8
TP_X, TP_Y, TP_Z = 0.3, 24.6, DECK
USB_Y, USB_Z = TP_Y + TP[1] / 2, TP_Z + TP[2] + USB[1] / 2
BTN = (38.0, 55.0)
LED = (RP_X + RP[0] / 2, RP_Y + RP[1] - RP_LED_FROM_USB)
SW_X, SW_FACE = 35.0, L - 0.8
SW_Z = DECK + SLIDE[2] / 2


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(
        x1 - x0, y1 - y0, z1 - z0
    )


def cyl(x, y, z0, z1, r):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(r, z1 - z0)


def cyl_y(x, z, y0, y1, r):
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, y1 - y0)


def outline(z0, z1):
    b = box(-WALL, W + WALL, -SOCKET_WALL, L + WALL, z0, z1)
    return fillet(b.edges().filter_by(Axis.Z), 4)


def usb_openings():
    """Socket slot and the recess for the plug body, in the left wall."""
    slot = box(-WALL - 1, 0.01, USB_Y - 4.9, USB_Y + 4.9, USB_Z - 2.0, USB_Z + 1.9)
    recess = box(-WALL - 1, -0.9, USB_Y - 6.6, USB_Y + 6.6, USB_Z - 3.4, USB_Z + 3.4)
    return slot + recess


def switch_openings():
    slot = box(SW_X - 2.8, SW_X + 2.8, L - 0.01, L + WALL + 1, SW_Z - 1.4, SW_Z + 1.4)
    recess = box(SW_X - 7, SW_X + 7, L + WALL - 1, L + WALL + 1, SW_Z - 3.4, RIM)
    return slot + recess


def make_base():
    b = outline(0, RIM)
    b = chamfer(b.faces().sort_by(Axis.Z)[0].edges(), 0.8)
    b -= box(0, W, 0, L, FLOOR, RIM + 1)

    for side in (-1, 1):
        root = -WALL + 1 if side < 0 else W + WALL - 1
        out = -WALL - EAR_OUT if side < 0 else W + WALL + EAR_OUT
        ear = box(min(root, out), max(root, out), *EAR_Y, 0, EAR_T)
        far = ear.edges().filter_by(Axis.Z).group_by(Axis.X)[0 if side < 0 else -1]
        ear = fillet(far, 3)
        x = (-WALL if side < 0 else W + WALL) + side * (1.5 + STRAP_SLOT[0] / 2)
        slot = Pos(x, sum(EAR_Y) / 2, 0) * Box(STRAP_SLOT[0], STRAP_SLOT[1], 20)
        b += ear - fillet(slot.edges().filter_by(Axis.Z), 1.5)

    # Walls that hold the tray and keep the battery away from the solder tabs
    b += box(0, W, 23.4, 24.3, FLOOR, TRAY_Z)
    b += box(0, W, 55.5, 56.5, FLOOR, TRAY_Z)
    b -= box(8, 14, 55, 57, 6, 10)  # wire gap
    for x in (12, 36):
        b += box(x, x + 5, L - 1.2, L, FLOOR, TRAY_Z)

    for x, y in BOSSES:
        b += cyl(x, y, FLOOR, BOSS_TOP, BOSS_R)
        # block that ties the post into the wall behind it
        if y < 9:
            b += box(x - BOSS_R, x + BOSS_R, -0.5, y, FLOOR, BOSS_TOP)
        else:
            b += box(x if x > 9 else -0.5, W + 0.5 if x > 9 else x, y, L + 0.5, FLOOR, BOSS_TOP)
        b -= cyl(x, y, BOSS_TOP - 10, BOSS_TOP + 1, 1.35)

    for x in PIN_X:  # D-shaped holes, flat side up: prints without support
        hole = cyl_y(x, SOCKET_Z, -SOCKET_WALL - 1, 0.01, SOCKET_D / 2 + 0.12)
        b -= hole - box(x - 5, x + 5, -10, 1, SOCKET_Z + 3.15, SOCKET_Z + 6)

    # Side openings run up to the rim so the loaded tray drops straight in
    u, s = usb_openings(), switch_openings()
    b -= u + box(-WALL - 1, 0.01, USB_Y - 4.9, USB_Y + 4.9, USB_Z, RIM + 1)
    b -= s + box(SW_X - 2.8, SW_X + 2.8, L - 0.01, L + WALL + 1, SW_Z, RIM + 1)
    return b


def make_tray():
    t = box(0.3, W - 0.3, 23.5, L - 0.3, TRAY_Z, DECK)
    for x, y in BOSSES[:2]:
        t -= cyl(x, y, 0, 30, BOSS_R + 0.4)
        t -= box(x - 3.7 if x < 9 else x, x if x < 9 else x + 3.7, y, L, 0, 30)
    t -= box(0, 3, 45, 51, 0, 30)  # battery wires, either side
    t -= box(W - 3, W, 50, 54, 0, 30)

    top = 11.9
    ribs = [
        (0.3, 28.5, 23.5, 24.4),  # charger
        (3, 23, 41.8, 43.7),  # charger / radio board
        (28.5, 29.5, 23.5, 48.2),  # charger / sensing board
        (47.9, 48.7, 23.5, 48.2),
        (29.5, 47.9, 23.5, 24.3),
        (30.5, 32.5, 48.2, 49.1),
        (45, 48.7, 48.0, 49.1),
        (7.4, 8.3, 45, 62),  # radio board
        (26.7, 27.6, 45, 62),
        (35, 41, 51.0, 51.85),  # pairing button
        (35, 41, 58.15, 59.0),
        (34, 34.85, 54, 56),
        (41.15, 42, 54, 56),
        (29.6, 30.5, 61.6, 66.2),  # power switch
        (39.5, 40.4, 61.6, 66.2),
        (29.6, 31.6, 61.6, 62.5),
        (38.4, 40.4, 61.6, 62.5),
    ]
    for r in ribs:
        t += box(*r, DECK, top)
    for bx, by, bz, (bw, bl, _) in ((RP_X, RP_Y, RP_Z, RP), (ESP_X, ESP_Y, ESP_Z, ESP)):
        for x in (bx, bx + bw - 2.2):
            for y in (by, by + bl - 2.2):
                t += box(x, x + 2.2, y, y + 2.2, DECK, bz)
    return t


def make_lid():
    top = RIM + LID
    d = outline(RIM, top)
    d = chamfer(d.faces().sort_by(Axis.Z)[-1].edges(), 1.4)

    lip = [
        (0.2, 1.4, 8, 22),
        (0.2, 1.4, 45, 58),
        (W - 1.4, W - 0.2, 8, 22),
        (W - 1.4, W - 0.2, 28, 58),
        (8, 27, L - 1.4, L - 0.2),
    ]
    for r in lip:
        d += box(*r, RIM - 1.4, RIM)
    # Ribs across the short span, where nothing tall sits below
    d += box(0.2, W - 0.2, 20.2, 22.2, 13.0, RIM)
    d += box(8, W - 8, 61.0, 62.6, 14.2, RIM)
    # Tongues close the side openings; pads stop the boards lifting
    d += box(-WALL, 0, USB_Y - 4.7, USB_Y + 4.7, USB_Z + 1.9, RIM)
    d += box(SW_X - 2.6, SW_X + 2.6, L, L + WALL, SW_Z + 1.4, RIM)
    d += box(1.5, 6.5, USB_Y - 3, USB_Y + 3, USB_Z + 1.9, RIM)
    d += box(
        ESP_X + 6, ESP_X + 12, ESP_Y + 0.5, ESP_Y + 5, ESP_Z + 1 + USB[1] + 0.3, RIM
    )
    d += box(SW_X - 4, SW_X + 4, 63, 65.6, SW_Z + SLIDE[2] / 2 + 0.2, RIM)
    for x, y in BOSSES:
        d += cyl(x, y, BOSS_TOP, RIM, BOSS_R) & box(0.2, W - 0.2, 0.2, L - 0.2, 0, 20)
        d -= cyl(x, y, 0, top + 1, 1.7)
        d -= Pos(x, y, top - 0.9) * Cone(1.7, 3.2, 1.8 + 0.02)

    x, y = BTN
    d -= cyl(x, y, 0, 30, 4.25)
    d -= Pos(x, y, top - 0.4) * Cone(6.2, 7.0, 0.8 + 0.001)  # finger dish
    d -= cyl(*LED, 0, 30, 2.1)
    d -= usb_openings() + switch_openings()
    word = Pos(x - 14.5, y, top - 0.4) * extrude(
        Text("PAIR", 5.5, font="Arial", font_style=FontStyle.BOLD), 1
    )
    return d - word


def make_button():
    x, y = BTN
    stem = DECK + TACT[2]
    c = cyl(x, y, stem - 0.4, RIM - 0.3, 5.25) + cyl(
        x, y, RIM - 0.3, RIM + LID - 0.6, 4.0
    )
    c = chamfer(c.faces().sort_by(Axis.Z)[-1].edges(), 0.4)
    return c - cyl(x, y, 0, stem, 2.0)


def make_window():
    x, y = LED
    return cyl(x, y, 14.8, RIM, 3.0) + cyl(x, y, RIM, RIM + LID - 0.1, 2.0)


# ---- stand-ins for bought parts -----------------------------------------
def usb_c(x, y, z, face):
    """USB-C socket, z = board surface, (x, y) = middle of its open end."""
    w, h, d = USB
    if face == "left":
        return box(x, x + d, y - w / 2, y + w / 2, z, z + h)
    s = 1 if face == "up" else -1
    return box(x - w / 2, x + w / 2, min(y, y - s * d), max(y, y - s * d), z, z + h)


def make_parts():
    p = {}
    for name, x in zip("ABC", PIN_X):
        f_d, f_t = SOCKET_FLANGE
        y0 = -SOCKET_WALL
        body = cyl_y(x, SOCKET_Z, y0, y0 + 18, SOCKET_D / 2)
        body -= box(x - 5, x + 5, y0, y0 + 18, SOCKET_Z + 3, SOCKET_Z + 6)
        s = cyl_y(x, SOCKET_Z, y0 - f_t, y0, f_d / 2) + body
        s += box(
            x - 3, x + 3, y0 + 18, y0 - f_t + SOCKET_LEN, SOCKET_Z - 0.4, SOCKET_Z + 0.4
        )
        s -= cyl_y(x, SOCKET_Z, y0 - f_t - 1, y0 + 17, 2.0)
        p[f"socket_{name}"] = s
        # nut as its corner circle: fits at any rotation
        ring = cyl_y(x, SOCKET_Z, 0, NUT_T, NUT_AF / 2 / 0.866)
        p[f"nut_{name}"] = ring - cyl_y(x, SOCKET_Z, -1, NUT_T + 1, SOCKET_D / 2)
    bx = (W - BATT[0]) / 2
    p["battery"] = box(bx, bx + BATT[0], 24.7, 24.7 + BATT[1], FLOOR, FLOOR + BATT[2])

    x, y, z = RP_X, RP_Y, RP_Z
    cx = x + RP[0] / 2
    r = box(x, x + RP[0], y, y + RP[1], z, z + RP[2])
    r += box(cx - 3.5, cx + 3.5, y + 6, y + 14, z - 1.0, z)  # chip underneath
    r += usb_c(cx, y + RP[1] + 0.9, z + RP[2], "up")
    for dx in (-4.6, 4.6):
        r += box(
            cx + dx - 1.7,
            cx + dx + 1.7,
            LED[1] - 2.8,
            LED[1] + 2.8,
            z + RP[2],
            z + RP[2] + 1.9,
        )
    p["sensing_board"] = r
    p["led"] = box(
        LED[0] - 1, LED[0] + 1, LED[1] - 1, LED[1] + 1, z + RP[2], z + RP[2] + 1
    )

    x, y, z = ESP_X, ESP_Y, ESP_Z
    e = box(x, x + ESP[0], y, y + ESP[1], z, z + ESP[2])
    e += box(x + 5, x + 13, y + 6, y + 17, z + ESP[2], z + ESP[2] + 1.9)
    e += usb_c(x + ESP[0] / 2, y - 1.0, z + ESP[2], "down")
    p["radio_board"] = e
    p["antenna"] = box(
        x + 5, x + 13, y + ESP[1] - 4, y + ESP[1] - 1, z + ESP[2], z + ESP[2] + 1.2
    )

    x, y, z = TP_X, TP_Y, TP_Z
    t = box(x, x + TP[0], y, y + TP[1], z, z + TP[2])
    t += usb_c(-0.8, USB_Y, z + TP[2], "left")
    t += box(x + 10, x + 25, y + 3, y + 14, z + TP[2], z + TP[2] + 1.8)
    p["charger"] = t

    x, y = BTN
    p["tact"] = box(x - 3, x + 3, y - 3, y + 3, DECK, DECK + TACT[1]) + cyl(
        x, y, DECK, DECK + TACT[2], 1.75
    )
    sx, sy, sz, lever = SLIDE
    s = box(SW_X - sx / 2, SW_X + sx / 2, SW_FACE - sy, SW_FACE, DECK, DECK + sz)
    s += box(
        SW_X - 1.75, SW_X - 0.25, SW_FACE, SW_FACE + lever, SW_Z - 0.75, SW_Z + 0.75
    )
    for dx in (-2.54, 0, 2.54):
        s += box(
            SW_X + dx - 0.25,
            SW_X + dx + 0.25,
            SW_FACE - sy - 3.2,
            SW_FACE - sy,
            SW_Z - 0.3,
            SW_Z + 0.3,
        )
    p["power_switch"] = s

    # small board with the six blade-signal parts, between sockets B and C
    p["front_end"] = box(27, 37, 8.5, 21.5, FLOOR, FLOOR + 6)
    for i, (x, y) in enumerate(BOSSES):
        top = RIM + LID
        p[f"screw_{i}"] = cyl(x, y, top - 12, top - 1.7, 1.35) + Pos(
            x, y, top - 0.85
        ) * Cone(1.5, 2.9, 1.7)
    return p


PRINTED = {
    "base": make_base,
    "tray": make_tray,
    "lid": make_lid,
    "button": make_button,
    "window": make_window,
}


def build():
    return {k: f() for k, f in PRINTED.items()}, make_parts()


def main(out):
    (out / "assembled").mkdir(parents=True, exist_ok=True)
    printed, parts = build()
    for name, s in printed.items():
        bb = s.bounding_box()
        print(
            f"{name:7s} solids={len(s.solids())} valid={s.is_valid} volume={s.volume / 1000:.2f} cm3 "
            f"size={bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f}"
        )
        # print orientation: lid outer face down, the rest as assembled
        q = Rot(180, 0, 0) * s if name == "lid" else s
        c = q.bounding_box()
        q = Pos(-c.center().X, -c.center().Y, -c.min.Z) * q
        export_stl(q, str(out / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.2)
        s.label = name
        export_stl(s, str(out / "assembled" / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.2)
        export_step(s, str(out / "assembled" / f"{name}.step"))
    for name, s in parts.items():
        s.label = "bought_" + name
        export_stl(s, str(out / "assembled" / f"bought_{name}.stl"), tolerance=0.02, angular_tolerance=0.2)
    export_step(
        Compound(label="fencer_box", children=[*printed.values(), *parts.values()]),
        str(out / "fencer_box_assembly.step"),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
