Minimal CPU Model
=================

**Version:** 0.1 **Status:** Living document. Update on each design decision. **Scope:** The smallest machine that computes. Nothing added for speed.

* * *

1. The Machine at a Glance

--------------------------

Concrete numbers, so every later claim has something to attach to.

| Property                    | Value                                          |
| --------------------------- | ---------------------------------------------- |
| Data width                  | 8 bits                                         |
| Instruction width           | 8 bits (single word)                           |
| Opcode field                | 3 bits (bits 7:5)                              |
| Operand field               | 5 bits (bits 4:0)                              |
| Address space               | 32 words                                       |
| Memory model                | von Neumann (code and data share the 32 words) |
| Registers                   | PC (5 bit), IR (8 bit), ACC (8 bit)            |
| Instructions                | 8                                              |
| Micro-steps per instruction | 4 (T0–T3)                                      |
| Estimated logic             | ~1,460 transistors                             |

### Instruction Set

| Opcode | Mnemonic | Effect                  |
| ------ | -------- | ----------------------- |
| 000    | NOP      | Nothing. PC advances.   |
| 001    | LDA a    | ACC ← M[a]              |
| 010    | STA a    | M[a] ← ACC              |
| 011    | ADD a    | ACC ← ACC + M[a]        |
| 100    | NAND a   | ACC ← ACC NAND M[a]     |
| 101    | JMP a    | PC ← a                  |
| 110    | BZ a     | if ACC == 0 then PC ← a |
| 111    | HLT      | Stop the sequencer      |

ADD and NAND cover the rest. NOT x is x NAND x. AND is NAND then NOT. Subtraction is NOT plus one, then ADD. Multiplication is a loop of ADD. Every arithmetic operation you know is a program written over these two.

* * *

2. The Eight Components

-----------------------

Each entry gives what the part is, what it does on a given cycle, what it touches, and what it costs.

### 2.1 Clock

**What it is:** A square wave from an external crystal, buffered on-die.

**How it functions:** Every storage element in the machine changes only on a rising clock edge. Between edges, voltages ripple through the gates and settle. The clock period must exceed the longest settling path in the machine, which here is the 8-bit ripple-carry adder at roughly 8 gate delays.

**What it touches:** The clock line reaches the PC, the IR, the ACC, and the step counter. Nothing else.

**Capacity:** 1 bit, no storage. ~20 transistors of buffering. The crystal sits off-chip.

**Why it is required:** Without an edge, the machine has no notion of "next." Logic still computes, but nothing ever commits, so the machine holds one settled state forever.

* * *

### 2.2 Program Counter

**What it is:** A 5-bit register plus a 5-bit incrementer.

**How it functions:** The PC holds the address of the instruction being fetched. On T1 the incrementer adds one and the result latches back into the PC. On a taken JMP or BZ, the T3 step loads the operand field into the PC instead, discarding the increment.

**What it touches:** Drives the address bus during T0. Receives from its own incrementer, or from IR[4:0] on a branch.

**Capacity:** 5 bits, holding one of 32 addresses. ~260 transistors: 5 D flip-flops, a ripple incrementer, and a 2-to-1 load mux.

**Why it is required:** Sequence. The PC is the only reason instruction 3 follows instruction 2, and the only reason a program can loop.

* * *

### 2.3 Memory

**What it is:** 32 words, 8 bits each. 256 bits total.

**How it functions:** An address on the address bus selects one row. A read gate puts that row on the data bus. A write gate latches the data bus into the row. The array does not know whether a given word is an instruction or a number, and it never finds out. Meaning comes from which cycle the CPU reads it on.

**What it touches:** The address bus, driven by the PC on T0 and by IR[4:0] on T2. The data bus, in both directions.

**Capacity:** 256 bits. As on-die 6T SRAM, about 1,536 transistors plus a 5-to-32 row decoder at roughly 300. Memory is larger than the entire CPU by a factor of about 1.25. That ratio holds at every scale since 1971.

**Why it is required:** The machine needs somewhere to keep the program that is not the machine. Registers alone give you a fixed circuit, not a computer.

* * *

### 2.4 Instruction Register and Decoder

**What it is:** An 8-bit latch, followed by combinational logic.

**How it functions:** On T0 the fetched word latches into the IR and stays there for the rest of the instruction. The high 3 bits feed a 3-to-8 decoder, which raises exactly one of eight opcode lines. Each opcode line is then ANDed with each step line from the sequencer. The product terms drive the control lines. The low 5 bits go straight to the address bus mux and to the PC load path, no decoding needed.

The decoder stores nothing. The meaning of opcode 011 lives in which AND gate its wire enters. Change the wiring and you change the instruction set. This is hardwired decode, as opposed to a microcode ROM that would hold the same information as data.

**What it touches:** Reads the data bus on T0. Reads the step counter continuously. Drives every control line in the machine. Feeds IR[4:0] to the address bus.

**Capacity:** IR holds 8 bits. Decoder holds nothing. ~200 transistors for the latch, ~200 for the decode logic and product terms.

**Why it is required:** Without it, the fetched word is a number nobody acts on.

* * *

### 2.5 ALU

**What it is:** An 8-bit ripple-carry adder, an 8-gate NAND array, an output mux, and a zero-detect tree.

**How it functions:** Both inputs are live at all times. Input A is the ACC output, input B is the data bus. The adder and the NAND array both compute continuously and both hold a valid answer within a few gate delays. The output mux picks one, selected by a control line the decoder raises. The zero-detect is a NOR tree across the ACC bits, which sits high when the ACC holds zero and feeds the BZ branch condition.

The adder is the slow path. Carry from bit 0 must propagate to bit 7 before the result is trustworthy, which sets the minimum clock period for the whole machine.

**What it touches:** Reads ACC and the data bus. Writes back to ACC on T3. Feeds one condition bit to the decoder.

**Capacity:** 8 bits wide, no storage. ~320 transistors: adder ~224, NAND array ~32, mux ~48, zero-detect ~20.

**Why it is required:** Add and NAND together are functionally complete over the integers. Remove either one and whole classes of program become unwritable.

* * *

### 2.6 Accumulator

**What it is:** An 8-bit register with a load-enable.

**How it functions:** The ACC holds the value currently being worked on. Its output goes three places at once: into the ALU as input A, onto the data bus during a STA, and into the zero-detect tree. On T3, if the decoder has raised the ACC load line, the ALU result latches in.

Every arithmetic instruction in this machine reads the ACC and writes the ACC. That single-register shape is what makes the instruction format fit in 8 bits: with one implicit operand, each instruction names only one address.

**What it touches:** ALU input, data bus, zero-detect. Loaded from the ALU output or from the data bus.

**Capacity:** 8 bits. ~220 transistors.

**Why it is required:** The ALU is combinational and forgets its answer the moment its inputs change. Something has to hold the result between steps.

* * *

### 2.7 Control Lines

**What it is:** About 15 wires running from the decoder to every other block, plus the 4-step ring counter that sequences them.

**How it functions:** Each wire enables one action. A partial list for this machine:

| Line          | Effect when high                |
| ------------- | ------------------------------- |
| `PC_OUT`      | PC drives the address bus       |
| `IR_ADDR_OUT` | IR[4:0] drives the address bus  |
| `MEM_READ`    | Memory drives the data bus      |
| `MEM_WRITE`   | Data bus latches into memory    |
| `IR_LOAD`     | Data bus latches into IR        |
| `PC_INC`      | PC takes its incremented value  |
| `PC_LOAD`     | PC takes IR[4:0]                |
| `ALU_SEL`     | 0 selects adder, 1 selects NAND |
| `ACC_LOAD`    | ALU output latches into ACC     |
| `ACC_OUT`     | ACC drives the data bus         |
| `HALT`        | Step counter stops advancing    |

The ring counter holds which of T0 through T3 is active. It advances on every clock edge and wraps after T3, which is what ends one instruction and begins the next.

**What it touches:** Everything. This is the connective tissue.

**Capacity:** ~15 bits of state per cycle, none of it stored past the edge. The step counter holds 2 bits. ~110 transistors for the counter, ~100 for the bus muxes and tri-state drivers.

**Why it is required:** The parts are otherwise inert boxes with no relationship to each other. The control lines are the relationship.

* * *

### 2.8 Reset

**What it is:** An external pin wired to the asynchronous clear input of the PC and the step counter.

**How it functions:** Hold the pin low and the PC forces to address 0 and the step counter forces to T0, regardless of the clock. Release the pin and the first rising edge fetches whatever sits at address 0.

**What it touches:** PC clear, step counter clear. Optionally the ACC clear, though a program can zero its own accumulator.

**Capacity:** 1 bit, no storage. ~30 transistors of clear logic and pin conditioning.

**Why it is required:** At power-on, every flip-flop settles to a random value. Without reset the machine starts fetching from an unknown address and runs garbage. Reset is what makes "the first instruction" a defined thing.

* * *

3. How They Interact

--------------------

### 3.1 One Instruction, Step by Step

Take `ADD 12` sitting at address 5, with ACC holding 7 and M[12] holding 3.

| Step | What happens                                                                                                                | Lines high                             |
| ---- | --------------------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| T0   | PC (5) drives the address bus. Memory puts the `ADD 12` word on the data bus. IR latches it.                                | `PC_OUT`, `MEM_READ`, `IR_LOAD`        |
| T1   | Decoder raises the ADD product terms. PC increments to 6.                                                                   | `PC_INC`                               |
| T2   | IR[4:0] (12) drives the address bus. Memory puts 3 on the data bus. The adder, already fed by ACC on side A, settles to 10. | `IR_ADDR_OUT`, `MEM_READ`, `ALU_SEL`=0 |
| T3   | ACC latches 10. Step counter wraps to T0.                                                                                   | `ACC_LOAD`                             |

Note what the address bus does across T0 and T2. It carries an instruction address, then a data address, over the same wires. One mux, selected by a control line, is the entire difference between "fetch" and "operand."

### 3.2 The Dependency Chain

Read this as "needs":
    Clock ──► Step counter ──► Control lines ──► every register
                                  ▲
                                  │
    Reset ──► PC ──► Address bus ──► Memory ──► Data bus ──► IR ──► Decoder
                         ▲                          │
                         │                          ▼
                     IR[4:0]                       ACC ◄── ALU
                                                     │      ▲
                                                     └──────┘

Two loops make the machine work.

**The instruction loop** runs PC to memory to IR to decoder to control lines and back to the PC. It is what makes the machine sequential.

**The data loop** runs ACC to ALU and back to ACC, with memory feeding the ALU's second input. It is what makes the machine compute.

The decoder is where the loops meet. It reads a value out of the data loop's memory and turns it into control over the instruction loop.

### 3.3 Capacity Summary

| Component                      | Bits held | Transistors | Share    |
| ------------------------------ | --------- | ----------- | -------- |
| Clock buffer                   | 0         | 20          | 1%       |
| Program counter                | 5         | 260         | 18%      |
| Instruction register + decoder | 8         | 400         | 27%      |
| ALU                            | 0         | 320         | 22%      |
| Accumulator                    | 8         | 220         | 15%      |
| Control lines + step counter   | 2         | 210         | 14%      |
| Reset                          | 0         | 30          | 2%       |
| **CPU total**                  | **23**    | **~1,460**  | **100%** |
| Memory (off the CPU total)     | 256       | ~1,840      | —        |

Total machine state: 23 bits inside the CPU, 256 bits in memory. 279 bits. That number is the complete description of what the machine is doing at any instant. Copy those 279 bits and you have copied the running program, mid-execution, exactly.

### 3.4 Calibration Against Real Chips

| Chip       | Year | Transistors |
| ---------- | ---- | ----------- |
| This model | —    | ~1,460      |
| Intel 4004 | 1971 | 2,300       |
| MOS 6502   | 1975 | 3,510       |
| Intel 8086 | 1978 | 29,000      |

The model lands below the 4004, which is the right place for it. The 4004 carried a 4-level address stack, decimal arithmetic, and 46 instructions. Strip those and the numbers converge.

* * *

4. Design Decisions Already Made

--------------------------------

* **Single accumulator, not a register file.** One implicit operand keeps the instruction at 8 bits.

* **Hardwired decode, not microcode.** Eight opcodes do not justify a ROM, and the ROM would cost more than the logic it replaces.

* **Zero flag computed, not stored.** A NOR tree across the live ACC output beats a flip-flop that has to be maintained.

* **No memory address register.** A mux on the address bus, selected per step, does the job.

* **Ripple-carry adder, not carry-lookahead.** Lookahead buys clock speed at roughly triple the transistors. Speed is out of scope.

* **von Neumann, not Harvard.** One memory, one bus. Harvard would need a second address decoder for no gain at this size.
5. Open Threads

---------------

Held for later sessions, not blocking:

* Whether 32 words is enough to run a program worth watching, or whether the operand field needs to widen to 6 bits with a 2-bit opcode extension scheme.
* Whether HLT should be a real opcode or handled by jumping to itself.
* What the first program should be. Candidates: multiply by repeated addition, or count down and stop.
* Whether input and output are in scope at all, or whether "computes" is satisfied by memory inspection after HLT.

* * *

Changelog
---------

| Version | Date       | Change                                                                                                      |
| ------- | ---------- | ----------------------------------------------------------------------------------------------------------- |
| 0.1     | 2026-08-12 | Initial model. Eight components specified, instruction set fixed at 8 opcodes, transistor budget estimated. |
