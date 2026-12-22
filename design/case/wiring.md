# Fencer back box: wiring and heat

Status 2026-12-22: designed and checked on the computer. Nothing is built. Wire paths are
in `viewer.html` (press "Lid on / off"). Both boxes are wired the same.

## Power

```
USB-C --> charger board --B+/B--> battery (603040, about 650 mAh, own protection)
          (TP4056 + protection)
             | OUT+ --> power switch --> 5V pin of sensing board --> 5V pin of radio board
             | OUT- --> GND of sensing board        (own wire)
             | OUT- --> GND of radio board          (own wire)
```

- Each board makes its own 3.3 V from the battery voltage. No extra regulator.
- **Two separate ground wires.** The radio draws up to 335 mA in short bursts. On a shared
  30 mm wire that is about 2 mV, the whole noise limit in [sensing.md](../sensing.md).
- Battery minus is not box ground. Box ground is OUT-, after the protection chip.
- Expected use is about 110 mA, so 4 to 5 hours per charge (80% of 650 mAh). Measure it.

Rules:

1. **Switch off before plugging USB into either board.** Their 5V pin is wired straight to
   USB (checked in the RP2350-Zero schematic), so 5 V would push back into the battery
   circuit. With the switch off this cannot happen. Plug in one board at a time.
2. **Switch off while charging**, or the charger cannot tell when the battery is full.
3. **Never charge while wearing the box.** The cable ties the lamé to the charger.

## Blade and lamé

Six parts on a small piece of perfboard (10 x 13 mm) between the B and C sockets:

```
GP14 --[1.6 k]--||--+-------------------- sockets B and C (blade)
              10 nF |
                    +--[100 R]----------- GP26 (ADC0)
                    +--[2.2 M]--- 3V3
                    +--[2.2 M]--- GND     two 2.2 M make the 1 M to 1.65 V
                    +--|<|------- GND     low-capacitance ESD diode

socket A (lamé) ------------------------- GND of this board --> GND of sensing board
```

GP27 (ADC1) stays free for the body-pad fallback. Check with a multimeter which socket is
the lamé: it is the outer pin on the 15 mm side.

## Between the boards

| From | To | Use |
|---|---|---|
| Sensing GP0 | Radio GPIO7 | data to radio |
| Sensing GP1 | Radio GPIO6 | data from radio: side, blade signal, light colour |
| Radio GPIO10 | Pairing button | input with pull-up |
| Radio GPIO20 | Other leg of the button | held low by software, so no ground wire |
| Radio GPIO3 | Middle of 220 k + 220 k, 5V to GND, with 100 nF | battery level |

- The side light is the one already on the sensing board (GP16).
- The battery level is an addition: protection cuts off only near 2.4 V, but the boards need
  about 3.4 V. Without a warning the box would misread hits before it switches off.
- Radio pins 2, 8 and 9 stay unused, because they control start-up.
- The button must use two legs that connect only when pressed. Check with a multimeter.

Wires: 28 AWG silicone for power, 30 AWG for signals. All 18 routes fit with no clash; the
longest is about 50 mm. The two resistors and capacitor for the battery level are not in the
3D model; they sit on the radio board's pins.

## Heat

Simulated on the real 3D model, with the back fully insulated and running for hours.

| Case | Heat | Battery | Limit |
|---|---|---|---|
| Bout, 38 C hall | 0.46 W | 50 C | 60 C |
| Charging 1 A (module default), 35 C room | 1.40 W | 80 C | 45 C |
| Charging 0.5 A | 0.70 W | 57 C | 45 C |
| Charging 0.25 A | 0.35 W | 46 C | 45 C |
| **Charging 0.18 A (chosen)** | 0.25 W | 43 C | 45 C |

With poorer air flow the chosen case gives 44 C and the bout 52 C.

**Change the charger's Rprog resistor from 1.2 k to 6.8 k.** A full charge then takes about
4 to 5 hours, so charge overnight. No air holes are needed, which keeps sweat out.

The solver agrees with a hand formula on a simple block. Material values and air flow are
typical figures, so expect a few degrees of error. The 1 A row ignores that the charger chip
slows down when hot. Check with a thermometer on the battery during the first charge.

## Still open

- Real current, and how low the battery can go before 3.3 V drops.
- Whether the radio's bursts disturb the blade reading. Test with the radio sending.
- Parts list with total cost.

Repeat with `case.py <out>`, then `wiring.py <out>` and `check_heat.py <out>`.

## Sources

- Radio current, 84 mA receiving and 335 mA peak: [ESP32-C3 datasheet v2.5](https://documentation.espressif.com/esp32-c3_datasheet_en.html), table 5-7
- 5V pin and USB: [RP2350-Zero schematic](https://files.waveshare.com/wiki/RP2350-Zero/RP2350_Zero.pdf)
- Radio board pins: [Last Minute Engineers](https://lastminuteengineers.com/esp32-c3-super-mini-pinout-reference/)
- Charging 10 to 45 C: [Zoncell LiPo datasheet](https://cdn.hackaday.io/files/1910878175466208/DataSheet-LP602530T-500W.pdf), a similar cell.
  60 C in use is a typical figure, not from this datasheet.
- Rprog table (5 k = 250 mA, 10 k = 130 mA): [TP4056 datasheet](https://www.mikrocontroller.net/attachment/273612/TP4056.pdf)
  (search excerpt). 6.8 k = 0.18 A comes from I = 1200 / R.
- Sensing board current: 25 mA assumed; the Pico 2 datasheet shows about 12 mA at 5 V (search excerpt).
