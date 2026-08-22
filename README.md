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
multiply-accumulate throughput of an AVX-512 core**. That is the honest way to state it,
because the comparison per core goes the other way. Part 6.3 of the paper
gives both directions and says which to trust.

**Read the paper: [the-temporal-generator-machine.md](docs/the-temporal-generator-machine.md)**

## Start here

| Document | What it is |
|---|---|
| [the-temporal-generator-machine.md](docs/the-temporal-generator-machine.md) | **The paper.** The whole argument, and the error log that comes with it. |
| [tgm0r-build-guide.md](docs/tgm0r-build-guide.md) | **Start here to build.** Three tracks, walkthroughs, shopping list. |
| [tgm0r-energy-measurement.md](docs/tgm0r-energy-measurement.md) | Five ways to measure energy, and which one fails. |
| [tgm-v09-worklog.md](docs/tgm-v09-worklog.md) | Unedited development log, all 23 versions. |
| [minimal-cpu-model.md](docs/minimal-cpu-model.md) | The baseline. An 8-bit von Neumann machine specified down to its eight components, written to understand what a CPU is before designing one. This is what the TGM argues against. |
| [prose-gate-report.md](docs/prose-gate-report.md) | What the prose pass changed, what it preserved as voice, and what it declined to cut. |

If you read one section, read **Part 3**. Its twenty-three findings are the transferable
result and they hold whether or not this machine is ever built. Several were found by
writing bugs rather than by reasoning, and those are marked as such.

If you want to know how much to trust it, read **Part 6** (what is measured versus what
is asserted) and **Part 7** (every material error made during development, including one
that stood for six versions and was wrong by a factor of 15).

## Run it

Python 3 and Icarus Verilog. No other dependencies, no install step.

```
python3 sim/v9test.py     # 17-test acceptance battery
python3 sim/final.py      # 16-test TGM-0r and TGM-5 battery
iverilog -g2012 -o tb rtl/tgm_lane.v rtl/tgm_group.v rtl/tb_group.v && ./tb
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
| `sim/v9test.py` | Build target | 17/17 |
| `sim/final.py` | TGM-0r and TGM-5, including random access | 16/16 |
| `sim/legacy.py` | Recovered mechanisms: self-healing scrub, defect remap, constant store | 6/6 |
| `versions/v8test.py` | Explanatory one-cell model | 12/12 |
| `versions/regress.py` | Historical regression across versions | 15/15 |
| `versions/collatz.py` | Collatz against true trajectory length | 5/6 (871 overflows 16-bit, exact at 24-bit) |

### Where things live

| Folder | What's in it |
|---|---|
| [`docs/`](docs/) | The paper, the build guide, the energy method, the worklog, and the baseline CPU. |
| [`rtl/`](rtl/) | `tgm_lane.v` and `tgm_group.v`, the synthesizable lane and twelve-lane interconnect, with their testbenches. |
| [`sim/`](sim/) | `tgm7.py`, the reference simulator and golden reference for the RTL, plus everything that runs against it: the two acceptance batteries, the recovered mechanisms, dispatch and time-as-address tests, the multiplier census, and the rejected residue variant. |
| [`analysis/`](analysis/) | Costing and baselines. Corrected SIMD and per-transistor comparisons, the energy budget by bucket, the FO4 timing calibration, the throughput ceiling, and the capability scorecard. |
| [`versions/`](versions/) | Earlier simulators, `tgm.py` through `tgm6.py`. Kept because the regression and explanatory suites above still run against them, not for nostalgia. |

Run scripts from the repo root; each resolves its own imports.

## Status, stated plainly

Functional simulator, two levels of RTL verified in simulation, gate counts from
synthesis. **Every performance ratio in the paper divides a simulator number by a number
the author chose**, and Part 6.1 lists which figures are asserted rather than
measured, including every energy figure and every von Neumann baseline.

One claim has been measured directly: synthesising both lane variants to gates gives a
2.52x area ratio at 32-bit width. The paper is explicit that this is a per-lane area
ratio and not the per-operation energy ratio quoted elsewhere, and that earlier text
conflated the two. An RTL toggle census on the same variants read 1.13x; that number is
wrong, and `tgm0r-energy-measurement.md` explains why RTL toggle counting cannot measure
a multiplier claim.

The next numbers that nobody chose will come from OpenLane. That is the next step, not
further design.

## Credit and license

Sammuel Pendry, developed with Claude (Anthropic). CC BY 4.0.
