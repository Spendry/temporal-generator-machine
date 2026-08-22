# Temporal Generator Machine

**Version:** 0.9
**Status:** Living document. Update on each design decision.
**Supersedes:** v0.1, the minimal von Neumann model, retained as Appendix A for calibration.

---

## 0. Standing Goal

**Build a post-von-Neumann temporal computation architecture in which memory is computed rather than stored.**

This goal governs every decision in this document. When a design choice trades stored state for a generator that reproduces that state from time, take the generator. When a mechanism requires an addressed array, look for the version that reaches the value by running the clock instead.

Speed is out of scope. Working is the bar. The v0.1 machine is kept only as a transistor-count reference, not as a target.

**Transistor count is not a constraint at this stage.** Spend area freely on anything that does not cost cycles. A working design can be scaled down later; a design crippled at birth by area anxiety cannot be scaled up. The one cost that still binds is the critical path, since a longer path lowers the clock and the clock is the only sequencer this machine has. Area is free. Time is not.

Two subordinate goals follow from the main one:

1. **Instructions are computed, not fetched.** Sections 1 through 3. Achieved in v0.2 and confirmed by simulation.
2. **Data is reached by time, not by address.** Section 5A, the state plane. Open.

---

## 0.1 The Claim

A von Neumann CPU stores instructions and retrieves one per cycle. This machine stores a **formula that produces instructions** and evaluates it per cycle. Time stops being an index into a table and becomes an argument to a function.

Everything else follows from that one substitution.

**Store only what cannot be computed.** A value derived from time by a known formula does not need a register. A value derived from data does. The line between those two is where the state plane sits.

---

## 1. The Three Levels

| Level | Name | Fires | Updates | Data-dependent |
|---|---|---|---|---|
| 1 | Lane | Every cycle | `instr <- instr + D1` | No |
| 2 | Group | Every II cycles | `D1 <- D1 + D2` (masked) | No |
| 3 | Host | Every window | Writes D2, mask, K, reads state | Yes |

Levels 1 and 2 run open-loop on the clock. Neither can see a data value, so neither can branch. Level 3 reads results at window boundaries and rewrites the generator. Time-driven inner, data-driven outer.

**The degree property.** Level 1 alone makes each lane's instruction stream linear in t. Level 2 makes it quadratic. Each level of hierarchy adds one degree to the polynomial in t that describes lane behavior. Hierarchy depth and expressive degree are the same number.

This is Babbage's method of finite differences, cascaded adders producing a degree-N polynomial with no multiplier present, applied to instruction words instead of logarithm tables.

---

## 2. The Lane

### 2.1 Contents

| Element | Width | Purpose |
|---|---|---|
| `STATE` | 8 bits | Working value. The lane's accumulator. |
| `K` | 8 bits | Local constant, written by host. |
| `INSTR` | 6 bits | The instruction executing this cycle. |
| `D1` | 6 bits | Per-cycle increment applied to INSTR. |
| ALU | 8 bits wide | Add, NAND, mux, zero-detect. |
| Generator adder | 6 bits | Segmented. Adds D1 to INSTR. |
| Source mux | 4:1, 8 bits | Selects the ALU's second input. |

No D2 register sits in the lane. Level 2 broadcasts one D2 to the whole group, gated by a per-lane mask bit. That choice cuts a register and an adder from every lane and still lets lanes diverge, since a masked lane keeps its old D1 while its neighbors advance.

### 2.2 The Generated Instruction Word

Six bits, three independent fields:

```
 5  4  3   2  1   0
[ opcode ][ src ][w]
```

| Field | Width | Values |
|---|---|---|
| `opcode` | 3 | 000 HOLD, 001 PASS, 010 ADD, 011 NAND, 100 LOADK, 101 SUB, 110 SHL, 111 ZERO |
| `src` | 2 | 00 west neighbor, 01 K, 10 own STATE, 11 east neighbor |
| `w` | 1 | Write enable. 0 makes the cycle a no-op regardless of opcode. |

**The carry break.** Adding D1 to a packed word would let a carry out of `w` corrupt `src`, and a carry out of `src` corrupt `opcode`. The generator adder breaks its carry chain at bit 1 and bit 3, so each field increments modulo its own width and none of them interact. That costs nothing. It saves two AND gates worth of carry logic per break.

### 2.3 Period Comes Free

A field of width w incremented by D every cycle repeats with period:

```
P = 2^w / gcd(D, 2^w)
```

For the 3-bit opcode field:

| D1 opcode field | Period | Sequence |
|---|---|---|
| 0 | 1 | same opcode forever |
| 4 | 2 | alternates between x and x+4 |
| 2 | 4 | four-step cycle |
| 1 | 8 | walks all eight |

No modulo hardware, no wrap logic, no counter. The register width does it. A lane's repetition period is a consequence of its D1, not a separately configured parameter.

Note the distinction. The **lane period** comes from D1 and field width. The **group II** is a separate number, the interval at which level 2 fires. Both exist and they need not match.

### 2.4 One Lane Cycle

Everything below happens between two rising edges.

1. `src` field selects one of four values onto the B input of the ALU.
2. ALU computes with `STATE` as A and the selected value as B. Both the adder and the NAND array settle. The opcode's low bits pick the mux output.
3. On the edge, if `w` is 1, `STATE` latches the ALU result.
4. On the same edge, `INSTR <- INSTR + D1` through the segmented adder.
5. If this cycle ends a group window and the lane's mask bit is set, `D1 <- D1 + D2`.

Steps 3, 4 and 5 all commit on one edge. The lane executes an instruction and produces its next instruction in the same cycle, which is why no fetch stage exists.

---

## 3. The Group

### 3.1 Contents

| Element | Width | Purpose |
|---|---|---|
| `D2` | 6 bits | Broadcast second difference. |
| `MASK` | 1 bit per lane | Which lanes accept D2 this window. |
| `II counter` | 3 bits | Modulo-N counter. Fires level 2 on wrap. |
| `PHASE` | 3 bits | Offset constant. Sets where in the II this group's window falls. |

### 3.2 Phase as Storage

If group B consumes what group A produces, and B's window sits three cycles behind A's, no FIFO is needed between them. The skew is the FIFO. Every cycle of phase offset is a register nobody built.

The offset also absorbs physical clock skew, since tolerance grows with the size of the offset already scheduled. Distribute one fast reference, give each group a modulo-N counter and a phase constant, and clock design stops being the hard part.

### 3.3 The Power-of-Two Constraint

Group IIs must be powers of two.

With arbitrary integer IIs, the hyperperiod of a set of groups is their least common multiple. Three groups at 3, 5 and 7 gives a hyperperiod of 105, and any stored schedule would scale with 105 rather than with each group's own II. Powers of two collapse the hyperperiod to the largest single II.

This machine does not store schedules, so the constraint costs less here than it would elsewhere. It still applies to level 3, which has to know when windows align.

---

## 4. The Host

Level 3 does four things and nothing else:

1. Write `K`, `D1`, `D2`, `MASK`, `PHASE` at reset or at a window boundary.
2. Read lane `STATE` at a window boundary.
3. Compare a read value against a constant.
4. Choose the next configuration based on that comparison.

Item 4 carries the entire data-dependent control of the machine. It is the branch, and it is the only branch. Branch latency quantizes to one group window.

The host can be the minimal von Neumann machine from Appendix A. Eight opcodes and one accumulator suffice for compare-and-reconfigure.

---

## 5. Does It Compute

Three questions decide whether the thing deserves the name.

### 5.1 Can it produce a function absent from its instruction set

Yes, and this is the sharpest demonstration.

**Demonstrator A: multiply.** No lane opcode multiplies. Configure one lane with `opcode = ADD`, `src = K`, `w = 1`, `D1 = 0`, `K = a`, `STATE = 0`. The lane adds a to itself every cycle. Run it for b cycles and read `STATE = a * b`. The host counts windows and stops it, which is where the data dependence lives.

Multiplication exists nowhere in the hardware. It exists in the duration.

**Demonstrator B: squares.** Set a lane to `ADD` with `src = K`, and let level 2 increment K's contribution by a constant each window. First differences of t^2 are the odd numbers, and their difference is 2. Set `D2` to produce that and the lane emits 1, 4, 9, 16 with no multiplier anywhere. This is the difference engine running on the same silicon that runs demonstrator A.

**Demonstrator C: alternation.** Two lanes, II of 2, `D2 = 0`. Lane 0 runs ADD forever. Lane 1 gets `D1 = 4` in the opcode field, so it alternates HOLD and LOADK on a period of 2. Lane 1 gates the input, lane 0 accumulates. A two-phase pipeline with no control logic and no state machine, produced by one increment value.

### 5.2 Is it Turing-complete

Under the usual finite-memory caveat that applies to every physical CPU, yes.

- **Functional completeness:** ADD and NAND in the lane ALU. NOT is x NAND x. AND is NAND then NOT. Subtraction is NOT plus one, then ADD.
- **Storage:** the array of lane `STATE` registers, plus host memory.
- **Unbounded iteration with data-dependent exit:** level 3 reads a `STATE`, compares, and rewrites the configuration. That is a while loop.

Remove level 3 and the machine becomes a fixed-function signal processor. It would still run demonstrators A, B and C, and it would not be a CPU. The claim rests on level 3.

### 5.3 Does it have defined state and a defined step

Machine state at any instant:

| Element | Bits, per lane | 4-lane group |
|---|---|---|
| STATE | 8 | 32 |
| K | 8 | 32 |
| INSTR | 6 | 24 |
| D1 | 6 | 24 |
| Group D2 | n/a | 6 |
| Group MASK | n/a | 4 |
| Group II counter | n/a | 3 |
| Group PHASE | n/a | 3 |
| **Total** | **28** | **128** |

128 bits fully describe a running four-lane group mid-execution. Copy them and you have copied the computation.

Reset clears `STATE`, `INSTR` and the II counter, then holds while the host writes `K`, `D1`, `D2`, `MASK` and `PHASE`. Release and the first edge executes.

---

## 6. Cost

### 6.1 Per Lane

| Element | Transistors |
|---|---|
| STATE register, 8 bit | 220 |
| K register, 8 bit | 220 |
| INSTR register, 6 bit | 150 |
| D1 register, 6 bit | 150 |
| Generator adder, 6 bit segmented | 150 |
| Lane ALU, 8 bit add + NAND + mux + zero | 320 |
| Source mux, 4:1 x 8 bit | 100 |
| Write enable and mask gating | 50 |
| **Lane total** | **~1,360** |

### 6.2 Per Group, Four Lanes

| Element | Transistors |
|---|---|
| 4 lanes | 5,440 |
| D2 register and broadcast | 180 |
| Level-2 adder, 6 bit | 150 |
| MASK register | 100 |
| II counter and phase compare | 200 |
| **Group total** | **~6,070** |

### 6.2a Per Lane, With the State Plane

| Element | Transistors |
|---|---|
| S register, 8 bit | 220 |
| S adder, 8 bit | 224 |
| SMODE register and mux | 80 |
| Nonzero compare and w gating | 40 |
| **S-lane total** | **~564** |

A state lane costs 41 percent of a compute lane. Group `THRESH` and the `GROUP_REDUCE` OR tree add about 260 per group. A four-lane group with the state plane lands near **8,590 transistors**, up 42 percent from 6,070.

### 6.3 The Generator Beats the Table

The argument that decides whether this design is worth building.

Store a schedule and each lane needs config storage proportional to the hyperperiod. At a hyperperiod of 105 cycles and 6 bits per entry, that is 630 bits, roughly 3,800 transistors of SRAM per lane before the address decoder.

The generator costs three registers and one adder, about 450 transistors, and that number does not move when the hyperperiod grows. Table cost scales linearly with period. Generator cost stays flat.

Crossover sits near a period of 12 cycles. Above that, generate. Below it, store.

---

## 6A. The State Plane

Every compute lane `L_i` gets a correlated state lane `S_i`. The state plane is where computed memory lives.

### 6A.1 What It Is

`S_i` sees three things: its own prior value, the state of the lane it shadows, and a group-wide reduction. It has no generator of its own. It inherits `L_i`'s timing, which keeps its cost near a third of a compute lane.

| Element | Width | Purpose |
|---|---|---|
| `S` | 8 bits | Accumulated summary of `L_i`'s history. |
| `SMODE` | 2 bits | Update rule. Written by host, or by level 2. |
| `THRESH` | 8 bits | Comparison constant. Shared per group, not per lane. |
| Adder | 8 bits | Reuses no lane hardware. Runs in parallel with the lane ALU. |

### 6A.2 Update Rules

| SMODE | Name | Effect on each edge |
|---|---|---|
| 00 | FREEZE | `S` unchanged. |
| 01 | INTEGRATE | `S <- S + L.STATE`. Running sum of the lane's whole history. |
| 10 | COUNT | `S <- S + 1` when `L.STATE` is nonzero. Event counter. |
| 11 | TRACK | `S <- S + GROUP_REDUCE`. Couples the lane to its group. |

`GROUP_REDUCE` is an OR tree across the zero-detect outputs of every lane in the group. It reads 1 when any lane holds a nonzero value and 0 when all lanes have converged. One OR tree per group, roughly 40 transistors.

### 6A.3 The Feedback Path, and What It Must Not Touch

`S_i` writes back into `L_i` through exactly one wire:

```
w_effective = INSTR.w AND (S_i != 0)
```

Under SMODE bit inversion, the sense flips to `S_i == 0`.

**The opcode schedule stays a closed-form polynomial in t. The write mask becomes a function of data.** That split is the whole design of the feedback path, and it preserves three properties that would otherwise die:

- Levels 1 and 2 remain open-loop, so the generator stays one adder.
- Machine timing remains data-independent, since a masked write takes the same cycle as an unmasked one. Constant-time execution survives as a structural property.
- Any cycle's configuration is still computable without simulating up to it.

Letting `S_i` write `Δ₁` instead of `w` would give tighter feedback and destroy all three. That path stays closed.

### 6A.4 Why This Is Memory

Data dependence currently lives at level 3, so branch latency quantizes to a group window. The state plane pulls conditional behavior down to cycle granularity without touching the schedule.

Retrieval works by running time. A value's address is the pair (lane, cycle), and you reach it by advancing the clock rather than by driving an address bus. Since levels 1 and 2 are closed form, the configuration at cycle t is computable directly, so only the state plane needs checkpointing. Everything else regenerates.

**The energy argument.** A DRAM access runs three orders of magnitude above an integer add. Any value reachable in fewer than roughly a thousand adds costs less to recompute than to fetch. Compilers already exploit this under the name rematerialization, and ML training does it as gradient checkpointing, recomputing activations rather than holding them. Both recompute to save memory. This machine recomputes because it has no memory to save to.

**The retention question is unresolved.** Rematerialization works when a value is cheap to reproduce and expensive to hold. A machine whose working set is a long random sequence has no formula to fall back on, and the state plane holds only a summary, not the sequence. Whether real workloads decompose into a computable part plus a small non-computable residue is the load-bearing assumption of the whole goal. Section 10 carries it.

### 6A.5 Two Cascades, One Shape

Simulation of demonstrator B surfaced a symmetry neither level of the spec had named.

- The **temporal cascade** runs down the hierarchy. `Δ₂` feeds `Δ₁` feeds `INSTR`. It produces polynomials in t on the instruction word.
- The **spatial cascade** runs down the lane chain. Lane 0 feeds lane 1 feeds lane 2. It produces polynomials in t on data.

Same structure, same registers, same adder, different axis. Demonstrator B needs the spatial one, because the Δ chain acts on instruction words and squares are a fact about data.

The consequence is a design knob: for a degree-N polynomial, spend hierarchy depth or spend chain length. Depth costs a register and an adder per lane. Length costs a lane and one cycle of latency. The two trade along a continuous line.

---

## 6B. Simulation Results

`tgm2.py` implements v0.4. Read-old, write-new commit semantics, one edge per step. `tgm.py` is the v0.2 simulator, kept for the 8-bit results.

### v0.4 Changes, All Bought With Area

| Change | From | To | Reason |
|---|---|---|---|
| Datapath | 8 bit | 16 bit | The 8-bit wrap capped squares at 225. Now exact past 1600. |
| Opcode field | 3 bit | 4 bit | Room for MUL, MAC, XOR, MIN, MAX, CMPGT. |
| Source field | 2 bit | 3 bit | Compute lanes can now read the state plane, a neighbor's state plane, and GROUP_REDUCE. |
| Multiplier | absent | MUL and MAC | A systolic FIR is unreachable without it. |
| Opcode order | arbitrary | HOLD at 0000, ADD at 1000 | Puts {HOLD, ADD} 8 apart, so a lane can alternate compute and hold at period 2. Verified. |

### Results

| Test | Result |
|---|---|
| A, multiply by duration | 42. PASS |
| B, squares, spatial cascade | Exact through 1600 at 16 bits. PASS |
| C, w-field gating | Alternate-cycle accumulation. PASS |
| D, level 2 rewriting level 1 | Lane rate becomes a function of t. PASS |
| E, NAND and SUB | PASS |
| Opcode reorder, {HOLD, ADD} at period 2 | ADD, HOLD, ADD, HOLD. PASS |
| F, self-halting accumulator | Stops at 56, first value over THRESH=50, no overshoot. PASS |
| G, convergence detect | GROUP_REDUCE falls at cycle 8 for starts (3, 5, 8). PASS |
| H, 4-tap systolic FIR | Exact. PASS |
| H, 8-tap systolic FIR | Exact. PASS |

### Instruction Accounting, 8-Tap FIR, 1000 Samples

| Machine | Instructions issued |
|---|---|
| Scalar von Neumann, unrolled | 26,000 |
| TGM, setup writes | 32 |
| TGM, steady state | 0 |

The TGM figure does not grow with sample count. This is the first measured result that favors the architecture on something other than elegance.

---

## 6C. Findings From v0.4

**The guard cannot be a register.** GUARD started as a latched state-plane mode, one of the four update rules. It overshot by exactly one write: the comparison ran against the pre-edge STATE, so the lane took one more operation after crossing the threshold. Making the guard combinational, evaluated against the live STATE in the same cycle, fixed it exactly.

The general form: **any state-plane mode that gates the current cycle must be combinational, and any mode that summarizes history must be latched.** Those are different circuits and the spec had them as one. GUARD_LT and GUARD_GE are comparators. INTEGRATE, COUNT, TRACK and DECAY are accumulators. The cost is a compare in the write-enable path, which is the one place where area does buy time and the trade is worth taking.

**Guards need both senses.** Demonstrator G froze at cycle 0. With GUARD_LT and THRESH=1, a lane starting at 3 evaluates 3 < 1 as false, so its write-enable never asserted and it could never count down to release itself. A guard that gates its own escape is a deadlock. Both senses now exist: GUARD_LT for run-until-exceeded, GUARD_GE for run-until-drained.

**The FIR was right and the test was wrong.** The 4-tap FIR looked like a failure against my reference model. The machine was computing a standard unit-delay FIR and the reference was computing a decimated one. The 2-deep delay line advances samples by two positions per lane while the partial sum advances one lane per cycle, and the two motions compose into a unit delay between adjacent taps. Fill latency is n+1 cycles for n taps, after which output is valid every cycle.

Worth recording as a habit: when a systolic result disagrees with a reference, check the reference's delay assumption before touching the machine.

---

| Demonstrator | Configuration | Result |
|---|---|---|
| A, multiply | 1 lane, ADD from K, K=7, run 6 cycles | 42. PASS |
| B, squares | 2 lanes, spatial cascade | 1, 4, 9 through 225. PASS |
| C, w-gating | 1 lane, Δ₁ sets only the w field | Accumulates on alternate cycles. PASS |
| D, level 2 | 1 lane, II=4, Δ₂ drives Δ₁.w | Lane rate becomes a function of t. PASS |
| E, completeness | NAND(x,x), SUB | Inversion and subtraction correct. PASS |

Live state of a 4-lane group measured at 128 bits, matching section 5.3.

### Findings That Changed the Spec

**Chain orientation.** Demonstrator B failed on first run. Lane 0's west port reaches the group boundary, not lane 1, so a producer placed at the higher index is invisible to its consumer. Rule: producers occupy lower indices, data flows west to east.

**The opcode field cannot gate accumulation.** Δ₁ = 4 gives period 2, but the encoding fixes the pair at {x, x+4}. Under the v0.2 opcode order that pairs ADD with SHL. ADD and HOLD are not reachable together. Gating has to come from the w bit.

The general result is sharper than the specific one. **Opcode numbering is load-bearing.** Which opcodes sit 4 apart determines which pairs a lane can alternate between at period 2, which opcodes sit 2 apart determines the period-4 rotations, and so on down. The usual freedom to number opcodes arbitrarily does not exist here.

---

## 6D. The Time Axis, Pushed

If time is the storage medium, then an unused cycle is unused storage and a short hyperperiod is a small disk. v0.5 spends the time axis as hard as v0.4 spent area.

### 6D.1 Reversal: Coprime Periods, Not Powers of Two

Section 3.3 required group IIs to be powers of two, to collapse the hyperperiod. **That decision is retired.**

It was correct when schedules were stored, since table size scales with hyperperiod. It is wrong now that schedules are generated, since generator cost is flat in period. Under the goal in section 0, a large hyperperiod is not a cost. It is free storage.

Measured, 8 lanes:

| Period set | Hyperperiod |
|---|---|
| Powers of two, {2,4,8,16,8,4,2,16} | 16 cycles |
| Coprime, {3,5,7,11,13,17,19,23} | 111,546,435 cycles |

Roughly 62 bits of phase and period state hold 111.5 million cycles of non-repeating schedule, near 1.8 million cycles of distinct behavior per bit. That ratio is the clearest single number behind "memory computed, not stored."

The decision that led here still did its job. Powers of two were the right call for a machine that stored its schedule, and holding that constraint is what made the generator-versus-table comparison in section 6.3 legible in the first place.

**Cost:** a non-power-of-two period needs a modulo-p counter with a comparator, since register width no longer supplies the wrap. Area, not latency. Accepted under the section 0 rule.

### 6D.2 Rendezvous Is Arithmetic, Not Signaling

With lane i holding a given opcode when `(φ_i + t) mod p_i == r_i`, asking when several lanes coincide is a system of congruences. The Chinese remainder theorem solves it directly.

Verified: lanes with periods {3,5,7} and residues {1,4,2} meet at t = 79 and only at t = 79 within the 105-cycle hyperperiod. Predicted by CRT, confirmed by exhaustive search.

**No barriers, no handshakes, no locks, no arbitration.** Synchronization between lanes is a closed-form solve, computable before the machine runs. This is the property that a fetch-based machine cannot have at any price, because its future depends on instructions it has not read yet.

### 6D.3 Fast-Forward

Levels 1 and 2 are closed form, so the state of a degree-2 field at cycle t is:

```
INSTR(t) = (a + b*t + c*t*(t-1)/2) mod 2^w
```

Verified against 10,000 stepped cycles: identical. The machine can be advanced 10,000 cycles with one multiply.

Three consequences. The host can skip a prologue rather than run it. A checkpoint stores coefficients plus the state plane, and nothing else. Any lane's future is inspectable without simulation, which is what makes 6D.2 possible.

### 6D.4 The Three Axes of Lane Autonomy

"Lanes choose when they compute what" decomposes into three independent questions, and the machine currently answers two.

| Question | Mechanism | Depends on | Status |
|---|---|---|---|
| Whether to commit | `w` bit gated by the guard | Data | Working, v0.4 |
| What to execute | opcode field driven by Δ₁ | Time | Working, v0.2 |
| When to execute | per-lane phase φ_i | Lane index | **Missing** |

The gap is phase. Every lane currently evaluates its schedule at the same t, so the generator has no dependence on lane position. In polyhedral terms the machine implements θ(t) and not θ(p, t), and p is half the map.

**The fix is cheap and self-similar.** Give each lane φ_i, then `INSTR_i(t) = f(t + φ_i)`. One coefficient set produces N distinct instruction streams. And since φ_i = i × stride is linear in lane index, the phase plane is generated by the same three-register cell running down the chain. That makes three instances of one structure: temporal cascade down the levels, spatial cascade down the chain, phase cascade across lane index.

### 6D.5 Contexts: Reclaiming Dead Cycles

The 8-tap FIR wrote on 138 of 208 lane-cycles. One third of the machine's storage medium sat idle.

Add a context field to the generated instruction word, selecting among several `STATE` registers per lane. Δ₁ on that field rotates contexts with no scheduler, no arbiter and no thread state, because context selection is produced by the adder that was already running. Two interleaved contexts saturate the measured FIR duty cycle.

Non-uniform allocation comes from the decode, not the increment. A 2-bit context field mapping {00,01,10} to A and {11} to B gives a 3:1 split, so time allocation becomes a wiring choice rather than a scheduling decision.

This is barrel processing with the round-robin replaced by a Δ. Tera MTA and XMOS rotate contexts with hardware arbitration. Here the rotation is generated, so it costs nothing per cycle and it is knowable in advance.

---

## 6E. v0.5 Measured

`tgm3.py` implements phase, coprime periods and contexts. `anti.py` runs the comparison including workloads built to fail.

### Correction to 6D.5

The claim that the FIR left 33.7 percent of its cycles idle was wrong. Two metrics were conflated:

| Metric | Value |
|---|---|
| Write-enable asserted | 208/208, 100 percent |
| STATE value changed | 138/208, 66.3 percent |

The gap is fill and drain, where lanes multiply-accumulate zeros. That is pipeline work, not idle. **The FIR is already saturated and contexts buy nothing there.** Contexts pay where a guard creates real idle: a self-halting accumulator ran 8/20 lane-cycles at one context and 20/20 at two, producing two independent accumulations from one lane and one adder.

### Mechanisms Verified

**Phase.** Five lanes, identical coefficients, φ = 0 through 4, period 5. Output is a Latin square: every lane holds a different opcode every cycle and each walks the same sequence offset by its index. That is a systolic wavefront generated rather than wired, and it is θ(p, t) with the p dependence present for the first time.

**Coprime periods.** Opcode field wrapping at p instead of 16 verified at p = 3, 5 and 7. Clean repeat, no dead codes, no wrap logic beyond the comparator.

**Contexts.** Duty on a guarded workload went 40 percent to 100 percent with two contexts, holding two separate accumulators in one lane.

### Comparison, Scalar von Neumann at 1 IPC Against 8 Lanes

| Workload | vN cycles | TGM cycles | Ratio |
|---|---|---|---|
| 3x3 stencil, 256x256 | 786,432 | 8,196 | 96.0x |
| Vector add, 8k | 32,000 | 1,002 | 31.9x |
| 8-tap FIR, 1000 samples | 26,000 | 1,009 | 25.8x |
| Dot product, 8k | 24,000 | 1,009 | 23.8x |
| Squares to 1000 | 3,000 | 1,002 | 3.0x |
| Binary search, n=1024 | 60 | 200 | 0.3x |
| Linked list, 1000 nodes | 4,000 | 20,000 | 0.2x |
| Branchy parser, 10k tokens | 80,000 | 200,000 | 0.4x |
| Quicksort partition, 8k | 56,000 | 160,000 | 0.3x |

### The Losses Share One Cause

Every losing row costs one host round trip per data-dependent decision, because level 3 is the only place a decision can change what executes next. The guard decides **whether** a lane commits. It cannot decide **what** the lane does next, and it cannot compute an address.

**The wins scale with lane count. The losses do not scale at all.** A 1024-lane machine loses the branchy parser by the same factor as an 8-lane one, because the bottleneck is serial round trips and lanes do not help.

Sensitivity says break-even needs a host round trip under 6 to 8 cycles. Nothing at the far end of a group-window boundary hits that. A round trip that cheap is a per-lane sequencer, which is a different machine.

### What Scales

| Lanes | MAC/cycle | Coefficient bits | Hyperperiod |
|---|---|---|---|
| 4 | 4 | 80 | 1.2e3 |
| 8 | 8 | 160 | 1.1e8 |
| 16 | 16 | 320 | 9.6e20 |
| 32 | 32 | 640 | 3.6e52 |

Instruction storage stays flat per lane. Expressible schedule grows superexponentially in lane count. Arithmetic throughput grows linearly. Those are three different growth rates from one structure.

---

## 6F. The Correspondent Channel

v0.5.1 traced every loss to one cause: the guard controls **whether** a lane commits, never **what** it does or **where** it reads. The state plane already sits beside every lane. Making that channel bidirectional and giving it a small ALU converts it from a shadow into a coupled controller.

### 6F.1 Decomposing the Round Trip

The 20-cycle figure was a lump. Split:

| Stage | Cycles |
|---|---|
| Read mux and arbitration | 6 |
| Host decision logic | 4 |
| Config write and broadcast | 6 |
| Resync to window boundary | 4 |

A mailbox removes the first and third. A correspondent that decides locally removes all four.

| Design | Round trip |
|---|---|
| v0.5, no correspondent | 20 |
| v0.6, mailbox only | 10 |
| v0.6, correspondent ALU | 2 |

### 6F.2 The Loss Column, Rerun

| Workload | v0.5 | Mailbox | Correspondent ALU |
|---|---|---|---|
| Binary search, n=1024 | 0.30x | 0.60x | **3.00x** |
| Branchy parser, 10k tokens | 0.40x | 0.80x | **4.00x** |
| Quicksort partition, 8k | 0.35x | 0.70x | **3.50x** |
| Linked list, 1000 nodes | 0.20x | 0.40x | **2.00x** |

**A mailbox alone flips nothing.** Halving the round trip halves the loss and leaves every row losing. Moving the decision into the correspondent flips all four, which is a ten-fold swing on the worst case.

Worth naming: the win comes from the decision moving, not from the channel existing. A faster path to a distant decider is a smaller version of the same mistake.

The linked-list row flips only on the arithmetic. It still needs an addressed array to chase a pointer into. The correspondent can select among the sources a lane already has. It cannot invent memory that is not there.

### 6F.3 What the Correspondent May Drive

| Scope | Gains | Closed form | CRT | Constant time |
|---|---|---|---|---|
| `w` only, the v0.4 guard | Whether to commit | Yes | Yes | Yes |
| Plus `src` | Where to read from | No | Yes | Yes |
| Plus `opcode` | What to execute | No | No | Yes |
| Plus `ctx` | Which accumulator | No | No | Yes |

Driving `src` or `opcode` from data ends fast-forward and rendezvous for that lane, since `INSTR(t)` stops being a function of t alone. Constant-time execution survives at every scope, because a redirected operation still takes one cycle.

### 6F.4 Properties Go Per-Lane

The resolution that makes the whole thing safe: **mode is a per-lane declaration, not a machine-wide switch.**

A lane in GENERATED mode keeps closed form, rendezvous and fast-forward. A lane in CORRESPONDENT mode trades them for data-dependent control. Verified: five lanes at periods {3,5,7,11,13}, three generated and two correspondent, and CRT still solves the generated subset exactly. Predicted t = 79, brute force confirms t = 79 and nothing else in the 105-cycle window.

So a 32-lane group can run 30 systolic lanes with full closed-form guarantees beside 2 pointer-chasing lanes. The guarantees do not have to be given up globally to be given up anywhere.

### 6F.5 The Upward Path

Level 3 seeing level 1 is a reduction problem, not a channel problem. A sum, max or argmax tree over the correspondent plane hands level 3 a digest in one read at log depth.

| Lanes | Polling reads | Tree reads | Tree depth |
|---|---|---|---|
| 8 | 8 | 1 | 3 |
| 128 | 128 | 1 | 7 |
| 1024 | 1024 | 1 | 10 |

Polling cost stops scaling with lane count, which is what made the read-mux stage cost 6 cycles to begin with. GROUP_REDUCE from v0.3 is the 1-bit case of this tree.

---

## 6G. Evidence Audit

### Measured

Simulator against an independent reference, or algebra against exhaustive search.

FIR exact at 4 and 8 taps. Squares, multiply, NAND, SUB. Guard overshoot and guard deadlock, both found rather than predicted. Phase Latin square at 5 lanes. Coprime opcode periods at 3, 5 and 7. Context duty 40 to 100 percent. CRT rendezvous t = 79 confirmed by exhaustive search. Fast-forward matched against 10,000 stepped cycles. Mixed-mode CRT survival.

### Asserted

Every von Neumann baseline number. `HOST_RT = 20` and its four-stage split. Correspondent ALU at 2 cycles. All transistor counts. The energy argument, cited but never computed for this datapath. All 32-lane and 1024-lane behavior, extrapolated from a simulator that has never exceeded 8. Compiler feasibility.

**Every ratio in every comparison table is a simulator number divided by a number I chose.** The v0.6 loss-column flip rests entirely on HOST_RT = 20 and correspondent = 2.

### Critical Path, First Timing Check

| Path | FO4 |
|---|---|
| Generator, INSTR + Δ₁ to decode | 7 |
| Guard, STATE to compare to write-enable | 7 |
| Data, src mux to ADD to write | 10 |
| Correspondent override, registered | 12 |
| Correspondent override, combinational | 18 |
| **Data, src mux to MAC to write** | **20** |

Typical high-performance pipeline stage runs 14 to 18 FO4. The MAC sets the floor at 20 whatever else happens, so a clock penalty near 1.25x is structural.

| Workload | Cycle ratio | Wall-clock ratio |
|---|---|---|
| 3x3 stencil | 96.0x | 76.8x |
| 8-tap FIR | 25.8x | 20.6x |
| Dot product | 23.8x | 19.0x |
| Branchy parser | 4.0x | 3.2x |
| Binary search | 3.0x | 2.4x |

Survivable. Every headline drops by a fifth and none of them invert.

**A surprise worth recording.** The combinational correspondent override lands at 18 FO4, under the MAC's 20, so it is free at this configuration and `correspondent = 1` may be defensible rather than 2. That reverses what I said in 6F. The caveat is that pipelining the MAC drops the data path to about 12 and promotes the combinational override to critical, so the two decisions are coupled and cannot be made separately.

### Still Untested

- Compiled von Neumann baseline, real instruction counts rather than my formula
- SIMD baseline. AVX-512 FMA is the actual competitor, not a scalar core at 1 IPC
- Energy per operation computed for this datapath
- Synthesis for real area and Fmax
- Simulator beyond 8 lanes
- A workload chosen by someone other than me
- Whether Pluto or isl output maps onto this ISA

---

## 6H. Full Regression, v0.6

`tgm4.py` is the first simulator with a working correspondent. `regress.py` runs every test from every prior version against it.

### 15/15 Pass

Multiply, squares to 40 terms, w-gating, HOLD/ADD period-2 pair, NOT via NAND, SUB, level 2 altering lane rate, self-halt at threshold, GROUP_REDUCE falling at max start, FIR exact at 4 and 8 taps, FIR duty, phase Latin square, coprime periods, context duty.

### One Regression Found, In v0.5

v0.5 shipped with level 2 silently dead:

```
nd.append(L.D1 if not(fires and L.MASK) else L.D1)
```

Both branches return `D1`, so `Δ₂` never applied. Confirmed by running v0.5 with `Δ₂` set and getting output identical to `Δ₂ = 0`. The whole second level of the hierarchy, the thing that makes instruction streams quadratic in t rather than linear, did nothing for an entire version.

**No test caught it because v0.5's own test list dropped demonstrator D.** The regression was introduced during the rewrite that added phase and contexts, and it survived because I re-verified only the features I had just built. That is the failure mode a regression suite exists to prevent, and it took three versions to notice.

### Collatz: Converting an Asserted Number to a Measured One

The v0.6 loss-column flip was pure arithmetic. Collatz tests it directly, because it is data-dependent opcode selection with no addressed memory: even goes to SHR, odd goes to TRIP (3x+1), and the PARITY correspondent drives the opcode field.

| n | TGM cycles | True steps |
|---|---|---|
| 6 | 8 | 8 |
| 7 | 16 | 16 |
| 11 | 14 | 14 |
| 27 | 111 | 111 |
| 97 | 118 | 118 |
| 871 | 101 | 178 |

Five exact at one cycle per step. The 871 case overflows: its trajectory peaks at 190,996 against a 16-bit ceiling of 65,535. Datapath width, not a logic fault. A 20-bit datapath covers it.

Against a scalar core at 111 steps, counting a 6-cycle average mispredict penalty because Collatz parity is close to a coin flip: 1,221 cycles against 111, or **8.8x after the 1.25x clock penalty**. The correspondent selects the opcode with no speculation, so nothing can be mispredicted and the timing is data-independent.

### The Override Must Be Combinational

Collatz failed on the first run, returning 2 cycles for n = 6. The registered override reads the previous cycle's state, so the lane decided each step using the parity of the value *before* the operation, not after.

**Any loop whose decision depends on the value just computed requires a combinational override.** Registered is stale by exactly one step, and staleness is silent: the machine keeps running and produces plausible wrong answers.

This settles the open question from 6F and 6G in the other direction from 6F's guess. The timing check in 6G measured the combinational override at 18 FO4, under the MAC's 20, so it costs nothing at this configuration. Correspondent latency is **1 cycle, measured**, not the 2 that was assumed. The coupling noted in 6G still holds: pipelining the MAC would drop the data path to about 12 and promote the combinational override to critical.

### What Is Still Modeled

Binary search, linked list and quicksort all need an array the machine does not have. Their rows in the 6F loss table remain arithmetic. Collatz is the only data-dependent workload with a measured cycle count.

---

## 6I. v0.7: Delete the Opcode

One cut, chosen because it serves the goal in section 0 rather than despite it.

**Every lane becomes a single fused operation:**

```
STATE <- (c0*STATE + c1*src + c2) >> c3
```

Opcodes become coefficients. ADD is c0=1, c2=k. MUL is c0=0, c1=a. HOLD is c0=1 with the rest zero. SUB is c1=-1. The instruction stops being a symbol looked up in a table and becomes a number computed by an adder, which is the purest available form of "instructions computed, not fetched."

The clue that pointed here was the v0.5.1 finding that opcode *numbering* was load-bearing. When the encoding of a field starts doing architectural work, the field is carrying something the architecture should carry directly.

### What Got Deleted

| Removed | Because |
|---|---|
| Opcode field, 4 bits | Opcodes are coefficients |
| Instruction decoder | Nothing symbolic remains to decode |
| Segmented carry break | The word is one number, carry runs full width |
| Opcode-numbering constraint | No encoding, so no load-bearing ordering |
| OPBASE register | Gone with opcodes |
| Period on the opcode field | Period lives on the coefficient generator |
| Eight state-plane modes | The correspondent is the same Gen cell as the lane |
| Per-lane MASK | Each lane owns its Δ₂, no broadcast wiring |
| src codes for K, ZERO, ONE | c1 and c2 are literals already |
| Separate opcode override path | The correspondent writes coefficients directly |

Ten mechanisms gone. Distinct component types drop from about fifteen to **three**: the Gen cell, the fused MAC-plus-shift, and a comparator.

### Timing

| Path | FO4 |
|---|---|
| v0.6 MAC, unpipelined | 20 |
| v0.6 combinational opcode override | 18 |
| v0.7 MAC pipelined, multiply / add+shift | 13 |
| v0.7 coefficient override | 8 |

Clock gain **1.54x**. The override drops to 8 FO4 only because deleting opcodes deleted the decoder from the override path, so pipelining the MAC no longer promotes the override to critical. One cut resolved both halves of the coupling flagged in 6G.

| Workload | Cycles | v0.6 wall | v0.7 wall |
|---|---|---|---|
| 3x3 stencil | 96.0x | 76.8x | 118.2x |
| 8-tap FIR | 25.8x | 20.6x | 31.8x |
| Dot product | 23.8x | 19.0x | 29.3x |
| Collatz | 11.0x | 8.8x | 13.5x |
| Branchy parser | 4.0x | 3.2x | 4.9x |
| Binary search | 3.0x | 2.4x | 3.7x |

### Regression: 12/12

Multiply, squares to 40, alternating accumulate, 8-tap FIR exact, Collatz at all six values including 871 at 24 bits, fast-forward at 1000 cycles.

**Squares now run on one lane.** c2 is itself a generated series, so the second difference lives inside the coefficient instead of in a neighbouring lane. The spatial cascade becomes an option rather than a requirement, which retires the two-lane workaround from 6A.5.

**Collatz needs no opcode override.** The correspondent writes coefficients: odd is (3,0,1,0), even is (1,0,0,1). Control and data stop being different kinds of thing.

### Two Bugs Found, One a Repeat

**A pure MAC cannot halve.** Collatz failed until c3, a shift on the output, was added. MAC alone is not closed over the operations the machine needs: no right shift means no binary scaling and no fixed-point normalize. A barrel shifter costs about 2 FO4 and closes it.

**The inert-level bug appeared again.** `if s.ii > 1 and s.c % s.ii == 0` silently killed the second difference at ii=1, exactly as `nd.append(L.D1 if not(...) else L.D1)` killed level 2 in v0.5. Same shape both times: **a guard condition that makes an entire level do nothing, failing silently while the machine keeps producing plausible output.** Two occurrences make it a pattern worth a standing check rather than a one-off fix.

---

## 6J. The Goal, Narrowed by Measurement

Section 10 has carried one load-bearing assumption since v0.3: whether real workloads decompose into a computable part plus a small non-computable residue. Seven versions without testing it. Tested now.

| Computation | Recoverable | Source |
|---|---|---|
| FIR schedule, 1000 samples | 32,000 / 32,000 | Closed form in t |
| FIR partial sums | 0 / 8,000 | Depend on input |
| Collatz schedule | 0 / 444 | Correspondent-driven, not f(t) |
| Collatz trajectory | 0 / 111 | No closed form |

**The schedule is recoverable. The data is not.** Section 0 claims memory computed rather than stored. What the machine delivers is **control** computed rather than stored. Data still has to live somewhere, and once a lane goes correspondent-driven even the control stops being a function of t.

That is a real narrowing and no prior version stated it. The goal stands, but its scope is control, and the honest version of section 0 should say so.

## 6K. Retrospective Read

The consequence six versions never used: a generated lane is closed-form in t, so it can answer *what was your value at t−k* by evaluating rather than recalling.

Verified exact to 64 cycles of lookback from three registers.

| Lookback depth | Shift register | Generator | Ratio |
|---|---|---|---|
| 8 | 8 regs | 3 | 3x |
| 64 | 64 regs | 3 | 21x |
| 1,024 | 1,024 regs | 3 | 341x |
| 65,536 | 65,536 regs | 3 | 21,845x |

A generated lane needs no delay line. Unbounded lookback at constant storage. The FIR's 2-deep SHIFT2 line exists only because the *input* is not generated, and any intermediate that is generated needs no line at all.

This is the first mechanism that makes section 0 operational rather than aspirational. A memory read implemented as arithmetic, which is a different thing from every address-generation unit in the prior art: those generate addresses *into* a memory, this one replaces the memory.

## 6L. Negative t

Nothing in the closed form requires t ≥ 0. Evaluated at t = −4 through 4, a degree-2 generator gives 3, 0, −1, 0, 3, 8, 15, 24, 35, and the backward half is as valid as the forward half.

A lane can run its schedule in reverse, exactly. That gives rollback at zero cost and reverse-stepping for debug. A fetched machine cannot do this at any price, because it would have to un-fetch.

## 6M. Prior Art, First Search

Two queries, shallow.

| Reference | Overlap |
|---|---|
| US 8,332,701, QPP interleaver | Recursive units with modular adders generating a quadratic sequence. This **is** the generator cell, applied to addresses. |
| US 2006/0010255, scalar/vector processor | A code generation unit carrying counters, state, masks and polynomials. |
| US 11,822,510, Groq TSP | Compiler-determined deterministic schedule, no arbitration. Still fetches. |
| SambaNova AGCU patents | Address generation distributed through a reconfigurable array. |

**The generator cell applied to addresses is well-covered prior art.** What the search did not surface: generating the *operation* rather than the address, and a correspondent writing coefficients rather than selecting opcodes. That is a narrow gap and two queries is not a clearance search.

---

## 6N. v0.8: One Cell

Looking back at what actually advanced this project, every step deleted a distinction rather than adding a mechanism. Fetch versus execute. Stored versus generated. Whether versus what. Opcode versus coefficient. Powers-of-two versus coprime. Each gain came from removing a boundary, not from bolting something on.

Three distinctions survived into v0.7: coefficient versus data, Gen cell versus lane, correspondent versus lane. A Gen cell is `v ← v + d1`, which is the fused operation with A=1, B=0, D=d1. **A Gen cell is a lane.** Delete the distinction.

### The Whole Machine

```
STATE_i  <-  (A*STATE_i + B*C + D) >> E
```

A, B, C, D and E are each a literal or a reference to another cell's STATE. There is nothing else. Coefficients are cells. Correspondents are cells. Levels are graph depth. The wiring is the program.

### Battery: 12/12

| Test | Result | Cells |
|---|---|---|
| Multiply 7x6 | PASS | 1 |
| Squares to 40 | PASS | 2 |
| Cubes, degree 3 | PASS | 3 |
| Alternating accumulate | PASS | 2 |
| 8-tap FIR exact | PASS | 24 |
| Collatz, all six values | PASS | 6 |
| Closed-form cone | PASS | 3 |

Cubes failed on the first run because I seeded the second difference at 6 instead of 12. The third difference of n³ is 6; the second-difference *seed* is 12. My arithmetic, not the machine.

### What It Bought

| | v0.6 | v0.7 | v0.8 |
|---|---|---|---|
| Component types | ~15 | 3 | **1** |

**Closed form stopped being a declaration and became a graph property.** In v0.6 a lane was GENERATED or CORRESPONDENT because someone said so. In v0.8 a cell is generated iff its transitive input cone touches no stream, which is reachability, computable statically, verified on a 3-cell case. Rendezvous by CRT now applies to whatever the cone analysis returns rather than to whatever the programmer declared.

### What It Cost

| Workload | v0.7 lanes | v0.8 cells | Inflation |
|---|---|---|---|
| Multiply | 1 | 1 | 1.0x |
| Squares | 1 | 2 | 2.0x |
| Cubes | 1 | 3 | 3.0x |
| 8-tap FIR | 8 | 24 | 3.0x |
| Collatz | 1 | 6 | 6.0x |
| **Total** | **13** | **38** | **2.9x** |

The delay line and the partial-sum chain were free inside a v0.7 lane. Now each is a cell. Per-cell cost drops hard, since a cell has one MAC and five ports and no Gen registers, no SMODE, no opcode. Total transistors may barely move. **Cell count drives wiring, wiring drives latency, and section 0 says latency is the one cost that binds.**

---

## 6O. v0.9: The Build Target

v0.8 is the clearest description of the machine. v0.9 is what gets built. They sit side by side on purpose: one explains, one synthesizes.

### Retrospective, v0.2 Through v0.8

| Kept | From |
|---|---|
| The generator, value plus difference | v0.2 |
| Correspondent beside every lane | v0.3 |
| Guards combinational, never latched | v0.4 |
| Phase, and coprime periods | v0.5 |
| Decisions resolved locally, not at a host | v0.6 |
| Fused MAC plus shift, coefficients not opcodes | v0.7 |
| Ports may reference anything | v0.8 |

| Cut | Why |
|---|---|
| Packed symbolic opcode, segmented carry | Coefficients are numbers, carry runs full width |
| Eight state-plane modes | Collapsed into the condition unit |
| Opcode reordering | No opcodes to order |
| Declared per-lane mode | Replaced by cone reachability |
| Separate Gen cells | Folded back inside the lane |

**The v0.8 inflation had one cause.** Resources that were free *inside* a v0.7 lane, the delay pair and the context bank, became separate cells. v0.9 keeps v0.8's general ports and gives the lane its internals back.

### The New Piece: Conditional Ports

Every coefficient is a two-entry selector indexed by one condition bit derived from STATE:

```
STATE <- (A*STATE + B*C + D) >> E
A = cond ? A1 : A0      (same for B, C, D, E)
cond in {zero, parity, negative, less-than, greater-equal, always}
```

Collatz becomes one lane: A ∈ {1,3}, D ∈ {0,1}, E ∈ {1,0}, all selected by parity. v0.8 needed six cells for the same thing.

The condition unit is the v0.4 guard generalized. It stopped gating *whether* a lane writes and started selecting *which coefficients* it uses, which is strictly more, at the same cost.

### Battery: 17/17

Every test from v0.2 onward, on one simulator.

Multiply, squares, cubes, alternating accumulate, self-halt at threshold, 8-tap FIR exact, Collatz at all six values including 871, phase Latin square, coprime hyperperiod, fast-forward at 1000 cycles, closed-form cone, contexts.

### Lane Count

| Workload | v0.7 | v0.8 | v0.9 |
|---|---|---|---|
| Squares | 1 | 2 | 1 |
| Cubes | 3 | 3 | **1** |
| 8-tap FIR | 8 | 24 | 8 |
| Collatz | 1 | 6 | 1 |
| **Total** | **16** | **39** | **14** |

**2.8x leaner than v0.8, and it beats v0.7 rather than matching it.** Cubes drops from three lanes to one because the internal generator carries a live second difference. That path only exists because the v0.5 inert-level bug got fixed in v0.7.

### Scaling

**Lanes.** FIR verified exact at 4, 8, 16, 32, 64 and 128 taps. Fill latency n+1, one MAC per lane per cycle, five ports per lane at every size. Nothing about the lane changes as the array grows.

**Groups.** A lane reaches its own internals, two neighbours, any lane in its group, and one group bus. Cross-group traffic uses boundary ports only.

| Lanes/group | Groups | Total lanes | Wires | vs full crossbar |
|---|---|---|---|---|
| 16 | 4 | 64 | 1,032 | 4x |
| 16 | 16 | 256 | 4,128 | 16x |
| 16 | 64 | 1,024 | 16,512 | 64x |

Wiring grows linearly in total lanes. The crossbar advantage grows with group count, which is the argument for tiling rather than widening.

**Hyperperiod per group**, coprime generator periods:

| Lanes/group | Hyperperiod | State bits |
|---|---|---|
| 8 | 1.1e8 | 768 |
| 16 | 9.6e20 | 1,536 |
| 32 | 3.6e52 | 3,072 |

### Timing

| Path | FO4 |
|---|---|
| v0.7 pipelined stage | 13 |
| v0.9 condition bit to port mux | 3 |
| v0.9 port mux to multiply | 12 |
| v0.9 add, shift, writeback | 8 |
| **v0.9 pipelined worst stage** | **13** |

The conditional port costs 3 FO4 and hides inside the multiply stage. **Same clock as v0.7, more capability, fewer lanes.** Conditional coefficients are free in time, which is the entire reason to pay for them in area.

### Why This Is The One To Build

It is the only version that is simultaneously the leanest in lanes, unchanged in critical path, and passing every test any version has ever passed. v0.8 explains the machine better. v0.9 is the machine.

---

## 8. From Simulator to Silicon

A simulator is a sketch. RTL synthesized to an FPGA with real Fmax and LUT counts is the step that converts "I designed something" into "it ran." Everything below is learnable in a few months.

### Order of Work

**1. Language.** Pick Verilog or Chisel. Verilog is what hardware teams read and what every tool accepts. Chisel is Scala-embedded, generates Verilog, and suits parameterized designs like an N-cell array. Start with Verilog for the first cell so the output is unambiguous, then consider Chisel for the array generator.

**2. Toolchain, free and local.** Icarus Verilog or Verilator for simulation. GTKWave for waveforms. Yosys for synthesis. nextpnr for place and route. cocotb to drive testbenches from Python, which matters here because it lets the existing simulator become the golden reference directly.

**3. Board.** Any iCE40 or ECP5 board runs fully open-source through Yosys and nextpnr. An Artix-7 board runs Vivado and gets closer to what an employer recognizes. Either is under a couple hundred dollars.

### Order of Build

1. One cell in Verilog. Five ports, one MAC, one shifter, one register.
2. Testbench in cocotb that runs `tgm6.py` alongside the RTL and asserts cycle-by-cycle equality. The existing battery becomes the RTL regression suite unchanged.
3. Synthesize the single cell. Record LUTs, DSP blocks, Fmax. **This is the first real number the project will ever have** and it replaces every FO4 estimate in section 6G.
4. Parameterize to an N-cell array with the wiring as a configuration ROM.
5. Run the FIR on hardware. Compare measured Fmax against the 13 FO4 estimate.
6. Publish: the RTL, the cocotb bench, the synthesis report, and this document.

**Build v0.9, not v0.8.** `tgm7.py` is the golden reference. `v9test.py` is the acceptance suite. Keep v0.8 (`tgm6.py`) as the explanatory model and as a cross-check: any behaviour v0.9 produces should be reproducible in v0.8 with more cells.

### What to Expect

The Fmax number will be worse than the estimate. It always is. Routing, fanout on the port multiplexers, and the shifter will cost more than gate-delay counting suggests. **That measured disappointment is worth more than every ratio in this file**, because it is the first number nobody chose.

---

## 7. What the Eight Became

Mapping v0.1's components onto this machine.

| v0.1 component | Fate here |
|---|---|
| Clock | Survives, promoted. The only sequencer left. |
| Program counter | Deleted. Position in the grid replaces it. |
| Memory | Split. Instructions become generator state, data stays in lane STATE. |
| Instruction register | Survives per lane as INSTR, sourced from an adder rather than a bus. |
| Decoder | Survives, shrunk to 3 bits and replicated per lane. |
| ALU | Survives, replicated per lane. |
| Accumulator | Survives per lane as STATE. |
| Control lines | Become nearest-neighbor interconnect. Global fanout dies. |
| Reset | Survives, gains configuration loading. |

Six of eight survive. The fetch loop is what died, and the program counter with it.

---

## 8. Prior Art to Build On

| Work | Year | What transfers |
|---|---|---|
| Babbage difference engine | 1822 | Cascaded adders producing polynomials without a multiplier. The exact generator mechanism. |
| Kung and Leiserson, systolic arrays | 1978 | Clocked grid, nearest neighbor, small op per cell. |
| Lee and Messerschmitt, synchronous dataflow | 1987 | Fixed rates give a compile-time periodic schedule and bounded buffers. Deadlock becomes impossible rather than avoided. |
| Rau, iterative modulo scheduling | 1994 | The II, and the recurrence bound that floors it. |
| Feautrier, polyhedral model | 1992 | Affine space-time maps theta(p, t). Compilers evaluate theta at compile time. This machine evaluates it at run time. |
| CGRAs, TI C6000 VLIW | 1990s to 2000s | Per-slot issue with no arbitration, decided ahead of run time. |

The run-time evaluation of theta is where this design departs from all of them.

---

## 9. Design Decisions Made

- **Three levels, not more.** Degree three in t covers every periodic schedule under consideration. A fourth level costs a register and an adder per lane for cases nobody has named.
- **D2 broadcast per group, not stored per lane.** Saves a register and an adder in every lane. The per-lane mask preserves divergence.
- **Segmented generator adder.** Carry breaks at bit 1 and bit 3 keep opcode, src and w independent.
- ~~**Powers-of-two IIs only.**~~ Retired in v0.5. Correct while schedules were stored, wrong once they are generated. Coprime periods now preferred, because a long hyperperiod is free storage rather than a table cost.
- **Predication, not branching, inside a group.** A data-dependent rate would destroy the static schedule. Both paths execute, one writes.
- **All data dependence at level 3.** Levels 1 and 2 stay open-loop, which is what keeps the generator to one adder.
- **Linear chain first, grid later.** The demonstrator uses west-in, east-out only. Four-direction interconnect waits until the chain works.
- **Producers at lower indices.** Data flows west to east. Found by simulation, not by design.
- **State plane writes only the w bit.** Keeps the schedule closed-form in t and keeps timing data-independent.
- **THRESH shared per group, not per lane.** One 8-bit register instead of one per lane, for a case nobody has needed yet.
- **Opcode numbering is a design parameter.** Done in v0.4. HOLD at 0000, ADD at 1000, 8 apart in a 4-bit field, verified as a period-2 pair.
- **Area is free, latency is not.** Spend transistors on anything off the critical path. The clock is the only sequencer, so lengthening the critical path is the one cost that compounds.
- **Guards are comparators, accumulators are registers.** Separate circuits, separate modes. A latched guard overshoots by one write.
- **Every guard needs both senses.** A one-sided guard can gate its own escape and deadlock.

---

## 10. Open Threads

**Load-bearing, blocking the goal:**

- Whether real workloads decompose into a computable part plus a small non-computable residue. Everything in section 0 rests on this. A workload whose working set is an incompressible sequence has no generator to fall back on.
- Where the recompute-versus-store crossover actually falls once wire energy is counted, not just adder energy.

**Design, non-blocking:**

- Whether the state plane needs its own Δ generator, making it a fourth level, or whether inheriting lane timing suffices.
- Whether `GROUP_REDUCE` should be an OR, a sum, or configurable. Loop exit wants OR. Convergence testing may want sum.
- Whether `K` needs to be 8 bits per lane or whether a shared group constant with per-lane offset would serve.
- How the host observes lane STATE. Options: a read mux across the group, or a dedicated readout lane at the chain's east end.
- Whether SHL and ZERO earn their opcode slots, or whether four opcodes and a 2-bit field would leave room to widen `src`.
- What happens at the chain boundary. West input of lane 0 and east input of the last lane need defined sources. Candidates: zero, wraparound, host register.
- Piecewise schedules. Tiled loop nests need prologue, steady state and epilogue, which one polynomial cannot cover. Candidate repair: level 3 emits coefficients per tile, and group windows align to tile boundaries.

**Next build:**

- Done: 8-tap FIR, exact, zero host writes in the steady state.
- Done: countdown to convergence with loop exit in the fabric.
- 2D convolution. The FIR proves a 1D chain. A stencil needs the grid and four-direction interconnect, and it is the workload that would justify them.
- Matrix multiply with tiling, which is the first case that needs piecewise schedules and will exercise the level-3 coefficient-emission path.
- A state plane deep enough to serve as a working-set cache, testing whether the retention assumption in the load-bearing threads survives contact with a real kernel.

---

## Appendix A: The v0.1 Baseline

Retained for calibration. The minimal von Neumann machine, unchanged.

8-bit data, 3-bit opcode, 5-bit operand, 32 words of shared memory, one accumulator, four micro-steps per instruction, about 1,460 transistors of logic plus 1,840 of memory.

**Instruction set:** NOP, LDA, STA, ADD, NAND, JMP, BZ, HLT.

**The loop:** T0 fetch at PC, T1 decode and increment PC, T2 drive operand address and settle the ALU, T3 write back.

**The eight required components:** clock, program counter, memory, instruction register plus decoder, ALU, accumulator, control lines, reset.

**Calibration:** Intel 4004 was 2,300 transistors in 1971. MOS 6502 was 3,510 in 1975. The baseline lands below both, which is correct, since the 4004 carried a 4-level address stack, decimal arithmetic and 46 instructions.

A four-lane temporal group costs about 6,070 transistors, roughly four baseline CPUs. It buys four execution units running independent instruction streams with no fetch, no memory array for code, and no program counter.

---

## Changelog

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-08-12 | Initial model. Eight components, 8 opcodes, transistor budget. |
| 0.9 | 2026-08-12 | Build target. Retrospective across v0.2-v0.8 keeping the generator, correspondent, combinational guards, phase, coprime periods, local decisions, coefficient MAC and general ports, while cutting symbolic opcodes, state-plane modes and declared lane modes. New: conditional ports, where every coefficient is a two-entry selector indexed by a condition bit, which is the v0.4 guard generalized from gating whether to selecting which. Battery 17/17. Lane count 14 against v0.8's 39 and v0.7's 16, with cubes dropping 3 lanes to 1. Critical path unchanged at 13 FO4. FIR verified exact to 128 taps; wiring O(n) under group tiling. |
| 0.8 | 2026-08-12 | Collapsed to one cell type. A Gen cell is a lane, so coefficients, correspondents and hierarchy levels all become cells and wiring. Battery 12/12. Closed form stopped being a declared mode and became a reachability property of the wiring graph, computable statically. Cost: 2.9x cell inflation, worst at Collatz 6x and FIR 3x. Added section 8, the RTL path from simulator to FPGA. |
| 0.7.1 | 2026-08-12 | Tested the load-bearing assumption after seven versions: the schedule is recoverable, the data is not, so the goal's scope is control rather than memory generally. Added retrospective read, answering past values by evaluation at constant storage to unbounded depth. Noted that negative t is meaningful, giving exact reverse execution. First prior-art search: the generator cell applied to addresses is well covered; generating the operation is the narrow gap. |
| 0.7 | 2026-08-12 | Deleted the opcode field. Every lane is now one fused operation, STATE <- (c0*STATE + c1*src + c2) >> c3, so opcodes are coefficients and the decoder is gone. Ten mechanisms removed, component types from ~15 to 3. Critical path 20 to 13 FO4 pipelined, a 1.54x clock gain, possible only because removing the decoder cleared the override path. Regression 12/12. Squares now fit on one lane. Found that a pure MAC cannot halve, requiring a shift coefficient, and hit the inert-level bug a second time. |
| 0.6.2 | 2026-08-12 | First simulator with a working correspondent. Full regression 15/15. Found that v0.5 shipped with level 2 dead, undetected for three versions because the test list dropped the only demonstrator that exercised it. Measured Collatz at one cycle per step, 8.8x wall clock over a scalar core, converting the first loss-column entry from modeled to measured. Established that the correspondent override must be combinational, since a registered override is stale by one step and fails silently; timing budget allows it, so correspondent latency is 1 cycle, not 2. |
| 0.6.1 | 2026-08-12 | Evidence audit separating nine measured results from seven asserted ones. First timing check: MAC sets the critical path at 20 FO4 against a 14-18 typical stage, so a 1.25x clock penalty is structural and every headline ratio drops a fifth without inverting. Found that a combinational correspondent override fits under the MAC at 18 FO4, reversing the 6F claim, but only while the MAC stays unpipelined. |
| 0.6 | 2026-08-12 | Correspondent channel. Made the state plane bidirectional with its own ALU, so a decision resolves beside the lane rather than at level 3. Round trip 20 to 2 cycles, flipping all four losing workloads to wins. Established that mode is per-lane: generated lanes keep closed form and CRT rendezvous while correspondent lanes trade them, verified on a mixed 5-lane group. Added the reduction tree so level 3 reads one digest instead of polling N lanes. |
| 0.5.1 | 2026-08-12 | Corrected the idle-cycle claim: the FIR runs at 100 percent write-enable duty and contexts buy nothing there. Verified phase (Latin square, first p-dependence in the schedule), coprime opcode periods, and contexts on a guarded workload (40 to 100 percent duty). Ran the full comparison including four workloads built to fail. All four losses trace to one cause: the guard controls whether, never what or where. |
| 0.5 | 2026-08-12 | Time axis pushed. Retired the power-of-two II constraint in favor of coprime periods, giving 111.5M cycles of non-repeating schedule from ~62 bits. Verified rendezvous between lanes by Chinese remainder theorem, making synchronization a closed-form solve rather than signaling. Verified closed-form fast-forward against 10,000 stepped cycles. Named the missing third axis, per-lane phase, and added contexts to reclaim the measured 33.7 percent idle duty cycle. |
| 0.4 | 2026-08-12 | Area constraint lifted. Datapath to 16 bits, opcode to 4 bits with MUL and MAC, source field to 3 bits reaching the state plane and GROUP_REDUCE. Opcode reordered so {HOLD, ADD} alternate at period 2. Guards split into combinational comparators with two senses after a latched guard overshot and a one-sided guard deadlocked. Systolic FIR verified exact at 4 and 8 taps with zero host writes in the steady state. |
| 0.3 | 2026-08-12 | Standing goal written into section 0: post-von-Neumann temporal computation with computed rather than stored memory. Added the state plane, its four update rules, the w-bit-only feedback path, and the energy argument for recompute over fetch. Recorded simulation results and the three findings that changed the spec: chain orientation, opcode numbering as a design parameter, and the two-cascade symmetry. |
| 0.2 | 2026-08-12 | Replaced the von Neumann core with the temporal generator architecture. Added three-level hierarchy, generated instruction word with segmented carry, period formula, phase-as-storage, three demonstrators, generator-versus-table cost argument. v0.1 moved to Appendix A. |
