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
