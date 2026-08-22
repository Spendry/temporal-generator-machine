"""TGM v0.8. Applying the move that produced every prior gain.

Looking back at what actually advanced this project, every step deleted a
distinction rather than adding a mechanism: fetch vs execute, stored vs
generated, whether vs what, opcode vs coefficient. The distinctions left in
v0.7 are coefficient-vs-data, Gen-cell-vs-lane, and correspondent-vs-lane.

A Gen cell is v <- v + d1. That is the fused op with A=1, B=0, D=d1.
So a Gen cell IS a lane. Delete the distinction.

ONE CELL:   STATE_i <- (A*STATE_i + B*C + D) >> E

where A, B, C, D, E are each a literal or a reference to another cell's
STATE. Coefficients are cells. Correspondents are cells. The hierarchy is
the wiring graph. There is nothing else in the machine."""
W=32; M=(1<<W)-1
LIT=lambda v:("lit",v)
REF=lambda i:("ref",i)
SELF=("self",0)

class Cell:
    __slots__=("v","A","B","C","D","E","name")
    def __init__(s,v=0,A=LIT(1),B=LIT(0),C=LIT(0),D=LIT(0),E=LIT(0),name=""):
        s.v=v&M; s.A=A; s.B=B; s.C=C; s.D=D; s.E=E; s.name=name

class Machine:
    def __init__(s,cells,stream=None):
        s.c=cells; s.stream=stream or []; s.t=0
    def _p(s,i,port):
        k,x=port
        if k=="lit": return x
        if k=="self": return s.c[i].v
        if k=="ref": return s.stream[s.t] if x=="in" else s.c[x].v
        return 0
    def step(s):
        nv=[]
        for i,c in enumerate(s.c):
            A=s._p(i,c.A); B=s._p(i,c.B); C=s._p(i,c.C)
            D=s._p(i,c.D); E=s._p(i,c.E)
            nv.append((((A*c.v + B*C + D)&M) >> (E&31))&M)
        for i,c in enumerate(s.c): c.v=nv[i]
        s.t+=1
    def run(s,n):
        for _ in range(n): s.step()

def closed_form_cone(cells):
    """Closed-form-ness is now a reachability property in the wiring graph.
    A cell is generated iff its transitive input cone touches no stream and
    no cycle through a data-dependent source."""
    gen=set(range(len(cells)))
    changed=True
    while changed:
        changed=False
        for i,c in enumerate(cells):
            if i not in gen: continue
            for port in (c.A,c.B,c.C,c.D,c.E):
                k,x=port
                if k=="ref" and (x=="in" or x not in gen):
                    gen.discard(i); changed=True; break
    return gen
