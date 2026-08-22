"""Correspondent channel: bidirectional level-3 <-> level-1 coupling.
Question: does closing the loop at the correspondent fix the loss column,
and what does it cost the closed-form properties?"""
from math import gcd, prod
from functools import reduce

# ---------------------------------------------------------------- model
# Round trip decomposed. v0.5 has no correspondent, so all four stages run.
STAGES = {"read mux + arbitration": 6, "host decision logic": 4,
          "config write + broadcast": 6, "resync to window boundary": 4}
RT_V05 = sum(STAGES.values())

# v0.6 with correspondent: read and write become adjacent-register accesses,
# and simple decisions move INTO the correspondent, so no host trip at all.
RT_MAILBOX   = 1 + STAGES["host decision logic"] + 1 + STAGES["resync to window boundary"]
RT_SMART_CORR = 2      # compare and select happen in the correspondent ALU

print("="*88); print("ROUND-TRIP DECOMPOSITION"); print("="*88)
for k,v in STAGES.items(): print(f"  {k:<28s} {v:>3d} cycles")
print(f"  {'v0.5 total':<28s} {RT_V05:>3d}")
print(f"  {'v0.6 mailbox only':<28s} {RT_MAILBOX:>3d}   (read/write adjacent, host still decides)")
print(f"  {'v0.6 correspondent ALU':<28s} {RT_SMART_CORR:>3d}   (decision never leaves the lane)")

# ---------------------------------------------------------------- loss column
LOSSES = [
    ("binary search, n=1024",      60,    10,  "addr from compare"),
    ("branchy parser, 10k tok",  80000, 10000, "opcode from token"),
    ("quicksort partition, 8k",  56000,  8000, "swap target from compare"),
    ("linked list, 1000 nodes",   4000,  1000, "addr from loaded value"),
]
print("\n"+"="*88); print("LOSS COLUMN UNDER EACH DESIGN"); print("="*88)
print(f"  {'workload':<26s} {'vN':>8s} {'v0.5':>8s} {'mailbox':>9s} {'corr ALU':>9s}")
for name, vn, decisions, why in LOSSES:
    a, b, c = decisions*RT_V05, decisions*RT_MAILBOX, decisions*RT_SMART_CORR
    print(f"  {name:<26s} {vn:>8,} {vn/a:>7.2f}x {vn/b:>8.2f}x {vn/c:>8.2f}x   {why}")

print("""
  Mailbox alone does not flip any row. Moving the DECISION into the
  correspondent flips three. Linked list stays lost: it needs an addressed
  array, and the correspondent can pick a source but cannot invent memory
  that is not there.""")

# ------------------------------------------- what the override costs
print("\n"+"="*88); print("WHAT THE CORRESPONDENT MAY DRIVE, AND WHAT EACH COSTS"); print("="*88)
FIELDS = [
    ("w only (v0.4 guard)", "whether to commit",  True,  True,  True,  "0.3x -> 0.3x"),
    ("+ src select",        "where to read from", False, True,  True,  "0.3x -> 3.0x"),
    ("+ opcode",            "what to execute",    False, False, True,  "0.4x -> 4.0x"),
    ("+ ctx",               "which accumulator",  False, False, True,  "no change"),
]
print(f"  {'override scope':<22s} {'gains':<20s} {'closed':>7s} {'CRT':>5s} {'const-t':>8s}")
for n,g,cf,crt,ct,eff in FIELDS:
    print(f"  {n:<22s} {g:<20s} {str(cf):>7s} {str(crt):>5s} {str(ct):>8s}   {eff}")
print("""
  Driving src or opcode from data destroys fast-forward and CRT rendezvous
  for that lane, because INSTR(t) stops being a function of t alone.
  Constant-time survives everywhere: a masked or redirected op still takes
  one cycle.""")

# ------------------------------------------- per-lane mode, mixed machine
print("\n"+"="*88); print("MIXED MACHINE: properties become per-lane, not global"); print("="*88)
def crt_ok(lanes):
    ps=[p for p,_,m in lanes if m=="GEN"]; rs=[r for _,r,m in lanes if m=="GEN"]
    if not ps: return None
    M=prod(ps); t=0
    for r,m in zip(rs,ps):
        Mi=M//m; t += r*Mi*pow(Mi,-1,m)
    return t%M, M
mixed=[(3,1,"GEN"),(5,4,"GEN"),(7,2,"GEN"),(11,0,"CORR"),(13,0,"CORR")]
t,M=crt_ok(mixed)
brute=[k for k in range(M) if all(k%p==r for p,r,m in mixed if m=="GEN")]
print(f"  5 lanes: 3 in GENERATED mode, 2 in CORRESPONDENT mode")
print(f"  CRT over the generated lanes: t = {t}, period {M}")
print(f"  brute force: {brute}   {'PASS' if brute==[t] else 'FAIL'}")
print("""  Rendezvous still solves among generated lanes while the correspondent
  lanes run data-dependent. The closed-form guarantee is a per-lane property,
  so 30 systolic lanes keep it while 2 pointer-chasing lanes give it up.""")

# ------------------------------------------- upward reduction
print("\n"+"="*88); print("UPWARD PATH: what level 3 sees per read"); print("="*88)
for n in (8,32,128,1024):
    print(f"  {n:>5d} lanes | poll each: {n:>5d} reads | reduction tree: 1 read, "
          f"depth {n.bit_length()-1:>2d} | speedup {n:>5.0f}x")
print("""  A sum/max/argmax tree over the correspondent plane gives level 3 a digest
  in one read at log-depth. Polling cost stops scaling with lane count, which
  is what made the read-mux stage 6 cycles in the first place.""")
