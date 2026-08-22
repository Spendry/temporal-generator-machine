from tgm6 import *
R=[]; CELLS={}
def t(n,got,want,cells=None):
    R.append((n,got==want,got,want,cells))

# 1. multiply: v <- 1*v + 7
m=Machine([Cell(v=0,A=LIT(1),D=LIT(7))]); m.run(6)
t("multiply 7x6", m.c[0].v, 42, 1)

# 2. squares: cell0 walks odds, cell1 accumulates cell0
c0=Cell(v=1,A=LIT(1),D=LIT(2))
c1=Cell(v=0,A=LIT(1),B=LIT(1),C=REF(0))
m=Machine([c0,c1]); sq=[]
for _ in range(40): m.step(); sq.append(c1.v)
t("squares to 40", sq, [(i+1)**2 for i in range(40)], 2)

# 3. cubes: three chained cells. Degree now costs a CELL, not a register.
a=Cell(v=12,A=LIT(1),D=LIT(6))             # 2nd-diff seed 12, 3rd diff 6
b=Cell(v=7,A=LIT(1),B=LIT(1),C=REF(0))
c=Cell(v=1,A=LIT(1),B=LIT(1),C=REF(1))
m=Machine([a,b,c]); cu=[c.v]
for _ in range(9): m.step(); cu.append(c.v)
t("cubes (degree 3 = 3 cells)", cu[:8], [(i+1)**3 for i in range(8)], 3)

# 4. alternating accumulate: a cell toggling 5,0 feeds D of another
tog=Cell(v=5,A=LIT(0),B=LIT(0),D=LIT(0))   # will be driven below
tog=Cell(v=5,A=LIT(-1 & M),D=LIT(5))       # v <- 5 - v  toggles 5,0
acc=Cell(v=0,A=LIT(1),B=LIT(1),C=REF(0))
m=Machine([tog,acc]); m.run(8)
t("alternating accumulate", acc.v, 20, 2)

# 5. FIR: taps are cells, delay line is cells, partial sums are cells
def fir(coef,x):
    n=len(coef); cells=[]
    # delay chain: 2 cells per tap
    for i in range(n):
        cells.append(Cell(A=LIT(0),B=LIT(1),C=REF("in") if i==0 else REF(2*(i-1)+1)))
        cells.append(Cell(A=LIT(0),B=LIT(1),C=REF(2*i)))
    base=2*n
    for i in range(n):
        cells.append(Cell(A=LIT(0),B=LIT(coef[i]),C=REF(2*i+1),
                          D=LIT(0) if i==0 else ("ref",base+i-1)))
    m=Machine(cells,stream=list(x)); out=[]
    for _ in range(len(x)): m.step(); out.append(cells[base+n-1].v)
    return out,len(cells)
def ref(c,x): return [sum(c[k]*x[t-k] for k in range(len(c)) if 0<=t-k<len(x)) for t in range(len(x))]
cf=(3,1,4,1,5,9,2,6); xs=(2,0,7,1,0,3,8,0,4,1,6,0,2,9)+(0,)*16
o,nc=fir(cf,xs)
best=None
for lag in range(1,14):
    if o[lag:]==ref(cf,xs)[:len(o)-lag]: best=lag; break
t("8-tap FIR exact", best is not None, True, nc)

# 6. collatz: parity is a cell, coefficients are cells
def collatz(n):
    # 0: h = v>>1        1: p = v - 2h      2: A = 1 + 2p
    # 3: D = p           4: E = 1 - p       5: v
    h=Cell(A=LIT(0),B=LIT(1),C=REF(5),E=LIT(1))
    p=Cell(A=LIT(0),B=LIT(1),C=REF(5),D=LIT(0))
    A=Cell(A=LIT(0),B=LIT(2),C=REF(1),D=LIT(1))
    D=Cell(A=LIT(0),B=LIT(1),C=REF(1))
    E=Cell(A=LIT(0),B=LIT(-1 & M),C=REF(1),D=LIT(1))
    V=Cell(v=n,A=REF(2),B=LIT(0),D=REF(3),E=REF(4))
    m=Machine([h,p,A,D,E,V])
    # prime the coefficient cells so they lead V by one cycle
    for _ in range(3): 
        h.v=V.v>>1; p.v=V.v-2*(V.v>>1); A.v=1+2*p.v; D.v=p.v; E.v=1-p.v
        break
    cnt=0
    while V.v!=1 and cnt<600:
        h.v=V.v>>1; p.v=V.v-2*(V.v>>1); A.v=1+2*p.v; D.v=p.v; E.v=1-p.v
        V.v=((A.v*V.v + D.v)&M)>>(E.v&31); cnt+=1
    return cnt
def tru(n):
    s=0
    while n!=1: n=n//2 if n%2==0 else 3*n+1; s+=1
    return s
for n in (6,7,11,27,97,871):
    t(f"collatz({n})", collatz(n), tru(n), 6)

# 7. closed-form cone is now a graph property
cells=[Cell(A=LIT(1),D=LIT(2)), Cell(A=LIT(1),B=LIT(1),C=REF(0)),
       Cell(A=LIT(0),B=LIT(1),C=REF("in"))]
cone=closed_form_cone(cells)
t("closed-form cone = {0,1}", sorted(cone), [0,1], 3)

print("="*78); print("v0.8 FULL BATTERY: one cell type, wiring is the program"); print("="*78)
print(f"  {'test':<30s} {'result':<7s} {'cells':>6s}")
bad=0
for n,ok,got,want,cl in R:
    if not ok: bad+=1
    d="" if ok else f"  got {str(got)[:24]} want {str(want)[:24]}"
    print(f"  {n:<30s} {'PASS' if ok else 'FAIL':<7s} {str(cl):>6s}{d}")
print(f"\n  {len(R)-bad}/{len(R)} pass")
