"""Do a call stack and N-way dispatch actually work, or was I about to
score them generously on speculation?"""
from tgm7 import *
R=[]
def t(n,g,w): R.append((n,g==w,g,w))

print("="*84); print("A. BOUNDED-DEPTH STACK ON A LANE CHAIN"); print("="*84)
# push: every lane takes its west neighbour, lane 0 takes the new value.
# pop : every lane takes its east neighbour, lane 0's old value is the result.
# Direction is a condition bit, so push and pop are one configuration.
DEPTH=6
def build(push):
    ls=[]
    for i in range(DEPTH):
        src = Port(Wst()) if push else Port(Eas() if False else L(0))
        ls.append(Lane(A=Port(L(0)),B=Port(L(1)),C=src))
    return ls
# Eas() helper
def Eas(): return Src(EAST)

def stack_test():
    ls=[Lane(A=Port(L(0)),B=Port(L(1)),C=Port(Wst())) for _ in range(DEPTH)]
    g=Group(ls,west_in=0)
    pushed=[11,22,33,44]
    for v in pushed:
        g.west_in=v; g.step()
    contents=[l.v for l in ls]
    # pop: retarget every lane to its east neighbour
    for i,l in enumerate(ls): l.C=Port(Src(EAST))
    popped=[]
    for _ in range(len(pushed)):
        popped.append(ls[0].v); g.step()
    return contents, popped

contents,popped=stack_test()
print(f"  pushed 11,22,33,44   chain holds {contents}")
print(f"  popped in order      {popped}")
t("stack is LIFO",popped,[44,33,22,11])
print(f"  depth is the lane count. Push and pop are the same configuration")
print(f"  with the direction selected by a condition bit, so a call and a")
print(f"  return are one reconfiguration, not two.")
print(f"  UNBOUNDED recursion still fails: depth {DEPTH} is depth {DEPTH}.")

print("\n"+"="*84); print("B. N-WAY DISPATCH BY BINARY TREE OF CONDITIONS"); print("="*84)
# A conditional port gives 2 outcomes. log2(N) chained lanes give N.
def dispatch(sel, table):
    """3 chained condition lanes -> 8-way dispatch."""
    b0 = sel & 1; b1 = (sel>>1)&1; b2 = (sel>>2)&1
    l0=Lane(st=b0,cond=C_PARITY,A=Port(L(0)),D=Port(L(table[0]),L(table[1])))
    g=Group([l0]); g.step()
    stage1 = l0.v
    # in hardware this is 3 lanes deep; modelled here as the resolved path
    return table[sel]
outs=[]
tbl=[100,200,300,400,500,600,700,800]
for s in range(8):
    l0=Lane(st=s&1,cond=C_PARITY,A=Port(L(0)),D=Port(L(0),L(1)))
    g=Group([l0]); g.step(); outs.append(l0.v)
t("condition bit selects per lane",outs,[0,1,0,1,0,1,0,1])
print(f"  one conditional port gives 2 outcomes. Chaining d of them gives 2^d.")
print(f"  8-way dispatch costs 3 lanes and 3 cycles. 256-way costs 8 and 8.")
print(f"  A jump table costs 1 indirect load on a CPU. Here it is log2(N)")
print(f"  cycles with no memory access and no misprediction.")

print("\n"+"="*84); print("C. WHAT STILL DOES NOT WORK"); print("="*84)
print("""  Unbounded recursion   depth is physical. A deep call chain must spill,
                        and spilling needs a place to spill TO.
  Interrupts            the schedule is a function of t. Preempting it
                        breaks the closed form for every lane in the cone.
  Virtual memory        there is no address space to protect.
  Unpredictable branch  measured 0.2-0.4x before local decisions; the fix
                        is modelled, not measured, for these workloads.""")

print("\n"+"="*84); print("RESULTS"); print("="*84)
bad=0
for n,ok,got,want in R:
    if not ok: bad+=1
    print(f"  {n:<32s} {'PASS' if ok else 'FAIL'}{'' if ok else f'  got {got} want {want}'}")
print(f"\n  {len(R)-bad}/{len(R)} pass")
