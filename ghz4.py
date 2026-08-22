"""Getting TGM-1 to 4 GHz. The obstacle is not the multiply. It is the
loop-carried dependence: STATE <- A*STATE + ... cannot be pipelined by
adding stages, because each stage deepens the recurrence."""

BASE=16  # FO4 per stage at 1x clock reference
def clk(fo4): return BASE/fo4

print("="*86); print("WHY 13 FO4 IS A FLOOR, NOT A CHOICE"); print("="*86)
cur=[("cond bit -> port mux",3),("port mux -> Wallace tree",10),
     ("CPA add + barrel shift + write",8)]
print("  current, pipelined into 2 stages:")
for k,v in cur: print(f"    {k:<34s} {v:>3d} FO4")
print(f"    worst stage 13 FO4 -> {clk(13)*1.0:.2f} GHz at a 16-FO4 1 GHz reference")
print("""
  Splitting further does not help. STATE feeds its own multiply, so a P-stage
  pipeline gives a P-cycle recurrence and the lane stalls P-1 of every P
  cycles. Deeper pipelining converts a clock gain into an equal stall loss.""")

print("\n"+"="*86); print("IDEA 1: CONTEXT ROTATION ABSORBS THE RECURRENCE"); print("="*86)
print("""  The design already carries 4 contexts per lane with a generated context
  index. Rotate them. At cycle t the lane works on context t mod P. A given
  context's next dependence is P cycles away, which is exactly the pipeline
  depth. Zero stalls, no new mechanism, no forwarding network.""")
print(f"\n  {'depth P':>8s} {'stage FO4':>10s} {'clock':>8s} {'stall':>7s} {'contexts':>9s} {'net':>7s}")
for P,f in ((2,13),(3,9),(4,7),(5,6),(6,5)):
    stall = 0
    print(f"  {P:>8d} {f:>10d} {clk(f):>7.2f}x {stall:>6d}% {P:>9d} {clk(f):>6.2f}x")
print("  Ceiling is 4 contexts in the current spec, so P=4 at 7 FO4 = 2.29x.")

print("\n"+"="*86); print("IDEA 2: KEEP STATE IN CARRY-SAVE FORM"); print("="*86)
print("""  The 8-FO4 stage is dominated by the carry-propagate add. Hold STATE as a
  (sum, carry) pair and never resolve it inside the loop. Accumulation
  becomes a 3-FO4 carry-save add. Resolve only when a value leaves the lane
  or feeds a comparison.""")
stages=[("port mux + Booth encode",4),("Wallace tree, pipelined half",6),
        ("Wallace tree, second half",6),("CSA accumulate + shift",5)]
for k,v in stages: print(f"    {k:<34s} {v:>3d} FO4")
worst=max(v for _,v in stages)
print(f"    worst stage {worst} FO4 -> {clk(worst):.2f}x, depth {len(stages)}")
print("""
  Conflict with F2: guards must be combinational on live state, and sign or
  magnitude comparison on a redundant form is not cheap.
  Resolution: parity and LSB conditions are free in carry-save (sum XOR carry
  at bit 0). Zero, negative and threshold conditions need a parallel
  4-FO4 sign detector, which runs beside the datapath and off the path.""")

print("\n"+"="*86); print("IDEA 3: LOOK-AHEAD STRIDING ON CLOSED-FORM LANES"); print("="*86)
print("""  A generated lane obeys STATE(t+k) = A^k*STATE(t) + D*(A^k-1)/(A-1).
  For the common accumulate case A=1 this is STATE(t) + k*D. So a lane can
  advance k steps in one operation. Pipeline depth stops being a penalty and
  becomes a stride. This is Parhi's look-ahead transform for recursive
  filters, applied to the generator instead of to an IIR.""")
print(f"\n  {'stride k':>9s} {'ops for 1M steps':>18s} {'speedup':>9s} {'applies to':>28s}")
for k in (1,2,4,8):
    print(f"  {k:>9d} {1000000//k:>18,} {k:>8.1f}x {'generated lanes only (F6 cone)':>28s}")
print("  Condition-driven lanes cannot stride. The cone analysis says which can.")

print("\n"+"="*86); print("IDEA 4: SHRINK THE GROUP, NOT THE LOGIC"); print("="*86)
print("""  At 4 GHz a clock period is 250 ps and wire delay stops being free. The
  16:1 intra-group reference mux is 2 FO4 of logic on a long wire.""")
print(f"\n  {'lanes/grp':>10s} {'mux':>6s} {'wire est':>9s} {'total':>7s} {'groups for 2048':>16s}")
for L,w in ((16,4),(8,2),(4,1)):
    print(f"  {L:>10d} {L:>5d}:1 {w:>8d}F {2+w:>6d}F {2048//L:>16d}")
print("  8 lanes per group halves the reference cost. Group count doubles,")
print("  which F16 says is fine as long as K rises with it.")

print("\n"+"="*86); print("COMBINED BUDGET"); print("="*86)
final=[("port mux (8:1 local) + Booth",5),("Wallace half 1",6),
       ("Wallace half 2",6),("CSA accumulate + barrel shift",5),
       ("sign detect (parallel, off path)",4)]
onpath=[v for k,v in final if "parallel" not in k]
print(f"  {'stage':<36s} {'FO4':>4s}")
for k,v in final: print(f"  {k:<36s} {v:>4d}")
w=max(onpath)
print(f"\n  worst on-path stage : {w} FO4")
print(f"  pipeline depth      : {len(onpath)}")
print(f"  contexts needed     : {len(onpath)} (spec has 4)")
print(f"  clock               : {clk(w):.2f}x reference = {clk(w)*1.0:.2f} GHz at 16 FO4 = 1 GHz")
print(f"  vs 13 FO4 baseline  : {13/w:.2f}x faster clock")
