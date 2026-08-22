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
