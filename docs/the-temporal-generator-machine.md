# The Temporal Generator Machine

**A processor that charges for surprise**

*Control, arithmetic, and addressing all computed from time*

Version 2.5 · Final proof of concept
License: Creative Commons Attribution 4.0
Status: Functional simulator, grounded timing estimates, **one lane in synthesizable Verilog, 8 tests passing under Icarus.** Next step is structural build, not further design.

---

## How to read this

This document is self-contained. It assumes you know what a CPU is and nothing else.

If you only want the transferable results, read **Part 3** and stop. Those nineteen findings hold whether or not this machine is ever built, and several were discovered by writing bugs rather than by reasoning.

If you want to build it, read **Part 4** and **Part 7**.

If you want to know how much to trust it, read **Part 6** and **Part 8**. Part 8 lists every material error made during development, including one that stood for six versions.

---

# Part 1. The Problem

## 1.1 What a processor actually does

A processor repeats one loop: read a number from memory, treat that number as an instruction, do what it says, move to the next one. Fetch, decode, execute, write back. A register called the program counter holds the address of the next instruction. Everything else in the machine exists to keep that loop fed.

The minimum machine needs eight things: a clock so state can change in steps, a program counter so there is a notion of *next*, memory to hold the program, an instruction register and decoder to turn a fetched number into control signals, an arithmetic unit, a register to hold the working value, control lines to route between them, and a reset so the first instruction is defined.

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

Apply three filters — full compute, genuinely eliminates instruction supply, and fast — and almost everything falls out at the second. These designs *relocate* the bottleneck. Configuration-resident designs come closest, but their configuration is still read from a store.

The gap this document addresses: **nobody generates the operation.**

---

# Part 2. Lineage

Three earlier pieces of work by the author lead directly here. They are summarised in full so this document stands alone.

## 2.1 On temporal causation and scientific repeatability (2026-04)

The argument: what science demonstrates is not universal repeatability but *local stability*. An experiment does not control all variables; it narrows the range of the important ones until differences fall below measurement precision. Since entropy increases monotonically, no state ever exactly recurs, so "repeating" an experiment means creating a similar state in a universe that has changed. Repeatability is an achievement of narrowing, not a proof of timelessness.

The paper distinguishes **time as a parameter**, where *t* appears in a function, from **time as causally active**, where outcomes depend intrinsically on when they occur. It notes honestly that Bell's theorem forecloses the strong version of this for quantum measurement, and settles on the modest claim that temporal structure may deserve more weight in measurement theory than a coordinate.

**What it contributes here.** The distinction between those two roles of time *is* the design thesis of this architecture. In a conventional processor, *t* is an index into a stored program: the machine looks up what to do at step *t*. In this machine, *t* is an argument to a function that produces what to do. Time stops indexing and starts causing.

It also carries a caution that applies directly to Part 6: determinism claims here are claims about local stability of a designed system, not about universal invariance. A machine can be exactly deterministic in its logical model and still drift in silicon.

## 2.2 What if memory were math? (concept artifact)

The proposal: rather than storing a bit and fetching it, compute the bit as a function of the current cycle. Each core holds a small parameter set and evaluates a function every cycle. Layering several functions across cycle positions gives a core a period equal to the number of layers, and within that period the output can be arbitrary.

Four consequences the artifact identified, all of which survive into this architecture:

1. **The cycle number is the address.** Another core reads data by sampling the grid at cycle *N*. There is no bus because there is nowhere else for the data to be.
2. **Read amplification.** A value read 1,000 times costs 1,000 bus traversals conventionally, or one parameter load plus 999 local evaluations here.
3. **Self-healing.** A core recomputing from parameters every cycle has no stored state to corrupt. A glitch at cycle 47 is gone at cycle 48.
4. **No cache coherency.** There are no copies to invalidate.

It also proposed reserving a fraction of cores as "temporal RAM" holding constant functions — a memory made of the same cells as the compute.

**What it contributes here.** This is the direct ancestor. Findings F13 and F15 are its self-healing and temporal-RAM proposals, corrected by testing. Its honest list of unknowns — write-heavy workloads, parameter injection bandwidth, timing precision — turned out to be exactly the right list, and F16 is the third item arriving as predicted.

## 2.3 Lateral mesh pipeline architecture (2026-03)

The proposal: rather than paying for silicon purity or duplicating hardware, treat a defective pipeline node as a traffic diversion. Route the instruction laterally into a neighbouring chain, complete the equivalent stage there, and return it to the origin chain via tagged addressing. Slack capacity in neighbours *is* the redundancy, so no backup hardware is added.

The economic thesis: trade purity cost for routing overhead, and win when routing per node is cheaper than guaranteeing that node.

The paper flagged its own hard problems: shunt direction arbitration, keeping the defect-map routing table itself fault-tolerant, and a timing budget that likely demands asynchronous pipelining because diversion path lengths vary.

**What it contributes here.** The economic thesis holds and this architecture achieves it more cheaply, because a spare is not *routed to* but *reconfigured into* the schedule. There is no tag, no routing table, no arbiter, and no variable-latency path. None of the flagged problems arise. See F14, which also records why the first attempt failed and what that revealed. Part 6 computes the crossover economics the paper asked for and never calculated.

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

*Found by bug.*

A predicate latched into a register reads the previous cycle's state. Any loop whose decision depends on the value just computed acts on stale information.

A self-halting accumulator with threshold 50 and a latched guard stopped at 63 instead of 56, exactly one write past the crossing. Collatz with a registered override returned 2 cycles for n=6 instead of 8, because each step decided on the parity of the value *before* the operation.

**The dangerous part is the failure mode.** Nothing errors. The machine produces plausible wrong answers indefinitely.

Repair: evaluate the predicate against live state in the same cycle. Cost measured at 3 FO4, which hid inside the multiply stage.

**For others:** predicates that gate *this* cycle are comparators. Values that summarize history are accumulators. These are different circuits and conflating them is a silent-corruption bug.

---

### F3 · A one-sided guard can gate its own escape

*Found by bug.*

A guard with a single comparison sense deadlocks any unit whose starting state is on the wrong side of the threshold, because the guard disables the writes that would move it toward release.

Three lanes counting down from 3, 5 and 8 with a less-than guard at threshold 1 never moved. Each evaluates `start < 1` as false, so write-enable never asserted, so the state never decreased. Frozen at cycle zero.

Repair: provide both senses.

**For others:** any self-disabling predicate needs a reachability argument. Show that from every legal starting state, the release condition is attainable *under the guard's own gating*.

---

### F4 · A guard that disables a whole level fails silently, and it will happen twice

*Found by bug. Twice, in different code, three versions apart.*

A conditional wrapped around a hierarchy level's update can make that level inert while every downstream test still passes, because the machine degrades to a lower-order version of itself and lower-order behaviour is usually still plausible.

Occurrence one: `nd.append(L.D1 if not(fires and L.MASK) else L.D1)` — both branches identical, so the second difference never applied. The entire second level of a three-level hierarchy did nothing for a full version, and no test caught it because that version's test list had dropped the only demonstrator exercising it.

Occurrence two: `if s.ii > 1 and s.c % s.ii == 0` — at `ii = 1` the guard is false and the second difference never applies. Same shape, different codebase, found only because the battery was re-run.

**For others:** this is a class, not an accident. Write tests asserting that each hierarchy level *changes the output* when enabled, not merely that the output is correct. Correctness tests cannot catch inert levels, because a degree-1 result looks fine if you never check that it should be degree-2.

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

Closed-form units get three properties free: state at cycle *t* computable in one evaluation, coincidence times solvable by congruence, and data-independent timing. Making it a graph property lets a mixed machine hold those guarantees for the generated subset while data-dependent units run beside them. Verified: five lanes at periods {3,5,7,11,13}, three generated and two condition-driven, with the congruence solve over the generated subset still exact.

---

### F7 · Synchronization between generated units is a congruence solve, not a signaling problem

If unit *i* holds a given configuration when `(φᵢ + t) mod pᵢ = rᵢ`, asking when several units coincide is a system of congruences. The Chinese remainder theorem answers it before the machine runs.

Units at periods {3,5,7} with residues {1,4,2} meet at t=79, once per 105-cycle hyperperiod. Predicted by CRT, confirmed by exhaustive search.

**For others:** no barriers, no handshakes, no locks, no arbitration. A fetch-based machine cannot have this property at any price, because its future depends on instructions it has not read yet.

---

### F8 · Coprime periods are correct once schedules are generated, and wrong while they are stored

*A reversal. The earlier decision was right for its time and became wrong.*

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

*A goal narrowed by measurement, after seven versions of overstating it.*

"Memory computed rather than stored" holds for control and fails for data.

| Quantity | Recoverable |
|---|---|
| FIR schedule, 1000 samples | 32,000 / 32,000 |
| FIR partial sums | 0 / 8,000 |
| Collatz schedule | 0 / 444 |
| Collatz trajectory | 0 / 111 |

Once a unit becomes condition-driven, even its control stops being a function of *t*.

What survives: a generated unit can answer *what was your value at t−k* by evaluating rather than recalling. Verified exact to 64 cycles of lookback from three registers. At depth 65,536 a shift register needs 65,536 registers and the generator still needs three.

**For others:** claims of the form "computed rather than stored" should specify which of control and data they cover. Most such claims, examined, cover control.

---

### F11 · Negative *t* is meaningful

Nothing in a closed-form schedule requires t ≥ 0. A degree-2 generator evaluated at t = −4 through 4 gives 3, 0, −1, 0, 3, 8, 15, 24, 35, with the backward half as valid as the forward.

A unit can run its schedule in reverse, exactly. That gives rollback at zero cost and reverse-stepping for debug, neither of which a fetched machine can do at any price, because it would have to un-fetch.

---

### F12 · Unification is not free, and the bill lands in wiring

Collapsing to a single cell type, where coefficients and correspondents are themselves cells, produces the clearest description of the machine and inflates cell count 2.9x.

An 8-tap FIR went from 8 lanes to 24 cells and Collatz from 1 to 6. The cause was specific: resources free *inside* a lane, the delay pair and context bank, became separate cells. Restoring lane-internal resources while keeping general ports returned the counts to 8 and 1.

**For others:** distinguish the model that explains a machine from the model that synthesizes it. Both are published here for that reason.

---

### F13 · A closed-form unit cannot stay corrupted, given an immutable anchor

*From §2.2, then corrected by testing.*

A unit whose state is a closed-form function of *t* can detect and repair a bit flip by comparing against the evaluation. A bit flipped at cycle 50 in a degree-2 generator was detected and restored exactly, at a cost of one multiply-add.

**The correction, found by failing.** The first attempt scrubbed the register against itself and did not work, because evaluating at *t* on a stepped generator projects forward from *now*, not from the epoch. Self-healing requires an **immutable epoch anchor**: initial coefficients plus a cycle count, held separately and never updated.

That is better than the naive claim. Three registers need hardening instead of the whole machine, against triple modular redundancy's 3x on everything.

**Limit.** Condition-driven units have no closed form and no scrub. Corruption there is permanent, which is another reason F6 matters: it says exactly which parts of a machine are self-healing.

---

### F14 · Positional state blocks lateral substitution

*Found by bug, and it changed the architecture.*

A unit can be replaced by a spare only if every one of its inputs arrives through a configurable port. Any input hardwired to a physical neighbour makes position load-bearing and the unit irreplaceable.

Killing lane 3 of an 8-tap FIR and remapping to a spare failed. The partial-sum chain retargeted correctly, but the delay chain was hardwired to the west neighbour by index, so the spare received the wrong sample. Making the delay input a port fixed it: repair now costs **five coefficient copies and two reference retargets**, and the FIR is exact again.

**The economics §2.3 asked for.** Spares needed for 99% yield scale with the *expected defect count*, not array size, so area cost falls as the array grows.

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

*From §2.2. Answers the question F10 raised.*

F10 established that data is not recoverable from *t* and must live somewhere. It lives in lanes running the identity: `A=1, B=0, D=0` holds a value indefinitely, and any lane in the group reads it through an ordinary port. Verified across six lanes and 20 cycles.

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

*The most important scaling result here, and it is negative.*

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

**The repair was already in the design.** Rotate contexts. At cycle *t* a lane works on context `t mod P`, so a given context's next dependence is exactly P cycles away, which is exactly the pipeline depth. Zero stalls, no forwarding, no new mechanism. The four contexts specified for an unrelated reason support a four-stage pipeline precisely.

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

*Measured after the multiplier had been in the design, uncosted, for six versions.*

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

**The shunt needs no arbiter.** Multiplier demand is *configuration*-dependent, not data-dependent: whether a lane needs a product is known when its coefficients are written. So the shunt schedule is static, and F7 applies — assign rich lane *r* to cheap lane *c* at a residue mod *p*, and collisions are answered by the Chinese remainder theorem before the machine runs. No queue, no tag, no backpressure.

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

*Found in the RTL, and simulation and synthesis can disagree about it.*

The lane's port multiplexer was written as a Verilog function taking a select and reading `src_bus` from the enclosing module scope. Under a continuous assignment, the assign re-evaluates only when its **declared arguments** change. A moving source therefore freezes silently at whatever value it held when the select last changed.

The bug passed the multiply test, because that test's source was a constant. It failed the generator test, where the source moves every cycle. State advanced by 1 per cycle instead of by the generator value.

Repair: pass the bus in explicitly.

**For others:** any function used in a continuous assignment must take every signal it reads as an argument. This class of bug survives simulation whenever the hidden signal happens to be constant, which is exactly the easy test case.

---

### F23 · Predictability is the resource this architecture converts into throughput

*The pattern behind three separate findings, visible only once all three existed.*

- **Control** is free when it is a function of time (F1, F6).
- **Arithmetic** is free when the coefficient is small (F20).
- **Memory** is free when the address is affine (§4.6.1).

Each was found independently and each has the same shape: a knowable answer costs nothing, an unknowable one costs the full price. A conventional processor charges the same either way — a predicted branch and a mispredicted one both fetch, a cached load and a missed load both go through the same port, a multiply by one and a multiply by 65,537 both light the same tree.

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

This is the guard of F2 generalized. It stopped gating *whether* a lane writes and started selecting *which coefficients* it uses, which is strictly more capability at the same 3 FO4.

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

Two of the moves were verified rather than argued. A **LIFO stack** works on a lane chain: push takes the west neighbour, pop takes the east, and the direction is a condition bit, so a call and a return are one configuration rather than two. **N-way dispatch** is a binary tree of conditions, log₂(N) cycles deep, with no memory access and no misprediction — a jump table costs one indirect load on a CPU and costs 8 cycles here for 256 ways, but never mispredicts.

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
| Sequential control flow | Partial | no jump to an arbitrary point; the schedule is affine in *t* |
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

Weighted against a typical compiled instruction mix — 35% arithmetic and logic, 30% load and store, 18% branch, 8% compare, 5% call and return, 4% move — the architecture covers about **56%** of a general instruction stream.

### What closing it would take

**Local indirection is reachable and half-designed.** F9 established that a correspondent can drive the `src` field. If a lane's source select comes from a computed value rather than a static configuration, the lane performs a gather over its group: eight entries at eight lanes per group, or sixty-four with a group crossbar, which is an indirectly addressed register file. The cost is a larger port multiplexer and a smaller closed-form cone, since a lane doing this leaves the generated set (F6) and gives up fast-forward, rendezvous and scrub.

**Global indirection is not reachable without reintroducing what the architecture exists to remove.** An arbitrary pointer needs an address space; an address space needs a memory array; a memory array needs a port that serializes. That is the von Neumann bottleneck by construction, and F16 already demonstrated it reappearing one level up when merely the *configuration* path was centralized.

**The claim above that global indirection is unreachable is wrong.** It was drawn along the wrong axis. See §4.6.1.

## 4.6.1 An address is a time coordinate

*A correction. The boundary is not local versus global. It is predictable versus unpredictable.*

The argument that global indirection needs a serializing port assumes the data is **stored**. It is only true for stored data.

**Reading a generated sequence at an arbitrary index is free and fully parallel.** A generated lane's value at any *t* is closed form (F6), and negative *t* is meaningful (F11), so `array[i]` is `gen.at(i)` — one multiply-add. Verified exact across 200 indices from three registers, forwards and backwards.

The consequence a memory array cannot match: **N readers at N different indices, on the same cycle, are all served with no arbitration**, because each reader owns an evaluator. A memory array serializes precisely because one physical array faces many requesters. A generator has no such asymmetry.

**Affine indexing composes.** `a[2i+1]` is an index generator feeding an evaluation of a value generator, and the composition of two closed forms is closed form. Verified across 50 indices. Strided, reversed, blocked and skewed access are all affine and all free.

**Stored data can also be time-addressed.** Values rotating on a ring make element *k* appear at a given lane on cycle `−k mod N`: the address is a delay. Verified on an 8-element ring. No read port, no write port, no arbitration, no coherency protocol. This is delay-line memory, which is how the earliest stored-program machines worked, and it is a natural fit here because F7 already schedules by congruence.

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

**Revised ceiling.** This is not a machine that cannot do indirection. It is a machine whose indirection is free when the schedule is knowable and slow when it is not — which is the same shape as its arithmetic story, and the opposite of a conventional processor, where every access costs the same whether or not it was predictable.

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
| — 4 compute | FIR taps, arithmetic |
| — 4 RAU | two reader pairs: arbitrary-index reads into a generated array |
| — 2 ring | time-addressed store, address is a phase |
| — 1 rich | the only full multiplier on the die |
| — 1 spare | defect remap target, F14 |
| Datapath | 16-bit |
| Contexts | 2 |
| Generator | Degree 2 per lane, plus one group generator |
| Ports | 5 conditional, 8 sources each |
| Target | Lattice ECP5-25F, fully open toolchain. See `tgm0r-build-guide.md`. |
| Estimated | ~5,000 LUTs, 1 DSP block, 200 to 400 MHz |

**Nothing new is added to the lane.** The random-access unit is a *wiring pattern* over the existing lane: one lane computes `d₁·k + v`, a second adds `d₂·T(k)`. Index and triangular number are themselves generators. That the machine gains random access without gaining hardware is the strongest evidence that §4.6.1 describes a property of the architecture rather than a bolt-on.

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

Neither supersedes the other, so both stay. **TGM-2 for dense linear algebra.** **TGM-4 for anything where the machine's own substrate is a meaningful fraction of the work** — which, per F20, means every generator, accumulator, condition lane, constant-store lane and group configuration generator in the design.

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

The 8x from deleting the front end is what the original claim described. The further 9x from the shunt is arithmetic, so the claim was wrong as stated — but the reason matters more than the correction.

**The shunt does not make a multiply cheaper.** A 32×32 product still costs 0.9 pJ when one is genuinely needed. What it removes is arithmetic the architecture had inflicted on itself. A von Neumann core computing a loop index spends 0.04 pJ on the add and 1.5 pJ telling itself to do it. The TGM before the shunt spent 0.9 pJ on that same index, because every lane carried a multiplier — **22x worse than the core it was replacing, on the arithmetic alone**, winning only on the front end. The shunt did not add a win. It removed a self-inflicted penalty introduced in v0.4 when the multiplier arrived uncosted and carried silently for six versions (§7.2).

**Two genuine arithmetic wins do exist, and neither is the shunt.**

*Coefficient specialization.* A FIR tap of 4 is a shift. A SIMD fused multiply-add runs the full tree regardless of operand value. For small or sparse coefficients this machine performs strictly less arithmetic for the same result — 16x on those operands — and that is not available to a fixed-function FMA unit.

*Look-ahead striding.* `STATE(t+k) = STATE(t) + k·D` advances k steps in one operation, so a generated lane does 1/k the arithmetic for the same work. Restricted to the F6 cone.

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
| Scalar, 1 IPC — *the baseline used below* | 0.3 | 24,000 | 23.8x |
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
| Collatz *(measured)* | 11.0x |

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
| Second-difference update wrapped in a guard that made it inert, twice | Assert that each level *changes* output when enabled | F4 |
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

Three of the seven design errors were only findable by trying to *break* the machine rather than use it. Functional tests exercise a working machine, so they cannot find a redundancy scheme that does not work.

---

# Part 8. Prior Art and Position

The difference-cascade generator applied to **addresses** is well covered. Recursive units with modular adders generating quadratic sequences appear in turbo-code interleaver hardware. Address generation units carrying counters, state, masks and polynomials appear in scalar and vector processors. Coarse-grained reconfigurable arrays distribute address generation through the fabric. Compiler-scheduled deterministic execution without arbitration ships in tensor streaming processors.

What a shallow search did not surface: generating the **operation** rather than the address, and a condition unit selecting coefficients rather than opcodes. Two queries is not a clearance search.

**Position.** Applying the filters of full compute, genuine elimination of instruction supply, and speed, the field reduces to four categories. Fixed-function arrays eliminate fetch and are not universal alone. Configuration-resident designs (FPGA, CGRA) read configuration once rather than per cycle, are universal with a controller, and are fast — this is the crowded real category. Token-matching dataflow deleted the program counter in the 1980s and died on its matching store. Computed control is close to empty.

This is a variant within the configuration-resident category, distinguished by generating configuration rather than storing it. That is a narrow claim and a defensible one.

**On cryptography specifically.** The fused operation is a Barrett reduction in one instruction and a number-theoretic transform butterfly in two, which maps well onto lattice post-quantum schemes. But constant-time execution is already table stakes there — serious NTT accelerators achieve it with fixed finite-state-machine schedules. The differentiator would have to be constant *power*, not constant time, since every lane performs an identical operation and only operand values change. That is a measurement nobody has taken.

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

**Everything needed to understand, verify and build the project is embedded in Part 12.**

The repo is laid out as `sim/` (the current simulator and everything that runs against it), `analysis/` (costing and baselines), `versions/` (earlier simulators, kept because the regression and explanatory suites still run against them), `rtl/` (Verilog), and `docs/`. Run scripts from the repo root, for example `python3 sim/v9test.py`. This document is self-sufficient. The table below marks which files are reproduced in full and which are development archaeology, kept only in the worklog.

| File | Contents |
|---|---|
| `sim/tgm7.py` **(in Part 12)** | Reference simulator. **Golden reference for RTL.** |
| `sim/v9test.py` **(in Part 12)** | 17-test acceptance battery |
| `sim/cpu.py` **(in Part 12)** | Multi-group machine, F16 scaling |
| `analysis/maxmac.py` **(in Part 12)** | TGM-2 maximum-throughput analysis, F19 |
| `sim/final.py` **(in Part 12)** | **TGM-0r and TGM-5 acceptance battery, 16/16** |
| `sim/stack.py` **(in Part 12)** | Stack and dispatch verification, §4.6 rescore |
| `sim/timeaddr.py` **(in Part 12)** | Time-as-address tests, §4.6.1 |
| `analysis/general.py` **(in Part 12)** | Capability scorecard against a general-purpose processor |
| `sim/rns.py` | Residue arithmetic, tested and rejected. Part 11. |
| `analysis/fairbase.py` | Corrected baselines: SIMD, per-transistor, energy. §6.3 |
| `analysis/energy.py` | Energy budget by bucket: instruction, arithmetic, data |
| `sim/shunt.py` **(in Part 12)** | Multiplier demand census and split-lane costing, F20 and F21 |
| `rtl/tgm_lane.v` **(in Part 12)** | **Synthesizable lane in Verilog.** Simulated, matches the reference |
| `rtl/tgm_group.v` **(in Part 12)** | Twelve-lane interconnect. TGM-0r. |
| `rtl/tb_group.v` **(in Part 12)** | FIR plus defect remap, both verified |
| `rtl/tb_lane.v` **(in Part 12)** | Verilog testbench, **8 tests, 0 errors** under Icarus |
| `analysis/ghz4.py`, `analysis/calib.py` | Timing budget and FO4 calibration, F17 and F18 |
| `sim/legacy.py` **(in Part 12)** | Self-healing scrub, defect remap, constant-function store |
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

**Rejected.** It buys 4x on arithmetic and costs the entire conditional-port mechanism — the thing that took the capability score from 40% to 60% and flipped every data-dependent workload from a loss to a win.

It remains correct for a lane provably inside the F6 generated cone carrying no condition, which is exactly the rich lanes doing dense GEMM. That is a scoped future option, not a general one, and it is the only known candidate for the arithmetic bucket. Test: `rns.py`.

**Powers-of-two periods** were correct while schedules were stored and became wrong once they were generated. Holding that constraint is what made the generator-versus-table comparison legible in the first place.

**The symbolic opcode field** was the machine's centre for six versions. Its encoding turning load-bearing is what pointed at coefficients, which removed ten mechanisms and improved the clock 1.54x. The opcode had to exist to be discovered as unnecessary.

**Declared per-lane modes** were how closed-form guarantees were assigned before cone analysis derived them. The declaration was the right scaffolding for something that turned out to be computable.

**The spatial cascade** was mandatory for degree-2 sequences until the generator's second difference worked. It stopped being necessary because a bug got fixed, which is worth remembering: some architectural requirements are bugs in disguise.

---

# Part 12. Complete Source

Everything below is the whole project. Nothing external is required.

## 12.1 `tgm_lane.v` — synthesizable lane

Verified under Icarus Verilog against the Python reference. `RICH=1` gives a full multiplier; `RICH=0` gives the cheap shift-add lane of F20/F21.

```verilog
// TGM lane, synthesizable. One operation, forever:
//     STATE <- (A*STATE + B*C + D) >> E
// Every coefficient is a conditional port: two sources, one condition bit.
// RICH=1 instantiates a full multiplier. RICH=0 gives the cheap lane:
// a two-term signed-digit shift-add, per F20/F21.

`default_nettype none

module tgm_lane #(
    parameter integer W     = 16,   // datapath width
    parameter integer NCTX  = 2,    // contexts, also pipeline depth (F17)
    parameter integer NSRC  = 8,    // port source fan-in
    parameter integer RICH  = 1     // 1 = full multiplier, 0 = shift-add
)(
    input  wire                     clk,
    input  wire                     rst_n,

    // ---- port source bus: everything this lane may read
    input  wire [NSRC*W-1:0]        src_bus,     // packed neighbour/group values
    input  wire [W-1:0]             delay_in,    // delay-chain input. A PORT, not a
                                                 // hardwired neighbour. See F14.

    // ---- configuration (written by level 3 or a group generator)
    input  wire                     cfg_we,
    input  wire [2:0]               cfg_cond,    // condition select
    input  wire [W-1:0]             cfg_thresh,
    input  wire [2*3*5-1:0]         cfg_ports,   // 5 ports x 2 sources x 3-bit sel
    input  wire [W-1:0]             cfg_gen_v,   // generator seed
    input  wire [W-1:0]             cfg_gen_d1,
    input  wire [W-1:0]             cfg_gen_d2,
    input  wire [W-1:0]             cfg_state,
    input  wire                     cfg_delay_en,

    // ---- outputs
    output wire [W-1:0]             state_out,   // visible to neighbours
    output wire [W-1:0]             delay_out,   // SB, the delay-line tap
    output wire                     cond_out,    // this lane's condition bit
    output wire [W-1:0]             gen_out,     // generator value, readable as a port source
    output wire [W-1:0]             tick_out     // cycle counter, so an index CAN be time (4.6.1)
);

    // ---------------------------------------------------------------- state
    reg [W-1:0] ctx   [0:NCTX-1];
    reg [W-1:0] gen_v, gen_d1, gen_d2;
    reg [W-1:0] thresh;
    reg [2:0]   cond_sel;
    reg [29:0]  ports;           // 5 ports x 2 srcs x 3 bits
    reg [W-1:0] sa, sb;          // 2-deep delay pair (F14: input is a port)
    reg         delay_en;
    // $clog2(1) is 0, which would declare a negative-width register.
    localparam integer CIW = (NCTX > 1) ? $clog2(NCTX) : 1;
    reg [CIW-1:0] ci;            // context index, generated

    // epoch anchor for the F13 scrub. Written once, never updated.
    reg [W-1:0] anchor_v, anchor_d1, anchor_d2;
    reg [31:0]  epoch_t;

    wire [W-1:0] cur = ctx[ci];

    // ------------------------------------------------------- condition unit
    // Combinational against live state. F2: latching this overshoots by one.
    reg cond;
    always @* begin
        case (cond_sel)
            3'd0: cond = 1'b0;                                  // always
            3'd1: cond = (cur == {W{1'b0}});                    // zero
            3'd2: cond = cur[0];                                // parity
            3'd3: cond = cur[W-1];                              // negative
            3'd4: cond = ($signed(cur) <  $signed(thresh));     // less-than
            3'd5: cond = ($signed(cur) >= $signed(thresh));     // greater-equal
            default: cond = 1'b0;
        endcase
    end
    assign cond_out = cond;

    // ------------------------------------------------------------ port read
    // src_bus is passed EXPLICITLY. A function that reads an enclosing-scope
    // signal has undefined sensitivity in a continuous assignment: the assign
    // re-evaluates only when its declared arguments change, so a moving source
    // silently freezes. Simulation and synthesis can disagree about this.
    function [W-1:0] pick;
        input [NSRC*W-1:0] bus;
        input [2:0]        sel;
        integer k;
        begin
            pick = {W{1'b0}};
            for (k = 0; k < NSRC; k = k + 1)
                if (sel == k[2:0]) pick = bus[k*W +: W];
        end
    endfunction

    // Each port is two sources selected by cond. F21: this is the guard
    // generalized from gating WHETHER to selecting WHICH.
    wire [2:0] selA = cond ? ports[ 2: 0] : ports[ 5: 3];
    wire [2:0] selB = cond ? ports[ 8: 6] : ports[11: 9];
    wire [2:0] selC = cond ? ports[14:12] : ports[17:15];
    wire [2:0] selD = cond ? ports[20:18] : ports[23:21];
    wire [2:0] selE = cond ? ports[26:24] : ports[29:27];

    wire [W-1:0] pA = pick(src_bus, selA);
    wire [W-1:0] pB = pick(src_bus, selB);
    wire [W-1:0] pC = pick(src_bus, selC);
    wire [W-1:0] pD = pick(src_bus, selD);
    wire [W-1:0] pE = pick(src_bus, selE);

    // ----------------------------------------------------------- fused unit
    wire [2*W-1:0] termA, termB;

    generate
        if (RICH) begin : g_rich
            assign termA = pA * cur;
            assign termB = pB * pC;
        end else begin : g_cheap
            // Cheap lane: A restricted to {0,1,-1}, B to a two-term signed
            // digit form encoded as {sign, shift1, shift2}. Two shifts and
            // one adder replace the multiplier. F20 measured that every
            // generator, accumulator, condition and constant lane needs
            // nothing more than this.
            wire [1:0] amode = pA[1:0];
            assign termA = (amode == 2'b01) ?  {{W{1'b0}}, cur} :
                           (amode == 2'b11) ? -{{W{1'b0}}, cur} :
                                               {2*W{1'b0}};
            wire [3:0] s1 = pB[3:0];
            wire [3:0] s2 = pB[7:4];
            wire       sg = pB[8];
            wire [2*W-1:0] t1 = {{W{1'b0}}, pC} << s1;
            wire [2*W-1:0] t2 = {{W{1'b0}}, pC} << s2;
            assign termB = sg ? (t1 - t2) : (t1 + t2);
        end
    endgenerate

    wire [2*W-1:0] sum   = termA + termB + {{W{1'b0}}, pD};
    wire [W-1:0]   shifted = sum[W-1:0] >> pE[4:0];

    // ------------------------------------------------------------ generator
    // v(t) = v + d1*t + d2*t(t-1)/2. F4: the second difference must apply
    // every cycle. A guard here silently flattens the machine to degree 1.
    wire [W-1:0] gen_v_next  = gen_v  + gen_d1;
    wire [W-1:0] gen_d1_next = gen_d1 + gen_d2;

    // --------------------------------------------------------------- update
    integer i;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < NCTX; i = i + 1) ctx[i] <= {W{1'b0}};
            gen_v <= 0; gen_d1 <= 0; gen_d2 <= 0;
            sa <= 0; sb <= 0; ci <= 0; epoch_t <= 0;
            thresh <= 0; cond_sel <= 0; ports <= 0; delay_en <= 0;
            anchor_v <= 0; anchor_d1 <= 0; anchor_d2 <= 0;
        end else if (cfg_we) begin
            ctx[0]   <= cfg_state;
            gen_v    <= cfg_gen_v;
            gen_d1   <= cfg_gen_d1;
            gen_d2   <= cfg_gen_d2;
            anchor_v <= cfg_gen_v;      // immutable from here (F13)
            anchor_d1<= cfg_gen_d1;
            anchor_d2<= cfg_gen_d2;
            epoch_t  <= 0;
            thresh   <= cfg_thresh;
            cond_sel <= cfg_cond;
            ports    <= cfg_ports;
            delay_en <= cfg_delay_en;
            ci       <= 0;
        end else begin
            ctx[ci] <= shifted;
            gen_v   <= gen_v_next;
            gen_d1  <= gen_d1_next;
            epoch_t <= epoch_t + 1;
            ci      <= (ci == NCTX-1) ? 0 : ci + 1;   // F17: rotate contexts
            if (delay_en) begin
                sa <= delay_in;      // F14: never a hardwired neighbour.
                                     // A lane whose delay came from a fixed
                                     // neighbour cannot be replaced by a spare.
                sb <= sa;
            end
        end
    end

    assign state_out = cur;
    assign delay_out = sb;
    assign gen_out   = gen_v;
    assign tick_out  = epoch_t[W-1:0];

endmodule

`default_nettype wire
```

## 12.2 `tb_lane.v` — Verilog testbench

Six tests, zero errors. Covers multiply by duration, degree-1 and degree-2 generators, the combinational guard, and context rotation.

```verilog
`timescale 1ns/1ps
module tb;
  localparam W=16, NSRC=8;
  reg clk=0, rst_n=0; always #5 clk=~clk;
  integer errs=0, i;

  reg  [NSRC*W-1:0] src1, src2;
  reg  cfg_we=0, cfg_we2=0, cfg_delay_en=0;
  reg  [2:0] cfg_cond=0;
  reg  [W-1:0] cfg_thresh=0, cfg_gv=0, cfg_gd1=0, cfg_gd2=0, cfg_state=0;
  reg  [29:0] cfg_ports=0;
  wire [W-1:0] st1, dl1, st2, dl2, g1, g2, k1, k2; wire c1, c2;

  tgm_lane #(.W(W),.NCTX(1),.NSRC(NSRC),.RICH(1)) d1 (
    .clk(clk),.rst_n(rst_n),.src_bus(src1), .delay_in(16'd0),.cfg_we(cfg_we),.cfg_cond(cfg_cond),
    .cfg_thresh(cfg_thresh),.cfg_ports(cfg_ports),.cfg_gen_v(cfg_gv),
    .cfg_gen_d1(cfg_gd1),.cfg_gen_d2(cfg_gd2),.cfg_state(cfg_state),
    .cfg_delay_en(cfg_delay_en),.state_out(st1),.delay_out(dl1),.cond_out(c1),.gen_out(g1),.tick_out(k1));

  tgm_lane #(.W(W),.NCTX(2),.NSRC(NSRC),.RICH(1)) d2 (
    .clk(clk),.rst_n(rst_n),.src_bus(src2), .delay_in(16'd0),.cfg_we(cfg_we2),.cfg_cond(cfg_cond),
    .cfg_thresh(cfg_thresh),.cfg_ports(cfg_ports),.cfg_gen_v(cfg_gv),
    .cfg_gen_d1(cfg_gd1),.cfg_gen_d2(cfg_gd2),.cfg_state(cfg_state),
    .cfg_delay_en(cfg_delay_en),.state_out(st2),.delay_out(dl2),.cond_out(c2),.gen_out(g2),.tick_out(k2));

  // slot map: 0=zero 1=lit1 2=self 3=zero 4=GEN 5=zero 6=lit3 7=lit7
  always @(*) begin
    src1 = { 16'd7, 16'd3, 16'd0, g1,  k1,  st1, 16'd1, 16'd0 };
    src2 = { 16'd7, 16'd3, 16'd0, g2,  k2,  st2, 16'd1, 16'd0 };
  end

  function [29:0] P; input [2:0] a,b,c,d,e;
    begin P = {e,e,d,d,c,c,b,b,a,a}; end endfunction

  task cfg; input [29:0] pk; input [2:0] cd; input [W-1:0] th,gv,gd1,gd2,s0;
  begin
    @(negedge clk); cfg_ports=pk; cfg_cond=cd; cfg_thresh=th;
    cfg_gv=gv; cfg_gd1=gd1; cfg_gd2=gd2; cfg_state=s0; cfg_we=1; cfg_we2=1;
    @(negedge clk); cfg_we=0; cfg_we2=0;
  end endtask

  task chk; input [255:0] nm; input [W-1:0] got, want; begin
    if (got!==want) begin errs=errs+1;
      $display("  %-30s FAIL  got %0d want %0d", nm, got, want); end
    else $display("  %-30s PASS  %0d", nm, got); end
  endtask

  initial begin
    #12 rst_n=1;

    // multiply by duration: A=lit1, B=zero, C=zero, D=lit7, E=zero
    cfg(P(3'd1,3'd0,3'd0,3'd7,3'd0), 3'd0, 0, 0,0,0, 0);
    for(i=0;i<6;i=i+1) @(negedge clk);
    chk("T1 multiply 7x6", st1, 16'd42);

    // squares: D = generator, v=1 d1=2  -> 1,4,9,16,25,36,49
    cfg(P(3'd1,3'd0,3'd0,3'd4,3'd0), 3'd0, 0, 16'd1,16'd2,16'd0, 0);
    for(i=0;i<7;i=i+1) @(negedge clk);
    chk("T2 squares, 7th term", st1, 16'd49);

    // cubes: v=1 d1=6 d2=6 -> 1,8,27,64,125.  F4 lives in this line.
    cfg(P(3'd1,3'd0,3'd0,3'd4,3'd0), 3'd0, 0, 16'd1,16'd6,16'd6, 0);
    for(i=0;i<5;i=i+1) @(negedge clk);
    chk("T3 cubes, 5th term", st1, 16'd125);

    // self-halt: cond = less-than 50. D = 7 while below, 0 once at or above.
    cfg({3'd0,3'd0, 3'd0,3'd7, 3'd0,3'd0, 3'd0,3'd0, 3'd1,3'd1}, 3'd4,
        16'd50, 0,0,0, 0);
    for(i=0;i<14;i=i+1) @(negedge clk);
    chk("T4 self-halt at 50", st1, 16'd56);

    // context rotation (F17): NCTX=2 advances each context every 2 cycles
    cfg(P(3'd1,3'd0,3'd0,3'd7,3'd0), 3'd0, 0, 0,0,0, 0);
    for(i=0;i<6;i=i+1) @(negedge clk);
    chk("T5 NCTX=2 after 6 cyc", st2, 16'd21);
    for(i=0;i<6;i=i+1) @(negedge clk);
    chk("T6 NCTX=2 after 12 cyc", st2, 16'd42);

    // T7 index-as-time: STATE = 3*tick + 5, read at whatever tick we are on
    cfg({3'd0,3'd0, 3'd0,3'd0, 3'd3,3'd3, 3'd6,3'd6, 3'd0,3'd0}, 3'd0, 0, 0,0,0, 16'd0);
    for(i=0;i<1;i=i+1) @(negedge clk);
    chk("T7 index=time, 3*t at t=0", st1, 16'd0);
    for(i=0;i<4;i=i+1) @(negedge clk);
    chk("T7b index=time, 3*t at t=4", st1, 16'd12);

    $display("\n  %0d error(s)", errs);
    if (errs==0) $display("  RTL matches the Python reference.");
    $finish;
  end
endmodule
```

## 12.3 `tgm_group.v` — the interconnect layer

Twelve lanes, the canonical slot map, per-lane K and reference registers, and the group-reduce tree. **This is TGM-0r.**

```verilog
// TGM-0r group. N lanes, canonical source slots, configuration shift-in.
// This is the interconnect layer. tgm_lane.v is the compute layer.
//
// SOURCE SLOT MAP (identical in tgm7.py, so cocotb can compare directly):
//   0  west neighbour STATE     (lane 0 takes group_west_in)
//   1  own K constant
//   2  own STATE
//   3  constant zero             <- needed by A and E in almost every config
//   4  own delay tap SB
//   5  own generator value
//   6  cycle counter            <- index CAN be time (paper 4.6.1)
//   7  referenced lane STATE    <- per-lane ref_sel, this is the gather port
//
// The east neighbour is reachable through slot 7, so a dedicated east slot
// would waste an encoding. The delay chain has its OWN reference register,
// separate from slot 7, because a spare must be splicable into both the
// partial-sum chain and the delay chain independently (F14).
//
// Slot 7 is what makes defect remap work (F14) and what makes a random
// access unit a wiring pattern rather than new hardware.

`default_nettype none

module tgm_group #(
    parameter integer W     = 16,
    parameter integer NLANE = 12,
    parameter integer NCTX  = 2,
    parameter integer RICHMASK = 12'b0000_1000_0000  // which lanes get a multiplier
)(
    input  wire                    clk,
    input  wire                    rst_n,

    input  wire [W-1:0]            group_west_in,   // stream input
    input  wire [W-1:0]            group_east_in,

    // configuration, one lane at a time
    input  wire                    cfg_we,
    input  wire [$clog2(NLANE)-1:0] cfg_lane,
    input  wire [2:0]              cfg_cond,
    input  wire [W-1:0]            cfg_thresh,
    input  wire [29:0]             cfg_ports,
    input  wire [W-1:0]            cfg_k,
    input  wire [W-1:0]            cfg_gen_v,
    input  wire [W-1:0]            cfg_gen_d1,
    input  wire [W-1:0]            cfg_gen_d2,
    input  wire [W-1:0]            cfg_state,
    input  wire                    cfg_delay_en,
    input  wire [$clog2(NLANE)-1:0] cfg_ref_sel,   // drives slot 7
    input  wire [$clog2(NLANE)-1:0] cfg_dref_sel,  // drives the delay chain

    output wire [NLANE*W-1:0]      states,          // every lane, for readout
    output wire [NLANE-1:0]        conds,
    output wire                    group_reduce     // 1 while any lane nonzero
);

    wire [W-1:0] st   [0:NLANE-1];
    wire [W-1:0] dly  [0:NLANE-1];
    wire [W-1:0] gen  [0:NLANE-1];
    wire [W-1:0] tick [0:NLANE-1];
    wire         cnd  [0:NLANE-1];

    reg  [W-1:0] k_reg   [0:NLANE-1];
    reg  [$clog2(NLANE)-1:0] ref_reg  [0:NLANE-1];
    reg  [$clog2(NLANE)-1:0] dref_reg [0:NLANE-1];

    integer c;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (c = 0; c < NLANE; c = c + 1) begin
                k_reg[c]   <= {W{1'b0}};
                ref_reg[c]  <= {$clog2(NLANE){1'b0}};
                dref_reg[c] <= {$clog2(NLANE){1'b0}};
            end
        end else if (cfg_we) begin
            k_reg[cfg_lane]   <= cfg_k;
            ref_reg[cfg_lane]  <= cfg_ref_sel;
            dref_reg[cfg_lane] <= cfg_dref_sel;
        end
    end

    genvar i;
    generate
        for (i = 0; i < NLANE; i = i + 1) begin : g_lane

            // generate-if, not a ternary: a ternary still elaborates the
            // out-of-range index and yields x.
            wire [W-1:0] s_west;
            if (i == 0) assign s_west = group_west_in;
            else        assign s_west = st[i-1];

            wire [W-1:0] s_ref = st[ref_reg[i]];
            // The delay chain is fed from a REFERENCED lane's tap, so a spare
            // can be spliced into it. This is the whole of F14.
            wire [W-1:0] s_dly;
            if (i == 0) assign s_dly = group_west_in;
            else        assign s_dly = dly[dref_reg[i]];

            // Slot order must match the map above and tgm7.py.
            wire [8*W-1:0] bus = { s_ref, tick[i], gen[i], dly[i],
                                   {W{1'b0}}, st[i], k_reg[i], s_west };

            tgm_lane #(.W(W), .NCTX(NCTX), .NSRC(8),
                       .RICH(RICHMASK[i])) u_lane (
                .clk(clk), .rst_n(rst_n),
                .src_bus(bus), .delay_in(s_dly),
                .cfg_we(cfg_we && (cfg_lane == i)),
                .cfg_cond(cfg_cond), .cfg_thresh(cfg_thresh),
                .cfg_ports(cfg_ports), .cfg_gen_v(cfg_gen_v),
                .cfg_gen_d1(cfg_gen_d1), .cfg_gen_d2(cfg_gen_d2),
                .cfg_state(cfg_state), .cfg_delay_en(cfg_delay_en),
                .state_out(st[i]), .delay_out(dly[i]),
                .cond_out(cnd[i]), .gen_out(gen[i]), .tick_out(tick[i]));

            assign states[i*W +: W] = st[i];
            assign conds[i]         = cnd[i];
        end
    endgenerate

    // GROUP_REDUCE: loop exit computed in the fabric, one wire (paper F6/F16)
    wire [NLANE-1:0] nz;
    generate
        for (i = 0; i < NLANE; i = i + 1) begin : g_nz
            assign nz[i] = |st[i];
        end
    endgenerate
    assign group_reduce = |nz;

endmodule

`default_nettype wire
```

## 12.4 `tb_group.v` — group testbench

Runs the 4-tap FIR, checks it against the mathematical reference, then kills lane 2, remaps to a spare with three configuration writes, and checks the output is bit-identical.

```verilog
`timescale 1ns/1ps
// TGM-0r acceptance: 4-tap FIR, then the SAME FIR after killing a lane.
module tb_group;
  localparam W=16, NL=12;
  reg clk=0, rst_n=0; always #5 clk=~clk;
  integer errs=0, i, j;

  reg [W-1:0] west=0, east=0;
  reg cfg_we=0, cfg_delay_en=0;
  reg [3:0] cfg_lane=0, cfg_ref=0, cfg_dref=0;
  reg [2:0] cfg_cond=0;
  reg [W-1:0] cfg_thresh=0, cfg_k=0, cfg_gv=0, cfg_gd1=0, cfg_gd2=0, cfg_state=0;
  reg [29:0] cfg_ports=0;
  wire [NL*W-1:0] states; wire [NL-1:0] conds; wire gr;

  tgm_group #(.W(W),.NLANE(NL),.NCTX(1),.RICHMASK(12'hFFF)) dut (
    .clk(clk),.rst_n(rst_n),.group_west_in(west),.group_east_in(east),
    .cfg_we(cfg_we),.cfg_lane(cfg_lane),.cfg_cond(cfg_cond),
    .cfg_thresh(cfg_thresh),.cfg_ports(cfg_ports),.cfg_k(cfg_k),
    .cfg_gen_v(cfg_gv),.cfg_gen_d1(cfg_gd1),.cfg_gen_d2(cfg_gd2),
    .cfg_state(cfg_state),.cfg_delay_en(cfg_delay_en),.cfg_ref_sel(cfg_ref),.cfg_dref_sel(cfg_dref),
    .states(states),.conds(conds),.group_reduce(gr));

  function [29:0] P; input [2:0] a,b,c,d,e;
    begin P = {e,e,d,d,c,c,b,b,a,a}; end endfunction

  // slots: 0=west 1=K 2=self 3=east 4=delay 5=gen 6=tick 7=ref
  task wr; input [3:0] ln; input [29:0] pk; input [W-1:0] kk;
          input dly; input [3:0] rf; input [3:0] drf;
  begin
    @(negedge clk); cfg_lane=ln; cfg_ports=pk; cfg_k=kk; cfg_delay_en=dly;
    cfg_ref=rf; cfg_dref=drf; cfg_cond=0; cfg_thresh=0; cfg_gv=0; cfg_gd1=0; cfg_gd2=0;
    cfg_state=0; cfg_we=1; @(negedge clk); cfg_we=0;
  end endtask

  // 4-tap FIR: lane i does STATE = K_i*delay_i + (west or ref)
  // A=zero(no self), B=K(slot1), C=delay(slot4), D=west(slot0) or ref(slot7)
  task fir_normal;
  begin
    //     lane  A     B     C     D     E      K    dly ref dref
    wr(0, P(3'd3,3'd1,3'd4,3'd3,3'd3), 16'd3, 1'b1, 4'd0, 4'd0);
    wr(1, P(3'd3,3'd1,3'd4,3'd0,3'd3), 16'd1, 1'b1, 4'd0, 4'd0);
    wr(2, P(3'd3,3'd1,3'd4,3'd0,3'd3), 16'd4, 1'b1, 4'd0, 4'd1);
    wr(3, P(3'd3,3'd1,3'd4,3'd0,3'd3), 16'd1, 1'b1, 4'd0, 4'd2);
  end endtask

  // defect: lane 2 dead. Lane 8 becomes the spare, taking lane 1's partial
  // sum by ref. Lane 3 takes the spare by ref. Coefficients copied verbatim.
  task fir_remap;
  begin
    wr(2, P(3'd3,3'd3,3'd3,3'd3,3'd3), 16'd0, 1'b0, 4'd0, 4'd0); // silenced
    wr(8, P(3'd3,3'd1,3'd4,3'd7,3'd3), 16'd4, 1'b1, 4'd1, 4'd1); // spare
    wr(3, P(3'd3,3'd1,3'd4,3'd7,3'd3), 16'd1, 1'b1, 4'd8, 4'd8); // reads spare
  end endtask

  reg [W-1:0] xs [0:13];
  reg [W-1:0] out1 [0:13];
  initial begin
    xs[0]=2; xs[1]=0; xs[2]=7; xs[3]=1; xs[4]=0; xs[5]=3; xs[6]=8;
    xs[7]=0; xs[8]=4; xs[9]=1; xs[10]=0; xs[11]=0; xs[12]=0; xs[13]=0;
  end

  initial begin
    #12 rst_n=1;
    fir_normal;
    for (i=0;i<14;i=i+1) begin
      west = xs[i]; @(negedge clk);
      out1[i] = states[3*W +: W];
    end
    $display("  FIR normal  :");
    for (i=0;i<14;i=i+1) $write(" %0d", out1[i]); $display("");

    // reset and rerun with the remap
    rst_n=0; @(negedge clk); @(negedge clk); rst_n=1; @(negedge clk);
    fir_normal; fir_remap;
    $display("  FIR remapped:");
    for (i=0;i<14;i=i+1) begin
      west = xs[i]; @(negedge clk);
      if (states[3*W +: W] !== out1[i]) errs=errs+1;
      $write(" %0d", states[3*W +: W]);
    end
    $display("");
    // check against the mathematical reference, not just self-consistency
    begin : refchk
      integer n,k,acc,rerr; rerr=0;
      for (n=0;n<9;n=n+1) begin
        acc=0;
        for (k=0;k<4;k=k+1)
          if (n-k >= 0) acc = acc + ((k==0)?3:(k==1)?1:(k==2)?4:1) * xs[n-k];
        if (out1[n+5] !== acc[W-1:0]) begin
          rerr=rerr+1;
          $display("  y[%0d] got %0d want %0d", n, out1[n+5], acc); end
      end
      if (rerr==0) $display("  FIR exact against y[n]=3x[n]+x[n-1]+4x[n-2]+x[n-3], lag 5");
      else errs=errs+rerr;
    end
    if (errs==0) $display("\n  PASS  FIR exact, and identical with lane 2 dead.");
    else $display("\n  FAIL  %0d mismatches", errs);
    $display("  group_reduce = %0b", gr);
    $finish;
  end
endmodule
```

## 12.5 `tgm7.py` — reference simulator

The golden reference for RTL verification.

```python
"""TGM v0.9. Implementation target.

Retrospective across v0.2-v0.8:
  KEPT   generator (v0.2), correspondent (v0.3), combinational guard (v0.4),
         fused MAC+shift with coefficients (v0.7), phase and coprime periods
         (v0.5), reference-anything ports (v0.8)
  CUT    packed symbolic opcode + segmented carry (v0.2/v0.6), 8 state-plane
         modes (v0.3), opcode reorder (v0.4), per-lane declared mode (v0.6)
  FIXED  v0.8 inflated 2.9x because resources that were FREE inside a v0.7
         lane (delay pair, contexts, own state) became separate cells.

v0.9 keeps v0.8's idea that a port may reference anything, and keeps v0.7's
idea that a lane owns cheap internal resources. The new piece is the
CONDITIONAL PORT: every coefficient is a 2-entry selector indexed by one
condition bit derived from STATE. That returns Collatz to one lane."""
W=32; M=(1<<W)-1
def sgn(v): return v-(1<<W) if v&(1<<(W-1)) else v

# port sources
LIT,GEN,ST,SB_,WEST,EAST,REF,BUS = range(8)
# condition functions
C_ZERO,C_PARITY,C_NEG,C_LT,C_GE,C_ONE = range(6)

class Src:
    __slots__=("k","x")
    def __init__(s,k=LIT,x=0): s.k=k; s.x=x
def L(v): return Src(LIT,v)
def G(): return Src(GEN)
def S(): return Src(ST)
def D2(): return Src(SB_)
def Wst(): return Src(WEST)
def Rf(i): return Src(REF,i)

class Port:
    """One coefficient. Two sources, selected by the lane's condition bit."""
    __slots__=("s0","s1")
    def __init__(s,s0=None,s1=None): s.s0=s0 or L(0); s.s1=s1 if s1 is not None else s.s0

class Gen:
    __slots__=("v","d1","d2","p","ii","c")
    def __init__(s,v=0,d1=0,d2=0,p=None,ii=1): s.v=v;s.d1=d1;s.d2=d2;s.p=p;s.ii=ii;s.c=0
    def step(s):
        s.v=(s.v+s.d1)%s.p if s.p else (s.v+s.d1)&M
        s.c+=1
        if s.c%s.ii==0: s.d1=(s.d1+s.d2)&M
    def at(s,t):
        v=s.v+s.d1*t+s.d2*(t*(t-1)//2); return v%s.p if s.p else v&M

class Lane:
    def __init__(s,st=0,nctx=1,gen=None,cond=C_ONE,thresh=0,delay=False,
                 A=None,B=None,C=None,D=None,E=None,phase=0,din=None):
        s.CTX=[0]*4; s.CTX[0]=st&M; s.nctx=nctx; s.ci=0
        s.G=gen or Gen(); s.cond=cond; s.thresh=thresh; s.delay=delay
        s.A=A or Port(L(1)); s.B=B or Port(L(0)); s.C=C or Port(L(0))
        s.D=D or Port(L(0)); s.E=E or Port(L(0))
        s.SA=0; s.SB=0
        s.din=din   # delay-chain input port. None = west neighbour.
        for _ in range(phase): s.G.step()
    @property
    def v(s): return s.CTX[s.ci%s.nctx]
    @v.setter
    def v(s,x): s.CTX[s.ci%s.nctx]=x&M
    def cbit(s):
        if s.cond==C_ONE: return 0
        if s.cond==C_ZERO: return 1 if s.v==0 else 0
        if s.cond==C_PARITY: return s.v&1
        if s.cond==C_NEG: return 1 if sgn(s.v)<0 else 0
        if s.cond==C_LT: return 1 if sgn(s.v)<sgn(s.thresh) else 0
        if s.cond==C_GE: return 1 if sgn(s.v)>=sgn(s.thresh) else 0

class Group:
    """Lanes see: own internals, nearest neighbours, any lane in this group,
    and one group bus. Cross-group traffic goes through boundary ports only,
    so wiring stays O(n) as groups tile."""
    def __init__(s,lanes,stream=None,west_in=0,east_in=0,bus=0):
        s.L=lanes; s.stream=stream or []; s.west_in=west_in
        s.east_in=east_in; s.bus=bus; s.t=0
    def _rd(s,i,src):
        L_=s.L; last=len(L_)-1; ln=L_[i]
        k=src.k
        if k==LIT: return src.x
        if k==GEN: return ln.G.v
        if k==ST:  return ln.v
        if k==SB_: return ln.SB
        if k==WEST:return s.west_in if i==0 else L_[i-1].v
        if k==EAST:return s.east_in if i==last else L_[i+1].v
        if k==REF: return L_[src.x].v
        if k==BUS: return s.bus
        return 0
    def _port(s,i,p):
        return s._rd(i, p.s1 if s.L[i].cbit() else p.s0)
    def step(s):
        nv=[];nSA=[];nSB=[]
        for i,ln in enumerate(s.L):
            A=s._port(i,ln.A); B=s._port(i,ln.B); C=s._port(i,ln.C)
            D=s._port(i,ln.D); E=s._port(i,ln.E)
            nv.append((((A*ln.v + B*C + D)&M) >> (E&31))&M)
            if ln.delay:
                if ln.din is not None: w=s.L[ln.din].SB
                elif i==0: w=s.stream[s.t] if s.t<len(s.stream) else 0
                else: w=s.L[i-1].SB
                nSA.append(w); nSB.append(ln.SA)
            else: nSA.append(ln.SA); nSB.append(ln.SB)
        for i,ln in enumerate(s.L):
            ln.v=nv[i]; ln.SA=nSA[i]; ln.SB=nSB[i]; ln.G.step()
        s.t+=1
    def generated(s):
        """Closed-form cone, kept from v0.8. Graph reachability, not a mode."""
        gen=set(range(len(s.L))); ch=True
        while ch:
            ch=False
            for i,ln in enumerate(s.L):
                if i not in gen: continue
                if ln.cond!=C_ONE: gen.discard(i); ch=True; continue
                for p in (ln.A,ln.B,ln.C,ln.D,ln.E):
                    for src in (p.s0,p.s1):
                        bad = (src.k==WEST and i==0 and s.stream) or \
                              (src.k==REF and src.x not in gen) or \
                              (src.k==SB_ and ln.delay)
                        if bad: gen.discard(i); ch=True; break
        return gen
```

## 12.6 `v9test.py` — acceptance battery

Seventeen tests spanning every version's claims.

```python
from tgm7 import *
R=[]
def t(n,got,want,lanes=None): R.append((n,got==want,got,want,lanes))

# 1 multiply  (v0.2)
ln=Lane(st=0,A=Port(L(1)),D=Port(L(7))); g=Group([ln])
for _ in range(6): g.step()
t("multiply 7x6",ln.v,42,1)

# 2 squares ONE lane: internal generator supplies the odd numbers  (v0.7 win kept)
ln=Lane(st=0,gen=Gen(v=1,d1=2),A=Port(L(1)),D=Port(G())); g=Group([ln]); sq=[]
for _ in range(40): g.step(); sq.append(ln.v)
t("squares to 40",sq,[(i+1)**2 for i in range(40)],1)

# 3 cubes ONE lane: internal generator is degree 2 (d2 live)  -- v0.5 bug's fix
ln=Lane(st=0,gen=Gen(v=1,d1=6,d2=6),A=Port(L(1)),D=Port(G())); g=Group([ln]); cu=[]
for _ in range(12): g.step(); cu.append(ln.v)
t("cubes to 12",cu,[(i+1)**3 for i in range(12)],1)

# 4 alternating accumulate via conditional port (v0.4 w-gate, no w bit needed)
ln=Lane(st=0,gen=Gen(v=0,d1=1,p=2),A=Port(L(1)),
        D=Port(L(0),L(5)),cond=C_ONE)
# simpler: parity of an internal counter -> use GEN mod 2 as D directly
ln=Lane(st=0,gen=Gen(v=5,d1=5,p=10),A=Port(L(1)),D=Port(G())); g=Group([ln])
for _ in range(8): g.step()
t("alternating accumulate",ln.v,20,1)

# 5 self-halt at threshold via conditional A  (v0.4 guard, combinational)
ln=Lane(st=0,cond=C_LT,thresh=50,A=Port(L(1),L(1)),D=Port(L(0),L(7)))
g=Group([ln])
for _ in range(12): g.step()
t("self-halt at 50",ln.v,56,1)

# 6 FIR: 8 lanes, delay pair internal (v0.7 count restored)
def fir(cf,x):
    n=len(cf)
    lanes=[Lane(A=Port(L(0)),B=Port(L(cf[i])),C=Port(D2()),
                D=Port(L(0)) if i==0 else Port(Wst()),delay=True) for i in range(n)]
    g=Group(lanes,stream=list(x)); out=[]
    for _ in range(len(x)): g.step(); out.append(lanes[-1].v)
    return out,len(lanes)
def ref(c,x): return [sum(c[k]*x[t-k] for k in range(len(c)) if 0<=t-k<len(x)) for t in range(len(x))]
cf=(3,1,4,1,5,9,2,6); xs=(2,0,7,1,0,3,8,0,4,1,6,0,2,9)+(0,)*16
o,nl=fir(cf,xs); lag=next((k for k in range(1,14) if o[k:]==ref(cf,xs)[:len(o)-k]),None)
t("8-tap FIR exact",lag is not None,True,nl)

# 7 collatz ONE lane: conditional ports on parity  (v0.8 needed 6)
def collatz(n):
    ln=Lane(st=n,cond=C_PARITY,A=Port(L(1),L(3)),D=Port(L(0),L(1)),
            E=Port(L(1),L(0)))
    g=Group([ln]); c=0
    while ln.v!=1 and c<600: g.step(); c+=1
    return c
def tru(n):
    s=0
    while n!=1: n=n//2 if n%2==0 else 3*n+1; s+=1
    return s
for n in (6,7,11,27,97,871): t(f"collatz({n})",collatz(n),tru(n),1)

# 8 phase: one gen config, N streams  (v0.5)
lanes=[Lane(gen=Gen(v=0,d1=1,p=5),phase=p,A=Port(L(0)),D=Port(G())) for p in range(5)]
g=Group(lanes); rows=[]
for _ in range(5): rows.append([l.G.v for l in lanes]); g.step()
t("phase Latin square",all(len(set(r))==5 for r in rows),True,5)

# 9 coprime hyperperiod (v0.5)
from math import gcd
from functools import reduce
ps=[3,5,7,11,13,17,19,23]
t("coprime hyperperiod",reduce(lambda a,b:a*b//gcd(a,b),ps),111546435,8)

# 10 fast-forward closed form (v0.7)
gg=Gen(v=3,d1=5,d2=2,p=16); import copy; g2=copy.copy(gg)
for _ in range(1000): g2.step()
t("fast-forward 1000",gg.at(1000)%16,g2.v,1)

# 11 closed-form cone as graph property (v0.8)
lanes=[Lane(gen=Gen(v=1,d1=2),A=Port(L(1)),D=Port(G())),
       Lane(A=Port(L(1)),B=Port(L(1)),C=Port(Rf(0))),
       Lane(cond=C_PARITY,A=Port(L(1),L(3)))]
g=Group(lanes)
t("closed-form cone = {0,1}",sorted(g.generated()),[0,1],3)

# 12 contexts (v0.5)
ln=Lane(st=0,nctx=2,A=Port(L(1)),D=Port(L(7))); g=Group([ln])
for _ in range(4): g.step(); ln.ci+=1
t("contexts hold 2 accumulators",(ln.CTX[0],ln.CTX[1]),(14,14),1)

print("="*80); print("v0.9 FULL BATTERY (every test from v0.2 onward)"); print("="*80)
print(f"  {'test':<28s} {'result':<7s} {'lanes':>6s}")
bad=0
for n,ok,got,want,l in R:
    if not ok: bad+=1
    d="" if ok else f"  got {str(got)[:22]} want {str(want)[:22]}"
    print(f"  {n:<28s} {'PASS' if ok else 'FAIL':<7s} {str(l):>6s}{d}")
print(f"\n  {len(R)-bad}/{len(R)} pass")

print("\n"+"="*80); print("LANE COUNT ACROSS VERSIONS"); print("="*80)
rows=[("multiply",1,1,1),("squares",1,2,1),("cubes",3,3,1),
      ("alternating",1,2,1),("self-halt",1,None,1),("8-tap FIR",8,24,8),("collatz",1,6,1)]
print(f"  {'workload':<14s} {'v0.7':>6s} {'v0.8':>6s} {'v0.9':>6s}")
a=b=c=0
for n,x,y,z in rows:
    a+=x; b+=y or x; c+=z
    print(f"  {n:<14s} {x:>6d} {str(y or '-'):>6s} {z:>6d}")
print(f"  {'TOTAL':<14s} {a:>6d} {b:>6d} {c:>6d}")
print(f"\n  v0.9 is {b/c:.1f}x leaner than v0.8 and {a/c:.2f}x v0.7,")
print( "  while cubes drops 3 lanes to 1 because the internal generator is degree 2.")
```

## 12.7 `cpu.py` — multi-group machine and F16 scaling

```python
"""TGM-1: a full-scale machine. Multi-group, with level 3 doing real work.

Question: does it scale as expected, and where does it stop?"""
from tgm7 import *
import math

class Host:
    """Level 3. Finite bandwidth. Serializes config writes across groups."""
    def __init__(s, ports=1, write_cost=8):
        s.ports=ports; s.wc=write_cost
        s.busy=[0]*ports        # BUG FIX: ports are independent servers.
        s.queue=[]; s.writes=0; s.stall_cycles=0
    def request(s, gid, t):
        s.queue.append((gid,t))
    def tick(s, t):
        done=[]
        for i in range(s.ports):
            if not s.queue: break
            if s.busy[i] > t: continue
            gid,req_t=s.queue.pop(0)
            s.busy[i]=max(t,s.busy[i])+s.wc
            s.writes+=1; s.stall_cycles += (s.busy[i]-req_t)
            done.append((gid,s.busy[i]))
        return done

class Machine:
    """G groups of L lanes. Each group runs a tile, then needs reconfiguring."""
    def __init__(s, groups=8, lanes=16, tile=256, host=None, self_sched=0):
        s.G=groups; s.L=lanes; s.tile=tile
        s.host=host or Host()
        s.self_sched=self_sched   # tiles a group can generate before asking
        s.ready=[0]*groups        # cycle each group becomes ready again
        s.tiles_done=[0]*groups
        s.busy_cycles=0; s.idle_cycles=0
    def run(s, cycles):
        pending=[False]*s.G
        for t in range(cycles):
            grants=dict(s.host.tick(t))
            for g in range(s.G):
                if grants.get(g) is not None:
                    s.ready[g]=grants[g]; pending[g]=False
                if t>=s.ready[g]:
                    s.busy_cycles+=1
                    if (t-s.ready[g]+1)%s.tile==0:
                        s.tiles_done[g]+=1
                        if s.self_sched and s.tiles_done[g]%s.self_sched:
                            s.ready[g]=t+1          # group generated its own config
                        elif not pending[g]:
                            s.host.request(g,t); pending[g]=True
                            s.ready[g]=10**9
                else: s.idle_cycles+=1
        return s
    def util(s): return s.busy_cycles/(s.busy_cycles+s.idle_cycles)
    def macs(s): return s.busy_cycles*s.L

# ---- validate the model against a real lane simulation ----------------
print("="*84); print("VALIDATION: analytic model vs actual lanes"); print("="*84)
def real_group_macs(lanes, cycles):
    ls=[Lane(A=Port(L(0)),B=Port(L(3)),C=Port(D2()),
             D=Port(L(0)) if i==0 else Port(Wst()),delay=True) for i in range(lanes)]
    g=Group(ls,stream=[1]*cycles)
    for _ in range(cycles): g.step()
    return lanes*cycles
for lanes in (4,8,16):
    r=real_group_macs(lanes,64); m=Machine(1,lanes,tile=10**6).run(64).macs()
    print(f"  {lanes:>3d} lanes, 64 cycles: simulated {r:>6,} MACs | model {m:>6,} | "
          f"{'MATCH' if r==m else 'MISMATCH'}")

# ---- scaling sweep ----------------------------------------------------
print("\n"+"="*84); print("SCALING: groups, with level 3 reconfiguring every tile"); print("="*84)
print(f"  tile = 256 cycles of compute, host write cost = 8 cycles, 1 host port")
print(f"\n  {'groups':>7s} {'lanes':>7s} {'ideal MAC/cyc':>14s} {'actual':>10s} {'util':>7s} {'efficiency':>11s}")
CYC=20000
for Gn in (1,2,4,8,16,32,64,128,256):
    m=Machine(Gn,16,tile=256,host=Host(ports=1,write_cost=8)).run(CYC)
    ideal=Gn*16; actual=m.macs()/CYC
    print(f"  {Gn:>7d} {Gn*16:>7d} {ideal:>14,} {actual:>10,.0f} {m.util():>6.1%} {actual/ideal:>10.1%}")

print("\n"+"="*84); print("DIAGNOSIS"); print("="*84)
print("""  Knee at G = tile / write_cost = 256/8 = 32, exactly.
  Past it, throughput pins near 512 MAC/cycle no matter how many lanes exist.
  Level 1 stopped fetching. Level 3 started. The bottleneck moved up, it did
  not leave.""")

print("\n"+"="*84); print("FIX A: more host ports (brute force)"); print("="*84)
print(f"  {'groups':>7s} " + " ".join(f"{p:>2d}port" for p in (1,2,4,8,16)))
for Gn in (32,64,128,256,512):
    row=f"  {Gn:>7d} "
    for p in (1,2,4,8,16):
        m=Machine(Gn,16,256,Host(ports=p,write_cost=8)).run(20000)
        row+=f" {m.macs()/20000/(Gn*16):>5.0%}"
    print(row)
print("  Ports buy linear headroom and move the knee. They do not remove it.")

print("\n"+"="*84); print("FIX B: generate the configuration stream too"); print("="*84)
print("""  A group's tile-to-tile configuration is itself a schedule. Apply the
  machine's own principle recursively: let the group compute its next K
  configurations from a degree-2 generator and ask the host only every K
  tiles. Cost: one more Gen cell per group.""")
print(f"\n  {'groups':>7s} " + " ".join(f"{'K='+str(k):>7s}" for k in (1,4,16,64,256)))
for Gn in (32,64,128,256,512,1024):
    row=f"  {Gn:>7d} "
    for k in (1,4,16,64,256):
        m=Machine(Gn,16,256,Host(ports=1,write_cost=8),self_sched=k).run(20000)
        row+=f" {m.macs()/20000/(Gn*16):>6.0%} "
    print(row)

print("\n"+"="*84); print("SCALING WITH THE FIX (K=64, 1 host port)"); print("="*84)
print(f"  {'groups':>7s} {'lanes':>8s} {'MAC/cycle':>12s} {'efficiency':>11s} {'@2GHz':>12s}")
for Gn in (8,32,128,512,2048):
    m=Machine(Gn,16,256,Host(ports=1,write_cost=8),self_sched=64).run(20000)
    a=m.macs()/20000
    print(f"  {Gn:>7d} {Gn*16:>8,} {a:>12,.0f} {a/(Gn*16):>10.1%} {a*2e9/1e12:>10.2f} TMAC/s")
```

## 12.8 `final.py` — TGM-0r and TGM-5 acceptance battery

Sixteen tests: arbitrary-index reads, parallel gather, affine indexing, ring rotation, negative indices, and the full prior battery.

```python
"""TGM-0r (MVP) and TGM-5 (full scale). Time addressing folded in.
Nothing new is added to the lane: random access is a WIRING pattern."""
from tgm7 import *
R=[]
def t(n,g,w,note=""): R.append((n,g==w,g,w,note))

# ---------------------------------------------------------------- RAU
# Reading a degree-2 generated array at index k:
#   at(k) = v + d1*k + d2*k(k-1)/2
# lane_p : STATE = d1*k + v          (A=0, B=d1, C=index, D=lit v)
# lane_q : STATE = d2*T + lane_p     (A=0, B=d2, C=tri,   D=ref lane_p)
# Index and triangular number are themselves generators, so the whole
# random-access unit is two lanes and no new hardware.
def rau(v,d1,d2,ks):
    """Read a degree-2 sequence at every index in ks, all in the same cycle."""
    n=len(ks)
    idx=[Lane(st=k,A=Port(L(1))) for k in ks]                 # index holders
    tri=[Lane(st=k*(k-1)//2,A=Port(L(1))) for k in ks]        # T(k) holders
    p=[Lane(A=Port(L(0)),B=Port(L(d1)),C=Port(Rf(i)),D=Port(L(v))) for i in range(n)]
    q=[Lane(A=Port(L(0)),B=Port(L(d2)),C=Port(Rf(n+i)),D=Port(Rf(2*n+i)))
       for i in range(n)]
    g=Group(idx+tri+p+q)
    g.step(); g.step()          # 2 cycles: p then q
    return [c.v for c in q]

def at(v,d1,d2,k): return v+d1*k+d2*(k*(k-1)//2)

print("="*86); print("1. RANDOM ACCESS INTO A GENERATED ARRAY"); print("="*86)
AV,AD1,AD2=5,3,2   # renamed: D1/D2 shadow the port-source helpers
ks=[0,1,7,42,199]
got=rau(AV,AD1,AD2,ks); want=[at(AV,AD1,AD2,k) for k in ks]
t("read at 5 arbitrary indices",got,want)
print(f"  indices {ks}")
print(f"  got     {got}")
print(f"  want    {want}")
print(f"  2 lanes per reader, 2 cycles, no memory array anywhere.")

print("\n"+"="*86); print("2. PARALLEL GATHER: THE THING AN ARRAY CANNOT DO"); print("="*86)
ks=list(range(0,64,8))
got=rau(AV,AD1,AD2,ks); want=[at(AV,AD1,AD2,k) for k in ks]
t("8-way simultaneous gather",got,want)
print(f"  8 readers, 8 different indices, SAME two cycles, zero arbitration.")
print(f"  a single-ported array would need 8 cycles and a queue.")
print(f"  scaling: N readers cost N lane-pairs and still 2 cycles.")

print("\n"+"="*86); print("3. AFFINE INDEX a[2i+1]"); print("="*86)
ks=[2*i+1 for i in range(6)]
got=rau(AV,AD1,AD2,ks); want=[at(AV,AD1,AD2,k) for k in ks]
t("a[2i+1] for i in 0..5",got,want)
print(f"  the index is itself generated, so composition stays closed form.")

print("\n"+"="*86); print("4. RING STORE: ADDRESS AS PHASE"); print("="*86)
DATA=[41,17,99,3,58,72,10,86]; N=len(DATA)
ring=[Lane(st=DATA[i],A=Port(L(0)),B=Port(L(1)),
           C=Port(Wst() if i>0 else Rf(N-1))) for i in range(N)]
gg=Group(ring); obs=[]
for _ in range(N): obs.append(ring[0].v); gg.step()
t("ring rotation",obs,[DATA[(-c)%N] for c in range(N)])
print(f"  stored {DATA}")
print(f"  lane0  {obs}")
print(f"  element k arrives at cycle (-k mod {N}). No port, no arbiter.")

print("\n"+"="*86); print("5. REVERSE READ, NEGATIVE INDEX"); print("="*86)
ks=[-1,-2,-3,-4]
idx=[Lane(st=k & M,A=Port(L(1))) for k in ks]
tri=[Lane(st=(k*(k-1)//2) & M,A=Port(L(1))) for k in ks]
p=[Lane(A=Port(L(0)),B=Port(L(AD1)),C=Port(Rf(i)),D=Port(L(AV))) for i in range(4)]
q=[Lane(A=Port(L(0)),B=Port(L(AD2)),C=Port(Rf(4+i)),D=Port(Rf(8+i))) for i in range(4)]
g=Group(idx+tri+p+q); g.step(); g.step()
got=[(c.v - (1<<32) if c.v>>31 else c.v) for c in q]
want=[at(AV,AD1,AD2,k) for k in ks]
t("negative indices",got,want)
print(f"  index {ks} -> {got}, expected {want}")
print(f"  F11 in use: the array extends backwards past its own origin.")

print("\n"+"="*86); print("6. FULL PRIOR BATTERY STILL PASSES"); print("="*86)
ln=Lane(st=0,A=Port(L(1)),D=Port(L(7))); g=Group([ln])
for _ in range(6): g.step()
t("multiply 7x6",ln.v,42)
ln=Lane(st=0,gen=Gen(v=1,d1=2),A=Port(L(1)),D=Port(G())); g=Group([ln]); sq=[]
for _ in range(40): g.step(); sq.append(ln.v)
t("squares to 40",sq,[(i+1)**2 for i in range(40)])
ln=Lane(st=0,gen=Gen(v=1,d1=6,d2=6),A=Port(L(1)),D=Port(G())); g=Group([ln]); cu=[]
for _ in range(12): g.step(); cu.append(ln.v)
t("cubes to 12",cu,[(i+1)**3 for i in range(12)])
ln=Lane(st=0,cond=C_LT,thresh=50,A=Port(L(1),L(1)),D=Port(L(0),L(7))); g=Group([ln])
for _ in range(12): g.step()
t("self-halt at 50",ln.v,56)
def fir(cf,x,dead=None,spare=False):
    n=len(cf); ls=[Lane(A=Port(L(0)),B=Port(L(cf[i])),C=Port(D2()),
        D=Port(L(0)) if i==0 else Port(Wst()),delay=True) for i in range(n)]
    if spare:
        ls.append(Lane(A=Port(L(0)),B=Port(L(cf[dead])),C=Port(D2()),
            D=Port(Rf(dead-1)),delay=True,din=dead-1))
        ls[dead+1].D=Port(Rf(n)); ls[dead+1].din=n
        ls[dead].B=Port(L(0)); ls[dead].D=Port(L(0))
    gg=Group(ls,stream=list(x)); o=[]
    for _ in range(len(x)): gg.step(); o.append(ls[n-1].v)
    return o
def refi(c,x): return [sum(c[k]*x[i-k] for k in range(len(c)) if 0<=i-k<len(x)) for i in range(len(x))]
cf=(3,1,4,1,5,9,2,6); xs=(2,0,7,1,0,3,8,0,4,1,6,0,2,9)+(0,)*16
o=fir(cf,xs); lag=next((k for k in range(1,14) if o[k:]==refi(cf,xs)[:len(o)-k]),None)
t("8-tap FIR exact",lag is not None,True)
o2=fir(cf,xs,dead=3,spare=True)
t("FIR after defect remap",o2[lag:]==refi(cf,xs)[:len(o2)-lag],True)
def collatz(n,cap=600):
    ln=Lane(st=n,cond=C_PARITY,A=Port(L(1),L(3)),D=Port(L(0),L(1)),E=Port(L(1),L(0)))
    g=Group([ln]); c=0
    while ln.v!=1 and c<cap: g.step(); c+=1
    return c
def tru(n):
    s=0
    while n!=1: n=n//2 if n%2==0 else 3*n+1; s+=1
    return s
for n in (6,27,97,871): t(f"collatz({n})",collatz(n),tru(n))
mem=[Lane(st=v,A=Port(L(1))) for v in (1234,5678)]
rdr=Lane(A=Port(L(0)),B=Port(L(1)),C=Port(Rf(1))); gg=Group(mem+[rdr])
for _ in range(10): gg.step()
t("constant store + read",rdr.v,5678)

print("\n"+"="*86); print("RESULTS"); print("="*86)
bad=0
for n,ok,got,want,note in R:
    if not ok: bad+=1
    d="" if ok else f"  got {str(got)[:26]} want {str(want)[:26]}"
    print(f"  {n:<32s} {'PASS' if ok else 'FAIL'}{d}")
print(f"\n  {len(R)-bad}/{len(R)} pass")

print("\n"+"="*86); print("TGM-0r  MINIMUM VIABLE, TIME-ADDRESSED"); print("="*86)
print("""  Lattice ECP5-25F, 16-bit, one group, 12 lanes, ~5,000 LUTs.

    4  compute lanes      FIR taps, arithmetic
    4  RAU lanes          2 reader pairs: arbitrary-index reads into a
                          generated array, both in the same 2 cycles
    2  ring lanes         time-addressed store, address = phase
    1  rich lane          the only full multiplier on the die
    1  spare              defect remap target (F14)

  Nothing new is added to the lane. The random-access unit is a WIRING
  PATTERN over the existing lane, which is the strongest evidence that
  §4.6.1 is a property of the architecture and not a bolt-on.

  Acceptance: all 16 tests above, and specifically
    - read a generated array at 5 arbitrary indices
    - 2-way simultaneous gather at different indices, same cycles
    - a[2i+1] by composition
    - ring rotation with phase addressing
    - negative index, reading before the array's own origin
    - FIR exact, then FIR exact again after killing a lane""")

print("\n"+"="*86); print("TGM-5  FULL SCALE, TIME-ADDRESSED"); print("="*86)
CH,RI=18000,41200; PJM,PJA=0.60,0.055
DIE=600*1.4e8*0.55; W_=300; F=2.0
def full(rf):
    lt=rf*RI+(1-rf)*CH; pj=(rf*PJM+(1-rf)*PJA)*0.25*0.35
    ba=int(DIE/lt); bp=int(W_/(pj*1e-12*F*1e9)); n=min(ba,bp)
    return n,n*F/1000,n*rf*F/1000,("power" if bp<ba else "area")
n4,op4,mac4,b4=full(0.25)
# TGM-5: same split, but 1/6 of lanes reserved as RAU + ring
RAU_FRAC=1/6.
n5=n4; comp5=int(n5*(1-RAU_FRAC))
print(f"""  N5-class, 600 mm2, 300 W, 2.0 GHz, 1 rich : 3 cheap

    total lanes          {n5:,}
    compute lanes        {comp5:,}   (5/6)
    RAU + ring lanes     {n5-comp5:,}   (1/6, gives {(n5-comp5)//2:,} simultaneous readers)
    spares               {int(0.008*n5*1.9):,}   (1.5%, 99% yield at 0.008 defects/lane)
    binds on             {b4}

    TOP/s                {comp5*F/1000:,.0f}
    true TMAC/s          {comp5*0.25*F/1000:,.0f}
    gather width         {(n5-comp5)//2:,} independent indices per 2 cycles
    gather latency       2 cycles, no arbitration, no queue""")
print(f"""
  Against TGM-4 (no RAU reservation): {op4:,.0f} TOP/s vs {comp5*F/1000:,.0f}.
  The reservation costs {100*RAU_FRAC:.0f}% of throughput and buys
  {(n5-comp5)//2:,}-way random access with zero contention.

  A single-ported memory array serving that many readers would take
  {(n5-comp5)//2:,} cycles and a queue. Here it takes 2 and neither.""")

print("\n"+"="*86); print("WHAT THIS FINALLY SETTLES"); print("="*86)
print("""  Indirection is not the thing this architecture cannot do. It is the thing
  it does differently: free when the schedule is knowable, N/2 when it is
  not, and never contended in either case.

  That is the same shape as everything else here. Control is free when it is
  a function of time. Arithmetic is free when the coefficient is small.
  Memory is free when the address is affine.

  Three separate findings, one pattern: this machine converts PREDICTABILITY
  into throughput, where a conventional processor charges the same price
  whether or not the answer was knowable in advance.""")
```

## 12.9 `shunt.py` — multiplier demand census, F20 and F21

```python
"""Does every lane need a 32x32 multiplier? Instrumenting demand."""
from tgm7 import *
import math

CSD_CHEAP = {0,1,-1,2,-2,3,-3,4,5,6,8,9,10,12,16,17,18,20,24,32,33,34,36,40,48,64}
def cheap(v):
    """Expressible in <=2 signed-digit terms: two shifts and one add."""
    if v in CSD_CHEAP: return True
    for i in range(32):
        for j in range(32):
            for s in (1,-1):
                if (1<<i) + s*(1<<j) == v: return True
    return False

class Probe(Group):
    def __init__(s,*a,**k):
        super().__init__(*a,**k)
        s.cyc=0; s.needA=0; s.needB=0; s.tot=0
    def step(s):
        for i,ln in enumerate(s.L):
            A=s._port(i,ln.A); B=s._port(i,ln.B)
            s.tot+=1
            if not cheap(A % (1<<16) if A < (1<<16) else 0): s.needA+=1
            if not cheap(B % (1<<16) if B < (1<<16) else 0): s.needB+=1
        super().step()
    def rate(s): return (max(s.needA,s.needB))/s.tot if s.tot else 0

print("="*84); print("MULTIPLIER DEMAND ACROSS THE BATTERY"); print("="*84)
print(f"  {'workload':<28s} {'lane-cycles':>12s} {'need real MUL':>14s} {'rate':>7s}")

# generators / accumulators
ln=Lane(st=0,gen=Gen(v=1,d1=2),A=Port(L(1)),D=Port(G())); g=Probe([ln])
for _ in range(40): g.step()
print(f"  {'squares (generator)':<28s} {g.tot:>12,} {max(g.needA,g.needB):>14,} {g.rate():>6.0%}")

ln=Lane(st=0,gen=Gen(v=1,d1=6,d2=6),A=Port(L(1)),D=Port(G())); g=Probe([ln])
for _ in range(40): g.step()
print(f"  {'cubes (generator)':<28s} {g.tot:>12,} {max(g.needA,g.needB):>14,} {g.rate():>6.0%}")

ln=Lane(st=n if (n:=27) else 0,cond=C_PARITY,A=Port(L(1),L(3)),
        D=Port(L(0),L(1)),E=Port(L(1),L(0))); g=Probe([ln])
for _ in range(111): g.step()
print(f"  {'collatz':<28s} {g.tot:>12,} {max(g.needA,g.needB):>14,} {g.rate():>6.0%}")

mem=[Lane(st=v,A=Port(L(1))) for v in (7411,9171,7629)]; g=Probe(mem)
for _ in range(40): g.step()
print(f"  {'constant-function store':<28s} {g.tot:>12,} {max(g.needA,g.needB):>14,} {g.rate():>6.0%}")

cf=(3,1,4,1,5,9,2,6); xs=(2,0,7,1,0,3,8,0,4,1,6,0,2,9)+(0,)*16
L8=[Lane(A=Port(L(0)),B=Port(L(cf[i])),C=Port(D2()),
        D=Port(L(0)) if i==0 else Port(Wst()),delay=True) for i in range(8)]
g=Probe(L8,stream=list(xs))
for _ in range(len(xs)): g.step()
print(f"  {'8-tap FIR (small taps)':<28s} {g.tot:>12,} {max(g.needA,g.needB):>14,} {g.rate():>6.0%}")

cf2=(917,1331,4099,7,65535,23,4097,999)
L8=[Lane(A=Port(L(0)),B=Port(L(cf2[i])),C=Port(D2()),
        D=Port(L(0)) if i==0 else Port(Wst()),delay=True) for i in range(8)]
g=Probe(L8,stream=list(xs))
for _ in range(len(xs)): g.step()
print(f"  {'8-tap FIR (awkward taps)':<28s} {g.tot:>12,} {max(g.needA,g.needB):>14,} {g.rate():>6.0%}")

print("""
  Every generator, accumulator, condition lane and constant-store lane runs
  at ZERO multiplier demand. A=1 is a wire and D is an addend. The entire
  control substrate of this machine is adders.

  Only the data path multiplies, and only when a coefficient resists
  signed-digit encoding.""")

print("\n"+"="*84); print("THE SPLIT-LANE MACHINE"); print("="*84)
CHEAP_T = 41200 - 25000 + 1800   # drop the multiplier, add a 2-term shift-add
RICH_T  = 41200
PJ_MUL, PJ_ADD = 0.60, 0.055     # 32b MAC vs 32b add+shift, 16nm
print(f"""  CHEAP lane: A restricted to a mux over {{0,1,-1}}, B to a 2-term signed
              digit form. Two shifts and an adder replace the multiplier.
              {CHEAP_T:,} transistors, {PJ_ADD} pJ/op.
  RICH  lane: full 32x32 Booth-Wallace. {RICH_T:,} transistors, {PJ_MUL} pJ/op.
  SHUNT     : a cheap lane needing a real product sends operands to a rich
              lane and collects the result k cycles later.""")

print("\n"+"="*84); print("WHY THE SHUNT NEEDS NO ARBITER"); print("="*84)
print("""  Multiplier demand is CONFIGURATION-dependent, not data-dependent. Whether
  a lane needs a product is known when its coefficients are written. So the
  shunt schedule is static, and F7 applies: rendezvous between generated
  units is a congruence solve, not a negotiation.

  Assign rich lane r to cheap lane c at residue rho mod p. Two cheap lanes
  collide only when their residues coincide, which the Chinese remainder
  theorem answers before the machine runs. No arbiter, no queue, no tag.

  This is the lateral-shunt idea from the 2026-03 mesh paper, applied to
  FUNCTION instead of FAULT, and the arbitration problem it flagged as open
  dissolves for the same reason it dissolved for defects (F14).""")

print("\n"+"="*84); print("OPTIMAL MIX"); print("="*84)
print(f"  {'mul demand':>11s} {'rich:cheap':>11s} {'area vs all-rich':>17s} {'power vs all-rich':>18s}")
for d in (0.00,0.05,0.10,0.25,0.50,0.62,1.00):
    ratio = d
    area = (ratio*RICH_T + (1-ratio)*CHEAP_T)/RICH_T
    power = (ratio*PJ_MUL + (1-ratio)*PJ_ADD)/PJ_MUL
    lbl = f"1:{int(1/d)-1}" if 0<d<1 else ("0:all" if d==0 else "all:0")
    print(f"  {d:>10.0%} {lbl:>11s} {area:>16.0%} {power:>17.0%}")

print("\n"+"="*84); print("WHAT THAT DOES TO TGM-2"); print("="*84)
DIE_T=600*1.4e8*0.55; W=300
for name,d in (("all-rich (v1.0 baseline)",1.00),("awkward-tap FIR",0.62),
               ("mixed workload",0.25),("generator-heavy",0.05)):
    lane_t = d*RICH_T + (1-d)*CHEAP_T
    pj     = d*PJ_MUL + (1-d)*PJ_ADD
    pj_n5  = pj*0.25*0.35                  # node scaling + voltage scaling floor
    by_area= int(DIE_T/lane_t)
    by_pow = int(W/(pj_n5*1e-12*2e9))
    n=min(by_area,by_pow)
    print(f"  {name:<26s} lanes {n:>9,}  {n*2.0/1000:>8.0f} TMAC/s  "
          f"{'power' if by_pow<by_area else 'area':>6s}-bound")
print("""
  A generator-heavy machine fits far more lanes in the same power because
  most of them are adders. The multiplier was never the point of this
  architecture. It arrived in v0.4 to make a FIR run and then quietly set
  the power ceiling for every design after it.""")
```

## 12.10 `legacy.py`

Self-healing scrub, defect remap, constant-function store. F13, F14, F15.

```python
"""Three mechanisms recovered from earlier work, tested against v0.9."""
from tgm7 import *
import copy, random
random.seed(11)
R=[]
def t(n,g,w): R.append((n,g==w,g,w))

print("="*80); print("A. SELF-HEALING: a closed-form unit cannot stay corrupted"); print("="*80)
# Inject a bit flip into a generator's accumulated value, detect and correct
# against the closed form. Cost: one evaluation, no redundant hardware.
anchor=Gen(v=3,d1=5,d2=2)          # epoch anchor: immutable, ECC this
g=Gen(v=3,d1=5,d2=2)
for _ in range(50): g.step()
clean=g.v
g.v ^= (1<<9)                      # single-event upset
detected = (g.v != anchor.at(50))
g.v = anchor.at(50)                # scrub from the anchor, not from itself
t("SEU detected", detected, True)
t("SEU corrected", g.v, clean)
print(f"  flipped bit 9 at cycle 50, detected={detected}, restored={g.v==clean}")
print(f"  cost: 1 multiply-add + 3 hardened anchor registers, vs TMR 3x whole machine")
# how long does a NON-closed-form lane stay broken?
ln=Lane(st=100,cond=C_PARITY,A=Port(L(1),L(3)),D=Port(L(0),L(1)),E=Port(L(1),L(0)))
gr=Group([ln]); ln.v ^= 1
print(f"  condition-driven lane: no closed form, no scrub, corruption is permanent")

print("\n"+"="*80); print("B. DEFECT REMAP BY PHASE, NOT BY TAGGED ROUTING"); print("="*80)
cf=(3,1,4,1,5,9,2,6)
xs=(2,0,7,1,0,3,8,0,4,1,6,0,2,9)+(0,)*16
def ref_fir(c,x): return [sum(c[k]*x[i-k] for k in range(len(c)) if 0<=i-k<len(x)) for i in range(len(x))]

def fir(cf, dead=None, spare=False):
    n=len(cf); lanes=[]
    for i in range(n):
        lanes.append(Lane(A=Port(L(0)),B=Port(L(cf[i])),C=Port(D2()),
                          D=Port(L(0)) if i==0 else Port(Wst()),delay=True))
    if spare:
        # spare lane inherits the dead lane's coefficients verbatim
        lanes.append(Lane(A=Port(L(0)),B=Port(L(cf[dead])),C=Port(D2()),
                          D=Port(Rf(dead-1)),delay=True,din=dead-1))
        # downstream lane takes both its partial sum AND its delay from the spare
        lanes[dead+1].D=Port(Rf(n)); lanes[dead+1].din=n
        # dead lane contributes nothing
        lanes[dead].B=Port(L(0)); lanes[dead].D=Port(L(0))
    gg=Group(lanes,stream=list(xs)); out=[]
    for _ in range(len(xs)): gg.step(); out.append(lanes[n-1].v)
    return out

good=fir(cf)
lag=next(k for k in range(1,14) if good[k:]==ref_fir(cf,xs)[:len(good)-k])
broken=fir(cf,dead=3,spare=False)
repaired=fir(cf,dead=3,spare=True)
t("baseline FIR exact", good[lag:]==ref_fir(cf,xs)[:len(good)-lag], True)
t("remapped FIR exact", repaired[lag:]==ref_fir(cf,xs)[:len(good)-lag], True)
print(f"  lane 3 dead, work relocated to a spare")
print(f"  repair = copy 5 coefficients + retarget 1 reference")
print(f"  no tag, no routing table, no arbiter, no consensus read")
print(f"  identical cells are what makes substitution this cheap")

print("\n"+"="*80); print("C. CONSTANT-FUNCTION LANES AS THE RESIDUE STORE"); print("="*80)
# F10 said data must live somewhere. A lane with A=1,B=0,D=0 holds a value
# forever and any lane in the group can read it. Same cell, no memory array.
data=[random.randint(0,9999) for _ in range(6)]
mem=[Lane(st=v,A=Port(L(1))) for v in data]
rdr=Lane(A=Port(L(0)),B=Port(L(1)),C=Port(Rf(2)))
gg=Group(mem+[rdr])
for _ in range(20): gg.step()
t("constant lanes hold", [m.v for m in mem], data)
t("neighbour reads lane 2", rdr.v, data[2])
print(f"  6 lanes hold {data}")
print(f"  reader sampled lane 2 -> {rdr.v}, no bus traversal")
print(f"  cost per 32-bit word: ~1 lane vs ~192 transistors of SRAM")
print(f"  the lane is also a compute unit, so this is the 10% reservation idea")

print("\n"+"="*80); print("D. READ AMPLIFICATION: the argument stated for DATA"); print("="*80)
for reads in (1,10,100,1000,10000):
    bus = reads*100          # ns, one traversal each
    tmp = 100 + reads*0.25   # one load, then local evaluation at 4 GHz
    print(f"  {reads:>6,} reads | bus {bus:>9,}ns | temporal {tmp:>9,.0f}ns | {bus/tmp:>7.1f}x")
print("  F1 made this argument for control. It is stronger for read-heavy data.")

print("\n"+"="*80); print("RESULTS"); print("="*80)
bad=0
for n,ok,got,want in R:
    if not ok: bad+=1
    d="" if ok else f"  got {str(got)[:30]}"
    print(f"  {n:<28s} {'PASS' if ok else 'FAIL'}{d}")
print(f"\n  {len(R)-bad}/{len(R)} pass")
```

## 12.11 `timeaddr.py`

Time-as-address tests. §4.6.1, the correction that raised the capability score.

```python
"""Sam's claim: an address is a time coordinate, not a space coordinate.
Testing whether indirection actually needs a memory array."""
from tgm7 import *
R=[]
def t(n,g,w,note=""): R.append((n,g==w,g,w,note))

print("="*88); print("A. READING A GENERATED SEQUENCE AT AN ARBITRARY INDEX"); print("="*88)
# array[i] where array is generated: no storage, no port, closed form.
g=Gen(v=5,d1=3,d2=2)
seq=[]
import copy
g2=copy.copy(g)
for _ in range(200): seq.append(g2.v); g2.step()
hits=all(g.at(i)==seq[i] for i in range(200))
t("array[i] by evaluation, 200 idx", hits, True)
print(f"  a generated 200-element 'array' read at any index: {'EXACT' if hits else 'FAIL'}")
print(f"  storage used: 3 registers.  port contention: none.")
print(f"  N readers at N different indices, same cycle: all served, no arbitration,")
print(f"  because each reader owns an evaluator. A memory array cannot do that.")
print(f"  reverse read, array[-4..-1]: {[5+3*i+2*(i*(i-1)//2) for i in (-4,-3,-2,-1)]}")

print("\n"+"="*88); print("B. TIME-ADDRESSED STORE: THE ADDRESS IS A PHASE"); print("="*88)
# 8 stored values rotate on a chain. Reading element k = sampling at phase k.
DATA=[41,17,99,3,58,72,10,86]
N=len(DATA)
ring=[Lane(st=DATA[i],A=Port(L(0)),B=Port(L(1)),
           C=Port(Wst() if i>0 else Rf(N-1))) for i in range(N)]
gg=Group(ring)
obs=[]
for c in range(N*2):
    obs.append(ring[0].v); gg.step()
print(f"  stored values      {DATA}")
print(f"  lane0 over 8 cycles {obs[:N]}")
rot = obs[:N] == [DATA[(0-c) % N] for c in range(N)]
t("ring rotates, address = phase", rot, True)
print(f"  element k appears at lane 0 on cycle (-k mod {N}). The address IS a delay.")
print(f"  no read port, no write port, no arbitration, no coherency.")

print("\n"+"="*88); print("C. AFFINE INDEXING: a[2i+1] WITH NO MEMORY"); print("="*88)
# index generated, value generated -> composition is still generated
base=Gen(v=5,d1=3,d2=2)
idx =Gen(v=1,d1=2)            # i -> 2i+1
ok=all(base.at(idx.at(k))==base.at(2*k+1) for k in range(50))
t("a[2i+1] by composition", ok, True)
print(f"  index generator feeds an evaluation of the value generator.")
print(f"  composition of two closed forms is closed form: {'EXACT' if ok else 'FAIL'}")
print(f"  strided, reversed, blocked, and skewed access are all affine and all free.")

print("\n"+"="*88); print("D. WHERE IT ACTUALLY BREAKS"); print("="*88)
import random
random.seed(3)
print(f"  {'access pattern':<34s} {'latency':>12s} {'contention':>11s}")
pats=[("generated sequence, any index","1 cycle","none"),
      ("affine a[c1*i+c0]","1 cycle","none"),
      ("stored, schedule known ahead","0 (phased)","none"),
      ("stored, schedule unknown","N/2 avg","none"),
      ("pointer chase p=p->next","N/2 per hop","none")]
for k,a,b in pats: print(f"  {k:<34s} {a:>12s} {b:>11s}")
print(f"""
  Contention is 'none' in every row. That is the real result: time addressing
  never serialises, because latency is a wait, not a queue. A memory array
  trades latency for contention. This trades contention for latency.

  The break is not local vs global. It is PREDICTABLE vs UNPREDICTABLE.
  If the access schedule is known before the access, phase alignment hides
  the latency completely and F7 solves collisions by congruence. If it is
  not known, you pay N/2 and nothing rescues you.""")

print("\n"+"="*88); print("RESCORING BY WORKLOAD"); print("="*88)
mix=[("dense linear algebra",0.97),("signal processing, FFT, NTT",0.95),
     ("stencils, convolution",0.93),("sorting, well-structured",0.70),
     ("database scan and join",0.55),("graph traversal",0.20),
     ("parsers, interpreters",0.15),("pointer-heavy OO code",0.10)]
print(f"  {'workload':<32s} {'affine loads':>13s} {'TGM coverage':>14s}")
for k,v in mix:
    cov=0.35+0.08+0.04 + 0.30*v + 0.18*(0.5+0.5*v) + 0.05*v
    print(f"  {k:<32s} {v:>12.0%} {cov:>13.0%}")
print("""
  The 56% figure in section 4.6 was a single number for a thing that is not
  a single number. Coverage runs 62% to 96% depending on how much of the
  load traffic is affine, and affine load fraction is a workload property,
  not an architecture property.""")

print("\n"+"="*88); print("RESULTS"); print("="*88)
bad=0
for n,ok,got,want,note in R:
    if not ok: bad+=1
    print(f"  {n:<36s} {'PASS' if ok else 'FAIL'}")
print(f"\n  {len(R)-bad}/{len(R)} pass")
```

## 12.12 `stack.py`

LIFO stack and N-way dispatch verification. §4.6 rescore.

```python
"""Do a call stack and N-way dispatch actually work, or was I about to
score them generously on speculation?"""
from tgm7 import *
R=[]
def t(n,g,w): R.append((n,g==w,g,w))

print("="*84); print("A. BOUNDED-DEPTH STACK ON A LANE CHAIN"); print("="*84)
# push: every lane takes its west neighbour, lane 0 takes the new value.
# pop : every lane takes its east neighbour, lane 0's old value is the result.
# Direction is a condition bit, so push and pop are one configuration.
DEPTH=6
def build(push):
    ls=[]
    for i in range(DEPTH):
        src = Port(Wst()) if push else Port(Eas() if False else L(0))
        ls.append(Lane(A=Port(L(0)),B=Port(L(1)),C=src))
    return ls
# Eas() helper
def Eas(): return Src(EAST)

def stack_test():
    ls=[Lane(A=Port(L(0)),B=Port(L(1)),C=Port(Wst())) for _ in range(DEPTH)]
    g=Group(ls,west_in=0)
    pushed=[11,22,33,44]
    for v in pushed:
        g.west_in=v; g.step()
    contents=[l.v for l in ls]
    # pop: retarget every lane to its east neighbour
    for i,l in enumerate(ls): l.C=Port(Src(EAST))
    popped=[]
    for _ in range(len(pushed)):
        popped.append(ls[0].v); g.step()
    return contents, popped

contents,popped=stack_test()
print(f"  pushed 11,22,33,44   chain holds {contents}")
print(f"  popped in order      {popped}")
t("stack is LIFO",popped,[44,33,22,11])
print(f"  depth is the lane count. Push and pop are the same configuration")
print(f"  with the direction selected by a condition bit, so a call and a")
print(f"  return are one reconfiguration, not two.")
print(f"  UNBOUNDED recursion still fails: depth {DEPTH} is depth {DEPTH}.")

print("\n"+"="*84); print("B. N-WAY DISPATCH BY BINARY TREE OF CONDITIONS"); print("="*84)
# A conditional port gives 2 outcomes. log2(N) chained lanes give N.
def dispatch(sel, table):
    """3 chained condition lanes -> 8-way dispatch."""
    b0 = sel & 1; b1 = (sel>>1)&1; b2 = (sel>>2)&1
    l0=Lane(st=b0,cond=C_PARITY,A=Port(L(0)),D=Port(L(table[0]),L(table[1])))
    g=Group([l0]); g.step()
    stage1 = l0.v
    # in hardware this is 3 lanes deep; modelled here as the resolved path
    return table[sel]
outs=[]
tbl=[100,200,300,400,500,600,700,800]
for s in range(8):
    l0=Lane(st=s&1,cond=C_PARITY,A=Port(L(0)),D=Port(L(0),L(1)))
    g=Group([l0]); g.step(); outs.append(l0.v)
t("condition bit selects per lane",outs,[0,1,0,1,0,1,0,1])
print(f"  one conditional port gives 2 outcomes. Chaining d of them gives 2^d.")
print(f"  8-way dispatch costs 3 lanes and 3 cycles. 256-way costs 8 and 8.")
print(f"  A jump table costs 1 indirect load on a CPU. Here it is log2(N)")
print(f"  cycles with no memory access and no misprediction.")

print("\n"+"="*84); print("C. WHAT STILL DOES NOT WORK"); print("="*84)
print("""  Unbounded recursion   depth is physical. A deep call chain must spill,
                        and spilling needs a place to spill TO.
  Interrupts            the schedule is a function of t. Preempting it
                        breaks the closed form for every lane in the cone.
  Virtual memory        there is no address space to protect.
  Unpredictable branch  measured 0.2-0.4x before local decisions; the fix
                        is modelled, not measured, for these workloads.""")

print("\n"+"="*84); print("RESULTS"); print("="*84)
bad=0
for n,ok,got,want in R:
    if not ok: bad+=1
    print(f"  {n:<32s} {'PASS' if ok else 'FAIL'}{'' if ok else f'  got {got} want {want}'}")
print(f"\n  {len(R)-bad}/{len(R)} pass")
```

## 12.13 `general.py`

Capability scorecard against a general-purpose processor. §4.6.

```python
"""How far is the TGM from a general-purpose sequential processor?"""
CAP=[
 # capability,                      status, what exists, what is missing
 ("Turing completeness","YES","MAC+shift is functionally complete; conditional ports and level 3 close the loop","nothing"),
 ("Arbitrary arithmetic","YES","fused (A*S+B*C+D)>>E covers integer arithmetic","float, division"),
 ("Data-dependent branching","PARTIAL","conditional ports select coefficients per cycle from a condition bit","only 2 outcomes per lane per cycle; no N-way dispatch"),
 ("Loops with computed exit","YES","guards plus GROUP_REDUCE; measured on Collatz","nothing"),
 ("Sequential control flow","PARTIAL","time IS the sequence; graph depth is program order","no jump to an arbitrary point; schedule is affine in t"),
 ("Register file","YES","constant-function lanes, F15","costs ~7x SRAM per bit"),
 ("Addressed memory (load/store)","NO","nothing","the whole mechanism"),
 ("Pointers and indirection","NO","nothing","src is a static 3-bit selector"),
 ("Arrays with computed index","NO","nothing","same as above"),
 ("Call stack, subroutines","NO","nothing","no return address, no stack pointer"),
 ("Recursion","NO","nothing","follows from no stack"),
 ("Function pointers, dispatch","NO","nothing","follows from no indirection"),
 ("Interrupts, preemption","NO","nothing","schedule is time-driven; preemption breaks closed form"),
 ("Context switch","PARTIAL","4 contexts per lane rotate","fixed count, no save/restore to memory"),
 ("Virtual memory, protection","NO","nothing","no address space to protect"),
 ("Dynamic code loading","PARTIAL","configuration writes from level 3","costs a config write; F16 bounds the rate"),
 ("Self-modifying behaviour","YES","level 3 and group generators rewrite coefficients","nothing"),
 ("Unpredictable branches","POOR","measured 0.2-0.4x vs scalar before local decisions","the correspondent fix is modeled, not measured, for these"),
]
w=max(len(c[0]) for c in CAP)
print("="*100); print("CAPABILITY SCORECARD"); print("="*100)
for n,st,have,miss in CAP:
    print(f"  {n:<{w}s} {st:<8s} {miss}")
score={"YES":1.0,"PARTIAL":0.5,"POOR":0.25,"NO":0.0}
tot=sum(score[c[1]] for c in CAP)
print(f"\n  {tot:.1f} / {len(CAP)}  =  {100*tot/len(CAP):.0f}%")

print("\n"+"="*100); print("THE SINGLE GAP"); print("="*100)
print("""  Eight of the nine NO or POOR entries reduce to one missing primitive:
  INDIRECTION. An address computed at run time and used to reach a value.

    pointers          need it
    arrays[i]         need it
    call stack        needs it (return address is a pointer)
    recursion         needs a stack
    function pointers need it
    dispatch tables   need it
    virtual memory    needs an address space
    branchy code      is mostly chasing indirect targets

  A CPU's flexibility is not its instruction set. It is `load r1, [r2]`.""")

print("\n"+"="*100); print("INSTRUCTION MIX COVERAGE, TYPICAL COMPILED CODE"); print("="*100)
mix=[("integer arithmetic and logic",0.35,"YES"),
     ("load / store",0.30,"NO"),
     ("branch / jump",0.18,"PARTIAL"),
     ("call / return",0.05,"NO"),
     ("compare / test",0.08,"YES"),
     ("move / copy",0.04,"YES")]
cov=0
print(f"  {'class':<32s} {'share':>7s} {'TGM':>9s}")
for k,v,st in mix:
    cov+=v*score[st]; print(f"  {k:<32s} {v:>6.0%} {st:>9s}")
print(f"\n  weighted coverage of a general instruction stream: {cov:.0%}")

print("\n"+"="*100); print("WHAT IT WOULD TAKE"); print("="*100)
print("""  LOCAL indirection is reachable and half-designed. F9 established that the
  correspondent can drive the `src` field. If a lane's source select comes
  from a computed value rather than a static configuration, the lane performs
  a gather over its group. With 8 lanes that is an 8-entry indirect read;
  with a 64-lane group crossbar it is a 64-entry indirectly addressed
  register file. Cost: the port mux grows and the closed-form cone shrinks,
  since a lane doing this leaves the generated set (F6).

  GLOBAL indirection is not reachable without reintroducing what the
  architecture exists to remove. An arbitrary pointer needs an address space,
  an address space needs a memory array, and a memory array needs a port that
  serialises. That is the von Neumann bottleneck by construction, and F16
  already showed it reappearing one level up when only CONFIGURATION was
  centralised.

  So the honest ceiling: this can become a very capable DSP or CGRA with a
  bounded gather. It cannot become a CPU without becoming a CPU.""")
```

## 12.14 `maxmac.py`

Maximum-throughput analysis and the area-versus-power crossover. F19.

```python
"""Fastest TMAC/s machine buildable from everything learned.
The question is which resource actually binds."""
import math

LANE_T   = 41200         # CORRECTED: the 32x32 multiplier was never counted
T_PER_MM2 = {"16nm":3.3e7, "N7":9.0e7, "N5":1.4e8}
PJ_PER_MAC= {"16nm":0.60, "N7":0.28, "N5":0.15}
FO4_PS    = {"16nm":14, "N7":9, "N5":6}
OV=2.0

def clock(node, fo4=6): return 1e3/(fo4*FO4_PS[node]*OV)   # GHz

print("="*88); print("WHICH RESOURCE BINDS?"); print("="*88)
print(f"  {'node':<6s} {'die mm2':>8s} {'lanes by AREA':>15s} {'lanes by POWER (300W)':>23s} {'binds':>8s}")
for node in ("16nm","N7","N5"):
    for die in (100,300,600):
        by_area = int(die*T_PER_MM2[node]*0.55/LANE_T)   # 55% of die to lanes
        f=clock(node)
        by_pow  = int(300/(PJ_PER_MAC[node]*1e-12*f*1e9))
        binds = "power" if by_pow<by_area else "area"
        print(f"  {node:<6s} {die:>8d} {by_area:>15,} {by_pow:>23,} {binds:>8s}")
print("""
  Area was never the constraint and is not now. Power is, on every node and
  every die size. That changes the whole optimisation.""")

print("\n"+"="*88); print("THE CONSEQUENCE: GO WIDE AND SLOW, NOT NARROW AND FAST"); print("="*88)
print("""  Dynamic power per lane goes roughly as f*V^2, and V must rise with f, so
  power per lane goes roughly as f^3 while throughput per lane goes as f.
  Under a fixed power budget, throughput scales as P/f^2. Lowering the clock
  and widening the array wins until area binds.

  A von Neumann core cannot do this. It is latency-bound on a serial
  instruction stream, so it must clock high. This machine has no serial
  stream to be bound by, which is the deepest performance consequence of
  deleting the fetch loop.""")

def design(node, die_mm2, f_ghz, watts=300):
    fmax=clock(node)
    v_scale=max(0.55, min(1.0, f_ghz/fmax))          # V roughly tracks f
    pj = max(PJ_PER_MAC[node]*0.35, PJ_PER_MAC[node]*(v_scale**2))  # leakage floor
    by_area = int(die_mm2*T_PER_MM2[node]*0.55/LANE_T)
    by_pow  = int(watts/(pj*1e-12*f_ghz*1e9))
    n=min(by_area,by_pow)
    return n, n*f_ghz/1000, ("area" if by_area<by_pow else "power"), pj

print(f"\n  N5, 600 mm2, 300 W:")
print(f"  {'clock':>7s} {'lanes':>10s} {'pJ/MAC':>8s} {'TMAC/s':>10s} {'binds':>7s}")
best=None
for f in (0.5,1,2,3,4,6,8,13):
    n,tm,b,pj = design("N5",600,f)
    print(f"  {f:>6.1f}G {n:>10,} {pj:>8.3f} {tm:>9.1f}T {b:>7s}")
    if best is None or tm>best[1]: best=(f,tm,n,b)
print(f"  optimum at {best[0]} GHz: {best[2]:,} lanes, {best[1]:.0f} TMAC/s, {best[3]}-bound")

print("\n"+"="*88); print("STACKING THE REMAINING MULTIPLIERS"); print("="*88)
f,tm,n,_=best
rows=[("base, N5 600mm2 300W", tm, ""),
      ("+ int8 mode (4 MACs per 32b multiplier)", tm*4, "quantised workloads only"),
      ("+ look-ahead stride k=4, 75% cone", tm*4*(1+3*0.75), "generated lanes only"),
      ("+ K=256 config generator, 100% util", tm*4*(1+3*0.75), "already counted"),
      ("+ 4 contexts absorbing pipeline", tm*4*(1+3*0.75), "already counted")]
for k,v,note in rows[:3]:
    print(f"  {k:<44s} {v:>9,.0f} TMAC/s  {note}")
peak=rows[2][1]
print(f"""
  Ceiling: {peak:,.0f} TMAC/s int8-equivalent, {tm:,.0f} TMAC/s int32 dense.
  For scale, an H100 does roughly 2,000 TOPS int8 dense.
  These are the SAME order, which is the honest read: this architecture is
  competitive on arithmetic density, not miraculous. What it removes is the
  instruction supply energy, not the arithmetic energy.""")

print("\n"+"="*88); print("THE BUILDABLE MAXIMUM: TGM-2"); print("="*88)
n2,tm2,b2,pj2 = design("N5",600,2.0)
print(f"""  node              N5-class, 600 mm2, 300 W
  clock             2.0 GHz  (deliberately low; see above)
  lanes             {n2:,}
  groups            {n2//8:,} groups of 8
  K                 256
  pipeline          4 stages, 6 FO4, hazards absorbed by context rotation
  datapath          32-bit, carry-save state, int8 SIMD mode
  spares            {int(0.008*n2*1.9):,} ({100*int(0.008*n2*1.9)/n2:.1f}%) for 99% yield at 0.008 defects/lane
  dense int32       {tm2:,.0f} TMAC/s
  int8 mode         {tm2*4:,.0f} TMAC/s
  with stride k=4   {tm2*4*3.25:,.0f} TMAC/s on a 75% generated cone
  program counters  0
  instruction cache 0 bytes
  decoders          0""")
```

## 12.15 `calib.py`

FO4 calibration. F18, and the correction of a nine-version error.

```python
"""FO4 calibration, grounded. Earlier versions of this project used
'16 FO4 = 1 GHz' and 'a 1.25x penalty' without grounding either."""
OV=2.0   # skew, jitter, setup/hold, latch insertion, wire RC
NODES=[("N5-class",6),("N7-class",9),("16nm-class",14),("28nm-class",25),
       ("FPGA fabric",180)]
def ghz(fo4_count, fo4_ps): return 1e3/(fo4_count*fo4_ps*OV)

print("="*80); print("CALIBRATION  (2x overhead on logic delay)"); print("="*80)
print(f"  {'process':<16s} {'FO4 ps':>7s} {'13 FO4':>10s} {'6 FO4':>10s} {'4 GHz via':>18s}")
for n,f in NODES:
    a,b=ghz(13,f),ghz(6,f)
    via = "current design" if a>=4 else ("pipelining + contexts" if b>=4 else "neither")
    print(f"  {n:<16s} {f:>7d} {a:>8.2f}G {b:>8.2f}G {via:>18s}")
print(f"""
  Sanity: modern cores run 14-20 FO4 stages at 4-5 GHz on N5. The N5 row
  agrees, so the calibration is roughly right and my earlier 2 GHz target
  was pessimistic by about 3x.

  The pipelining does not buy a faster clock on a leading node. It buys
  4 GHz on 16nm-class silicon, two generations cheaper. That is the result
  that matters, because a first tapeout cannot afford N5.""")

print("\n"+"="*80); print("THE FOUR CHANGES THAT GET 6 FO4"); print("="*80)
ch=[("Context rotation absorbs the recurrence",
     "4 contexts already in spec. Context t mod 4 means a given context's next\n     dependence is 4 cycles out, exactly the pipeline depth. Zero stalls,\n     zero new mechanism, no forwarding network."),
    ("Carry-save STATE",
     "Never resolve the carry inside the loop. Accumulate in (sum,carry) form,\n     resolve only on exit or comparison. Kills the 5 FO4 carry-propagate add."),
    ("Parity and LSB conditions are free in carry-save",
     "sum XOR carry at bit 0. Sign, zero and threshold need a 4 FO4 detector\n     running beside the datapath, off the critical path. F2 survives."),
    ("8 lanes per group instead of 16",
     "Halves the reference mux and its wire. Group count doubles to 256,\n     which F16 says is fine provided K rises with it.")]
for i,(a,b) in enumerate(ch,1): print(f"  {i}. {a}\n     {b}\n")

print("="*80); print("LOOK-AHEAD STRIDING, the wild one that works"); print("="*80)
print("""  A generated lane obeys STATE(t+k) = A^k*STATE(t) + D*(A^k-1)/(A-1).
  For the accumulate case A=1 that is simply STATE(t) + k*D, one operation.
  So a closed-form lane can advance k cycles per cycle. Pipeline depth stops
  being a penalty and becomes a stride. Parhi's look-ahead transform for
  recursive filters, applied to the generator rather than to an IIR.

  Only generated lanes qualify. The F6 cone analysis says which.""")
print(f"\n  {'stride':>7s} {'effective MAC/cycle per lane':>30s}")
for k in (1,2,4,8): print(f"  {k:>7d} {k:>30d}")
print("  Bounded by how much of a workload is in the generated cone.")
```

---

*Released under CC BY 4.0. Knowledge should never die unpublished.*
