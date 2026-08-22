"""TGM v0.7. One radical cut: delete the opcode field.

Every lane is a single fused MAC:   STATE <- c0*STATE + c1*src + c2
Opcodes become coefficients, and coefficients are numbers, which is exactly
what a difference generator produces well. The instruction stops being a
symbol looked up and becomes a number computed. That is more on-goal than
v0.6, not less."""
W=24; M=(1<<W)-1
def sgn(v): return v-(1<<W) if v&(1<<(W-1)) else v

class Gen:
    """The one primitive. Difference cascade, depth 2, optional modulus.
    Used for coefficients, for phase, for the correspondent. One cell type."""
    __slots__=("v","d1","d2","p","ii","c")
    def __init__(s,v=0,d1=0,d2=0,p=None,ii=1):
        s.v=v; s.d1=d1; s.d2=d2; s.p=p; s.ii=ii; s.c=0
    def step(s):
        s.v = (s.v+s.d1) % s.p if s.p else (s.v+s.d1)&M
        s.c+=1
        if s.c%s.ii==0: s.d1=(s.d1+s.d2)&M
        # NOTE: 'if s.ii>1 and ...' here silently killed the second difference
        # at ii=1. Identical failure to the v0.5 level-2 death. Second time
        # this exact shape has appeared: a guard that makes a level inert.
    def at(s,t):
        """Closed form. Fast-forward survives the rewrite."""
        v=s.v+s.d1*t+s.d2*(t*(t-1)//2)
        return v%s.p if s.p else v&M

class Lane:
    """No opcode. No decoder. Three coefficient generators and one MAC."""
    def __init__(s,c0=None,c1=None,c2=None,c3=None,src=0,nctx=1,states=None,corr=None):
        s.c0=c0 or Gen(1); s.c1=c1 or Gen(0); s.c2=c2 or Gen(0); s.c3=c3 or Gen(0)
        s.src=src; s.NCTX=nctx; s.CTX=[0]*4
        for i,v in enumerate(states or []): s.CTX[i]=v&M
        s.ci=Gen(0)              # context index generator
        s.corr=corr              # correspondent: same Gen cell, or a compare
        s.S=0; s.SA=0; s.SB=0
    @property
    def STATE(s): return s.CTX[s.ci.v%s.NCTX]
    @STATE.setter
    def STATE(s,x): s.CTX[s.ci.v%s.NCTX]=x&M

class Group:
    def __init__(s,lanes,stream=None,west_in=0,thresh=0,shift=False):
        s.L=lanes; s.stream=stream or []; s.west_in=west_in
        s.thresh=thresh; s.shift=shift; s.cycle=0
    def _src(s,i,code):
        L=s.L; last=len(L)-1
        if code==0: return s.west_in if i==0 else L[i-1].STATE
        if code==1: return L[i].SB          # delay line
        if code==2: return L[i].STATE
        if code==3: return 0 if i==last else L[i+1].STATE
        if code==4: return 1
        return 0
    def step(s):
        ns=[];nSA=[];nSB=[]
        for i,L in enumerate(s.L):
            b=s._src(i,L.src)
            c0,c1,c2,c3 = L.c0.v, L.c1.v, L.c2.v, L.c3.v
            if L.corr=="parity":
                # correspondent drives COEFFICIENTS, not opcodes. Combinational.
                c0,c1,c2,c3 = (3,0,1,0) if (L.STATE&1) else (1,0,0,1)
            ns.append(((c0*L.STATE + c1*b + c2)&M) >> c3)
            wsp=(s.stream[s.cycle] if s.cycle<len(s.stream) else 0) if i==0 else s.L[i-1].SB
            nSA.append(wsp if s.shift else L.SA); nSB.append(L.SA if s.shift else L.SB)
        for i,L in enumerate(s.L):
            L.STATE=ns[i]; L.SA=nSA[i]; L.SB=nSB[i]
            L.c0.step(); L.c1.step(); L.c2.step(); L.c3.step(); L.ci.step()
        s.cycle+=1
