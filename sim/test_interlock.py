"""Check the interlock firmware on the s51 (uCsim) 8051 simulator.

1. For each sensor level on P2.0, capture the characters sent to the LCD and
   read the motor-driver (P3.0, P3.1) and buzzer (P0.0) pins.
2. Measure how often the main loop re-reads the sensor.
3. Toggle the sensor at t = 3 s and back at t = 7 s, record the pins, and
   save the trace (sim/build/trace.json) and a plot (docs/simulated-timing.png).

Usage: python3 test_interlock.py path/to/alcohol_detection_sdcc.ihx
"""
import itertools
import json
import os
import re
import subprocess
import sys

F_OSC = 11_059_200          # s51 default crystal, Hz
IHX = sys.argv[1]
MAP = IHX[:-4] + ".map"
HERE = os.path.dirname(os.path.abspath(__file__))


def run(cmds):
    return subprocess.run(["s51", "-q", IHX], input="\n".join(cmds) + "\nquit\n",
                          capture_output=True, text=True, timeout=900).stdout


def symbol(name):
    m = re.search(r"C:\s+([0-9A-F]{8})\s+_%s\b" % name, open(MAP).read())
    return int(m.group(1), 16)


def port(out, n):
    return [int(x, 16) for x in re.findall(r"^P%d\s+\d+ 0x(..)" % n, out, re.M)]


# 1. Both sensor states -------------------------------------------------------
ldata = symbol("ldata")
print("sensor | LCD line 1        | P3.0 P3.1 | motor | P0.0 buzzer")
ok = True
for pin, sensor in (("0xfe", 0), ("0xff", 1)):
    out = run([f"set hw port[2] {pin}", f"break 0x{ldata:x}"]
              + ["run", "dump sfr 0x82 0x82"] * 16
              + ["info hw port[3]", "info hw port[0]"])
    text = "".join(chr(int(v, 16)) for v in re.findall(r"^0x82\s+([0-9a-f]{2})", out, re.M))
    p3, p0 = port(out, 3)[-1], port(out, 0)[-1]
    a, b, bz = p3 & 1, (p3 >> 1) & 1, p0 & 1
    motor = "run" if (a, b) == (1, 0) else "stop"
    print(f"  {sensor}    | {text!r:17} |  {a}    {b}   | {motor:5} | {bz}")
    want = ("Alcohol Free    ", "run", 0) if sensor == 0 else ("Alcohol Detected", "stop", 1)
    ok &= (text, motor, bz) == want

# 2. Main-loop period ---------------------------------------------------------
cmd = symbol("cmd")
out = run(["set hw port[2] 0xfe", f"break 0x{cmd:x}"] + ["run"] * 6)
ticks = [int(x) for x in re.findall(r"Simulated (\d+) ticks", out)]
period = ticks[-1] / F_OSC
print(f"sensor is re-read every {period:.3f} s (one full LCD refresh)")

# 3. Timing trace -------------------------------------------------------------
STEP = 3000                                   # instructions per sample
tpi = int(re.search(r"stepped (\d+) ticks", run([f"step {STEP}"])).group(1)) / STEP
n = int(10 * F_OSC / tpi / STEP) + 20
sens = [1 if 3.0 <= k * STEP * tpi / F_OSC < 7.0 else 0 for k in range(n)]
cmds = []
for s in sens:
    cmds += [f"set hw port[2] {'0xff' if s else '0xfe'}", f"step {STEP}",
             "info hw port[3]", "info hw port[0]"]
out = run(cmds)
steps = [int(x) for x in re.findall(r"stepped (\d+) ticks", out)]
t_end = [x / F_OSC for x in itertools.accumulate(steps)]
trace = {"t_start": [0.0] + t_end[:-1], "t_end": t_end, "sensor": sens[:len(steps)],
         "p3": port(out, 3), "p0": port(out, 0)}
os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
json.dump(trace, open(os.path.join(HERE, "build", "trace.json"), "w"))

run_flag = [int((v & 3) == 1) for v in trace["p3"]]
ts, te, s = trace["t_start"], trace["t_end"], trace["sensor"]
on = next(ts[k] for k in range(len(s)) if s[k])
off = next(ts[k] for k in range(len(s)) if ts[k] > on and not s[k])
stop = next(te[k] for k in range(len(s)) if ts[k] >= on and not run_flag[k])
restart = next(te[k] for k in range(len(s)) if ts[k] >= off and run_flag[k])
print(f"alcohol at {on:.2f} s -> motor stopped after {stop - on:.2f} s")
print(f"clear at {off:.2f} s   -> motor restarted after {restart - off:.2f} s")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.size": 10})
    fig, ax = plt.subplots(3, 1, figsize=(7.5, 4.3), sharex=True)
    bz = [v & 1 for v in trace["p0"]]
    for a, y, label, colour in zip(ax, [s, run_flag, bz],
                                   ["MQ-3 input\n(P2.0)", "Motor running\n(P3.0=1, P3.1=0)", "Buzzer\n(P0.0)"],
                                   ["#b03030", "#1f3b63", "#2e7d32"]):
        a.step([0.0] + ts, [y[0]] + y, where="post", color=colour, lw=1.8)
        a.set_ylim(-0.25, 1.45); a.set_yticks([0, 1]); a.grid(alpha=0.3)
        a.set_ylabel(label, rotation=0, ha="right", va="center", fontsize=9)
        for x in (on, off):
            a.axvline(x, color="0.55", ls=":", lw=1)
    for t0, t1 in ((on, stop), (off, restart)):
        ax[1].annotate("", xy=(t1, 0.45), xytext=(t0, 0.45), arrowprops=dict(arrowstyle="<->", lw=1))
        ax[1].text((t0 + t1) / 2, 0.58, f"{t1 - t0:.2f} s", ha="center", fontsize=8.5)
    ax[-1].set_xlabel("Simulated time (s) at 11.0592 MHz"); ax[-1].set_xlim(0, 10)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "..", "docs", "simulated-timing.png"), dpi=170, facecolor="white")
    print("saved docs/simulated-timing.png")
except ImportError:
    print("matplotlib not installed; plot skipped")

print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
