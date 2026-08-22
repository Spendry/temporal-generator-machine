"""TGM v0.9. Implementation target.

Retrospective across v0.2-v0.8:
  KEPT   generator (v0.2), correspondent (v0.3), combinational guard (v0.4),
         fused MAC+shift with coefficients (v0.7), phase and coprime periods
         (v0.5), reference-anything ports (v0.8)
  CUT    packed symbolic opcode + segmented carry (v0.2/v0.6), 8 state-plane
         modes (v0.3), opcode reorder (v0.4), per-lane declared mode (v0.6)
  FIXED  v0.8 inflated 2.9x because resources that were FREE inside a v0.7
         lane (delay pair, contexts, own state) became separate cells.

v0.9 keeps v0.8's idea that a port may reference anything, and keeps v0.7's
idea that a lane owns cheap internal resources. The new piece is the
CONDITIONAL PORT: every coefficient is a 2-entry selector indexed by one
condition bit derived from STATE. That returns Collatz to one lane."""
W=32; M=(1<<W)-1
def sgn(v): return v-(1<<W) if v&(1<<(W-1)) else v

# port sources
LIT,GEN,ST,SB_,WEST,EAST,REF,BUS = range(8)
# condition functions
C_ZERO,C_PARITY,C_NEG,C_LT,C_GE,C_ONE = range(6)

class Src:
    __slots__=("k","x")
    def __init__(s,k=LIT,x=0): s.k=k; s.x=x
def L(v): return Src(LIT,v)
def G(): return Src(GEN)
def S(): return Src(ST)
def D2(): return Src(SB_)
def Wst(): return Src(WEST)
def Rf(i): return Src(REF,i)

class Port:
    """One coefficient. Two sources, selected by the lane's condition bit."""
    __slots__=("s0","s1")
    def __init__(s,s0=None,s1=None): s.s0=s0 or L(0); s.s1=s1 if s1 is not None else s.s0

class Gen:
    __slots__=("v","d1","d2","p","ii","c")
    def __init__(s,v=0,d1=0,d2=0,p=None,ii=1): s.v=v;s.d1=d1;s.d2=d2;s.p=p;s.ii=ii;s.c=0
    def step(s):
        s.v=(s.v+s.d1)%s.p if s.p else (s.v+s.d1)&M
        s.c+=1
        if s.c%s.ii==0: s.d1=(s.d1+s.d2)&M
    def at(s,t):
        v=s.v+s.d1*t+s.d2*(t*(t-1)//2); return v%s.p if s.p else v&M

class Lane:
    def __init__(s,st=0,nctx=1,gen=None,cond=C_ONE,thresh=0,delay=False,
                 A=None,B=None,C=None,D=None,E=None,phase=0,din=None):
        s.CTX=[0]*4; s.CTX[0]=st&M; s.nctx=nctx; s.ci=0
        s.G=gen or Gen(); s.cond=cond; s.thresh=thresh; s.delay=delay
        s.A=A or Port(L(1)); s.B=B or Port(L(0)); s.C=C or Port(L(0))
        s.D=D or Port(L(0)); s.E=E or Port(L(0))
        s.SA=0; s.SB=0
        s.din=din   # delay-chain input port. None = west neighbour.
        for _ in range(phase): s.G.step()
    @property
    def v(s): return s.CTX[s.ci%s.nctx]
    @v.setter
    def v(s,x): s.CTX[s.ci%s.nctx]=x&M
    def cbit(s):
        if s.cond==C_ONE: return 0
        if s.cond==C_ZERO: return 1 if s.v==0 else 0
        if s.cond==C_PARITY: return s.v&1
        if s.cond==C_NEG: return 1 if sgn(s.v)<0 else 0
        if s.cond==C_LT: return 1 if sgn(s.v)<sgn(s.thresh) else 0
        if s.cond==C_GE: return 1 if sgn(s.v)>=sgn(s.thresh) else 0

class Group:
    """Lanes see: own internals, nearest neighbours, any lane in this group,
    and one group bus. Cross-group traffic goes through boundary ports only,
    so wiring stays O(n) as groups tile."""
    def __init__(s,lanes,stream=None,west_in=0,east_in=0,bus=0):
        s.L=lanes; s.stream=stream or []; s.west_in=west_in
        s.east_in=east_in; s.bus=bus; s.t=0
    def _rd(s,i,src):
        L_=s.L; last=len(L_)-1; ln=L_[i]
        k=src.k
        if k==LIT: return src.x
        if k==GEN: return ln.G.v
        if k==ST:  return ln.v
        if k==SB_: return ln.SB
        if k==WEST:return s.west_in if i==0 else L_[i-1].v
        if k==EAST:return s.east_in if i==last else L_[i+1].v
        if k==REF: return L_[src.x].v
        if k==BUS: return s.bus
        return 0
    def _port(s,i,p):
        return s._rd(i, p.s1 if s.L[i].cbit() else p.s0)
    def step(s):
        nv=[];nSA=[];nSB=[]
        for i,ln in enumerate(s.L):
            A=s._port(i,ln.A); B=s._port(i,ln.B); C=s._port(i,ln.C)
            D=s._port(i,ln.D); E=s._port(i,ln.E)
            nv.append((((A*ln.v + B*C + D)&M) >> (E&31))&M)
            if ln.delay:
                if ln.din is not None: w=s.L[ln.din].SB
                elif i==0: w=s.stream[s.t] if s.t<len(s.stream) else 0
                else: w=s.L[i-1].SB
                nSA.append(w); nSB.append(ln.SA)
            else: nSA.append(ln.SA); nSB.append(ln.SB)
        for i,ln in enumerate(s.L):
            ln.v=nv[i]; ln.SA=nSA[i]; ln.SB=nSB[i]; ln.G.step()
        s.t+=1
    def generated(s):
        """Closed-form cone, kept from v0.8. Graph reachability, not a mode."""
        gen=set(range(len(s.L))); ch=True
        while ch:
            ch=False
            for i,ln in enumerate(s.L):
                if i not in gen: continue
                if ln.cond!=C_ONE: gen.discard(i); ch=True; continue
                for p in (ln.A,ln.B,ln.C,ln.D,ln.E):
                    for src in (p.s0,p.s1):
                        bad = (src.k==WEST and i==0 and s.stream) or \
                              (src.k==REF and src.x not in gen) or \
                              (src.k==SB_ and ln.delay)
                        if bad: gen.discard(i); ch=True; break
        return gen
