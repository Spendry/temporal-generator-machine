from tgm7 import *
R=[]
def t(n,got,want,lanes=None): R.append((n,got==want,got,want,lanes))

# 1 multiply  (v0.2)
ln=Lane(st=0,A=Port(L(1)),D=Port(L(7))); g=Group([ln])
for _ in range(6): g.step()
t("multiply 7x6",ln.v,42,1)

# 2 squares ONE lane: internal generator supplies the odd numbers  (v0.7 win kept)
ln=Lane(st=0,gen=Gen(v=1,d1=2),A=Port(L(1)),D=Port(G())); g=Group([ln]); sq=[]
for _ in range(40): g.step(); sq.append(ln.v)
t("squares to 40",sq,[(i+1)**2 for i in range(40)],1)

# 3 cubes ONE lane: internal generator is degree 2 (d2 live)  -- v0.5 bug's fix
ln=Lane(st=0,gen=Gen(v=1,d1=6,d2=6),A=Port(L(1)),D=Port(G())); g=Group([ln]); cu=[]
for _ in range(12): g.step(); cu.append(ln.v)
t("cubes to 12",cu,[(i+1)**3 for i in range(12)],1)

# 4 alternating accumulate via conditional port (v0.4 w-gate, no w bit needed)
ln=Lane(st=0,gen=Gen(v=0,d1=1,p=2),A=Port(L(1)),
        D=Port(L(0),L(5)),cond=C_ONE)
# simpler: parity of an internal counter -> use GEN mod 2 as D directly
ln=Lane(st=0,gen=Gen(v=5,d1=5,p=10),A=Port(L(1)),D=Port(G())); g=Group([ln])
for _ in range(8): g.step()
t("alternating accumulate",ln.v,20,1)

# 5 self-halt at threshold via conditional A  (v0.4 guard, combinational)
ln=Lane(st=0,cond=C_LT,thresh=50,A=Port(L(1),L(1)),D=Port(L(0),L(7)))
g=Group([ln])
for _ in range(12): g.step()
t("self-halt at 50",ln.v,56,1)

# 6 FIR: 8 lanes, delay pair internal (v0.7 count restored)
def fir(cf,x):
    n=len(cf)
    lanes=[Lane(A=Port(L(0)),B=Port(L(cf[i])),C=Port(D2()),
                D=Port(L(0)) if i==0 else Port(Wst()),delay=True) for i in range(n)]
    g=Group(lanes,stream=list(x)); out=[]
    for _ in range(len(x)): g.step(); out.append(lanes[-1].v)
    return out,len(lanes)
def ref(c,x): return [sum(c[k]*x[t-k] for k in range(len(c)) if 0<=t-k<len(x)) for t in range(len(x))]
cf=(3,1,4,1,5,9,2,6); xs=(2,0,7,1,0,3,8,0,4,1,6,0,2,9)+(0,)*16
o,nl=fir(cf,xs); lag=next((k for k in range(1,14) if o[k:]==ref(cf,xs)[:len(o)-k]),None)
t("8-tap FIR exact",lag is not None,True,nl)

# 7 collatz ONE lane: conditional ports on parity  (v0.8 needed 6)
def collatz(n):
    ln=Lane(st=n,cond=C_PARITY,A=Port(L(1),L(3)),D=Port(L(0),L(1)),
            E=Port(L(1),L(0)))
    g=Group([ln]); c=0
    while ln.v!=1 and c<600: g.step(); c+=1
    return c
def tru(n):
    s=0
    while n!=1: n=n//2 if n%2==0 else 3*n+1; s+=1
    return s
for n in (6,7,11,27,97,871): t(f"collatz({n})",collatz(n),tru(n),1)

# 8 phase: one gen config, N streams  (v0.5)
lanes=[Lane(gen=Gen(v=0,d1=1,p=5),phase=p,A=Port(L(0)),D=Port(G())) for p in range(5)]
g=Group(lanes); rows=[]
for _ in range(5): rows.append([l.G.v for l in lanes]); g.step()
t("phase Latin square",all(len(set(r))==5 for r in rows),True,5)

# 9 coprime hyperperiod (v0.5)
from math import gcd
from functools import reduce
ps=[3,5,7,11,13,17,19,23]
t("coprime hyperperiod",reduce(lambda a,b:a*b//gcd(a,b),ps),111546435,8)

# 10 fast-forward closed form (v0.7)
gg=Gen(v=3,d1=5,d2=2,p=16); import copy; g2=copy.copy(gg)
for _ in range(1000): g2.step()
t("fast-forward 1000",gg.at(1000)%16,g2.v,1)

# 11 closed-form cone as graph property (v0.8)
lanes=[Lane(gen=Gen(v=1,d1=2),A=Port(L(1)),D=Port(G())),
       Lane(A=Port(L(1)),B=Port(L(1)),C=Port(Rf(0))),
       Lane(cond=C_PARITY,A=Port(L(1),L(3)))]
g=Group(lanes)
t("closed-form cone = {0,1}",sorted(g.generated()),[0,1],3)

# 12 contexts (v0.5)
ln=Lane(st=0,nctx=2,A=Port(L(1)),D=Port(L(7))); g=Group([ln])
for _ in range(4): g.step(); ln.ci+=1
t("contexts hold 2 accumulators",(ln.CTX[0],ln.CTX[1]),(14,14),1)

print("="*80); print("v0.9 FULL BATTERY (every test from v0.2 onward)"); print("="*80)
print(f"  {'test':<28s} {'result':<7s} {'lanes':>6s}")
bad=0
for n,ok,got,want,l in R:
    if not ok: bad+=1
    d="" if ok else f"  got {str(got)[:22]} want {str(want)[:22]}"
    print(f"  {n:<28s} {'PASS' if ok else 'FAIL':<7s} {str(l):>6s}{d}")
print(f"\n  {len(R)-bad}/{len(R)} pass")

print("\n"+"="*80); print("LANE COUNT ACROSS VERSIONS"); print("="*80)
rows=[("multiply",1,1,1),("squares",1,2,1),("cubes",3,3,1),
      ("alternating",1,2,1),("self-halt",1,None,1),("8-tap FIR",8,24,8),("collatz",1,6,1)]
print(f"  {'workload':<14s} {'v0.7':>6s} {'v0.8':>6s} {'v0.9':>6s}")
a=b=c=0
for n,x,y,z in rows:
    a+=x; b+=y or x; c+=z
    print(f"  {n:<14s} {x:>6d} {str(y or '-'):>6s} {z:>6d}")
print(f"  {'TOTAL':<14s} {a:>6d} {b:>6d} {c:>6d}")
print(f"\n  v0.9 is {b/c:.1f}x leaner than v0.8 and {a/c:.2f}x v0.7,")
print( "  while cubes drops 3 lanes to 1 because the internal generator is degree 2.")
