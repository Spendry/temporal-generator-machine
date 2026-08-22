# TGM-0r Build Guide

**How to build and test the minimum viable Temporal Generator Machine**

Companion to `the-temporal-generator-machine.md` (what it is and why) and
`tgm0r-energy-measurement.md` (how to measure energy).

License: CC BY 4.0

---

# Part 0. Read this first: what you are actually building

You asked whether we are building this architecture or the closest available
approximation. The answer depends on which track you take, and they are not
the same thing.

## Track A · FPGA — this is an **emulation**, not the architecture

An FPGA does not contain your lane. It contains a fabric that behaves like it.

- Your Booth-Wallace multiplier becomes a hardened DSP block, or a pile of
  LUTs. Either way it is not the tree you designed.
- Your five port multiplexers become LUT-based routing, which costs far more
  on an FPGA than a multiplexer costs on a die.
- Your clock is limited to roughly 200-400 MHz by the fabric, regardless of
  the 6 FO4 stage in the paper.
- Energy per operation runs 10 to 100x an ASIC's and is dominated by routing.

**Proves:** the logic is correct, the configuration scheme works, defect
remap works, and you get a real Fmax for this implementation on this fabric.

**Does not prove:** anything in Part 5 of the paper. Not clock, not area,
not energy.

## Track B · OpenLane + sky130 — this **is** the architecture

Free, open source, no hardware, no fabrication. It synthesises your Verilog
against a real standard-cell library, places it, routes it, and reports area
in um2, timing in nanoseconds, and power from a characterised library.

This is your design, laid out. It is simply not manufactured.

**Proves:** real area, real clock, real power, the rich-versus-cheap ratio
properly, and whether the 6 FO4 stage was achievable.

**Does not prove:** anything about a 5nm process directly. 130nm scales, but
you have to say you are scaling.

## Track C · Tiny Tapeout — **silicon**

Around $150 for one tile plus a demo board, roughly $50 per extra tile.
Skywater 130nm, one tile is about 160 x 100 um, holding on the order of 1,000
to 2,000 gates after routing. Check `tinytapeout.com` for the current shuttle
schedule and pricing before planning around any number here.

Measured from the yosys runs in this project:

| Design | Gates | Tiles | Rough cost |
|---|---|---|---|
| 8-bit cheap lane | 1,141 | 1 | $150 |
| 8-bit rich lane | 1,391 | 1 | $150 |
| 16-bit cheap lane | 2,103 | 2 | $200 |
| 16-bit rich lane | 3,399 | 3 | $250 |
| 32-bit rich lane | 9,843 | 8 | $500 |

**A 16-bit rich lane and a 16-bit cheap lane side by side on one die is four
tiles.** That single submission would measure the energy claim on real
silicon, which is the one number in the paper nobody could argue with.

## The order to do them in

1. **OpenLane first, not the FPGA.** Free, needs no hardware, and produces
   exactly the numbers the paper is missing. A weekend.
2. **FPGA second**, to prove the twelve-lane group and the defect remap in
   something you can poke with a logic analyser.
3. **Tiny Tapeout third**, and only if the first two hold. Submitting silicon
   that has not passed a group-level remap test wastes a shuttle.

---

# Part 1. What TGM-0r is

Twelve lanes, one group, 16-bit datapath, two contexts.

| Lanes | Role |
|---|---|
| 4 | compute, FIR taps and arithmetic |
| 4 | random access unit, two reader pairs, arbitrary-index reads |
| 2 | ring, time-addressed store, address is a phase |
| 1 | rich, the only full multiplier |
| 1 | spare, defect remap target |

Roughly 5,000 LUTs and 1 DSP block on an ECP5.

**Nothing new is added to the lane.** The random-access unit is a wiring
pattern: one lane computes `d1*k + v`, a second adds `d2*T(k)`, and the index
and triangular number are themselves generators.

## The sixteen acceptance tests

| Test | Proves |
|---|---|
| Multiply 7x6 by duration | a product exists nowhere in the hardware |
| Squares to 40 terms | degree-1 generator |
| Cubes to 12 terms | degree-2 generator, and the inert-level bug has not recurred |
| Self-halt at threshold 50 | combinational guard |
| 4-tap FIR exact | systolic chain, delay pair |
| **4-tap FIR after killing lane 2** | **defect remap, the test that finds bugs** |
| Collatz at 6, 7, 11, 27 | conditional ports selecting coefficients |
| Constant store and read | residue store |
| Generated array at 5 arbitrary indices | time as address |
| 2-way simultaneous gather | no contention; an array cannot do this |
| `a[2i+1]` by composition | affine indexing is closed form |
| Ring rotation | stored data, time-addressed |
| Negative index | reading before the array's own origin |

All sixteen pass in the Python model. `final.py` runs them.

**One known limit at 16 bits.** Collatz(871) diverges because its trajectory
peaks at 190,996 against a 65,535 ceiling. Width limit, not a fault. Use
24-bit if you want it to pass.

---

# Part 2. The source slot map

Every lane sees eight sources. **This map is identical in `tgm7.py`,
`tgm_lane.v` and `tgm_group.v`**, which is what lets cocotb compare RTL
against the Python reference directly.

| Slot | Source |
|---|---|
| 0 | West neighbour STATE (lane 0 takes the stream input) |
| 1 | Own K constant |
| 2 | Own STATE |
| 3 | **Constant zero**, needed by A and E in almost every configuration |
| 4 | Own delay tap SB |
| 5 | Own generator value |
| 6 | **Cycle counter**, this is what lets an index be time |
| 7 | **Referenced lane STATE**, per-lane `ref_sel`. The gather port. |

There is no east slot; the east neighbour is reachable through slot 7.

**The delay chain has its own reference register, `dref_sel`**, separate from
slot 7. A spare must be splicable into the partial-sum chain and the delay
chain independently. Sharing one register makes remap impossible, and that
was found by building it.

## Configuring the acceptance FIR

Four taps, coefficients (3, 1, 4, 1). Ports are (A, B, C, D, E) by slot.

| Lane | A | B | C | D | E | K | delay | ref | dref |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 1 | 4 | 3 | 3 | 3 | on | 0 | 0 |
| 1 | 3 | 1 | 4 | 0 | 3 | 1 | on | 0 | 0 |
| 2 | 3 | 1 | 4 | 0 | 3 | 4 | on | 0 | 1 |
| 3 | 3 | 1 | 4 | 0 | 3 | 1 | on | 0 | 2 |

A is zero, B is this lane's coefficient, C is its delay tap, D is the west
partial sum, E is zero. Output appears at lane 3 with a lag of 5.

## Configuring the defect remap

Kill lane 2, splice lane 8 in as the spare. **Three configuration writes. No
routing table, no tag, no arbiter.**

| Lane | A | B | C | D | E | K | delay | ref | dref | |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 3 | 3 | 3 | 3 | 3 | 0 | off | 0 | 0 | silenced |
| 8 | 3 | 1 | 4 | **7** | 3 | 4 | on | **1** | **1** | spare, reads lane 1 |
| 3 | 3 | 1 | 4 | **7** | 3 | 1 | on | **8** | **8** | now reads the spare |

Verified in simulation: exact against
`y[n] = 3x[n] + x[n-1] + 4x[n-2] + x[n-3]`, and bit-identical with lane 2 dead.

---

# Part 3. Track B walkthrough: OpenLane. Do this first.

## 3.1 What you need

A computer with Docker. Linux or macOS; on Windows use WSL2. No hardware.

## 3.2 Install

```bash
# Docker, if you do not have it
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER    # log out and back in

pip install openlane
# it pulls the sky130 PDK on first run, roughly 5 GB
```

If pip gives trouble, use Nix:

```bash
curl -L https://nixos.org/nix/install | sh
nix profile install github:efabless/openlane2
```

## 3.3 Lay out one lane

Put `tgm_lane.v` in a directory with this `config.json`:

```json
{
  "DESIGN_NAME": "tgm_lane",
  "VERILOG_FILES": ["dir::tgm_lane.v"],
  "CLOCK_PORT": "clk",
  "CLOCK_PERIOD": 10,
  "FP_CORE_UTIL": 45,
  "PL_TARGET_DENSITY_PCT": 55,
  "RUN_LINTER": true,
  "QUIT_ON_SYNTH_CHECKS": false
}
```

`CLOCK_PERIOD` is nanoseconds. Start at 10 (100 MHz), which passes easily,
then walk it down until timing fails. **Where it fails is your Fmax, and that
is the number the paper is missing.**

```bash
openlane config.json
```

Results land in `runs/RUN_*/`. Four things to read:

| File | Number |
|---|---|
| `reports/metrics.csv` | `design__instance_count`, gate count |
| `reports/metrics.csv` | `design__die__area`, area in um2 |
| `reports/signoff/*/sta/*/max.rpt` | worst slack. Negative means timing failed |
| `reports/signoff/*/power.rpt` | internal, switching and leakage power |

## 3.4 Do it twice

Change `RICH` in `tgm_lane.v` from 1 to 0 and run again. **The ratio between
the two area figures, and between the two power figures, is the F20/F21 claim
measured properly.**

Already measured with yosys alone, no place and route:

| Width | Rich cells | Cheap cells | Ratio |
|---|---|---|---|
| 8 | 1,391 | 1,141 | 1.22x |
| 16 | 3,399 | 2,103 | 1.62x |
| 32 | 9,843 | 3,902 | **2.52x** |

Reproduce in thirty seconds without OpenLane:

```bash
yosys -p "read_verilog -sv tgm_lane.v; \
          chparam -set W 32 -set NCTX 1 -set NSRC 8 -set RICH 1 tgm_lane; \
          hierarchy -top tgm_lane; proc; opt; techmap; opt; \
          abc -g AND,OR,XOR,NAND,NOR,XNOR,MUX; opt_clean; stat"
```

Repeat with `RICH 0`.

---

# Part 4. Track A walkthrough: FPGA

## 4.1 Shopping list

| Item | What to get | Roughly |
|---|---|---|
| Board | **ULX3S with ECP5-85F**, or a **Colorlight i5/i9** with an adapter | $60-120 |
| Programmer | ULX3S has USB built in. Colorlight needs an FT2232H breakout | $0-15 |
| Optional | any cheap 8-channel USB logic analyser | $10 |
| Optional | INA219 current sensor breakout, for energy | $5 |

The ULX3S is the easier path: one USB cable, fully open toolchain, no
adapters. A Colorlight is cheaper but costs you an evening of wiring.

## 4.2 Install the toolchain

```bash
sudo apt update
sudo apt install -y build-essential git python3 python3-pip \
                    iverilog gtkwave yosys nextpnr-ecp5 \
                    prjtrellis openfpgaloader
pip install cocotb cocotb-test
```

If your distribution's yosys or nextpnr is old, use OSS CAD Suite, one
download containing everything. Check
`github.com/YosysHQ/oss-cad-suite-build/releases` for the current file, then:

```bash
tar xzf oss-cad-suite-*.tgz
source oss-cad-suite/environment    # in every new shell
```

## 4.3 Get the source

Every file is embedded in Part 12 of the paper. Extract them:

```python
import re
s = open('the-temporal-generator-machine.md').read()
p = s[s.index('# Part 12. Complete Source'):]
for name, code in re.findall(
        r'## 12\.\d+ `([^`]+)`.*?```(?:python|verilog)\n(.*?)\n```', p, re.S):
    open(name, 'w').write(code + '\n')
```

Fifteen files. You need `tgm_lane.v`, `tgm_group.v`, `tb_lane.v`,
`tb_group.v`, `tgm7.py`, `v9test.py`, `final.py`.

## 4.4 Simulate before you synthesise

```bash
iverilog -g2012 -o tbl rtl/tgm_lane.v rtl/tb_lane.v && ./tbl
iverilog -g2012 -o tbg rtl/tgm_lane.v rtl/tgm_group.v rtl/tb_group.v && ./tbg
```

Expected: 8 tests and 0 errors from the lane, and
`PASS  FIR exact, and identical with lane 2 dead` from the group. If either
fails, stop. Something is wrong with the extraction, not with you.

## 4.5 Synthesise

```bash
yosys -p "synth_ecp5 -top tgm_group -json tgm.json" tgm_lane.v tgm_group.v

nextpnr-ecp5 --85k --package CABGA381 --json tgm.json \
             --lpf ulx3s_v20.lpf --textcfg tgm.cfg --freq 100

ecppack tgm.cfg tgm.bit
openFPGALoader -b ulx3s tgm.bit
```

**Read nextpnr's `Max frequency for clock 'clk'` line.** That is your Fmax.
Compare against the 6 FO4 estimate and expect it to be worse.

The `.lpf` file maps ports to physical pins. The ULX3S one ships with the
board's example projects; add lines for whatever you expose.

## 4.6 What to write: the top level

You need a wrapper that instantiates `tgm_group`, holds the configuration,
and lets you see results. **Ask me and I will write it.** The shape is:

- A configuration ROM holding the tables in Part 2, shifted in one lane per
  cycle after reset.
- A small state machine: reset, configure, run N cycles, halt.
- Output: a UART dumping lane states, or the ULX3S's LEDs showing the low
  bits of lane 3.

The UART route is better because it lets you diff against `final.py`
automatically instead of squinting at LEDs.

## 4.7 Compare against the Python model automatically

cocotb runs `tgm7.py` alongside the RTL and asserts cycle-by-cycle equality,
so the acceptance battery becomes the RTL regression suite unchanged.

`test_tgm.py`, sketch:

```python
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from tgm7 import Lane, Group, Port, L, Wst, D2

@cocotb.test()
async def fir_matches_reference(dut):
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    dut.rst_n.value = 0
    await RisingEdge(dut.clk); await RisingEdge(dut.clk)
    dut.rst_n.value = 1

    cf = (3, 1, 4, 1)
    lanes = [Lane(A=Port(L(0)), B=Port(L(cf[i])), C=Port(D2()),
                  D=Port(L(0)) if i == 0 else Port(Wst()), delay=True)
             for i in range(4)]
    ref = Group(lanes, stream=[2,0,7,1,0,3,8,0,4,1] + [0]*10)

    # configure the RTL identically here, then step both together
    for cycle in range(20):
        await RisingEdge(dut.clk)
        ref.step()
        rtl = (int(dut.states.value) >> (3*16)) & 0xFFFF
        assert rtl == lanes[3].v, f"cycle {cycle}: RTL {rtl} vs model {lanes[3].v}"
```

```bash
make SIM=icarus TOPLEVEL=tgm_group MODULE=test_tgm
```

Ask me for the full version including the configuration sequence. It is
mechanical and I would rather write it than describe it.

---

# Part 5. Track C walkthrough: Tiny Tapeout

Only after A and B pass.

1. Read `tinytapeout.com/hdl` for the current template and shuttle dates.
2. Fork the Verilog template repository.
3. Drop in `tgm_lane.v`. Wrap it to present Tiny Tapeout's fixed pinout:
   8 inputs, 8 outputs, 8 bidirectional, one clock, one reset.
4. With only 8 input pins, configuration must be **shifted in serially**.
   Write a shift register that accepts the 30-bit port word, the K value and
   the reference selects one bit at a time.
5. Run their GitHub Action, which runs the OpenLane flow and reports whether
   you fit and whether you meet timing.
6. Submit before the shuttle deadline.

**What to put on it.** A 16-bit rich lane and a 16-bit cheap lane side by
side, sharing the configuration shifter, with a pin selecting which drives
the outputs. Four tiles. Measure the current draw of each on the demo board
and you have the energy ratio on silicon.

---

# Part 6. What to record

Publish these regardless of what they say.

| Number | From |
|---|---|
| Gates and area, rich lane, 16 and 32 bit | Track B |
| Gates and area, cheap lane, same widths | Track B |
| Fmax where timing first fails, both variants | Track B |
| Power at a fixed clock, both variants | Track B |
| Fmax of the twelve-lane group on ECP5 | Track A |
| LUT count of the group, separating interconnect from lane cost | Track A |
| Measured current, rich versus cheap, at the same clock | Track C |

Those replace every estimate in the paper. They are the first numbers in this
project that nobody chose.

---

# Part 7. When something fails

The project's own error history, ordered by how often each class occurred.
All five happened at least once; two happened twice.

1. **A guard that gates the current cycle is latched instead of
   combinational.** Overshoots by exactly one operation and never errors.
2. **A guard has only one comparison sense.** Deadlocks at cycle zero for any
   starting state on the wrong side of the threshold.
3. **A conditional makes an entire hierarchy level inert.** The machine keeps
   producing plausible output one degree lower than intended. Happened twice,
   in different code, three versions apart.
4. **An input is hardwired to a physical neighbour.** Everything works until
   you try to remap a lane, then nothing does.
5. **A function reads a signal from enclosing scope in a continuous assign.**
   Freezes at whatever that signal held when the declared arguments last
   changed, and passes any test where the signal is constant.

The defect-remap test exists because three of those five were only ever found
by trying to break the machine rather than use it.

---

# Part 8. Ask for code

Everything in this guide that is programming, I can write:

- The FPGA top-level wrapper and configuration ROM.
- The UART readout and a host-side script that diffs against `final.py`.
- The full cocotb bench with the configuration sequence.
- The Tiny Tapeout wrapper and serial configuration shifter.
- The `.lpf` pin constraints for whichever board you buy.
- The INA219 measurement script and the three-state subtraction.
- A gate-level toggle-counting script for the energy work.

Bring back the outputs, whether that is nextpnr's Fmax line, OpenLane's
`metrics.csv`, or a failing waveform, and I can read them and tell you what
they mean.

---

*Released under CC BY 4.0.*
