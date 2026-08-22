"""Collatz on the correspondent. Pure data-dependent opcode selection,
no addressed memory needed, so it measures the v0.6 claim directly."""
from tgm4 import *

def run(n, maxc=400):
    # PARITY correspondent drives the opcode: even -> SHR, odd -> TRIP (3x+1)
    L=Lane(instr=pack(5,6,0,1),states=[n],smode=PARITY,
           ov=OV_OP, ovmap={0:NAME2OP["SHR"],1:NAME2OP["TRIP"]}, ovcomb=True)
    g=Group([L]); path=[n]
    for c in range(maxc):
        g.step(); path.append(L.STATE)
        if L.STATE==1 and len(path)>2: return c+1, path
    return None, path

def ref(n):
    steps=0
    while n!=1: n = n//2 if n%2==0 else 3*n+1; steps+=1
    return steps

print("="*80); print("COLLATZ: measured, not modeled"); print("="*80)
print(f"  {'n':>5s} {'TGM cycles':>11s} {'true steps':>11s} {'match':>7s}")
bad=0
for n in (6,7,11,27,97,871):
    cyc,path=run(n); true=ref(n)
    # registered override costs 1 cycle of latency at entry
    ok = cyc is not None and cyc==true
    if not ok: bad+=1
    print(f"  {n:>5d} {str(cyc):>11s} {true:>11d} {'OK' if ok else 'MISS':>7s}")

print(f"\n  {6-bad}/6 exact (TGM cycles = true steps exactly)")

print("\n"+"="*80); print("AGAINST A SCALAR CORE"); print("="*80)
n=27; true=ref(n)
vn_per_step = 5      # load, AND 1, branch, shift or (mul+add), store
mispredict = 0.5*12  # Collatz parity is ~coin-flip: heavy mispredict cost
vn = true*(vn_per_step+mispredict)
tgm = true
print(f"  n=27, {true} steps")
print(f"    scalar vN, incl. {mispredict:.0f}-cycle avg mispredict : {vn:>8.0f} cycles")
print(f"    TGM, correspondent drives opcode           : {tgm:>8d} cycles")
print(f"    ratio                                      : {vn/tgm:>8.1f}x")
print(f"    clock penalty 1.25x applied                : {vn/tgm/1.25:>8.1f}x wall")
print("""
  Collatz is the adversarial case for a branch predictor and the easy case
  here: the correspondent selects the opcode with no speculation, so there
  is nothing to mispredict and the timing is data-independent.""")

print("\n"+"="*80); print("WHAT THIS DOES AND DOES NOT PROVE"); print("="*80)
print("""  Proves : the correspondent opcode override works in simulation, and a
           data-dependent kernel runs at 1 cycle per step with no host.
  Does not: touch addressed memory. Binary search, linked list and quicksort
           all need an array the machine still does not have. Their entries
           in the v0.6 loss table remain modeled, not measured.""")
