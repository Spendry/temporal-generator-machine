# The Temporal Generator Machine

> Part of my [portfolio](https://github.com/Spendry/portfolio).

A processor that charges for surprise. Control, arithmetic, and addressing are all
computed from time rather than fetched from memory. Every lane runs one operation,
forever:

```
STATE <- (A*STATE + B*C + D) >> E
```

No opcodes, no decoder, no program counter, no instruction cache. A conventional core
spends roughly ten to twenty times the energy of an integer add on the fetch, decode,
and control that surround it; this design pays that bill once, at configuration, and
nothing in the steady state. At equal transistor budget the result is **about 46x the
multiply-accumulate throughput of an AVX-512 core** — which is the honest way to state
it, because per *core* the same comparison goes the other way. Part 6.3 of the paper
gives both directions and says which to trust.

**Read the paper: [the-temporal-generator-machine.md](the-temporal-generator-machine.md)**

## Start here

| Document | What it is |
|---|---|
| [the-temporal-generator-machine.md](the-temporal-generator-machine.md) | **The paper.** Self-contained; all source reproduced in Part 12. |
| [tgm0r-build-guide.md](tgm0r-build-guide.md) | **Start here to build.** Three tracks, walkthroughs, shopping list. |
| [tgm0r-energy-measurement.md](tgm0r-energy-measurement.md) | Five ways to measure energy, and which one fails. |
| [tgm-v09-worklog.md](tgm-v09-worklog.md) | Unedited development log, all 23 versions. |
| [minimal-cpu-model.md](minimal-cpu-model.md) | The baseline. An 8-bit von Neumann machine specified down to its eight components, written to understand what a CPU is before designing one. This is what the TGM argues against. |

If you read one section, read **Part 3**. Its twenty-three findings are the transferable
result and they hold whether or not this machine is ever built. Several were found by
writing bugs rather than by reasoning, and those are marked as such.

If you want to know how much to trust it, read **Part 6** (what is measured versus what
is asserted) and **Part 7** (every material error made during development, including one
that stood for six versions and was wrong by a factor of 15).

## Run it

Python 3 and Icarus Verilog. No other dependencies, no install step.

```
python3 v9test.py     # 17-test acceptance battery
python3 final.py      # 16-test TGM-0r and TGM-5 battery
iverilog -g2012 -o tb tgm_lane.v tgm_group.v tb_group.v && ./tb
```

```
  test                         result   lanes
  multiply 7x6                 PASS         1
  squares to 40                PASS         1
  cubes to 12                  PASS         1
  alternating accumulate       PASS         1
  self-halt at 50              PASS         1
  8-tap FIR exact              PASS         8
  collatz(27)                  PASS         1
  phase Latin square           PASS         5
  coprime hyperperiod          PASS         8
  fast-forward 1000            PASS         1
  closed-form cone = {0,1}     PASS         3
  contexts hold 2 accumulators PASS         1

  17/17 pass
```

## What each file backs

Every claim in the paper's evidence table has a script you can run. The five suites
below are the whole of Part 6.2.

| Run this | Suite | Result |
|---|---|---|
| `v9test.py` | Build target | 17/17 |
| `final.py` | TGM-0r and TGM-5, including random access | 16/16 |
| `legacy.py` | Recovered mechanisms: self-healing scrub, defect remap, constant store | 6/6 |
| `v8test.py` | Explanatory one-cell model | 12/12 |
| `regress.py` | Historical regression across versions | 15/15 |
| `collatz.py` | Collatz against true trajectory length | 5/6 — 871 overflows 16-bit, exact at 24-bit |

**The machine.** `tgm7.py` is the reference simulator and the golden reference for the
RTL. `tgm_lane.v` and `tgm_group.v` are the synthesizable lane and the twelve-lane
interconnect, with `tb_lane.v` and `tb_group.v` as their testbenches.

**Costing and analysis.** `fairbase.py` corrects the baselines to SIMD and per-transistor
(§6.3). `energy.py` splits the budget into instruction, arithmetic, and data. `shunt.py`
is the multiplier demand census behind F20 and F21. `maxmac.py` is the throughput ceiling
(F19). `calib.py` and `ghz4.py` ground the FO4 timing (F17, F18). `cpu.py` is the
multi-group scaling model (F16). `stack.py` and `timeaddr.py` test dispatch and
time-as-address (§4.6, §4.6.1). `general.py` scores the design against a general-purpose
processor. `rns.py` is residue arithmetic — tested and rejected, and Part 11 says why.

**Earlier simulators**, kept because the regression and explanatory suites above still run
against them: `tgm.py`, `tgm2.py`, `tgm3.py`, `tgm4.py`, `tgm5.py`, `tgm6.py`, plus
`phase.py`, `anti.py`, `corr.py`, and `audit.py`.

## Status, stated plainly

Functional simulator, two levels of RTL verified in simulation, gate counts from
synthesis. **Every performance ratio in the paper divides a simulator number by a number
the author chose**, and Part 6.1 lists exactly which figures are asserted rather than
measured — every energy figure and every von Neumann baseline among them.

One claim has been measured directly: synthesising both lane variants to gates gives a
2.52x area ratio at 32-bit width. The paper is explicit that this is a per-lane *area*
ratio and not the per-operation *energy* ratio quoted elsewhere, and that earlier text
conflated the two. An RTL toggle census on the same variants read 1.13x; that number is
wrong, and `tgm0r-energy-measurement.md` explains why RTL toggle counting cannot measure
a multiplier claim.

The next numbers that nobody chose will come from OpenLane. That is the next step, not
further design.

## Credit and license

Sammuel Pendry, developed with Claude (Anthropic). CC BY 4.0.
