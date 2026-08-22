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
