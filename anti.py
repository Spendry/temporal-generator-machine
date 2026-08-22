"""Where the TGM loses. Broad comparison including cases built to fail."""
HOST_RT = 20   # host round-trip: read STATE, compare, rewrite config, resync

def row(name, vn, tgm, note):
    r = vn/tgm if tgm else float('inf')
    v = "WIN " if r>1.5 else ("TIE " if r>0.67 else "LOSS")
    print(f"  {name:<26s} {vn:>9,} {tgm:>9,} {r:>7.1f}x  {v}  {note}")

print("="*94)
print("CYCLE COMPARISON  (vN = scalar core at 1 IPC; TGM = 8 lanes)")
print("="*94)
print(f"  {'workload':<26s} {'vN':>9s} {'TGM':>9s} {'ratio':>8s}")

N=1000
row("8-tap FIR, 1000 samples", 26*N, N+9, 0, ) if False else None
row("8-tap FIR, 1000 samples", 26*N, N+9, "no host in steady state")
row("dot product, 8k elements", 8000*3, 8000//8 + 9, "8 MACs/cycle")
row("3x3 stencil, 256x256", 256*256*12, 256*256//8 + 4, "needs grid interconnect")
row("vector add, 8k", 8000*4, 8000//8+2, "trivially parallel")
row("squares to 1000", 1000*3, 1000+2, "generated, no multiply")
# --- built to fail ---
print("  " + "-"*90)
row("binary search, n=1024", 10*6, 10*HOST_RT, "address depends on last compare")
row("linked list, 1000 nodes", 1000*4, 1000*HOST_RT, "no addressed memory at all")
row("branchy parser, 10k tok", 10000*8, 10000*HOST_RT, "one host trip per token")
row("quicksort partition, 8k", 8000*7, 8000*HOST_RT, "data-dependent swap targets")

print("\n"+"="*94); print("WHY THE LOSSES LOOK IDENTICAL"); print("="*94)
print(f"""  Every losing row costs exactly HOST_RT={HOST_RT} cycles per data-dependent
  decision, because level 3 is the only place a decision can change what
  executes next. The guard changes WHETHER a lane commits. It cannot change
  WHAT the lane does next, and it cannot compute an address.

  The wins scale with lane count. The losses do not scale at all: 8 lanes
  and 1024 lanes lose the branchy parser by the same factor.""")

print("\n"+"="*94); print("SENSITIVITY: how good would a cheap host trip have to be?"); print("="*94)
for rt in (20,8,4,2,1):
    print(f"  HOST_RT={rt:>2d}: binary search {10*6/(10*rt):>5.2f}x   "
          f"parser {10000*8/(10000*rt):>5.2f}x   "
          f"{'TGM competitive' if 8/rt>1 else 'still losing'}")
print("""
  Break-even needs a host round trip under 8 cycles for the parser and under
  6 for binary search. That is not a host at all. It is a per-lane sequencer,
  which is a different machine.""")

print("\n"+"="*94); print("WHAT SCALES"); print("="*94)
print(f"  {'lanes':>6s} {'FIR taps':>9s} {'MAC/cyc':>8s} {'coeff bits':>11s} {'hyperperiod':>16s}")
from math import gcd
from functools import reduce
primes=[3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59,61,67,71,73,79,83,89,97,101,103,107,109,113,127,131,137]
for n in (4,8,16,32):
    hp=reduce(lambda a,b:a*b//gcd(a,b), primes[:n])
    bits=n*20
    print(f"  {n:>6d} {n:>9d} {n:>8d} {bits:>11d} {hp:>16.3e}")
print("\n  Instruction storage stays flat per lane. The expressible schedule")
print("  grows superexponentially in lane count.")
