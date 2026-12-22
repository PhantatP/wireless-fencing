# Sensing design: blade on lamé with no wire between fencers

Status 2026-12-22: simulated only. No hardware test yet. The stray values are
estimates, so the percentages compare methods; they do not predict real accuracy.

## Idea

1. Each box sends its own small signal into its own blade: fencer A at 0.8 MHz,
   fencer B at 1.0 MHz.
2. The box ground is the fencer's own lamé.
3. There is no return wire, but two bodies near the floor act like capacitor
   plates. At about 1 MHz enough current returns that way to measure.
4. Each box measures only one point, its own blade line, but reads two things:
   how strong its **own** signal is, and how much of the **opponent's** signal
   appears.
5. Both boxes send their readings by radio. The scoring box decides.

## How to read the signals

Typical simulated values, dry clothing:

| Situation | A's own signal | A's signal seen in B's box | Decision |
|---|---|---|---|
| Nothing | no change | 0 mV | nothing |
| **A hits B** | drops about 17% | about 28 mV | light for A |
| B hits A | almost no change | about 28 mV | light for B |
| **Double hit** | drops about 53% | about 500 mV | both lights |
| Blades touch (parry) | drops about 15% | about 190 mV | nothing |
| **A hits B while blades touch** | drops about 17% | about 3 mV, and B's own signal collapses | light for A |
| A touches own lamé | collapses (-98%) | 0 mV | nothing |
| Blade close to lamé | drops about 2% | about 3 mV | nothing |
| Blade on opponent's leg, dry | drops about 3% | about 2 mV | nothing |
| Blade on opponent's leg, soaked | drops about 8% | about 4 mV | nothing (hardest case) |

A hit is a sudden step, so the box compares each reading with the one just
before it. A slow baseline does not work: "own lamé" false hits rise to about 20%.

## Simulation results

`sensing_sim.py` solves the circuit for thousands of random stray values, learns
a decision rule on one set and counts errors on a new set. The solver was checked
against a hand formula for one simple loop. Error in %:

| Method (dry / damp / soaked) | Missed single hits | Worst false hit |
|---|---|---|
| **Lamé as ground, 800 kHz (chosen)** | 0.7 / 0.4 / 1.1 | 0.4 / 0.4 / 1.9 |
| Lamé as ground, 300 kHz | 0.7 / 0.5 / 2.5 | 0.4 / 0.3 / 6.5 |
| Pad on the body as ground, 800 kHz | 2.0 / 1.9 / 3.5 | 1.0 / 0.6 / 8.1 |
| Chosen, floor coupling 3 times weaker | 6.7 / 5.1 / 7.3 | 6.5 / 6.5 / 16.8 |
| Chosen (1 MHz), floor coupling 4 times stronger | 0.1 / 0.0 / 0.3 | 0.1 / 0.0 / 0.1 |

What this says:

- Both boxes are needed. In the early pad-method runs, one box alone missed
  about 2 to 4 times as many hits.
- Noise must stay low: at 10 mV and 2 degrees, missed hits rise to 4-9% and a
  metal floor gives over 20% false hits. Target: under 2 mV and 0.5 degrees.
- **Floor coupling is the biggest risk.** It depends on shoes, floor and building.

Not simulated: bodies or lamés pressed together during a hit (looks like touching
your own lamé), radio delay, movement over time, and interference from phones,
chargers and AM radio.

## Circuit (one box)

No custom circuit board: two ready-made modules, six small parts, a few wires.

```
RP2350 PWM pin --[1.6 k]--||--+----- body cord B + C (blade)
                         10 nF|
                              +--[100 R]-- RP2350 ADC pin
                              |
                     1 M to 1.65 V bias, low-capacitance ESD diode

box ground (battery minus) ---------- body cord A (lamé)
```

- **Waveshare RP2350-Zero** (about 23.5 x 18 mm) for sensing.
- **ESP32-C3 Super Mini** (about the same size) for the radio, reusing the current
  ESP-NOW code. Its own ADC is limited to about 83,000 samples/s, too slow to
  do the sensing as well.

| Setting | Value | Reason |
|---|---|---|
| System clock | 144 MHz | divides exactly to both blade signals |
| Blade signals | 144/180 = 0.8 MHz, 144/144 = 1.0 MHz | same as simulated |
| ADC rate | 48 MHz/100 = 480,000 samples/s | limit is 500,000 |
| Reading | 24 samples = 50 us | whole number of cycles of both signals |
| Hit needs | 3 readings in a row | never fires under 100 us, always over 200 us |

The ADC is slower than the signals, which is fine because the frequencies are
known: 0.8 MHz appears as 160 kHz and 1.0 MHz as 40 kHz.

Calculated with 9.2 effective bits, a 28 mV opponent signal reads within
0.5 mV, or 1.6-2.0 mV if the sampling time wobbles by 1 ns. That meets the 2 mV
target, but at 3 ns it is about 5 mV and fails. Even harmonics of 1.0 MHz land on
0.8 MHz, so the drive must be a clean 50% square wave.

Check on the real board: ADC noise with a 1 MHz input, and the RP2350 pin leakage
erratum.

**If the RP2350 is too noisy:** STM32G431 board, about 500 baht on Shopee. It has
a faster ADC (4 million samples/s) and op-amps. Suitable settings: 160 MHz clock,
ADC at 160/72 = 2.22 million samples/s, 100 samples = 45 us.

The current through a person is at most about 2 mA by design (3.3 V through
1.6 k) and much less in normal use. Anyone with a pacemaker or other implant
should not take part in tests.

## Parts for the first test

Baht values marked * are estimates, not checked in Thai shops.

| Part | Qty | Baht |
|---|---|---|
| RP2350-Zero (seen at EUR 6.40 and USD 5.39 abroad) | 2 | 360-500* |
| ESP32-C3 Super Mini (80-160 in Thai shops) | 2 | 160-320 |
| ESP32 for the scoring box | 1 | 80-160 (or reuse the old one) |
| Battery holder + regulator module | 2 | 150-300* |
| Resistors, capacitors, diodes, wires, clips | | 150-300* |
| **Total** | | **about 900-1,600** |

## First test in Thailand

**Run both boxes on batteries, with no USB cable connected.** A USB cable to the
same laptop joins the grounds and makes a bad design look like it works. Read the
results by radio.

| Step | Pass |
|---|---|
| 1. One box, nobody touching: noise | under 2 mV and 0.5 degrees |
| 2. Two people in full gear, A holds blade on B's lamé | A's own signal drops at least 8%; B's box sees at least 10 mV |
| 3. Parry, own lamé, leg, near miss | each clearly different from step 2, as in the table above |
| 4. Repeat with other shoes and floors, and with sweaty gear | same |
| 5. 200 real hits and 200 parries, filmed | under 2% missed, under 1% false |

Save all readings: the final decision rule is learned from them, not from the
simulation.

## If it fails

Try in this order. The first three use the same boards
(step 2 gives up some speed):

1. Change the frequency (0.3 to 3 MHz) by software.
2. Let the boxes take turns sending, so a box never hears its own signal while
   listening. The simulation shows about the same accuracy, so it helps only if
   own-signal noise is the problem.
3. Use a pad against the body as ground instead of the lamé. Needs a second
   input, so leave one free on the test board.
4. Put a metal mat or metal piste under the fencers. Nothing is attached to them,
   and it directly fixes weak floor coupling, but it costs more and must be carried.

## Sources

- Own frequency per blade: [US20060100022A1](https://patents.google.com/patent/US20060100022A1/en)
  (page shows it as abandoned). It does not explain the return path or parries.
- Body-to-ground capacitance about 150 pF: [Nature Scientific Reports](https://www.nature.com/articles/s41598-020-79788-9)
  (search excerpt).
- ESP32-C3 ADC limit: [Espressif](https://docs.espressif.com/projects/esp-idf/en/release-v4.4/esp32c3/api-reference/peripherals/adc.html)
  (search excerpt).
- RP2350 ADC, 500 kS/s and 9.2 effective bits: [datasheet](https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf)
  (search excerpt from a copy).
- RP2350-Zero size and price: [CNX Software](https://www.cnx-software.com/2024/11/28/waveshare-rp2350-usb-c-development-boards-castellated-design-battery-support-built-in-ethernet-port/)
  (search excerpt).
- STM32G431: [ST datasheet](https://www.st.com/resource/en/datasheet/stm32g431cb.pdf)
  (search excerpt).
