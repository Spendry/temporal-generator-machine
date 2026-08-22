# Measuring energy on TGM-0r

The paper's energy figures come from published per-operation energy tables,
not from this design. Here is what can actually be measured, in order of
effort, with what each method can and cannot see.

## Method 1 · Gate-level cell counts (free, no board, done)

    yosys -p "read_verilog -sv tgm_lane.v; \
              chparam -set W 32 -set RICH 1 tgm_lane; \
              hierarchy -top tgm_lane; proc; opt; techmap; opt; \
              abc -g AND,OR,XOR,NAND,NOR,XNOR,MUX; opt_clean; stat"

Repeat with `-set RICH 0`. The delta is the multiplier.

**Measured, one lane, no vendor tools:**

| Width | Rich cells | Cheap cells | Ratio | Multiplier share of lane |
|---|---|---|---|---|
| 8 | 1,391 | 1,141 | 1.22x | 18% |
| 16 | 3,399 | 2,103 | 1.62x | 38% |
| 24 | 6,231 | 3,017 | 2.07x | 52% |
| 32 | 9,843 | 3,902 | **2.52x** | **60%** |

Sees: combinational area, and how it scales with width.
Cannot see: switching activity, wire capacitance, leakage.

## Method 2 · RTL toggle census (free, and it does not work)

Dump a VCD from `tb_lane.v` and count bit transitions per lane instance.

**Measured: 7,362 toggles rich against 6,517 cheap, a ratio of 1.13x.**

That number is wrong and it is worth knowing why. A behavioural `pA * cur`
is one signal in a VCD. The dump records the toggles of the product wire and
nothing of the 1,296 gates inside the partial-product tree, which is where
the energy goes. **RTL toggle counting cannot measure a multiplier claim.**

Use it for control-path activity, where the RTL and the gates correspond.

## Method 3 · Gate-level toggle census (free, the right free method)

Write the synthesised netlist and simulate that instead of the RTL.

    yosys -p "...; write_verilog -noattr gate.v" tgm_lane.v
    iverilog -g2012 -o tbg gate.v rtl/tb_lane.v && ./tbg

Then count toggles as in method 2. Now every gate is a signal, so the census
reflects real switched capacitance. Multiply toggles by a per-cell energy
figure from any standard-cell library to get joules.

Sees: switching activity, correctly weighted by activity per node.
Cannot see: wire capacitance, which depends on placement.

## Method 4 · Vendor power estimate with a SAIF (free, FPGA-specific)

Run place and route, dump a SAIF activity file from simulation, feed both to
the vendor power analyser. Vivado's report_power takes this directly; for the
open flow, nextpnr reports utilisation and you pair it with a Lattice power
calculator.

Sees: fabric-accurate dynamic and static power.
Cannot see: anything that transfers to an ASIC. FPGA energy per operation
runs 10 to 100x an ASIC's and is dominated by routing.

## Method 5 · Physical measurement (a shunt resistor and an INA219)

Put a sense resistor on the FPGA core rail. Measure three states:

1. Held in reset — this is your leakage and clock-tree floor.
2. Running the FIR with all-rich lanes.
3. Running the same FIR with cheap lanes.

Subtract state 1 from states 2 and 3. **The ratio between those two deltas
is a real measurement of the F20/F21 claim**, and it is the only number here
that comes from silicon rather than a model.

Sees: everything, on this fabric.
Cannot see: an ASIC. Report it as a ratio, never as pJ/op.

## What to publish

Absolute pJ/op from an FPGA predicts nothing about an ASIC. **Publish
ratios**, measured the same way on both variants, and publish the gate counts
from method 1 alongside them. Two numbers, both honest:

- Rich-to-cheap gate ratio at 32 bits, from synthesis.
- Rich-to-cheap measured power ratio at the same clock, from the board.

If those two disagree by more than about 2x, the difference is routing, and
that is itself a result worth writing down.
