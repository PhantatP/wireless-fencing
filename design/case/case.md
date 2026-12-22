# Fencer back box: case and pairing

Status 2026-12-22: first model. Checked on the computer only; nothing printed, no
real part measured. Do not print the final version before the blade test in
[sensing.md](../sensing.md) passes.

Open `viewer.html` for a 3D view, or `fencer_box_assembly.step` in SolidWorks.

## The box

- 53 x 72 x 19.6 mm, 71 mm wide with the strap ears (sockets add 4 mm to the
  length). About 41 g of plastic and 14.5 g of battery, before boards and sockets.
- Both boxes are identical. Pairing decides left or right.
- Bottom: three 4 mm sockets for a normal body cord. The 15 and 20 mm spacing means
  the plug fits only one way.
- Sides: ears for a 25 mm elastic strap. USB-C charging slot on one side, above
  the strap ear.
- Front: pairing button and side light. Top: power switch, inside a recess.
- Inside: battery against the back, a tray over it, boards on the tray. The tray
  keeps solder points away from the battery. The antenna is at the top, 8.7 mm from
  other metal parts.

## Pairing (Joy-Con idea)

1. Choose **Pair** on the scoreboard or phone. The screen says "LEFT fencer: hold the
   button".
2. The left fencer's box is held for 2 seconds. Its light turns **red**, the
   scoreboard's left colour.
3. The screen says "RIGHT fencer: hold the button". That box turns **blue**.

Both boxes remember this after power off. Pair again only to swap sides or boxes.

Rules for the firmware:

- Pairing also gives each box its blade signal: left 0.8 MHz, right 1.0 MHz. Two boxes
  on the same signal could not tell a hit from their own blade. So a box sends nothing
  into the blade until it has a side.
- The scoring box accepts new boxes only while the pairing screen is open, so a second
  piste cannot join by mistake.
- The right side accepts only a hold that starts after the left is done, and never the
  same box twice.
- The box learns the scoring box address while pairing. This replaces the fixed
  `FENCER_ID` and `receiverMAC` in the code.
- Light: blinking white = not paired, red or blue = paired and connected, blinking red or
  blue = connection lost.

The button sits 0.6 mm below the surface, so a flat push on the lid does not press it.
The 2 second hold covers the rest.

Not written yet: the firmware, and the link from the scoreboard back to the scoring box
(`scoreboard.py` only reads from it today).

## Checks

| Check | Result |
|---|---|
| Overlap between all 23 parts | none |
| Assembly: battery, loaded tray, button and lid lowered into place | no collisions |
| Body cord, largest USB-C plug, 25 mm strap | all fit; cord backwards is blocked |
| 500 N spread over the lid (someone falls on it) | bends 1.0 mm, safety factor 1.8 |
| Cord pulled straight out, 100 N | safety factor 3.5 |
| Cord pulled away from the back, 60 N | safety factor 1.8 |

The first version failed the fall and the sideways pull. The lid is now thicker with
ribs, and the ears are larger. Strength uses typical values for printed PETG and slow
loads. It does not cover a sharp blow from a blade.

Repeat with `case.py <out>`, then `check_fit.py <out>` and `check_strength.py <out> lid`
or `base`. The Python environment is in `C:\Users\phant\dev-cache\fencing-cad`.

## Known weak points

- **Strap ears:** Indy expects them to break easily (2026-12-22); kept for now. The
  checks cover only a pull on the cord, not a fall or a knock on the ear itself, or
  repeated bending. Idea for the next version: no ears, the strap runs through a
  closed channel behind the box. That makes the box narrower but a few mm thicker.

Wiring and heat are in [wiring.md](wiring.md). The wires fit without changing the case.

## Before printing

- **Measure the real parts.** Sizes marked M at the top of `case.py` are typical values:
  board thickness, USB sockets, nuts, both switches.
- **Charging current:** charger modules usually come set to 1 A, which overheats the
  battery in this box. Change its resistor (Rprog) from 1.2 k to 6.8 k (0.18 A).
- **Do not wear the box while it charges**: the cable connects the lamé to the charger.
- Use plain PETG. Carbon-filled filament weakens the radio.
- The battery and charger work on paper (see wiring.md) but are not tested.

## Sources

- Body cord plug, 4 mm pins at 15 and 20 mm: [FIE material rules, 2018](https://static.fie.org/uploads/20/101379-book%20m%20ang.pdf) (search excerpt)
- Sensing board drawing: [Waveshare](https://www.waveshare.com/wiki/RP2350-Zero)
- Socket drawing: [RS PRO 0205394](https://docs.rs-online.com/5270/A700000012613552.pdf)
- Charger size, 28 x 17 mm: [Robu](https://robu.in/product/tp4056-1a-li-ion-battery-charging-board-micro-usb-with-current-protection-type-c-connector) (search excerpt; some sellers list 25 x 19)
- Battery 603040: [Akyga](https://www.akyga.com/products/872-lithium-polymer-battery-3-7v-650mah-pcm-connector-socket-2-54-jst-2-pins-l-150mm.html) (search excerpt)
