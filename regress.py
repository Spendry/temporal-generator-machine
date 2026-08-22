from tgm4 import *
R=[]
def t(name, got, want, prior=None):
    ok = got==want
    R.append((name, ok, got, want, prior))

# ---- v0.2 era
L=Lane(k=7,instr=pack(8,1,0,1)); g=Group([L])
for _ in range(6): g.step()
t("multiply 7x6 [v0.2]", L.STATE, 42, "42")

l0=Lane(k=2,instr=pack(8,1,0,1),states=[1]); l1=Lane(instr=pack(8,0,0,1))
g=Group([l0,l1]); sq=[]
for _ in range(40): g.step(); sq.append(l1.STATE)
t("squares to 40 [v0.4]", sq, [(i+1)**2 for i in range(40)], "exact to 1600")

L=Lane(k=5,instr=pack(8,1,0,1),d1=pack(0,0,0,1)); g=Group([L])
for _ in range(8): g.step()
t("w-gating [v0.2]", L.STATE, 20, "20")

L=Lane(k=5,instr=pack(8,1,0,1),d1=pack(8,0,0,0)); g=Group([L]); ops=[]
for _ in range(6): ops.append(OPS[L.fields()[0]]); g.step()
t("HOLD/ADD period-2 [v0.4]", ops, ["ADD","HOLD"]*3, "ADD,HOLD,...")

L=Lane(instr=pack(2,2,0,1),states=[0b1011000110110001]); before=L.STATE
Group([L]).step()
t("NOT via NAND [v0.2]", L.STATE, (~before)&MASKD, "PASS")
L=Lane(k=7,instr=pack(3,1,0,1),states=[20]); Group([L]).step()
t("SUB 20-7 [v0.2]", L.STATE, 13, "13")

# ---- v0.3/v0.4 era: level 2, guards, FIR
L=Lane(k=3,instr=pack(8,1,0,1),d1=pack(0,0,0,0),d2=pack(0,0,0,1))
g=Group([L],ii=4); seq=[]
for _ in range(12): g.step(); seq.append(L.STATE)
t("level 2 alters rate [v0.3]", seq!=[3*(i+1) for i in range(12)], True,
  "rate becomes f(t)")

L=Lane(k=7,instr=pack(8,1,0,1),smode=GUARD_LT); g=Group([L],thresh=50)
for _ in range(12): g.step()
t("self-halt at threshold [v0.4]", L.STATE, 56, "56")

lanes=[Lane(k=1,instr=pack(3,1,0,1),smode=GUARD_GE,states=[v]) for v in (3,5,8)]
g=Group(lanes,thresh=1); grlog=[]
for _ in range(10): grlog.append(g.gr()); g.step()
t("GR falls at max start [v0.4]", grlog.index(0) if 0 in grlog else None, 8, "8")

def fir(c,x):
    n=len(c)
    L=[Lane(k=c[i],instr=pack(11,0 if i else 6,0,1),smode=SHIFT2) for i in range(n)]
    g=Group(L,stream=list(x)); o=[]
    for _ in range(len(x)): g.step(); o.append(L[-1].STATE)
    return o,g
def ref(c,x): return [sum(c[k]*x[t-k] for k in range(len(c)) if 0<=t-k<len(x)) for t in range(len(x))]
for cc,lbl in (((1,2,3,4),"4-tap"),((3,1,4,1,5,9,2,6),"8-tap")):
    xx=(5,1,0,2,7,3,0,4,6,1)+(0,)*16
    o,gg=fir(cc,xx); lag=len(cc)+1
    t(f"FIR {lbl} exact [v0.4]", o[lag:], ref(cc,xx)[:len(o)-lag], "exact")
t("FIR duty (write-enable)", f"{100*gg.written/gg.issued:.1f}%", "100.0%", "100.0%")

# ---- v0.5 era: phase, coprime, contexts
lanes=[Lane(instr=pack(0,1,0,1),d1=pack(1,0,0,0),phase=p,period=5) for p in range(5)]
g=Group(lanes); rows=[]
for _ in range(5):
    rows.append([OPS[l.fields()[0]] for l in lanes]); g.step()
latin=all(len(set(r))==5 for r in rows)
t("phase Latin square [v0.5]", latin, True, "Latin")

seqs={}
for p in (3,5,7):
    L=Lane(instr=pack(0,1,0,1),d1=pack(1,0,0,0),period=p); g=Group([L]); s2=[]
    for _ in range(p+1): s2.append(L.fields()[0]); g.step()
    seqs[p]=(s2[0]==s2[p])
t("coprime periods 3/5/7 [v0.5]", all(seqs.values()), True, "clean repeat")

L=Lane(k=7,instr=pack(8,1,0,1),smode=GUARD_LT); ga=Group([L],thresh=50)
for _ in range(20): ga.step()
d1=100*ga.written/ga.issued
L2=Lane(k=7,instr=pack(8,1,0,1),d1=pack(0,0,1,0),nctx=2); gb=Group([L2],thresh=50)
for _ in range(20): gb.step()
d2=100*gb.written/gb.issued
t("context duty 40->100 [v0.5]", (round(d1),round(d2)), (40,100), "(40,100)")

print("="*94); print("FULL REGRESSION ON v0.6"); print("="*94)
print(f"  {'test':<34s} {'v0.6':<6s} {'prior':<16s} detail")
nfail=0
for name,ok,got,want,prior in R:
    if not ok: nfail+=1
    d="" if ok else f"got {str(got)[:34]} want {str(want)[:34]}"
    print(f"  {name:<34s} {'PASS' if ok else 'FAIL':<6s} {str(prior):<16s} {d}")
print(f"\n  {len(R)-nfail}/{len(R)} pass")
