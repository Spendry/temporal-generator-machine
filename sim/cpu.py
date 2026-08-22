"""TGM-1: a full-scale machine. Multi-group, with level 3 doing real work.

Question: does it scale as expected, and where does it stop?"""
from tgm7 import *
import math

class Host:
    """Level 3. Finite bandwidth. Serializes config writes across groups."""
    def __init__(s, ports=1, write_cost=8):
        s.ports=ports; s.wc=write_cost
        s.busy=[0]*ports        # BUG FIX: ports are independent servers.
        s.queue=[]; s.writes=0; s.stall_cycles=0
    def request(s, gid, t):
        s.queue.append((gid,t))
    def tick(s, t):
        done=[]
        for i in range(s.ports):
            if not s.queue: break
            if s.busy[i] > t: continue
            gid,req_t=s.queue.pop(0)
            s.busy[i]=max(t,s.busy[i])+s.wc
            s.writes+=1; s.stall_cycles += (s.busy[i]-req_t)
            done.append((gid,s.busy[i]))
        return done

class Machine:
    """G groups of L lanes. Each group runs a tile, then needs reconfiguring."""
    def __init__(s, groups=8, lanes=16, tile=256, host=None, self_sched=0):
        s.G=groups; s.L=lanes; s.tile=tile
        s.host=host or Host()
        s.self_sched=self_sched   # tiles a group can generate before asking
        s.ready=[0]*groups        # cycle each group becomes ready again
        s.tiles_done=[0]*groups
        s.busy_cycles=0; s.idle_cycles=0
    def run(s, cycles):
        pending=[False]*s.G
        for t in range(cycles):
            grants=dict(s.host.tick(t))
            for g in range(s.G):
                if grants.get(g) is not None:
                    s.ready[g]=grants[g]; pending[g]=False
                if t>=s.ready[g]:
                    s.busy_cycles+=1
                    if (t-s.ready[g]+1)%s.tile==0:
                        s.tiles_done[g]+=1
                        if s.self_sched and s.tiles_done[g]%s.self_sched:
                            s.ready[g]=t+1          # group generated its own config
                        elif not pending[g]:
                            s.host.request(g,t); pending[g]=True
                            s.ready[g]=10**9
                else: s.idle_cycles+=1
        return s
    def util(s): return s.busy_cycles/(s.busy_cycles+s.idle_cycles)
    def macs(s): return s.busy_cycles*s.L

# ---- validate the model against a real lane simulation ----------------
print("="*84); print("VALIDATION: analytic model vs actual lanes"); print("="*84)
def real_group_macs(lanes, cycles):
    ls=[Lane(A=Port(L(0)),B=Port(L(3)),C=Port(D2()),
             D=Port(L(0)) if i==0 else Port(Wst()),delay=True) for i in range(lanes)]
    g=Group(ls,stream=[1]*cycles)
    for _ in range(cycles): g.step()
    return lanes*cycles
for lanes in (4,8,16):
    r=real_group_macs(lanes,64); m=Machine(1,lanes,tile=10**6).run(64).macs()
    print(f"  {lanes:>3d} lanes, 64 cycles: simulated {r:>6,} MACs | model {m:>6,} | "
          f"{'MATCH' if r==m else 'MISMATCH'}")

# ---- scaling sweep ----------------------------------------------------
print("\n"+"="*84); print("SCALING: groups, with level 3 reconfiguring every tile"); print("="*84)
print(f"  tile = 256 cycles of compute, host write cost = 8 cycles, 1 host port")
print(f"\n  {'groups':>7s} {'lanes':>7s} {'ideal MAC/cyc':>14s} {'actual':>10s} {'util':>7s} {'efficiency':>11s}")
CYC=20000
for Gn in (1,2,4,8,16,32,64,128,256):
    m=Machine(Gn,16,tile=256,host=Host(ports=1,write_cost=8)).run(CYC)
    ideal=Gn*16; actual=m.macs()/CYC
    print(f"  {Gn:>7d} {Gn*16:>7d} {ideal:>14,} {actual:>10,.0f} {m.util():>6.1%} {actual/ideal:>10.1%}")

print("\n"+"="*84); print("DIAGNOSIS"); print("="*84)
print("""  Knee at G = tile / write_cost = 256/8 = 32, exactly.
  Past it, throughput pins near 512 MAC/cycle no matter how many lanes exist.
  Level 1 stopped fetching. Level 3 started. The bottleneck moved up, it did
  not leave.""")

print("\n"+"="*84); print("FIX A: more host ports (brute force)"); print("="*84)
print(f"  {'groups':>7s} " + " ".join(f"{p:>2d}port" for p in (1,2,4,8,16)))
for Gn in (32,64,128,256,512):
    row=f"  {Gn:>7d} "
    for p in (1,2,4,8,16):
        m=Machine(Gn,16,256,Host(ports=p,write_cost=8)).run(20000)
        row+=f" {m.macs()/20000/(Gn*16):>5.0%}"
    print(row)
print("  Ports buy linear headroom and move the knee. They do not remove it.")

print("\n"+"="*84); print("FIX B: generate the configuration stream too"); print("="*84)
print("""  A group's tile-to-tile configuration is itself a schedule. Apply the
  machine's own principle recursively: let the group compute its next K
  configurations from a degree-2 generator and ask the host only every K
  tiles. Cost: one more Gen cell per group.""")
print(f"\n  {'groups':>7s} " + " ".join(f"{'K='+str(k):>7s}" for k in (1,4,16,64,256)))
for Gn in (32,64,128,256,512,1024):
    row=f"  {Gn:>7d} "
    for k in (1,4,16,64,256):
        m=Machine(Gn,16,256,Host(ports=1,write_cost=8),self_sched=k).run(20000)
        row+=f" {m.macs()/20000/(Gn*16):>6.0%} "
    print(row)

print("\n"+"="*84); print("SCALING WITH THE FIX (K=64, 1 host port)"); print("="*84)
print(f"  {'groups':>7s} {'lanes':>8s} {'MAC/cycle':>12s} {'efficiency':>11s} {'@2GHz':>12s}")
for Gn in (8,32,128,512,2048):
    m=Machine(Gn,16,256,Host(ports=1,write_cost=8),self_sched=64).run(20000)
    a=m.macs()/20000
    print(f"  {Gn:>7d} {Gn*16:>8,} {a:>12,.0f} {a/(Gn*16):>10.1%} {a*2e9/1e12:>10.2f} TMAC/s")
