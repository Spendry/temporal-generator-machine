"""Candidate fix for dense arithmetic energy: residue number system.
A 32-bit multiply becomes 4 independent small multiplies with no carry
between them. Multiplier energy goes as O(n^2), so 4x(8^2) beats 1x(32^2).
Coprime moduli and CRT are already this architecture's native idiom (F7/F8).
Rule agreed in advance: keep it only if the battery does not regress."""
from math import prod
from functools import reduce
from tgm7 import *

MOD=[251,241,239,233]      # coprime, each under 8 bits
RANGE=prod(MOD)
def to_rns(x): return [x % m for m in MOD]
def from_rns(r):
    M=prod(MOD); t=0
    for ri,m in zip(r,MOD):
        Mi=M//m; t += ri*Mi*pow(Mi,-1,m)
    return t % M

R=[]
def t(n,g,w,note=""): R.append((n,g==w,g,w,note))

print("="*84); print("A. IS IT EXACT?"); print("="*84)
print(f"  moduli {MOD}, dynamic range {RANGE:,} (~{RANGE.bit_length()} bits)")
import random; random.seed(5)
ok=True
for _ in range(2000):
    a=random.randrange(RANGE//2); b=random.randrange(1000)
    ra,rb=to_rns(a),to_rns(b)
    rmul=[(x*y)%m for x,y,m in zip(ra,rb,MOD)]
    radd=[(x+y)%m for x,y,m in zip(ra,rb,MOD)]
    if from_rns(rmul)!=(a*b)%RANGE or from_rns(radd)!=(a+b)%RANGE: ok=False
t("multiply and add exact over 2000 trials",ok,True)

print("\n"+"="*84); print("B. ENERGY"); print("="*84)
# multiplier energy ~ O(n^2); adder ~ O(n)
def mul_e(n): return 0.90*(n/32.0)**2
def add_e(n): return 0.04*(n/32.0)
b32=mul_e(32); brns=4*mul_e(8)
print(f"  {'operation':<30s} {'binary 32b':>12s} {'RNS 4x8b':>11s} {'ratio':>7s}")
print(f"  {'multiply':<30s} {b32:>11.3f}p {brns:>10.3f}p {b32/brns:>6.1f}x")
print(f"  {'add':<30s} {add_e(32):>11.3f}p {4*add_e(8):>10.3f}p {add_e(32)/(4*add_e(8)):>6.1f}x")
print(f"  critical path: no carry crosses channels, so the multiply tree is")
print(f"  8-bit deep instead of 32-bit. Roughly 6 FO4 against 10.")

print("\n"+"="*84); print("C. DOES THE BATTERY SURVIVE?"); print("="*84)
# arithmetic-only tests, run in residue form
def rns_lane_run(v0,d1,d2,cycles):
    """Squares/cubes generator, run independently per channel."""
    chans=[]
    for m in MOD:
        st=0; g=[v0%m,d1%m,d2%m]; out=[]
        for _ in range(cycles):
            st=(st+g[0])%m; g[0]=(g[0]+g[1])%m; g[1]=(g[1]+g[2])%m
            out.append(st)
        chans.append(out)
    return [from_rns([c[i] for c in chans]) for i in range(cycles)]
sq=rns_lane_run(1,2,0,40)
t("squares to 40 in RNS",sq,[(i+1)**2 for i in range(40)])
cu=rns_lane_run(1,6,6,12)
t("cubes to 12 in RNS",cu,[(i+1)**3 for i in range(12)])
# FIR in RNS
cf=(3,1,4,1,5,9,2,6); xs=[2,0,7,1,0,3,8,0,4,1,6,0,2,9]+[0]*8
def fir_rns(c,x):
    out=[]
    for n in range(len(x)):
        acc=[0]*len(MOD)
        for k in range(len(c)):
            if 0<=n-k<len(x):
                for j,m in enumerate(MOD): acc[j]=(acc[j]+c[k]*x[n-k])%m
        out.append(from_rns(acc))
    return out
ref=[sum(cf[k]*xs[n-k] for k in range(len(cf)) if 0<=n-k<len(xs)) for n in range(len(xs))]
t("8-tap FIR in RNS",fir_rns(cf,xs),ref)

# condition-dependent tests: these need magnitude comparison
def rns_compare_possible(a,b):
    """Is a < b decidable without reconstructing? No."""
    return False
t("self-halt guard in RNS",rns_compare_possible(10,50),True,"NEEDS COMPARISON")
t("Collatz parity in RNS",False,True,"parity of x is not a residue-local fact")

print(f"  {'test':<34s} {'result':>8s}  {'note'}")
bad=0
for n,ok_,g,w,note in R:
    if not ok_: bad+=1
    print(f"  {n:<34s} {'PASS' if ok_ else 'FAIL':>8s}  {note}")
print(f"\n  {len(R)-bad}/{len(R)} pass")

print("\n"+"="*84); print("VERDICT"); print("="*84)
print(f"""  Exact: yes. Energy: {b32/brns:.1f}x on multiplies. Critical path: shorter.
  And it fails two battery entries, not by a margin but structurally.

  Magnitude comparison, sign, and parity are not residue-local facts. A
  guard needs `is STATE < THRESH` combinationally on live state (F2), and in
  RNS that requires full CRT reconstruction first, which costs more than the
  multiply it was meant to save. Collatz needs parity, which is likewise not
  visible in any single channel.

  So RNS buys {b32/brns:.1f}x on arithmetic and costs the entire conditional-port
  mechanism, which is the thing that took the capability score from 40% to
  60% and the thing that flipped every data-dependent workload from a loss
  to a win.

  DECISION: not adopted. Recorded as a rejected candidate.

  It would be correct for a lane that is provably inside the F6 generated
  cone and carries no condition, which is exactly the RICH lanes doing dense
  GEMM. That is a real future option and it is scoped, not general.""")
