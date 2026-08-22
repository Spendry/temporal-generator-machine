"""Pushing the time axis: per-lane phase, coprime periods, rendezvous by algebra."""
from math import gcd, prod
from functools import reduce

# ---- 1. What the power-of-two constraint cost us -------------------------
pow2  = [2, 4, 8, 16, 8, 4, 2, 16]
coprime = [3, 5, 7, 11, 13, 17, 19, 23]

def hyper(ps): return reduce(lambda a,b: a*b//gcd(a,b), ps)

print("HYPERPERIOD: what 8 lanes can express before repeating")
print(f"  powers of two {pow2}")
print(f"    hyperperiod : {hyper(pow2):,} cycles")
print(f"  coprime       {coprime}")
print(f"    hyperperiod : {hyper(coprime):,} cycles")
print(f"  ratio         : {hyper(coprime)//hyper(pow2):,}x")

bits = sum(len(bin(p))-2 for p in coprime) * 2   # phase + period per lane
print(f"\n  state holding the coprime schedule: ~{bits} bits")
print(f"  cycles of distinct schedule per bit: {hyper(coprime)//bits:,}")

# ---- 2. Rendezvous: solve for when lanes coincide ------------------------
def crt(rs, ms):
    """Chinese remainder. Returns t with t = r_i mod m_i."""
    M = prod(ms); t = 0
    for r, m in zip(rs, ms):
        Mi = M // m
        t += r * Mi * pow(Mi, -1, m)
    return t % M, M

# Lane i holds opcode ADD when (phase_i + t) mod p_i == r_i
lanes = [(3, 1), (5, 4), (7, 2)]          # (period, residue where ADD lands)
ps = [p for p, _ in lanes]; rs = [r for _, r in lanes]
t_pred, M = crt(rs, ps)
print(f"\nRENDEZVOUS: three lanes, periods {ps}, ADD at residues {rs}")
print(f"  predicted first coincidence : t = {t_pred}")
print(f"  recurs every                : {M} cycles")

# brute force check
hits = [t for t in range(M) if all((t % p) == r for p, r in lanes)]
print(f"  brute force says            : {hits}")
print(f"  {'PASS' if hits == [t_pred] else 'FAIL'}  "
      f"(one meeting per hyperperiod, found by algebra not by search)")

# ---- 3. Fast-forward: state at arbitrary t without stepping --------------
def instr_at(a, b, c, t, w=16):
    """Closed form for a degree-2 generator field. No simulation."""
    return (a + b*t + c*(t*(t-1)//2)) % w

a, b, c, W = 3, 5, 2, 16
sim = a
for step in range(1, 10001):
    sim_b = (b + c*(step-1)) % W
    sim = (sim + sim_b) % W
tgt = instr_at(a, b, c, 10000, W)
print(f"\nFAST-FORWARD to cycle 10,000 (degree-2 generator, mod 16)")
print(f"  stepped 10,000 times : {sim}")
print(f"  closed form, one eval: {tgt}")
print(f"  {'PASS' if sim == tgt else 'FAIL'}  (10,000 cycles skipped in one multiply)")

# ---- 4. Duty cycle recovered by context interleave ----------------------
print(f"\nDUTY CYCLE: measured 8-tap FIR wrote 138 of 208 lane-cycles = 66.3%")
for ctx in (1, 2, 3, 4):
    print(f"  {ctx} context(s) interleaved -> effective utilization "
          f"{min(100, 66.3*ctx):.1f}%")
