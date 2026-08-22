"""How far is the TGM from a general-purpose sequential processor?"""
CAP=[
 # capability,                      status, what exists, what is missing
 ("Turing completeness","YES","MAC+shift is functionally complete; conditional ports and level 3 close the loop","nothing"),
 ("Arbitrary arithmetic","YES","fused (A*S+B*C+D)>>E covers integer arithmetic","float, division"),
 ("Data-dependent branching","PARTIAL","conditional ports select coefficients per cycle from a condition bit","only 2 outcomes per lane per cycle; no N-way dispatch"),
 ("Loops with computed exit","YES","guards plus GROUP_REDUCE; measured on Collatz","nothing"),
 ("Sequential control flow","PARTIAL","time IS the sequence; graph depth is program order","no jump to an arbitrary point; schedule is affine in t"),
 ("Register file","YES","constant-function lanes, F15","costs ~7x SRAM per bit"),
 ("Addressed memory (load/store)","NO","nothing","the whole mechanism"),
 ("Pointers and indirection","NO","nothing","src is a static 3-bit selector"),
 ("Arrays with computed index","NO","nothing","same as above"),
 ("Call stack, subroutines","NO","nothing","no return address, no stack pointer"),
 ("Recursion","NO","nothing","follows from no stack"),
 ("Function pointers, dispatch","NO","nothing","follows from no indirection"),
 ("Interrupts, preemption","NO","nothing","schedule is time-driven; preemption breaks closed form"),
 ("Context switch","PARTIAL","4 contexts per lane rotate","fixed count, no save/restore to memory"),
 ("Virtual memory, protection","NO","nothing","no address space to protect"),
 ("Dynamic code loading","PARTIAL","configuration writes from level 3","costs a config write; F16 bounds the rate"),
 ("Self-modifying behaviour","YES","level 3 and group generators rewrite coefficients","nothing"),
 ("Unpredictable branches","POOR","measured 0.2-0.4x vs scalar before local decisions","the correspondent fix is modeled, not measured, for these"),
]
w=max(len(c[0]) for c in CAP)
print("="*100); print("CAPABILITY SCORECARD"); print("="*100)
for n,st,have,miss in CAP:
    print(f"  {n:<{w}s} {st:<8s} {miss}")
score={"YES":1.0,"PARTIAL":0.5,"POOR":0.25,"NO":0.0}
tot=sum(score[c[1]] for c in CAP)
print(f"\n  {tot:.1f} / {len(CAP)}  =  {100*tot/len(CAP):.0f}%")

print("\n"+"="*100); print("THE SINGLE GAP"); print("="*100)
print("""  Eight of the nine NO or POOR entries reduce to one missing primitive:
  INDIRECTION. An address computed at run time and used to reach a value.

    pointers          need it
    arrays[i]         need it
    call stack        needs it (return address is a pointer)
    recursion         needs a stack
    function pointers need it
    dispatch tables   need it
    virtual memory    needs an address space
    branchy code      is mostly chasing indirect targets

  A CPU's flexibility is not its instruction set. It is `load r1, [r2]`.""")

print("\n"+"="*100); print("INSTRUCTION MIX COVERAGE, TYPICAL COMPILED CODE"); print("="*100)
mix=[("integer arithmetic and logic",0.35,"YES"),
     ("load / store",0.30,"NO"),
     ("branch / jump",0.18,"PARTIAL"),
     ("call / return",0.05,"NO"),
     ("compare / test",0.08,"YES"),
     ("move / copy",0.04,"YES")]
cov=0
print(f"  {'class':<32s} {'share':>7s} {'TGM':>9s}")
for k,v,st in mix:
    cov+=v*score[st]; print(f"  {k:<32s} {v:>6.0%} {st:>9s}")
print(f"\n  weighted coverage of a general instruction stream: {cov:.0%}")

print("\n"+"="*100); print("WHAT IT WOULD TAKE"); print("="*100)
print("""  LOCAL indirection is reachable and half-designed. F9 established that the
  correspondent can drive the `src` field. If a lane's source select comes
  from a computed value rather than a static configuration, the lane performs
  a gather over its group. With 8 lanes that is an 8-entry indirect read;
  with a 64-lane group crossbar it is a 64-entry indirectly addressed
  register file. Cost: the port mux grows and the closed-form cone shrinks,
  since a lane doing this leaves the generated set (F6).

  GLOBAL indirection is not reachable without reintroducing what the
  architecture exists to remove. An arbitrary pointer needs an address space,
  an address space needs a memory array, and a memory array needs a port that
  serialises. That is the von Neumann bottleneck by construction, and F16
  already showed it reappearing one level up when only CONFIGURATION was
  centralised.

  So the honest ceiling: this can become a very capable DSP or CGRA with a
  bounded gather. It cannot become a CPU without becoming a CPU.""")
