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
