"""Every ratio in this project is measured against 'a scalar core at 1 IPC'.
That is a 1985 baseline. Recomputing against what actually ships."""
E={"add32":0.04,"mul32":0.90,"shiftadd":0.055,"regfile":0.10,
   "L1":0.70,"fetch":1.50,"port":0.05}
N=1000; TAPS=8; MACS=TAPS*N

print("="*90); print("DIRECTION CHECK"); print("="*90)
print("""  Every 'x' in this project is vN divided by TGM, for both cycles and
  energy. Above 1.0 means the TGM is better. Below 1.0 means worse, which is
  why the four rows in the F9 loss table read 0.2x to 0.4x.""")

print("\n"+"="*90); print("THE BASELINE PROBLEM"); print("="*90)
cores=[("scalar, 1 IPC (the paper's baseline)", 1, 1, 26),
       ("superscalar, 4 IPC, no SIMD",          4, 1, 26),
       ("AVX2, 8-wide int32, 2 FMA ports",      2, 8,  6),
       ("AVX-512, 16-wide int32, 2 FMA ports",  2,16,  4)]
print(f"  {'baseline':<38s} {'MAC/cyc':>8s} {'cycles':>9s} {'TGM 8 lanes':>13s} {'ratio':>8s}")
tgm_cycles=N+TAPS+1
for name,ipc,width,ins_per in cores:
    mac_per_cyc = ipc*width if width>1 else ipc/3.0
    cyc = MACS/mac_per_cyc
    print(f"  {name:<38s} {mac_per_cyc:>8.1f} {cyc:>9,.0f} {tgm_cycles:>13,} {cyc/tgm_cycles:>7.1f}x")
print("""
  Against a real AVX-512 core, 8 TGM lanes LOSE the FIR by roughly 2x.
  The 25.8x in the paper is 8 lanes against a scalar core, which is not a
  comparison anybody should be impressed by.""")

print("\n"+"="*90); print("THE FAIR COMPARISON IS PER TRANSISTOR"); print("="*90)
LANE=41200
CORE=60_000_000       # one big OoO core, logic only, excluding L2/L3
lanes_equal = CORE//LANE
print(f"  one modern core, logic only        {CORE:>12,} transistors")
print(f"  one TGM lane                       {LANE:>12,}")
print(f"  lanes for the same budget          {lanes_equal:>12,}")
print(f"\n  {'design':<34s} {'MAC/cycle':>11s} {'at equal transistors':>22s}")
print(f"  {'AVX-512 core':<34s} {32:>11.0f} {32:>21.0f}")
print(f"  {'TGM lanes':<34s} {1:>11.0f} {lanes_equal:>21,}")
print(f"  {'ratio':<34s} {'':>11s} {lanes_equal/32:>21.0f}x")
print("""
  So both statements are true and they point opposite ways:
    per CORE      a modern CPU beats 8 TGM lanes on the FIR by 2x
    per TRANSISTOR the TGM wins by roughly 45x

  The honest headline is the second one, and the paper should say which it
  means every time it prints an 'x'.""")

print("\n"+"="*90); print("ENERGY, SAME CORRECTION"); print("="*90)
def vn(width, ins_per_sample):
    # SIMD amortises fetch and register traffic across the vector width
    return {"instr": ins_per_sample*E["fetch"],
            "arith": TAPS*E["mul32"] + (TAPS*2)*E["add32"],
            "data":  (2*TAPS/width)*E["L1"] + ins_per_sample*E["regfile"]}
def tgm(rich):
    return {"instr":0.0,"arith":TAPS*(rich*E["mul32"]+(1-rich)*E["shiftadd"]),
            "data":TAPS*E["port"]}
print(f"  per FIR output sample, pJ")
print(f"  {'design':<34s} {'instr':>8s} {'arith':>8s} {'data':>7s} {'total':>9s} {'vs TGM':>8s}")
t0=sum(tgm(0.0).values())
for name,w,ins in (("scalar, 1 IPC",1,26),("AVX2 8-wide",8,6),("AVX-512 16-wide",16,4)):
    d=vn(w,ins); tot=sum(d.values())
    print(f"  {name:<34s} {d['instr']:>8.1f} {d['arith']:>8.2f} {d['data']:>7.2f} {tot:>8.2f}p {tot/t0:>7.1f}x")
d=tgm(0.0); print(f"  {'TGM + shunt, small taps':<34s} {0.0:>8.1f} {d['arith']:>8.2f} {d['data']:>7.2f} {t0:>8.2f}p {1.0:>7.1f}x")
d=tgm(1.0); t1=sum(d.values())
print(f"  {'TGM all-rich':<34s} {0.0:>8.1f} {d['arith']:>8.2f} {d['data']:>7.2f} {t1:>8.2f}p {t1/t0:>7.1f}x")
print(f"""
  Energy survives the correction much better than cycles do. SIMD amortises
  fetch across the vector width but still pays it; the TGM pays zero. Against
  AVX-512 the energy advantage is {sum(vn(16,4).values())/t0:.1f}x rather than the 72x printed
  against a scalar core, and that {sum(vn(16,4).values())/t0:.1f}x is the number worth defending.""")
