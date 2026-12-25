# Alcohol Detection & Machine Safety Interlock

An 8051 safety interlock: an MQ-3 alcohol sensor decides whether a DC-motor-driven machine may run. When alcohol is sensed, the AT89C51 stops the motor through an L293D driver, sounds a buzzer and shows `Alcohol Detected` on a 16×2 LCD. When the air is clear, the motor runs and the LCD shows `Alcohol Free`.

Written in Embedded C (Keil µVision) and built in Proteus. The firmware is also compiled with the free SDCC compiler and checked on the s51 8051 simulator, so anyone can rebuild and test it without Keil or Proteus.

![Proteus schematic](hardware/circuit-schematic.png)

## How it works

| MQ-3 output (P2.0) | Motor (L293D IN1/IN2 = P3.0/P3.1) | Buzzer (P0.0) | LCD line 1 |
|---|---|---|---|
| 0 | runs (1 / 0) | off | `Alcohol Free` |
| 1 | stops (0 / 0) | on | `Alcohol Detected` |

The main loop reads P2.0, sets the motor and buzzer pins, then rewrites the LCD line, and repeats.

<p align="center">
  <img src="docs/block-diagram.png" width="46%" alt="Block diagram">
  <img src="docs/system-flowchart.png" width="46%" alt="Flowchart">
</p>

## Pin map

| 8051 pin | Connected to |
|---|---|
| P2.0 | MQ-3 digital output |
| P3.0, P3.1 | L293D IN1, IN2 (OUT1/OUT2 drive the DC motor; EN1 tied high) |
| P0.0 | Buzzer |
| P1.0–P1.7 | LCD D0–D7 (8-bit mode) |
| P2.5, P2.6, P2.7 | LCD RS, RW, E |
| XTAL1/2, RST | Crystal with 2 caps; RC power-on reset with push button |

## Simulator check

`sim/build.sh` compiles `src/alcohol_detection.c` with SDCC and runs `sim/test_interlock.py` on s51 (11.0592 MHz):

```
sensor | LCD line 1        | P3.0 P3.1 | motor | P0.0 buzzer
  0    | 'Alcohol Free    ' |  1    0   | run   | 0
  1    | 'Alcohol Detected' |  0    0   | stop  | 1
sensor is re-read every 1.887 s (one full LCD refresh)
alcohol at 2.97 s -> motor stopped after 0.98 s
clear at 6.91 s   -> motor restarted after 0.81 s
PASS
```

![Simulated timing](docs/simulated-timing.png)

The logic is correct in both states. The test also shows the main weakness: the sensor is read only once per LCD refresh, so the machine can keep running for up to **~1.9 s** after alcohol appears. The time is spent in the busy-wait delays used for each LCD write. (Keil generates different code, so the exact figure on the Keil build will differ, but the structure is the same.)

## Build

- **Keil µVision:** create an AT89C51 project, add `src/alcohol_detection.c`, enable *Create HEX File*, build, and load the hex into the AT89C51 in Proteus.
- **SDCC + s51 (no Keil needed):** `apt install sdcc sdcc-ucsim`, then `sh sim/build.sh`. The prebuilt result is `firmware/alcohol_detection_sdcc.hex`. The script only rewrites the Keil `sbit` lines and the header name; the C logic is untouched.

## Limitations and improvements

- **Reaction time.** Check the sensor between LCD characters, or use a timer interrupt for the delays, and only rewrite the LCD when the state changes. This brings the stop time from ~1.9 s down to milliseconds.
- **Sensor polarity.** In Proteus, logic 1 means alcohol. Many MQ-3 breakout boards pull their digital output *low* on detection, so check the module and flip the `if` if needed.
- **Fail-safe default.** Port 2 has internal pull-ups, so a disconnected sensor reads 1 and the machine stops. That is the safe direction. Keep it that way if the polarity is changed, for example with an external pull-up and inverted logic.
- **Power-on.** The 8051 ports reset high, so the buzzer sounds for about 0.17 s and both L293D inputs are high (motor braked) until the first loop runs.
- **Threshold.** The digital output only says above or below the module's trimmer setting. A real interlock would read the analog output through an ADC, need a warm-up period, and have a latching alarm that a supervisor must reset.

## Repository

```
src/alcohol_detection.c              firmware (Keil C51)
firmware/alcohol_detection_sdcc.hex  SDCC build used in the simulator test
sim/build.sh, sim/test_interlock.py  build + simulator check + timing plot
hardware/circuit-schematic.pdf|png   Proteus schematic
docs/Alcohol_Interlock_Technical_Report.pdf   technical report
docs/report_source/                  LaTeX source of the report
docs/*.png                           block diagram, flowchart, timing plot
```

## Author

**Bhargab Gogoi**, with **Nishita Phukan** and **Pallab Sonowal** · B.Tech mini-project, Electrical Engineering, Jorhat Engineering College

MIT License.
