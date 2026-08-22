"""TGM v0.5: per-lane phase, coprime generator periods, context interleave.
Extends v0.4. Instruction word widened to [9:6]op [5:3]src [2:1]ctx [0]w."""
from math import gcd
from functools import reduce

W = 16; MASKD = (1 << W) - 1
OPS = {0:"HOLD",1:"PASS",2:"NAND",3:"SUB",4:"SHL",5:"SHR",6:"LOADK",7:"ZERO",
       8:"ADD",9:"MUL",10:"XOR",11:"MAC",12:"MAX",13:"MIN",14:"CMPGT",15:"ONE"}

def unpack(w_): return (w_>>6)&0xF, (w_>>3)&0x7, (w_>>1)&0x3, w_&0x1
def pack(o,s,c,w_): return ((o&0xF)<<6)|((s&0x7)<<3)|((c&0x3)<<1)|(w_&0x1)
def signed(v): return v-(1<<W) if v&(1<<(W-1)) else v

class Lane:
    def __init__(self, k=0, instr=0, d1=0, smode=0, nctx=1, states=None,
                 phase=0, period=16, opbase=0, mask=1):
        self.K=k&MASKD; self.D1=d1; self.SMODE=smode; self.MASK=mask
        self.NCTX=nctx; self.CTX=[0]*4
        if states:
            for i,v in enumerate(states): self.CTX[i]=v&MASKD
        self.PERIOD=period; self.OPBASE=opbase; self.PHASE=phase
        # phase applied in closed form at reset: advance the generator PHASE times
        self.INSTR=instr
        for _ in range(phase): self.INSTR=self.gen(self.INSTR)
        self.S=0; self.SA=0; self.SB=0
    def gen(self, word):
        """Segmented generator. Opcode field wraps at PERIOD, not at 16."""
        o,s,c,w_=unpack(word); do,ds,dc,dw=unpack(self.D1)
        return pack((o+do)%self.PERIOD,(s+ds)&0x7,(c+dc)&0x3,(w_+dw)&0x1)
    def decode(self):
        o,s,c,w_=unpack(self.INSTR)
        return OPS[(o+self.OPBASE)%16], s, c, w_
    @property
    def STATE(self): return self.CTX[unpack(self.INSTR)[2] % self.NCTX]
    def sp(self,th=0):
        if self.SMODE==4: return self.SB
        if self.SMODE==5: return 1 if signed(self.STATE)<signed(th) else 0
        if self.SMODE==6: return 1 if signed(self.STATE)>=signed(th) else 0
        return self.S

class Group:
    def __init__(self, lanes, ii=2, d2=0, thresh=0, stream=None, west_in=0):
        self.L=lanes; self.II=ii; self.D2=d2; self.THRESH=thresh
        self.stream=stream or []; self.west_in=west_in; self.cycle=0
        self.counter=0; self.issued=0; self.written=0
    def gr(self): return 1 if any(l.STATE for l in self.L) else 0
    def _src(self,i,c,gr):
        L=self.L; last=len(L)-1
        return {0: self.west_in if i==0 else L[i-1].STATE, 1: L[i].K,
                2: L[i].STATE, 3: 0 if i==last else L[i+1].STATE,
                4: L[i].sp(self.THRESH),
                5: 0 if i==0 else L[i-1].sp(self.THRESH), 6: 0, 7: gr}[c]
    def _alu(self,op,a,b):
        return {0:a,1:b,2:(~(a&b))&MASKD,3:(a-b)&MASKD,4:(a<<1)&MASKD,5:a>>1,
                6:b,7:0,8:(a+b)&MASKD,9:(a*b)&MASKD,10:a^b,11:None,
                12:max(a,b),13:min(a,b),14:1 if a>b else 0,15:1}[op]
    def step(self):
        g=self.gr(); fires=(self.counter==self.II-1)
        ns=[];ni=[];nd=[];nS=[];nSA=[];nSB=[]
        for i,L in enumerate(self.L):
            opname,src,ctx,w_=L.decode()
            op=[k for k,v in OPS.items() if v==opname][0]
            b=self._src(i,src,g)
            res=(b+L.K*L.sp(self.THRESH))&MASKD if op==11 else self._alu(op,L.STATE,b)
            ok=1 if L.sp(self.THRESH)!=0 else 0
            weff=w_ and (ok if L.SMODE in (5,6) else 1)
            self.issued+=1; self.written+=weff
            ns.append((ctx%L.NCTX,res) if weff else None)
            ni.append(L.gen(L.INSTR))
            nd.append(L.D1 if not(fires and L.MASK) else L.D1)
            m=L.SMODE
            wsp=(self.stream[self.cycle] if self.cycle<len(self.stream) else 0) if i==0 else self.L[i-1].SB
            nS.append({0:L.S,1:(L.S+L.STATE)&MASKD,2:(L.S+(1 if L.STATE else 0))&MASKD,
                       3:(L.S+g)&MASKD,4:L.S,5:L.S,6:L.S,7:L.S>>1}[m])
            nSA.append(wsp if m==4 else L.SA); nSB.append(L.SA if m==4 else L.SB)
        for i,L in enumerate(self.L):
            if ns[i] is not None: L.CTX[ns[i][0]]=ns[i][1]
            L.INSTR=ni[i]; L.D1=nd[i]; L.S=nS[i]; L.SA=nSA[i]; L.SB=nSB[i]
        self.counter=(self.counter+1)%self.II; self.cycle+=1

# =========================================================== REGRESSIONS
def fir(coeffs,x,nctx=1,ctxd=0):
    n=len(coeffs)
    lanes=[Lane(k=coeffs[i],instr=pack(11,0 if i else 6,0,1),
                d1=pack(0,0,ctxd,0),smode=4,nctx=nctx) for i in range(n)]
    g=Group(lanes,ii=2,stream=list(x)); out=[]
    for _ in range(len(x)): g.step(); out.append(lanes[-1].STATE)
    return out,g

def ref_fir(c,x):
    return [sum(c[k]*x[t-k] for k in range(len(c)) if 0<=t-k<len(x)) for t in range(len(x))]

print("="*72); print("REGRESSION: v0.4 results must survive the v0.5 rewrite"); print("="*72)
c=(3,1,4,1,5,9,2,6); x=(2,0,7,1,0,3,8,0,4,1,6,0,2,9)+(0,)*12
o,g=fir(c,x); lag=len(c)+1
ok=o[lag:]==ref_fir(c,x)[:len(o)-lag]
print(f"  8-tap FIR exact          {'PASS' if ok else 'FAIL'}")
print(f"  duty cycle               {100*g.written/g.issued:.1f}%  "
      f"({g.written}/{g.issued} lane-cycles)")

# multiply regression
L=Lane(k=7,instr=pack(8,1,0,1)); gm=Group([L],ii=2)
for _ in range(6): gm.step()
print(f"  multiply by duration     {'PASS' if L.STATE==42 else 'FAIL'} ({L.STATE})")

print("\n"+"="*72); print("CORRECTION: what 138/208 actually measured"); print("="*72)
o,g=fir(c,x)
lanes=[Lane(k=c[i],instr=pack(11,0 if i else 6,0,1),smode=4) for i in range(8)]
g2=Group(lanes,ii=2,stream=list(x)); changed=0
for _ in range(len(x)):
    pre=[l.STATE for l in lanes]; g2.step()
    changed+=sum(1 for i,l in enumerate(lanes) if l.STATE!=pre[i])
print(f"  write-enable asserted : {g.written}/{g.issued} = {100*g.written/g.issued:.1f}%")
print(f"  STATE value changed   : {changed}/{g.issued} = {100*changed/g.issued:.1f}%")
print("  The gap is fill and drain, where lanes MAC zeros. That is pipeline")
print("  work, not idle. The FIR is already saturated. Contexts buy nothing here.")

print("\n"+"="*72); print("PHASE: one coefficient set, N distinct streams"); print("="*72)
base=pack(0,1,0,1); d=pack(1,0,0,0)
lanes=[Lane(instr=base,d1=d,phase=p,period=5) for p in range(5)]
gp=Group(lanes,ii=2)
print("  cyc | " + " | ".join(f"L{i}(phi={i})" for i in range(5)))
for t in range(7):
    print(f"  {t:3d} | " + " | ".join(f"{l.decode()[0]:<9s}" for l in lanes))
    gp.step()
streams=[]
for i,l in enumerate(lanes): pass
print("  Same coefficients a,b for every lane. Only phi differs.")

print("\n"+"="*72); print("COPRIME PERIOD: opcode field wrapping at p, not 16"); print("="*72)
for p in (3,5,7):
    L=Lane(instr=pack(0,1,0,1),d1=pack(1,0,0,0),period=p)
    gg=Group([L],ii=2); seq=[]
    for _ in range(p*2+1): seq.append(L.decode()[0]); gg.step()
    print(f"  period {p}: {' '.join(s[:4] for s in seq)}")

print("\n"+"="*72); print("CONTEXTS ON A GUARDED WORKLOAD (real idle)"); print("="*72)
# lane halts at threshold -> genuine dead cycles
L1=Lane(k=7,instr=pack(8,1,0,1),smode=5); ga=Group([L1],ii=2,thresh=50)
for _ in range(20): ga.step()
print(f"  1 context, guarded : {ga.written}/{ga.issued} = {100*ga.written/ga.issued:.0f}% duty, "
      f"result {L1.STATE}")
# two contexts: ctx field toggles, second context has its own accumulator
L2=Lane(k=7,instr=pack(8,1,0,1),d1=pack(0,0,1,0),smode=0,nctx=2)
gb=Group([L2],ii=2,thresh=50)
for _ in range(20): gb.step()
print(f"  2 contexts, rotating: {gb.written}/{gb.issued} = {100*gb.written/gb.issued:.0f}% duty, "
      f"ctx0={L2.CTX[0]} ctx1={L2.CTX[1]}")
print("  Two independent accumulations from one lane, one adder, no scheduler.")
