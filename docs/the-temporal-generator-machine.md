# The Temporal Generator Machine

**A processor that charges for surprise**

Control, arithmetic, and addressing all computed from time

Version 2.5 · Final proof of concept
License: Creative Commons Attribution 4.0
Status: Functional simulator, grounded timing estimates, **one lane in synthesizable Verilog, 8 tests passing under Icarus.** Next step is structural build, not further design.

---

## How to read this

This document assumes you know what a CPU is and nothing else. It is the reasoning; the
source sits beside it in the repo, and Part 12 says what to run.

If you only want the transferable results, read **Part 3** and stop. Those nineteen findings hold whether or not this machine is ever built, and several were discovered by writing bugs rather than by reasoning.

If you want to build it, read **Part 4** and **Part 7**.

If you want to know how much to trust it, read **Part 6** and **Part 8**. Part 8 lists every material error made during development, including one that stood for six versions.

---

# Part 1. The Problem

## 1.1 What a processor actually does

A processor repeats one loop: read a number from memory, treat that number as an instruction, do what it says, move to the next one. Fetch, decode, execute, write back. A register called the program counter holds the address of the next instruction. Everything else in the machine exists to keep that loop fed.

The minimum machine needs eight things: a clock so state can change in steps, a program counter so the machine knows which instruction comes next, memory to hold the program, an instruction register and decoder to turn a fetched number into control signals, an arithmetic unit, a register to hold the working value, control lines to route between them, and a reset so the first instruction is defined.

Four instructions suffice for universal computation: load, store, add, and a conditional branch. Everything else is convenience.

## 1.2 The bottleneck

John von Neumann's 1945 design put instructions and data in the same memory, reached over the same path. That path is the bottleneck, and it has never gone away.

The modern form of the problem is energy rather than bandwidth. On a current process, a 32-bit integer addition costs on the order of 0.1 picojoules. The fetch, decode, register-file access and control logic surrounding it cost ten to twenty times that. **The arithmetic is nearly free. The instruction supply is the bill.**

Caches, prefetchers, branch predictors, out-of-order execution, and memory hierarchies are all workarounds for the same constraint. Roughly ninety percent of the transistor budget on a modern die goes not to computing but to guessing what data and instructions will be needed next, so the arithmetic never has to wait.

## 1.3 What has been tried

Every serious attack on the bottleneck moves memory closer to compute or fixes the schedule ahead of time:

- **Wafer-scale integration** (Cerebras) and **in-processor memory** (Graphcore) put the data on the die.
- **Processing-in-memory** (UPMEM) and **compute-in-memory** (Mythic) put small processors in the memory.
- **Deterministic compiler-scheduled execution** (Groq) removes arbitration by fixing the schedule at compile time.
- **Coarse-grained reconfigurable arrays** (SambaNova and the CGRA literature) hold configuration in the fabric instead of streaming instructions.
- **Systolic arrays** (Kung and Leiserson, 1978) eliminate fetch entirely by being fixed-function.
- **Dataflow machines** (MIT Tagged-Token, Manchester, 1980s) genuinely deleted the program counter and died because the token-matching store became its own bottleneck.

Apply three filters: full compute, genuine elimination of instruction supply, and speed. Almost everything falls out at the second. These designs move the bottleneck rather than remove it. Configuration-resident designs come closest, but their configuration is still read from a store.

The gap this document addresses: **nobody generates the operation.**

---

# Part 2. Lineage

Three earlier pieces of work by the author lead directly here. They are summarised in full so this document stands alone.

## 2.1 On temporal causation and scientific repeatability (2026-04)

The argument: what science demonstrates is not universal repeatability but something narrower: local stability. An experiment does not control all variables; it narrows the range of the important ones until differences fall below measurement precision. Since entropy increases monotonically, no state ever exactly recurs, so "repeating" an experiment means creating a similar state in a universe that has changed. Repeatability is an achievement of narrowing, not a proof of timelessness.

The paper distinguishes **time as a parameter**, where `t` appears in a function, from **time as causally active**, where outcomes depend intrinsically on when they occur. It notes honestly that Bell's theorem forecloses the strong version of this for quantum measurement, and settles on the modest claim that temporal structure may deserve more weight in measurement theory than a coordinate.

**What it contributes here.** The distinction between those two roles of time is itself the design thesis of this architecture. In a conventional processor, `t` is an index into a stored program: the machine looks up what to do at step `t`. In this machine, `t` is an argument to a function that produces what to do. Time stops indexing and starts causing.

It also carries a caution that applies directly to Part 6: determinism claims here are claims about local stability of a designed system, not about universal invariance. A machine can be exactly deterministic in its logical model and still drift in silicon.

## 2.2 What if memory were math? (concept artifact)

The proposal: rather than storing a bit and fetching it, compute the bit as a function of the current cycle. Each core holds a small parameter set and evaluates a function every cycle. Layering several functions across cycle positions gives a core a period equal to the number of layers, and within that period the output can be arbitrary.

Four consequences the artifact identified, all of which survive into this architecture:

1. **The cycle number is the address.** Another core reads data by sampling the grid at cycle `N`. There is no bus because there is nowhere else for the data to be.
2. **Read amplification.** A value read 1,000 times costs 1,000 bus traversals conventionally, or one parameter load plus 999 local evaluations here.
3. **Self-healing.** A core recomputing from parameters every cycle has no stored state to corrupt. A glitch at cycle 47 is gone at cycle 48.
4. **No cache coherency.** There are no copies to invalidate.

It also proposed reserving a fraction of cores as "temporal RAM" holding constant functions. That is a memory made of the same cells as the compute.

**What it contributes here.** This is the direct ancestor. Findings F13 and F15 are its self-healing and temporal-RAM proposals, corrected by testing. Its honest list of unknowns named write-heavy workloads, parameter injection bandwidth, and timing precision. That turned out to be exactly the right list, and F16 is the third item arriving as predicted.

## 2.3 Lateral mesh pipeline architecture (2026-03)

The proposal: rather than paying for silicon purity or duplicating hardware, treat a defective pipeline node as a traffic diversion. Route the instruction laterally into a neighbouring chain, complete the equivalent stage there, and return it to the origin chain via tagged addressing. Slack capacity in neighbours is the only redundancy, so no backup hardware is added.

The economic thesis: trade purity cost for routing overhead, and win when routing per node is cheaper than guaranteeing that node.

The paper flagged its own hard problems: shunt direction arbitration, keeping the defect-map routing table itself fault-tolerant, and a timing budget that likely demands asynchronous pipelining because diversion path lengths vary.

**What it contributes here.** The economic thesis holds and this architecture achieves it more cheaply, because a spare is reconfigured into the schedule rather than routed to. There is no tag, no routing table, no arbiter, and no variable-latency path. None of the flagged problems arise. See F14, which also records why the first attempt failed and what that revealed. Part 6 computes the crossover economics the paper asked for and never calculated.

---

# Part 3. Findings

Each item states the observation, the evidence, and the consequence for someone building something else. This part is written to be lifted out and used independently.

---

### F1 · The generator beats the table above a period of roughly 12 cycles

Storing a repeating control schedule costs storage proportional to the hyperperiod. Generating it from a difference cascade costs three registers and an adder, flat in period.

At a 105-cycle hyperperiod and 6 bits per entry, a table needs about 630 bits per lane, roughly 3,800 transistors of SRAM before the address decoder. The generator costs about 450 transistors and does not grow. Crossover near period 12.

**For others:** any design with a repeating per-cycle control pattern longer than about a dozen cycles should compute it rather than store it. This applies to address generation units, DMA descriptors, and FSM-driven accelerator schedules, none of which are this architecture.

---

### F2 · A guard that gates the current cycle must be combinational

**Found by bug.**

A predicate latched into a register reads the previous cycle's state. Any loop whose decision depends on the value just computed acts on stale information.

A self-halting accumulator with threshold 50 and a latched guard stopped at 63 instead of 56, exactly one write past the crossing. Collatz with a registered override returned 2 cycles for n=6 instead of 8, because each step decided on the parity of the value as it stood before the operation.

**The dangerous part is the failure mode.** Nothing errors. The machine produces plausible wrong answers indefinitely.

Repair: evaluate the predicate against live state in the same cycle. Cost measured at 3 FO4, which hid inside the multiply stage.

**For others:** predicates that gate the current cycle are comparators. Values that summarize history are accumulators. These are different circuits and conflating them is a silent-corruption bug.

---

### F3 · A one-sided guard can gate its own escape

**Found by bug.**

A guard with a single comparison sense deadlocks any unit whose starting state is on the wrong side of the threshold, because the guard disables the writes that would move it toward release.

Three lanes counting down from 3, 5 and 8 with a less-than guard at threshold 1 never moved. Each evaluates `start < 1` as false, so write-enable never asserted, so the state never decreased. Frozen at cycle zero.

Repair: provide both senses.

**For others:** any self-disabling predicate needs a reachability argument. Show that from every legal starting state, the release condition is attainable while the guard is still gating.

---

### F4 · A guard that disables a whole level fails silently, and it will happen twice

**Found by bug. Twice, in different code, three versions apart.**

A conditional wrapped around a hierarchy level's update can make that level inert while every downstream test still passes, because the machine degrades to a lower-order version of itself and lower-order behaviour is usually still plausible.

Occurrence one: `nd.append(L.D1 if not(fires and L.MASK) else L.D1)`. Both branches are identical, so the second difference never applied. The entire second level of a three-level hierarchy did nothing for a full version, and no test caught it because that version's test list had dropped the only demonstrator exercising it.

Occurrence two: `if s.ii > 1 and s.c % s.ii == 0`. At `ii = 1` the guard is false and the second difference never applies. Same shape, different codebase, found only because the battery was re-run.

**For others:** this is a class, not an accident. Write tests asserting that enabling each hierarchy level
changes the output, not merely that the output is correct. Correctness tests cannot catch inert levels, because a degree-1 result looks fine if you never check that it should be degree-2.

---

### F5 · Opcode numbering becomes load-bearing the moment a generator increments it

If an opcode field is produced by adding a constant, the reachable sequences are fixed by the encoding. In a 3-bit field, increment 4 gives period 2 and the pair is always `{x, x+4}`.

Under one ordering, ADD paired with SHL and could not pair with HOLD, so gating accumulation on and off was unreachable. Reordering so HOLD sat at 0000 and ADD at 1000 made `{HOLD, ADD}` a period-2 pair, verified as ADD, HOLD, ADD, HOLD.

**The deeper reading.** Opcode numbering is normally the most arbitrary decision in an instruction set. When it stops being arbitrary, the field is carrying something symbolic that the architecture wants to be numeric. Following that signal led to deleting the opcode field entirely, which removed ten mechanisms and improved the critical path 1.54x.

**For others:** treat a suddenly load-bearing encoding as a design smell pointing at a representation change, not as a constraint to satisfy.

---

### F6 · Closed-form execution is a reachability property, not a mode

Whether a unit's future is computable without simulation should be derived from the wiring, not declared. A unit is closed-form iff its transitive input cone contains no data-dependent source.

Static cone analysis over a 3-lane group correctly returned `{0, 1}`, excluding the lane whose coefficients are selected by a parity condition.

Closed-form units get three properties free: state at cycle `t` computable in one evaluation, coincidence times solvable by congruence, and data-independent timing. Making it a graph property lets a mixed machine hold those guarantees for the generated subset while data-dependent units run beside them. Verified: five lanes at periods {3,5,7,11,13}, three generated and two condition-driven, with the congruence solve over the generated subset still exact.

---

### F7 · Synchronization between generated units is a congruence solve, not a signaling problem

If unit `i` holds a given configuration when `(φᵢ + t) mod pᵢ = rᵢ`, asking when several units coincide is a system of congruences. The Chinese remainder theorem answers it before the machine runs.

Units at periods {3,5,7} with residues {1,4,2} meet at t=79, once per 105-cycle hyperperiod. Predicted by CRT, confirmed by exhaustive search.

**For others:** no barriers, no handshakes, no locks, no arbitration. A fetch-based machine cannot have this property at any price, because its future depends on instructions it has not read yet.

---

### F8 · Coprime periods are correct once schedules are generated, and wrong while they are stored

**A reversal. The earlier decision was right for its time and became wrong.**

Powers-of-two periods collapse the hyperperiod, minimizing table size. Once the schedule is generated, generator cost is flat in period, so a long hyperperiod is free capacity rather than a storage cost.

| Period set, 8 units | Hyperperiod |
|---|---|
| Powers of two {2,4,8,16,8,4,2,16} | 16 cycles |
| Coprime {3,5,7,11,13,17,19,23} | 111,546,435 cycles |

About 62 bits of phase and period state hold 111.5 million cycles of non-repeating schedule, near 1.8 million cycles of distinct behaviour per bit.

Cost: a non-power-of-two period needs a modulo comparator, since register width no longer supplies the wrap. Area, not latency.

**For others:** constraints inherited from a storage-based design must be re-derived, not carried, when the storage goes away.

---

### F9 · Data-dependent control must resolve beside the unit, not at a controller

Halving the latency to a distant decision-maker halves the penalty and changes nothing structural. Moving the decision itself is what flips the result.

Decomposing a 20-cycle round trip into read arbitration (6), decision logic (4), config write (6) and resync (4): a mailbox removing the first and third leaves every data-dependent workload still losing.

| Workload | Distant controller | Mailbox | Local decision |
|---|---|---|---|
| Binary search | 0.30x | 0.60x | 3.00x |
| Branchy parser | 0.40x | 0.80x | 4.00x |
| Quicksort partition | 0.35x | 0.70x | 3.50x |

Measured case: Collatz runs at exactly one cycle per step with local coefficient selection, verified against true trajectory length at n = 6, 7, 11, 27, 97, 871. The table above is modeled; only Collatz is measured.

---

### F10 · The schedule is recoverable. The data is not.

**A goal narrowed by measurement, after seven versions of overstating it.**

"Memory computed rather than stored" holds for control and fails for data.

| Quantity | Recoverable |
|---|---|
| FIR schedule, 1000 samples | 32,000 / 32,000 |
| FIR partial sums | 0 / 8,000 |
| Collatz schedule | 0 / 444 |
| Collatz trajectory | 0 / 111 |

Once a unit becomes condition-driven, even its control stops being a function of `t`.

What survives: a generated unit can answer the question "what was your value at `t−k`" by evaluating rather than recalling. Verified exact to 64 cycles of lookback from three registers. At depth 65,536 a shift register needs 65,536 registers and the generator still needs three.

**For others:** claims of the form "computed rather than stored" should specify which of control and data they cover. Most such claims, examined, cover control.

---

### F11 · Negative `t` is meaningful

Nothing in a closed-form schedule requires t ≥ 0. A degree-2 generator evaluated at t = −4 through 4 gives 3, 0, −1, 0, 3, 8, 15, 24, 35, with the backward half as valid as the forward.

A unit can run its schedule in reverse, exactly. That gives rollback at zero cost and reverse-stepping for debug, neither of which a fetched machine can do at any price, because it would have to un-fetch.

---

### F12 · Unification is not free, and the bill lands in wiring

Collapsing to a single cell type, where coefficients and correspondents are themselves cells, produces the clearest description of the machine and inflates cell count 2.9x.

An 8-tap FIR went from 8 lanes to 24 cells and Collatz from 1 to 6. The cause was specific: resources
that had been free within a lane, the delay pair and context bank, became separate cells. Restoring lane-internal resources while keeping general ports returned the counts to 8 and 1.

**For others:** distinguish the model that explains a machine from the model that synthesizes it. Both are published here for that reason.

---

### F13 · A closed-form unit cannot stay corrupted, given an immutable anchor

**From §2.2, then corrected by testing.**

A unit whose state is a closed-form function of `t` can detect and repair a bit flip by comparing against the evaluation. A bit flipped at cycle 50 in a degree-2 generator was detected and restored exactly, at a cost of one multiply-add.

**The correction, found by failing.** The first attempt scrubbed the register against itself and did not work, because evaluating at `t` on a stepped generator projects forward from the current cycle, not from the epoch. Self-healing requires an **immutable epoch anchor**: initial coefficients plus a cycle count, held separately and never updated.

That is better than the naive claim. Three registers need hardening instead of the whole machine, against triple modular redundancy's 3x on everything.

**Limit.** Condition-driven units have no closed form and no scrub. Corruption there is permanent, which is another reason F6 matters: it says exactly which parts of a machine are self-healing.

---

### F14 · Positional state blocks lateral substitution

**Found by bug, and it changed the architecture.**

A unit can be replaced by a spare only if every one of its inputs arrives through a configurable port. Any input hardwired to a physical neighbour makes position load-bearing and the unit irreplaceable.

Killing lane 3 of an 8-tap FIR and remapping to a spare failed. The partial-sum chain retargeted correctly, but the delay chain was hardwired to the west neighbour by index, so the spare received the wrong sample. Making the delay input a port fixed it: repair now costs **five coefficient copies and two reference retargets**, and the FIR is exact again.

**The economics §2.3 asked for.** Spares needed for 99% yield scale with the expected defect count
rather than array size, so area cost falls as the array grows.

| Lanes | Defects/lane | Spares for 99% | Area cost |
|---|---|---|---|
| 256 | 0.002 | 3 | 1.2% |
| 1,024 | 0.002 | 6 | 0.6% |
| 1,024 | 0.008 | 16 | 1.6% |
| 4,096 | 0.008 | 47 | 1.1% |

A 4,096-lane array survives 33 expected defects for 1.1% area. Redundancy scales sublinearly when substitution is a configuration write rather than a routing event.

**For others:** audit every input of a replaceable unit. One hardwired neighbour reference is enough to make a whole redundancy scheme fail, and it passes every functional test until you try to use it, because functional tests exercise a working machine.

---

### F15 · The non-computable residue lives in constant-function units

**From §2.2. Answers the question F10 raised.**

F10 established that data is not recoverable from `t` and must live somewhere. It lives in lanes running the identity: `A=1, B=0, D=0` holds a value indefinitely, and any lane in the group reads it through an ordinary port. Verified across six lanes and 20 cycles.

Cost, honestly: a 32-bit word costs roughly a lane against roughly 192 transistors of SRAM. The lane is also a compute unit, which is why the sensible form is a reservation.

Read amplification, for data rather than control:

| Reads of one value | Bus traversals | Load once, evaluate locally |
|---|---|---|
| 10 | 1,000 ns | 102 ns |
| 100 | 10,000 ns | 125 ns |
| 1,000 | 100,000 ns | 350 ns |

Crossover at two reads.

---

### F16 · Removing the fetch loop at level 1 reintroduces it at level 3

**The most important scaling result here, and it is negative.**

A machine whose lanes never fetch still has a controller that writes configurations. As group count rises, that controller serializes.

16 lanes per group, 256-cycle tiles, 8-cycle configuration write, one controller port:

| Groups | Lanes | Ideal MAC/cycle | Actual | Efficiency |
|---|---|---|---|---|
| 32 | 512 | 512 | 494 | 96.4% |
| 64 | 1,024 | 1,024 | 515 | **50.3%** |
| 128 | 2,048 | 2,048 | 528 | **25.8%** |
| 256 | 4,096 | 4,096 | 554 | **13.5%** |

The knee sits at exactly `tile / write_cost = 32` groups. Past it, adding hardware stops adding performance.

**Fix A, brute force:** more controller ports. Each doubling moves the knee one step and buys nothing structural.

**Fix B, on thesis:** a group's tile-to-tile configuration is itself a schedule, so generate it. One more degree-2 generator per group lets it compute its next K configurations and ask the controller only every K tiles.

| Groups | K=1 | K=16 | K=64 | K=256 |
|---|---|---|---|---|
| 128 | 26% | 97% | 97% | 100% |
| 512 | 7% | 90% | 90% | 100% |
| 1,024 | 4% | 55% | 86% | 100% |

**For others:** the von Neumann bottleneck is not a property of a level. It is a property of any level where one agent supplies control to many consumers. Removing it below relocates it above, and the repair is recursive. The cost of not applying it is invisible until group count crosses `tile / write_cost`.

---

### F17 · A recurrence cannot be pipelined, but it can be interleaved

`STATE ← A·STATE + …` has a loop-carried dependence, so adding pipeline stages converts a clock gain into an equal stall loss. The standard repairs are forwarding networks and speculation, neither of which this machine has.

**The repair was already in the design.** Rotate contexts. At cycle `t` a lane works on context `t mod P`, so a given context's next dependence is exactly P cycles away, which is exactly the pipeline depth. Zero stalls, no forwarding, no new mechanism. The four contexts specified for an unrelated reason support a four-stage pipeline precisely.

Three further changes reach 6 FO4 per stage: hold STATE in carry-save form so the carry never resolves inside the loop, removing the 5 FO4 carry-propagate add; take parity and LSB conditions free from carry-save (sum XOR carry at bit 0) with a 4 FO4 sign detector beside the datapath for the rest, so F2 survives; and use eight lanes per group instead of sixteen to halve the reference mux and its wire.

**Look-ahead striding**, for generated lanes only: `STATE(t+k) = Aᵏ·STATE(t) + D·(Aᵏ−1)/(A−1)`, which for the accumulate case A=1 is just `STATE(t) + k·D`. A closed-form lane advances k cycles per cycle, so pipeline depth becomes a stride rather than a penalty. This is Parhi's look-ahead transform for recursive filters applied to the generator. F6 says which lanes qualify.

---

### F18 · Removing the fetch loop removes the reason to clock high

Dynamic power per lane goes roughly as f·V², and voltage must rise with frequency, so power per lane goes roughly as f³ while throughput per lane goes as f. Under a fixed power budget, throughput scales as P/f². **Lowering the clock and widening the array wins until area binds.**

A von Neumann core cannot take this trade. It is latency-bound on a serial instruction stream, so it must clock high to finish that stream. This machine has no serial stream to be bound by.

Measured against a corrected FO4 calibration at 2x overhead for skew, jitter, setup/hold, latch insertion and wire RC:

| Process | FO4 (ps) | 13 FO4 stage | 6 FO4 stage | 4 GHz via |
|---|---|---|---|---|
| N5-class | 6 | 6.41 GHz | 13.89 GHz | current design |
| N7-class | 9 | 4.27 GHz | 9.26 GHz | current design |
| 16nm-class | 14 | 2.75 GHz | 5.95 GHz | pipelining + contexts |
| 28nm-class | 25 | 1.54 GHz | 3.33 GHz | neither |
| FPGA fabric | 180 | 0.21 GHz | 0.46 GHz | neither |

Sanity check: modern cores run 14 to 20 FO4 stages at 4 to 5 GHz on N5, and the N5 row agrees.

**The consequence reframes F17.** The pipelining does not buy a faster clock on a leading node, where 13 FO4 already clears 4 GHz. It buys 4 GHz on 16nm-class silicon, two process generations cheaper, which matters more because a first tapeout cannot afford N5.

---

### F19 · Area was never the constraint. Power is.

Under a 300 W budget on any node and any die size tested, the power ceiling on lane count is reached before the area ceiling, or the two are within a small factor.

| Node | Die mm² | Lanes by area | Lanes by power at 300 W |
|---|---|---|---|
| 16nm | 300 | 132,000 | 35,700 |
| N7 | 300 | 360,000 | 79,400 |
| N5 | 600 | 1,121,000 | 208,000 at 4 GHz |

This is the correct version of a claim made incorrectly for six versions. See §7.2.

**For others:** an architecture that deletes its front end has moved the constraint, not removed it. Know which resource binds before optimizing.

---

### F20 · The machine's own substrate needs no multiplier

**Measured after the multiplier had been in the design, uncosted, for six versions.**

Instrumenting multiplier demand across the whole battery, where "demand" means a coefficient that resists a two-term signed-digit encoding:

| Workload | Lane-cycles | Needing a real product | Rate |
|---|---|---|---|
| Squares, generator | 40 | 0 | **0%** |
| Cubes, generator | 40 | 0 | **0%** |
| Collatz | 111 | 0 | **0%** |
| Constant-function store | 120 | 0 | **0%** |
| 8-tap FIR, small taps | 240 | 0 | **0%** |
| 8-tap FIR, awkward taps | 240 | 150 | 62% |

**Every difference generator, accumulator, condition lane, constant-store lane and per-group configuration generator runs at zero multiplier demand.** `A=1` is a wire and `D` is an addend. The entire control substrate of this architecture is adders.

Only the data path multiplies, and only when a coefficient resists signed-digit encoding.

The multiplier entered in v0.4 to make a FIR run, was never costed (§7.2), and then silently set the power ceiling for every design after it.

---

### F21 · Split the lane, and the binding constraint flips back to area

A **cheap lane** restricts `A` to a mux over {0, 1, −1} and `B` to a two-term signed-digit form, so two shifts and an adder replace the multiplier. About 18,000 transistors against 41,200, and 0.055 pJ against 0.60. A **rich lane** keeps the full Booth-Wallace multiplier. A cheap lane needing a real product shunts operands to a rich partner and collects the result some cycles later.

**The shunt needs no arbiter.** Multiplier demand depends on configuration rather than data: whether a lane needs a product is known when its coefficients are written. So the shunt schedule is static, and F7 applies. Assign rich lane `r` to cheap lane `c` at a residue mod `p`, and collisions are answered by the Chinese remainder theorem before the machine runs. No queue, no tag, no backpressure.

This is the lateral shunt of §2.3 applied to **function** rather than **fault**, and the arbitration problem that paper flagged as open dissolves for the same reason it dissolved for defects in F14.

**Cost and effect**, N5-class, 600 mm², 300 W, 2 GHz:

| Mix | Lanes | TOP/s | True TMAC/s | Binds |
|---|---|---|---|---|
| All rich (v1.0) | 1,121,000 | 2,243 | **2,243** | area |
| 1 rich : 3 cheap | 1,941,000 | 3,882 | 971 | area |
| 1 rich : 9 cheap | 2,274,000 | 4,547 | 455 | area |
| 1 rich : 19 cheap | 2,411,000 | 4,823 | 241 | area |

**Two things must be read carefully here.**

A cheap lane performs an add and a shift, not a multiply-accumulate. Counting it as a MAC inflates the figure, so TOP/s and true TMAC/s are both given and they diverge sharply. **The split does not accelerate dense linear algebra**, which needs a product per lane per cycle and wants all-rich.

And the split flips the binding constraint. F19 established that power binds; with cheap lanes the power ceiling rises above the area ceiling and the machine becomes **area-bound again**. That is a regime change rather than a speedup, and it is the more valuable of the two results: in an area-bound regime throughput is purchased with die, which is a buyable resource, where power is not.

**For others:** cost every functional unit against the fraction of cycles that actually use it. A unit added to make one workload run can set the ceiling for every workload after it, and nothing in a functional test will say so.

---

### F22 · A function reading enclosing scope has undefined sensitivity

**Found in the RTL, and simulation and synthesis can disagree about it.**

The lane's port multiplexer was written as a Verilog function taking a select and reading `src_bus` from the enclosing module scope. Under a continuous assignment, the assign re-evaluates only when its **declared arguments** change. A moving source therefore freezes silently at whatever value it held when the select last changed.

The bug passed the multiply test, because that test's source was a constant. It failed the generator test, where the source moves every cycle. State advanced by 1 per cycle instead of by the generator value.

Repair: pass the bus in explicitly.

**For others:** any function used in a continuous assignment must take every signal it reads as an argument. This class of bug survives simulation whenever the hidden signal happens to be constant, which is exactly the easy test case.

---

### F23 · Predictability is the resource this architecture converts into throughput

**The pattern behind three separate findings, visible only once all three existed.**

- **Control** is free when it is a function of time (F1, F6).
- **Arithmetic** is free when the coefficient is small (F20).
- **Memory** is free when the address is affine (§4.6.1).

Each was found independently and each has the same shape: a knowable answer costs nothing, an unknowable one costs the full price. A conventional processor charges the same either way. A predicted branch and a mispredicted one both fetch, a cached load and a missed load both go through the same port, a multiply by one and a multiply by 65,537 both light the same tree.

**This machine bills for surprise.** That is the single sentence description of what it is, and it explains the entire good-at / bad-at table without reference to any mechanism.

**For others:** if a design has three independent "free when predictable" results, they are probably one result. Look for the shared resource before adding a fourth mechanism.

---

# Part 4. The Architecture

## 4.1 The lane

Every lane performs one operation, every cycle, forever:

```
STATE  ←  (A · STATE  +  B · C  +  D)  >>  E
```

There is no opcode, no decoder, and no program counter. Operations are coefficients. ADD is `A=1, D=k`. MULTIPLY is `A=0, B=a`. HOLD is `A=1` and the rest zero. SUBTRACT is `B=−1`. Multiply-accumulate is the native form.

The output shift `E` is mandatory, not optional: a pure multiply-accumulate cannot halve, so it cannot express Collatz, binary scaling, or fixed-point normalization.

## 4.2 Conditional ports

Each of the five coefficients is a **conditional port**: two sources, selected by one condition bit derived from STATE.

```
A = cond ? A₁ : A₀           (likewise B, C, D, E)
cond ∈ { zero, parity, negative, less-than, greater-equal, always }
```

Each source is one of: a literal, the lane's internal difference generator, the lane's own STATE, the lane's delay register, a west or east neighbour, any lane in the same group, or the group bus.

This is the guard of F2 generalized. It no longer gates the decision to write. It selects which coefficients a lane
uses, which is strictly more capability at the same 3 FO4.

## 4.3 Lane internals

| Element | Purpose |
|---|---|
| STATE bank, 4 contexts | Working values. Index generated. Also absorbs pipeline hazards (F17). |
| Delay pair SA, SB | Two-deep systolic delay line. **Its input is a port** (F14). |
| Difference generator | `v`, `d₁`, `d₂`, optional modulus, interval. Closed form `v(t) = v + d₁t + d₂t(t−1)/2`. |
| Condition unit | One comparator against a per-lane threshold. Combinational (F2). |
| Epoch anchor | Initial coefficients plus cycle count, immutable, ECC. Enables the F13 scrub. |
| Fused unit | **Cheap lane:** two-term signed-digit shift-add, carry-save accumulate, barrel shifter. **Rich lane:** full Booth-Wallace multiplier. Cheap lanes shunt to a rich partner on a static residue schedule (F20, F21). |

The generator's second difference must apply at interval 1. See F4.

## 4.4 Groups

A lane reaches its own internals, two neighbours, any lane in its group, and one group bus. Cross-group traffic uses boundary ports only, so wiring grows linearly in total lanes rather than quadratically.

| Lanes/group | Groups | Total lanes | Wires | vs full crossbar |
|---|---|---|---|---|
| 16 | 16 | 256 | 4,128 | 16x |
| 16 | 64 | 1,024 | 16,512 | 64x |

Each group carries its own degree-2 generator producing its next K configurations (F16).

## 4.5 The explanatory model

An equivalent formulation exists with exactly one cell type and nothing else:

```
STATE_i  ←  (A · STATE_i + B · C + D) >> E
```

where A, B, C, D and E are each a literal or a reference to another cell's STATE. Coefficients are cells. Correspondents are cells. Hierarchy levels are graph depth. The wiring is the entire program.

This explains the machine better than §4.1 and costs 2.9x the cells to run (F12). It is kept as a cross-check: anything the build target produces should be reproducible here with more cells.

## 4.6 How general-purpose is it?

Scored against what a sequential, flexible instruction processor actually needs:

Scored twice: before §4.6.1, and after the time-addressing results.

| Capability | v1.0 | v2.0 | Note |
|---|---|---|---|
| Turing completeness | Yes | **Yes** | |
| Arbitrary arithmetic | Yes | **Yes** | float and division still absent |
| Loops with computed exit | Yes | **Yes** | |
| Register file | Yes | **Yes** | constant-function lanes, F15 |
| Self-modifying behaviour | Yes | **Yes** | |
| **Arrays with computed index** | No | **Yes** | verified: arbitrary index, gather, `a[2i+1]`, negative |
| **Addressed memory** | No | **Partial** | ring store, address is a phase; N/2 if unscheduled |
| **Pointers, indirection** | No | **Partial** | free when affine, N/2 when not, never contended |
| **Call stack, subroutines** | No | **Partial** | verified LIFO on a lane chain; depth is physical |
| **Recursion** | No | **Partial** | bounded by chain depth; unbounded needs spill |
| **Function pointers, dispatch** | No | **Partial** | binary tree of conditions, log₂(N) cycles, no misprediction |
| Data-dependent branching | Partial | Partial | two outcomes per lane; N-way costs log₂(N) lanes |
| Sequential control flow | Partial | Partial | no jump to an arbitrary point |
| Context switch | Partial | Partial | fixed count, no save or restore |
| Dynamic code loading | Partial | Partial | configuration write, rate-bounded by F16 |
| Unpredictable branches | Poor | Poor | the fix is modelled, not measured, for these |
| Interrupts, preemption | No | No | preemption breaks the closed form for the whole cone |
| Virtual memory, protection | No | No | no address space to protect |

**7.25 / 18 = 40% → 10.75 / 18 = 60%.** Seven entries moved, none downward.

Two of the moves were verified rather than argued. A **LIFO stack** works on a lane chain: push takes the west neighbour, pop takes the east, and the direction is a condition bit, so a call and a return are one configuration rather than two. **N-way dispatch** is a binary tree of conditions, log₂(N) cycles deep, with no memory access and no misprediction. A jump table costs one indirect load on a CPU and 8 cycles here for 256 ways, and never mispredicts.

**Read the score honestly.** 60% is not "60% of a CPU". Half the remaining gap is interrupts and virtual memory, which a coprocessor is not supposed to have. Excluding those it scores 10.75 / 16 = 67%, and the three genuinely missing capabilities are unbounded recursion, arbitrary jumps, and unpredictable branches.

All three are the same complaint: **this machine wants to know where it is going.**

<details><summary>Original v1.0 scoring, kept for the record</summary>

| Capability | Status | What is missing |
|---|---|---|
| Turing completeness | **Yes** | nothing |
| Integer arithmetic | **Yes** | float, division |
| Loops with computed exit | **Yes** | nothing |
| Register file | **Yes** | costs ~7x SRAM per bit (F15) |
| Self-modifying behaviour | **Yes** | nothing |
| Data-dependent branching | Partial | two outcomes per lane per cycle, no N-way dispatch |
| Sequential control flow | Partial | no jump to an arbitrary point; the schedule is affine in `t` |
| Context switch | Partial | fixed count, no save or restore to memory |
| Dynamic code loading | Partial | costs a configuration write, rate-bounded by F16 |
| Unpredictable branches | Poor | 0.2–0.4x vs scalar measured before local decisions |
| **Addressed memory** | **No** | the entire mechanism |
| **Pointers, indirection** | **No** | `src` is a static 3-bit selector |
| Arrays with computed index | No | follows from indirection |
| Call stack, subroutines | No | no return address, no stack pointer |
| Recursion | No | follows from no stack |
| Function pointers, dispatch | No | follows from indirection |
| Interrupts, preemption | No | the schedule is time-driven; preemption breaks closed form |
| Virtual memory, protection | No | no address space to protect |

**7.2 of 18, about 40%.**

</details>

### The single gap

Eight of the nine failing entries reduce to one missing primitive: **indirection**, an address computed at run time and used to reach a value. Pointers need it. Arrays need it. A call stack needs it, because a return address is a pointer. Recursion needs a stack. Dispatch tables need it. Branchy code is mostly chasing indirect targets.

A processor's flexibility is not its instruction set. It is `load r1, [r2]`.

Weighted against a typical compiled instruction mix (35% arithmetic and logic, 30% load and store, 18% branch, 8% compare, 5% call and return, 4% move), the architecture covers about **56%** of a general instruction stream.

### What closing it would take

**Local indirection is reachable and half-designed.** F9 established that a correspondent can drive the `src` field. If a lane's source select comes from a computed value rather than a static configuration, the lane performs a gather over its group: eight entries at eight lanes per group, or sixty-four with a group crossbar, which is an indirectly addressed register file. The cost is a larger port multiplexer and a smaller closed-form cone, since a lane doing this leaves the generated set (F6) and gives up fast-forward, rendezvous and scrub.

**Global indirection is not reachable without reintroducing what the architecture exists to remove.** An arbitrary pointer needs an address space; an address space needs a memory array; a memory array needs a port that serializes. That is the von Neumann bottleneck by construction, and F16 already demonstrated it reappearing one level up when only the configuration path was centralized.

**The claim above that global indirection is unreachable is wrong.** It was drawn along the wrong axis. See §4.6.1.

## 4.6.1 An address is a time coordinate

**A correction. The boundary is not local versus global. It is predictable versus unpredictable.**

The argument that global indirection needs a serializing port assumes the data is **stored**. It is only true for stored data.

**Reading a generated sequence at an arbitrary index is free and fully parallel.** A generated lane's value at any `t` is closed form (F6), and negative `t` is meaningful (F11), so `array[i]` is `gen.at(i)`, one multiply-add. Verified exact across 200 indices from three registers, forwards and backwards.

The consequence a memory array cannot match: **N readers at N different indices, on the same cycle, are all served with no arbitration**, because each reader owns an evaluator. A memory array serializes precisely because one physical array faces many requesters. A generator has no such asymmetry.

**Affine indexing composes.** `a[2i+1]` is an index generator feeding an evaluation of a value generator, and the composition of two closed forms is closed form. Verified across 50 indices. Strided, reversed, blocked and skewed access are all affine and all free.

**Stored data can also be time-addressed.** Values rotating on a ring make element `k` appear at a given lane on cycle `−k mod N`: the address is a delay. Verified on an 8-element ring. No read port, no write port, no arbitration, no coherency protocol. This is delay-line memory, which is how the earliest stored-program machines worked, and it is a natural fit here because F7 already schedules by congruence.

**The corrected boundary:**

| Access pattern | Latency | Contention |
|---|---|---|
| Generated sequence, any index | 1 cycle | none |
| Affine `a[c₁i + c₀]` | 1 cycle | none |
| Stored, schedule known ahead | 0, phase-aligned | none |
| Stored, schedule unknown | N/2 average | none |
| Pointer chase `p = p->next` | N/2 per hop | none |

**Contention is none in every row.** Time addressing never serializes, because its cost is a wait rather than a queue. A memory array trades latency for contention; this trades contention for latency. Where the schedule is known before the access, phase alignment hides the latency completely.

The break is unpredictability, not scope.

### Coverage is a workload property, not an architecture property

The 56% figure above is a single number for something that is not a single number:

| Workload | Affine loads | Coverage |
|---|---|---|
| Dense linear algebra | 97% | **99%** |
| Signal processing, FFT, NTT | 95% | 98% |
| Stencils, convolution | 93% | 97% |
| Sorting, well-structured | 70% | 87% |
| Database scan and join | 55% | 80% |
| Graph traversal | 20% | 65% |
| Parsers, interpreters | 15% | 63% |
| Pointer-heavy object code | 10% | **60%** |

Coverage runs 60% to 99% depending on how much load traffic is affine.

**Revised ceiling.** This is not a machine that cannot do indirection. It is a machine whose indirection is free when the schedule is knowable and slow when it is not. That is the same shape as its arithmetic story, and the opposite of a conventional processor, where every access costs the same whether or not it was predictable.

Every design in Part 5 is still best deployed as a coprocessor beside a host that owns the unpredictable pointers. But the reason is latency on unpredictable access, not an inability to address.

## 4.7 What it is good and bad at

**Good:** dense linear algebra and GEMM inner loops, FIR and IIR filtering, convolution, stencils, number-theoretic transforms and modular arithmetic, constant-time cryptography, hard real-time with provable worst-case execution time, anything with a static affine schedule.

**Bad:** pointer chasing, since there is no addressed memory. Irregular per-element branching. Workloads whose schedule changes faster than K tiles. Anything needing more residue than constant-function lanes can hold.

---

# Part 5. The Designs

**Build instructions live in a companion file, `tgm0r-build-guide.md`.** This part describes what the designs are; that file describes how to make one.

Four configurations. TGM-0 is what to build first. The others follow from the same lane.

## 5.1 TGM-0r · the minimum viable machine

**This is the one to build.** One group, eight lanes, on a hobby FPGA. Everything the architecture claims can be demonstrated at this size, and nothing smaller can demonstrate defect remap.

| | |
|---|---|
| Lanes | **12** |
| 4 compute | FIR taps, arithmetic |
| 4 RAU | two reader pairs: arbitrary-index reads into a generated array |
| 2 ring | time-addressed store, address is a phase |
| 1 rich | the only full multiplier on the die |
| 1 spare | defect remap target, F14 |
| Datapath | 16-bit |
| Contexts | 2 |
| Generator | Degree 2 per lane, plus one group generator |
| Ports | 5 conditional, 8 sources each |
| Target | Lattice ECP5-25F, fully open toolchain. See `tgm0r-build-guide.md`. |
| Estimated | ~5,000 LUTs, 1 DSP block, 200 to 400 MHz |

**Nothing new is added to the lane.** The random-access unit is only a wiring pattern over the existing
lane: one lane computes `d₁·k + v`, a second adds `d₂·T(k)`. Index and triangular number are themselves generators. That the machine gains random access without gaining hardware is the strongest evidence that §4.6.1 describes a property of the architecture rather than a bolt-on.

**What it must demonstrate**, all verified in the 16-bit simulator:

| Test | Proves |
|---|---|
| Multiply 7×6 by duration | A product exists nowhere in the hardware |
| Squares to 40 terms | Degree-1 generator |
| Cubes to 12 terms | Degree-2 generator, and that F4 has not recurred |
| Self-halt at threshold 50 | Combinational guard, F2 |
| 4-tap FIR exact | Systolic chain, delay pair |
| **4-tap FIR after killing lane 2** | **Defect remap, F14. The test that finds bugs.** |
| Collatz at 6, 7, 11, 27 | Conditional ports selecting coefficients |
| Constant store and read | Residue store, F15 |
| **Read a generated array at 5 arbitrary indices** | **Time as address, §4.6.1** |
| **2-way simultaneous gather, different indices** | **No contention. An array cannot do this.** |
| **`a[2i+1]` by composition** | **Affine indexing is closed form** |
| **Ring rotation, address as phase** | **Stored data, time-addressed** |
| **Negative index** | **Reading before the array's own origin, F11** |

All sixteen verified. `final.py` runs them.

**One known limit at 16 bits.** Collatz(871) diverges, because its trajectory peaks at 190,996 against a 65,535 ceiling. That is a width limit, not a fault, and it is a useful demonstration of exactly that distinction. Use 24-bit if you want it.


## 5.2 TGM-1 and TGM-3 · the 2,048-lane die

Same lane count, different mix.

| | TGM-1, all rich | TGM-3, 1 rich : 3 cheap |
|---|---|---|
| Lanes | 2,048 | 2,048 |
| Transistors | 84.4M | **48.7M** |
| Power at 4 GHz | 4.92 W | **1.57 W** |
| TOP/s | 8.19 | 8.19 |
| True TMAC/s | **8.19** | 2.05 |

TGM-3 is not faster on dense multiply-accumulate and was never going to be. It is **2.2x cheaper in transistors and 2.9x cheaper in power for the same lane count**, which is what lets the full-scale version go wider under a fixed budget.

Both reach 100% efficiency at K=256, measured in the multi-group simulator:

| Configuration | Lanes | MAC/cycle | Efficiency | TOP/s at 4 GHz |
|---|---|---|---|---|
| 128 groups × 16, K=1 | 2,048 | 528 | 26% | 2.1 |
| 128 groups × 16, K=64 | 2,048 | 1,995 | 97% | 8.0 |
| **256 groups × 8, K=256** | **2,048** | **2,048** | **100%** | **8.2** |
| 512 groups × 8, K=256 | 4,096 | 4,096 | 100% | 16.4 |
| 1,024 groups × 8, K=256 | 8,192 | 8,192 | 100% | 32.8 |

## 5.3 TGM-2 and TGM-4 · full scale

N5-class, 600 mm², 300 W, deliberately clocked at **2 GHz** per F18.

| | TGM-2, all rich | TGM-4, 1 rich : 3 cheap |
|---|---|---|
| Lanes | 1,121,000 | **1,941,000** |
| TOP/s | 2,243 | **3,882** |
| True TMAC/s | **2,243** | 971 |
| TOP per watt | 7.5 | **12.9** |
| Binds on | area | area |
| Spares for 99% yield | 17,000 (1.5%) | 29,000 (1.5%) |

**TGM-4 delivers 1.7x the operations per second and 1.7x the operations per watt, at 0.43x the dense multiply-accumulate rate.**

Neither supersedes the other, so both stay. **TGM-2 for dense linear algebra.** **TGM-4 for anything where the machine's own substrate is a meaningful fraction of the work.** Per F20, that means every generator, accumulator, condition lane, constant-store lane and group configuration generator in the design.

## 5.4 TGM-5 · full scale, time-addressed

N5-class, 600 mm², 300 W, 2 GHz, 1 rich : 3 cheap, with one sixth of lanes reserved for random access.

| | |
|---|---|
| Total lanes | 1,941,000 |
| Compute lanes | 1,617,000 (5/6) |
| RAU and ring lanes | 324,000 (1/6) |
| Spares | 29,500 (1.5%) |
| Binds on | area |
| TOP/s | 3,235 |
| True TMAC/s | 809 |
| **Gather width** | **161,765 independent indices per 2 cycles** |
| Gather latency | 2 cycles, no arbitration, no queue |

The reservation costs 17% of throughput against TGM-4 and buys 161,765-way random access with zero contention. **A single-ported memory array serving that many readers would take 161,765 cycles and a queue. Here it takes two and neither.**

**The honest comparison.** An H100 delivers roughly 2,000 TOPS int8 dense. These are the same order of magnitude. This architecture is competitive on arithmetic density, not miraculous.

**On what the energy saving actually is.** Earlier versions of this document said the architecture removes instruction-supply energy but not arithmetic energy. That was written before F20 and F21 and is only two thirds right. Measured per 8-tap FIR output sample, 16nm-class:

| Design | Instruction | Arithmetic | Data | Total | vs vN |
|---|---|---|---|---|---|
| Scalar von Neumann | 39.0 | 7.92 | 13.80 | 60.7 pJ | 1.0x |
| TGM, all rich | 0.0 | 7.20 | 0.40 | 7.60 pJ | 8.0x |
| TGM + shunt, small taps | 0.0 | 0.44 | 0.40 | **0.84 pJ** | **72x** |
| TGM + shunt, awkward taps | 0.0 | 4.63 | 0.40 | 5.03 pJ | 12x |
| TGM + shunt + stride k=4 | 0.0 | 0.11 | 0.10 | 0.21 pJ | 289x |

The 8x from deleting the front end is what the original claim described. The further 9x from the shunt is arithmetic, so the claim was wrong as stated. The reason matters more than the correction.

**The shunt does not make a multiply cheaper.** A 32×32 product still costs 0.9 pJ when one is genuinely needed. What it removes is arithmetic the architecture had inflicted on itself. A von Neumann core computing a loop index spends 0.04 pJ on the add and 1.5 pJ telling itself to do it. The TGM before the shunt spent 0.9 pJ on that same index, because every lane carried a multiplier. That is **22x worse than the core it was replacing, on the arithmetic alone**, winning only on the front end. The shunt did not add a win. It removed a self-inflicted penalty introduced in v0.4 when the multiplier arrived uncosted and carried silently for six versions (§7.2).

**Two genuine arithmetic wins do exist, and neither is the shunt.**

**Coefficient specialization.** A FIR tap of 4 is a shift. A SIMD fused multiply-add runs the full tree regardless of operand value. For small or sparse coefficients this machine performs strictly less arithmetic for the same result, 16x on those operands. A fixed-function FMA unit cannot do that.

**Look-ahead striding.** `STATE(t+k) = STATE(t) + k·D` advances k steps in one operation, so a generated lane does 1/k the arithmetic for the same work. Restricted to the F6 cone.

**And for dense arbitrary-operand multiplication, nothing.** The shunt saves nothing, striding does not apply, and the original sentence holds exactly: the power-limited ceiling is arithmetic energy. GEMM on random matrices is the case where this architecture's advantage is the front end and only the front end.

The structural gain is real: no instruction cache, no decoders, no branch predictors, no register-file ports, no scheduler. On a conventional die that is most of the transistor budget. Here it is zero.

# Part 6. Evidence

## 6.1 Standard

**Measured** means the simulator against an independent reference, or algebra against exhaustive search.

FIR exact at 4, 8, 16, 32, 64 and 128 taps. Squares, cubes, multiply, alternating accumulate. Self-halt at threshold. Collatz at six values against true trajectory length. Phase Latin square. Coprime hyperperiod. Fast-forward against 1,000 stepped cycles. Closed-form cone against simulator behaviour. Congruence rendezvous against exhaustive search. Contexts. Self-healing scrub. Defect remap. Constant-function store. Multi-group scaling, validated against real lane simulation at 4, 8 and 16 lanes.

**Asserted** means chosen by the author: every von Neumann baseline instruction count, **every energy figure in this document** (they come from published per-operation tables, not from this design), all round-trip latency figures, all transistor counts, all FO4 estimates, all energy figures, and all behaviour above 8 lanes other than the FIR and the group-scaling model.

**Every performance ratio in this document divides a simulator number by a number the author chose.** The first number nobody chose will come from synthesis.

## 6.2 Battery

| Suite | Result |
|---|---|
| Build target, 17 tests | 17/17 |
| Recovered mechanisms, 6 tests | 6/6 |
| Explanatory model, 12 tests | 12/12 |
| Historical regression, 15 tests | 15/15 |
| Collatz | 5/6 (871 exceeds 16-bit range; exact at 24-bit) |

## 6.3 Reading the ratios

**Every `x` in this document is von Neumann divided by TGM**, for cycles and for energy alike. Above 1.0 means the TGM is better; below 1.0 means worse, which is why the four rows in F9's loss table read 0.2x to 0.4x.

**The baseline is weak and the reader should know by how much.** "A scalar core at 1 IPC" is a 1985 machine. Against what actually ships:

| Baseline | MAC/cycle | Cycles for 8-tap FIR, 1000 samples | vs 8 TGM lanes |
|---|---|---|---|
| Scalar, 1 IPC (the baseline used below) | 0.3 | 24,000 | 23.8x |
| Superscalar, 4 IPC, no SIMD | 1.3 | 6,000 | 5.9x |
| AVX2, 8-wide int32 | 16.0 | 500 | 0.5x |
| AVX-512, 16-wide int32 | 32.0 | 250 | **0.2x** |

**Against a real AVX-512 core, eight TGM lanes lose the FIR by about 2x.** Eight lanes against one modern core was never a fair comparison, in either direction.

**The comparison that is fair is per transistor.** One TGM lane is 41,200 transistors; one large out-of-order core is roughly 60 million of logic, excluding L2 and L3.

| Design | MAC/cycle | At equal transistor budget |
|---|---|---|
| AVX-512 core | 32 | 32 |
| TGM lanes | 1 | 1,456 |
| **Ratio** | | **46x** |

Both statements are true and they point opposite ways. Per core, a modern CPU beats eight TGM lanes. Per transistor, the TGM wins by roughly 46x. **The second is the honest headline**, and it is the one to quote.

**Energy survives the correction far better than cycles do.** SIMD amortizes instruction fetch across the vector width but still pays it; this machine pays zero.

| Design | Instruction | Arithmetic | Data | Total | vs TGM |
|---|---|---|---|---|---|
| Scalar, 1 IPC | 39.0 | 7.84 | 13.80 | 60.6 pJ | 72.2x |
| AVX2, 8-wide | 9.0 | 7.84 | 2.00 | 18.8 pJ | 22.4x |
| AVX-512, 16-wide | 6.0 | 7.84 | 1.10 | 14.9 pJ | **17.8x** |
| TGM + shunt, small taps | 0.0 | 0.44 | 0.40 | 0.84 pJ | 1.0x |

**17.8x against AVX-512 is the number worth defending**, not the 72x against a scalar core.

## 6.35 One energy claim, measured

Everything in the energy tables is a published per-operation figure applied to an operation count. One piece of it has now been measured directly, by synthesising both lane variants to gates.

| Width | Rich cells | Cheap cells | Ratio | Multiplier share of lane |
|---|---|---|---|---|
| 8 | 1,391 | 1,141 | 1.22x | 18% |
| 16 | 3,399 | 2,103 | 1.62x | 38% |
| 24 | 6,231 | 3,017 | 2.07x | 52% |
| 32 | 9,843 | 3,902 | **2.52x** | **60%** |

**This is a per-lane area ratio and the paper's 11x is a per-operation energy ratio. They measure different things, and earlier text conflated them.** The 2.52x figure includes registers, ports, the generator and the condition unit, all identical in both variants and all diluting the ratio. The per-operation claim may still hold; it has not been shown here.

**A negative result worth recording.** An RTL toggle census on the same two variants read 1.13x. That number is wrong, and the reason is instructive: a behavioural `pA * cur` is one signal in a VCD, so the dump records the product wire and none of the 1,296 gates inside the partial-product tree. **RTL toggle counting cannot measure a multiplier claim.** Gate-level simulation can, and `tgm0r-energy-measurement.md` gives the method.

## 6.4 Cycle comparison against the scalar baseline

Kept because the rest of this document quotes it. Divide by roughly 100 for an AVX-512 comparison, or read it as a per-transistor figure at 46x. Eight lanes, scalar core at 1 IPC:

| Workload | Cycle ratio |
|---|---|
| 3×3 stencil, 256² | 96.0x |
| Vector add, 8k | 31.9x |
| 8-tap FIR, 1000 samples | 25.8x |
| Dot product, 8k | 23.8x |
| Collatz (measured) | 11.0x |

Read these as order-of-magnitude indications. A modern core with wide fused multiply-add ties the FIR on throughput. The defensible claim is instruction supply: 26,000 instructions issued against 32 configuration writes and nothing in the steady state.

---


# Part 7. Errors

Every material error made during development, kept because the corrections were consistently better than the originals and because a reader deserves to know the failure rate.

## 8.1 Errors that changed the design

| Error | Correction | Where |
|---|---|---|
| Chain orientation reversed; a producer at a higher index was invisible to its consumer | Producers occupy lower indices, data flows west to east | F12 context |
| Guard latched instead of combinational; overshot by one write, silently | Guards are comparators, accumulators are registers | F2 |
| Guard with one comparison sense; deadlocked at cycle zero | Both senses required | F3 |
| Second-difference update wrapped in a guard that made it inert, twice | Assert that enabling each level changes its output | F4 |
| Delay chain hardwired to a physical neighbour; blocked all lateral substitution | Every input of a replaceable unit must be a port | F14 |
| Scrub attempted against the register being scrubbed | Self-healing needs an immutable epoch anchor | F13 |
| Multi-port controller modeled with one scalar busy time; showed identical efficiency at every port count | Independent servers | F16 |

## 8.2 Errors in the numbers

**Lane transistor count omitted the multiplier for six versions.** The figure of 320 transistors for an "ALU" was set when the arithmetic unit was an 8-bit adder plus NAND, and was never revised when multiply and multiply-accumulate arrived. Corrected:

| Element | Transistors |
|---|---|
| 32×32 Booth-Wallace multiplier | 25,000 (never counted) |
| Conditional ports, 5 × 2 sources × 8:1 × 32b | 5,000 |
| 4 contexts × 32b | 3,000 |
| Barrel shifter | 2,000 |
| Carry-save accumulate + final adder | 1,500 |
| Difference generator | 1,500 |
| Delay pair with ported input | 1,500 |
| Condition unit + sign detector | 800 |
| Epoch anchor + ECC | 900 |
| **Total** | **41,200** |

Previously claimed 2,720. **Error factor 15x.** Every absolute area figure before v1.0 was wrong. Relative lane counts between design variants are unaffected.

**FO4 calibration was ungrounded for nine versions.** "16 FO4 = 1 GHz" and "a 1.25x clock penalty" both appeared without derivation. Grounded in F18. The earlier 2 GHz target was pessimistic by about 3x.

**A yield conclusion contradicted its own table.** The claim that four spares rescues 1,024 lanes at a 0.008 defect rate was written directly beneath a table reading 8.8%. The correct figure is 16 spares, and the corrected result is better than the claimed one, since spares scale with expected defect count rather than array size.

## 8.3 What the error pattern says

Every failure was a specification error rather than an expressiveness error. Not once did a test fail because the architecture could not express something. Designs that are wrong usually fail the other way.

Three of the seven design errors were only findable by trying to break the machine rather than use it. Functional tests exercise a working machine, so they cannot find a redundancy scheme that does not work.

---

# Part 8. Prior Art and Position

The difference-cascade generator applied to **addresses** is well covered. Recursive units with modular adders generating quadratic sequences appear in turbo-code interleaver hardware. Address generation units carrying counters, state, masks and polynomials appear in scalar and vector processors. Coarse-grained reconfigurable arrays distribute address generation through the fabric. Compiler-scheduled deterministic execution without arbitration ships in tensor streaming processors.

What a shallow search did not surface: generating the **operation** rather than the address, and a condition unit selecting coefficients rather than opcodes. Two queries is not a clearance search.

**Position.** Applying the filters of full compute, genuine elimination of instruction supply, and speed, the field reduces to four categories. Fixed-function arrays eliminate fetch and are not universal alone. Configuration-resident designs (FPGA, CGRA) read configuration once rather than per cycle, are universal with a controller, and are fast. This is the crowded real category. Token-matching dataflow deleted the program counter in the 1980s and died on its matching store. Computed control is close to empty.

This is a variant within the configuration-resident category, distinguished by generating configuration rather than storing it. That is a narrow claim and a defensible one.

**On cryptography specifically.** The fused operation is a Barrett reduction in one instruction and a number-theoretic transform butterfly in two, which maps well onto lattice post-quantum schemes. But constant-time execution is already table stakes there. Serious NTT accelerators achieve it with fixed finite-state-machine schedules. The differentiator would have to be constant power rather than constant time, since every lane performs an identical operation and only operand values change. That is a measurement nobody has taken.

---

# Part 9. Open Threads

**Load-bearing.**
- Whether bounded local indirection (§4.6) is worth the closed-form guarantees it costs. This decides whether the machine stays a coprocessor or reaches DSP generality.
- Whether workloads decompose into a computable part plus a small non-computable residue. F10 narrowed this to control; the data half is unresolved and probably decides the architecture.
- Whether constant power follows from constant operation. This is the strongest remaining differentiation claim and it is untested.
- Where the recompute-versus-fetch crossover falls once wire energy is counted, not just arithmetic energy.

**Design.**
- Piecewise schedules. Tiled loop nests need prologue, steady state and epilogue, which one polynomial cannot cover. Candidate: coefficients emitted per tile with group windows aligned to tile boundaries.
- Two independent condition bits, giving four-way coefficient selection.
- Grid interconnect for 2D stencils. Everything built so far is a linear chain.
- Whether a compiler can find the schedule automatically. Affine scheduling under the polyhedral model produces exactly the map this machine wants, and today's compilers compute it and then discard it by expanding it into instruction bytes. Untested against this instruction set.

**Unbuilt.**
- Retrospective read (F10, F11) is derived but never exercised: a generated lane needing no delay line at all has not been simulated.
- Carry-save state and the 4-stage pipeline are timing analysis only, not implemented.

---

# Part 10. Files

**Every file below is in the repo and can be run.**

The repo is laid out as `sim/` (the current simulator and everything that runs against it), `analysis/` (costing and baselines), `versions/` (earlier simulators, kept because the regression and explanatory suites still run against them), `rtl/` (Verilog), and `docs/`. Run scripts from the repo root, for example `python3 sim/v9test.py`. The table below maps each file to the finding or figure it backs; those
marked as archaeology are earlier work kept because the regression suites still run against them.

| File | Contents |
|---|---|
| `sim/tgm7.py` | Reference simulator. **Golden reference for RTL.** |
| `sim/v9test.py` | 17-test acceptance battery |
| `sim/cpu.py` | Multi-group machine, F16 scaling |
| `analysis/maxmac.py` | TGM-2 maximum-throughput analysis, F19 |
| `sim/final.py` | **TGM-0r and TGM-5 acceptance battery, 16/16** |
| `sim/stack.py` | Stack and dispatch verification, §4.6 rescore |
| `sim/timeaddr.py` | Time-as-address tests, §4.6.1 |
| `analysis/general.py` | Capability scorecard against a general-purpose processor |
| `sim/rns.py` | Residue arithmetic, tested and rejected. Part 11. |
| `analysis/fairbase.py` | Corrected baselines: SIMD, per-transistor, energy. §6.3 |
| `analysis/energy.py` | Energy budget by bucket: instruction, arithmetic, data |
| `sim/shunt.py` | Multiplier demand census and split-lane costing, F20 and F21 |
| `rtl/tgm_lane.v` | **Synthesizable lane in Verilog.** Simulated, matches the reference |
| `rtl/tgm_group.v` | Twelve-lane interconnect. TGM-0r. |
| `rtl/tb_group.v` | FIR plus defect remap, both verified |
| `rtl/tb_lane.v` | Verilog testbench, **8 tests, 0 errors** under Icarus |
| `analysis/ghz4.py`, `analysis/calib.py` | Timing budget and FO4 calibration, F17 and F18 |
| `sim/legacy.py` | Self-healing scrub, defect remap, constant-function store |
| `versions/tgm6.py`, `versions/v8test.py` | One-cell explanatory model |
| `versions/tgm5.py` | Coefficient formulation, recoverability audit |
| `versions/tgm4.py`, `versions/regress.py`, `versions/collatz.py` | Correspondent, full regression, Collatz measurement |
| `versions/tgm3.py`, `versions/phase.py`, `versions/anti.py` | Phase and coprime periods, adversarial comparison |
| `versions/tgm2.py`, `versions/tgm.py`, `versions/corr.py`, `versions/audit.py` | Earlier simulators and analyses |
| `docs/tgm-v09-worklog.md` | Full unedited development log |

---

# Part 11. Lineage of Retired Ideas

Ideas that were wrong and did their job anyway.

**Residue number system arithmetic** was tested as a fix for the one energy bucket the shunt cannot touch: dense arbitrary-operand multiplication. Representing a value as residues over coprime moduli {251, 241, 239, 233} turns one 32-bit multiply into four independent 8-bit multiplies with no carry between channels. Multiplier energy goes as the square of width, so this is a **4.0x arithmetic saving, exact, with a shorter critical path**, and coprime moduli plus CRT reconstruction are already this architecture's native idiom (F7, F8).

It scored 4/6 on the battery and the two failures are structural, not marginal. Magnitude comparison, sign, and parity are not residue-local facts. A guard needs `STATE < THRESH` combinationally on live state (F2), and in residue form that requires full CRT reconstruction first, which costs more than the multiply it was meant to save. Collatz needs parity, which is invisible in any single channel.

**Rejected.** It buys 4x on arithmetic and costs the entire conditional-port mechanism. That mechanism took the capability score from 40% to 60% and flipped every data-dependent workload from a loss to a win.

It remains correct for a lane provably inside the F6 generated cone carrying no condition, which is exactly the rich lanes doing dense GEMM. That is a scoped future option, not a general one, and it is the only known candidate for the arithmetic bucket. Test: `rns.py`.

**Powers-of-two periods** were correct while schedules were stored and became wrong once they were generated. Holding that constraint is what made the generator-versus-table comparison legible in the first place.

**The symbolic opcode field** was the machine's centre for six versions. Its encoding turning load-bearing is what pointed at coefficients, which removed ten mechanisms and improved the clock 1.54x. The opcode had to exist to be discovered as unnecessary.

**Declared per-lane modes** were how closed-form guarantees were assigned before cone analysis derived them. The declaration was the right scaffolding for something that turned out to be computable.

**The spatial cascade** was mandatory for degree-2 sequences until the generator's second difference worked. It stopped being necessary because a bug got fixed, which is worth remembering: some architectural requirements are bugs in disguise.

---

# Part 12. The Source

The source is not reproduced here. It lives in the repo, where it can be run
rather than read, and where it stays correct when it changes.

| Want to | Run |
|---|---|
| See the machine work | `python3 sim/v9test.py` (17 tests) |
| See TGM-0r and TGM-5, random access included | `python3 sim/final.py` (16 tests) |
| Check the RTL against the reference | `iverilog -g2012 -o tb rtl/tgm_lane.v rtl/tgm_group.v rtl/tb_group.v && ./tb` |
| Check one lane on its own | `iverilog -g2012 -o tbl rtl/tgm_lane.v rtl/tb_lane.v && ./tbl` |
| Re-derive a number in Part 6 | the script named beside it in Part 10 |

`sim/tgm7.py` is the reference simulator and the golden reference the RTL is
checked against. `rtl/tgm_lane.v` and `rtl/tgm_group.v` are the synthesizable
lane and the twelve-lane interconnect. Part 10 maps every remaining file to the
finding or the figure it backs.
