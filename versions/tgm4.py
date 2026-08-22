"""TGM v0.6 with a real correspondent. Full regression battery against
recorded v0.2/v0.4/v0.5 results."""
W=16; MASKD=(1<<W)-1
OPS={0:"HOLD",1:"PASS",2:"NAND",3:"SUB",4:"SHL",5:"SHR",6:"LOADK",7:"ZERO",
     8:"ADD",9:"MUL",10:"XOR",11:"MAC",12:"MAX",13:"MIN",14:"CMPGT",15:"TRIP"}
NAME2OP={v:k for k,v in OPS.items()}
def unpack(w): return (w>>6)&0xF,(w>>3)&0x7,(w>>1)&0x3,w&0x1
def pack(o,s,c,w): return ((o&0xF)<<6)|((s&0x7)<<3)|((c&0x3)<<1)|(w&0x1)
def sgn(v): return v-(1<<W) if v&(1<<(W-1)) else v

# correspondent modes
FREEZE,INTEG,COUNT,TRACK,SHIFT2,GUARD_LT,GUARD_GE,PARITY=range(8)
# override scope
OV_NONE,OV_SRC,OV_OP=0,1,2

class Lane:
    def __init__(s,k=0,instr=0,d1=0,d2=0,smode=FREEZE,nctx=1,states=None,
                 phase=0,period=16,opbase=0,mask=1,ov=OV_NONE,ovmap=None,ovcomb=False):
        s.K=k&MASKD; s.D1=d1; s.D2=d2; s.SMODE=smode; s.MASK=mask
        s.NCTX=nctx; s.CTX=[0]*4
        for i,v in enumerate(states or []): s.CTX[i]=v&MASKD
        s.PERIOD=period; s.OPBASE=opbase; s.INSTR=instr
        s.OV=ov; s.OVMAP=ovmap or {}; s.OVREG=0; s.OVCOMB=ovcomb     # registered override
        for _ in range(phase): s.INSTR=s.gen(s.INSTR)
        s.S=0; s.SA=0; s.SB=0
    def gen(s,word):
        o,ss,c,w=unpack(word); do,ds,dc,dw=unpack(s.D1)
        return pack((o+do)%s.PERIOD,(ss+ds)&7,(c+dc)&3,(w+dw)&1)
    def bump_d1(s):
        """Level 2. This was dead in v0.5: both branches returned D1."""
        o,ss,c,w=unpack(s.D1); do,ds,dc,dw=unpack(s.D2)
        return pack((o+do)&0xF,(ss+ds)&7,(c+dc)&3,(w+dw)&1)
    def fields(s):
        o,ss,c,w=unpack(s.INSTR)
        op=(o+s.OPBASE)%16
        # Registered override reads last cycle's state. Combinational reads
        # this cycle's. Any loop whose decision depends on the value just
        # computed REQUIRES combinational; registered is stale by one step.
        sel = s.sp() if s.OVCOMB else s.OVREG
        if s.OV==OV_OP and sel in s.OVMAP: op=s.OVMAP[sel]
        if s.OV==OV_SRC and sel in s.OVMAP: ss=s.OVMAP[sel]
        return op,ss,c,w
    @property
    def STATE(s): return s.CTX[unpack(s.INSTR)[2]%s.NCTX]
    def sp(s,th=0):
        if s.SMODE==SHIFT2: return s.SB
        if s.SMODE==GUARD_LT: return 1 if sgn(s.STATE)<sgn(th) else 0
        if s.SMODE==GUARD_GE: return 1 if sgn(s.STATE)>=sgn(th) else 0
        if s.SMODE==PARITY: return s.STATE&1
        return s.S

class Group:
    def __init__(s,lanes,ii=2,thresh=0,stream=None,west_in=0):
        s.L=lanes; s.II=ii; s.THRESH=thresh; s.stream=stream or []
        s.west_in=west_in; s.cycle=0; s.counter=0; s.issued=0; s.written=0
    def gr(s): return 1 if any(l.STATE for l in s.L) else 0
    def _src(s,i,c,g):
        L=s.L; last=len(L)-1
        return {0:s.west_in if i==0 else L[i-1].STATE,1:L[i].K,2:L[i].STATE,
                3:0 if i==last else L[i+1].STATE,4:L[i].sp(s.THRESH),
                5:0 if i==0 else L[i-1].sp(s.THRESH),6:0,7:g}[c]
    def _alu(s,op,a,b):
        return {0:a,1:b,2:(~(a&b))&MASKD,3:(a-b)&MASKD,4:(a<<1)&MASKD,5:a>>1,
                6:b,7:0,8:(a+b)&MASKD,9:(a*b)&MASKD,10:a^b,11:None,
                12:max(a,b),13:min(a,b),14:1 if a>b else 0,
                15:(3*a+1)&MASKD}[op]
    def step(s):
        g=s.gr(); fires=(s.counter==s.II-1)
        ns=[];ni=[];nd=[];nS=[];nSA=[];nSB=[];nOV=[]
        for i,L in enumerate(s.L):
            op,src,ctx,w=L.fields()
            b=s._src(i,src,g)
            res=(b+L.K*L.sp(s.THRESH))&MASKD if op==11 else s._alu(op,L.STATE,b)
            ok=1 if L.sp(s.THRESH)!=0 else 0
            weff=w and (ok if L.SMODE in (GUARD_LT,GUARD_GE) else 1)
            s.issued+=1; s.written+=weff
            ns.append((ctx%L.NCTX,res) if weff else None)
            ni.append(L.gen(L.INSTR))
            nd.append(L.bump_d1() if (fires and L.MASK) else L.D1)
            nOV.append(L.sp(s.THRESH))      # registered: 1 cycle of latency
            m=L.SMODE
            wsp=(s.stream[s.cycle] if s.cycle<len(s.stream) else 0) if i==0 else s.L[i-1].SB
            nS.append({FREEZE:L.S,INTEG:(L.S+L.STATE)&MASKD,
                       COUNT:(L.S+(1 if L.STATE else 0))&MASKD,TRACK:(L.S+g)&MASKD,
                       SHIFT2:L.S,GUARD_LT:L.S,GUARD_GE:L.S,PARITY:L.S}[m])
            nSA.append(wsp if m==SHIFT2 else L.SA); nSB.append(L.SA if m==SHIFT2 else L.SB)
        for i,L in enumerate(s.L):
            if ns[i] is not None: L.CTX[ns[i][0]]=ns[i][1]
            L.INSTR=ni[i]; L.D1=nd[i]; L.S=nS[i]; L.SA=nSA[i]; L.SB=nSB[i]
            L.OVREG=nOV[i]
        s.counter=(s.counter+1)%s.II; s.cycle+=1
