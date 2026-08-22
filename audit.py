"""What has actually been measured vs. what I asserted. Then the one
missing measurement that could invalidate the rest: critical path."""

MEASURED = [
 ("FIR exact, 4 and 8 taps",        "simulator vs closed-form reference"),
 ("squares, multiply, NAND, SUB",   "simulator vs arithmetic"),
 ("guard overshoot / deadlock",     "simulator, found two real bugs"),
 ("phase Latin square",             "simulator, 5 lanes"),
 ("coprime opcode periods 3/5/7",   "simulator"),
 ("context duty 40% -> 100%",       "simulator"),
 ("CRT rendezvous t=79",            "CRT vs exhaustive search"),
 ("fast-forward 10,000 cycles",     "closed form vs stepped simulation"),
 ("mixed-mode CRT survival",        "CRT vs exhaustive search"),
]
ASSERTED = [
 ("every vN baseline number",       "taps*3+2 etc. I chose these"),
 ("HOST_RT = 20 and its 4 stages",  "I chose 6/4/6/4"),
 ("correspondent ALU = 2 cycles",   "I chose it"),
 ("all transistor counts",          "hand estimates, no synthesis"),
 ("energy argument",                "cited, never computed for this design"),
 ("32 and 1024 lane behavior",      "extrapolated, sim never exceeded 8"),
 ("compiler feasibility",           "asserted from Pluto/isl, untested"),
]
print("="*80); print("MEASURED"); print("="*80)
for a,b in MEASURED: print(f"  {a:<34s} {b}")
print("\n"+"="*80); print("ASSERTED"); print("="*80)
for a,b in ASSERTED: print(f"  {a:<34s} {b}")
print(f"""
  Every ratio in every comparison table is a simulator number divided by a
  number I invented. The v0.6 loss-column flip rests entirely on HOST_RT=20
  and correspondent=2, both of which I chose.""")

# ---------------------------------------------------------- critical path
print("\n"+"="*80); print("THE MISSING MEASUREMENT: CRITICAL PATH (gate delays, FO4)"); print("="*80)
paths = {
 "generator: INSTR+D1 -> decode": [("segmented 4b add",4),("3->8 decode",3)],
 "data: src mux -> ADD -> wr":    [("8:1 mux",3),("16b CLA add",5),("wr mux",1),("setup",1)],
 "data: src mux -> MAC -> wr":    [("8:1 mux",3),("16x16 Wallace",10),("16b CLA add",5),("wr mux",1),("setup",1)],
 "guard: STATE -> cmp -> wren":   [("16b compare",5),("AND",1),("wren",1)],
 "corr COMBINATIONAL override":   [("corr ALU",6),("field mux",2),("decode",3),("16b CLA add",5),("wr",2)],
 "corr REGISTERED override":      [("field mux",2),("decode",3),("16b CLA add",5),("wr",2)],
}
for name, parts in paths.items():
    tot=sum(d for _,d in parts)
    print(f"  {name:<32s} {tot:>3d} FO4   {' + '.join(f'{n} {d}' for n,d in parts)}")

crit_comb = max(sum(d for _,d in p) for p in paths.values())
crit_reg  = max(sum(d for _,d in p) for k,p in paths.items() if "COMBINATIONAL" not in k)
print(f"""
  critical path, combinational override : {crit_comb} FO4
  critical path, registered override    : {crit_reg} FO4
  typical high-perf pipeline stage      : 14-18 FO4""")

print("\n"+"="*80); print("CLOCK PENALTY APPLIED TO THE HEADLINE NUMBERS"); print("="*80)
BASE=16
for label, crit in (("registered override", crit_reg), ("combinational override", crit_comb)):
    ratio = crit/BASE
    print(f"\n  {label}: clock is {1/ratio:.2f}x a 16-FO4 core")
    for wl, cyc_ratio in (("8-tap FIR",25.8),("3x3 stencil",96.0),("dot product",23.8),
                          ("binary search",3.0),("branchy parser",4.0)):
        print(f"    {wl:<16s} {cyc_ratio:>6.1f}x cycles -> {cyc_ratio/ratio:>6.1f}x wall clock")

print(f"""
  The MAC sets the floor at 20 FO4 whatever else happens, so a 1.25x clock
  penalty is baked in. That is survivable. A combinational correspondent
  override at {crit_comb} FO4 would cost {crit_comb/BASE:.2f}x and eat most of the win, which
  is why the override has to be registered. Registering it is exactly the
  1-cycle latency already assumed in correspondent=2. That number survives
  its own timing check.""")

print("\n"+"="*80); print("STILL UNTESTED"); print("="*80)
for t in ["compiled vN baseline (gcc -O3 instruction counts, not my formula)",
          "SIMD baseline (AVX-512 FMA is the real competitor, not scalar)",
          "energy per op computed for this datapath",
          "synthesis for real area and Fmax",
          "simulator beyond 8 lanes",
          "a workload chosen by someone other than me",
          "whether Pluto/isl output maps onto this ISA"]:
    print(f"  [ ] {t}")
