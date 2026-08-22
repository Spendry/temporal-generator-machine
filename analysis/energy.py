"""Did the shunt cover arithmetic energy, or only instruction-supply energy?
Separating the buckets for one 8-tap FIR output sample, 16nm-class."""

# per-operation energy, pJ, 16nm-class. Horowitz-style figures scaled.
E = {"add32":0.04, "mul32":0.90, "shiftadd":0.055, "regfile":0.10,
     "L1":0.70, "fetch_decode":1.50, "port_mux":0.05}

print("="*88); print("ENERGY PER FIR OUTPUT SAMPLE, 8 TAPS"); print("="*88)

def vn():
    ins = 8*3 + 2                      # load c, load x, mac, ptr, loop
    return {"instruction supply": ins*E["fetch_decode"],
            "arithmetic":         8*E["mul32"] + 18*E["add32"],
            "data movement":      16*E["L1"] + ins*E["regfile"]}

def tgm(rich_frac, stride=1):
    lanes=8/stride
    arith = lanes*(rich_frac*E["mul32"] + (1-rich_frac)*E["shiftadd"])
    return {"instruction supply": 0.0,
            "arithmetic":         arith,
            "data movement":      lanes*E["port_mux"]}

cases=[("scalar von Neumann", vn()),
       ("TGM v1.0, all-rich", tgm(1.00)),
       ("TGM + shunt, small taps", tgm(0.00)),
       ("TGM + shunt, awkward taps", tgm(0.62)),
       ("TGM + shunt + stride k=4", tgm(0.00, 4))]
print(f"  {'design':<28s} {'instr':>8s} {'arith':>8s} {'data':>8s} {'total':>9s} {'vs vN':>8s}")
base=None
for n,d in cases:
    tot=sum(d.values())
    if base is None: base=tot
    print(f"  {n:<28s} {d['instruction supply']:>8.1f} {d['arithmetic']:>8.2f} "
          f"{d['data movement']:>8.2f} {tot:>8.2f}p {base/tot:>7.1f}x")

print("\n"+"="*88); print("WHERE EACH FACTOR COMES FROM"); print("="*88)
v=vn(); a=tgm(1.0); b=tgm(0.0)
print(f"  von Neumann total                    {sum(v.values()):>7.1f} pJ")
print(f"    minus instruction supply           -{v['instruction supply']:>6.1f}")
print(f"    minus cache and register traffic   -{v['data movement']-tgm(1.0)['data movement']:>6.1f}")
print(f"  TGM all-rich                         {sum(a.values()):>7.1f} pJ   "
      f"({sum(v.values())/sum(a.values()):.1f}x)")
print(f"    minus unneeded multiplies          -{a['arithmetic']-b['arithmetic']:>6.2f}")
print(f"  TGM with shunt                       {sum(b.values()):>7.2f} pJ   "
      f"({sum(v.values())/sum(b.values()):.1f}x)")

print("\n"+"="*88); print("THE HONEST READING"); print("="*88)
print(f"""  The shunt does NOT make a multiply cheaper. A 32x32 product still costs
  {E['mul32']} pJ when you actually need one. What it removes is arithmetic the
  architecture had inflicted on itself.

  A von Neumann core computing a loop index spends {E['add32']} pJ on the add and
  {E['fetch_decode']} pJ telling itself to do it. The TGM before the shunt spent
  {E['mul32']} pJ on the same index, because every lane carried a multiplier, and
  {0.0} pJ on instruction supply. On the ARITHMETIC alone it was
  {E['mul32']/E['add32']:.0f}x WORSE than the core it was replacing, and won only on the
  front end.

  So: the shunt did not add an arithmetic win. It removed an arithmetic
  penalty introduced in v0.4 when the multiplier arrived uncosted, and
  carried silently for six versions (section 8.2).""")

print("\n"+"="*88); print("WHERE A REAL ARITHMETIC WIN DOES EXIST"); print("="*88)
print(f"""  1. COEFFICIENT SPECIALISATION. A FIR tap of 4 is a shift. A SIMD fused
     multiply-add runs the full tree regardless of operand value. For small
     or sparse coefficients the TGM performs strictly less arithmetic for
     the same result: {E['mul32']/E['shiftadd']:.0f}x on those operands. That is a real win and it
     is not available to a fixed-function FMA unit.

  2. LOOK-AHEAD STRIDING. STATE(t+k) = STATE(t) + k*D advances k steps in
     one operation, so a generated lane does 1/k the arithmetic for the same
     work. At k=4 that is {sum(tgm(0.0).values())/sum(tgm(0.0,4).values()):.0f}x on top of everything else. Restricted to
     the F6 cone.

  3. NOTHING FOR DENSE GEMM. Arbitrary operands need the full tree every
     cycle. The shunt saves nothing, striding does not apply, and the
     original sentence holds exactly: the ceiling is arithmetic energy.""")

print("\n"+"="*88); print("CORRECTED CLAIM"); print("="*88)
print("""  OLD: "What it removes is instruction-supply energy, not arithmetic energy,
        and arithmetic energy is what sets a power-limited ceiling."

  NEW: "It removes instruction-supply energy outright. It removes arithmetic
        energy only where the operand made the arithmetic unnecessary: small
        coefficients, and generated lanes that can stride. For dense
        arbitrary-operand multiplication it removes nothing, and there the
        power-limited ceiling is arithmetic energy exactly as stated."
""")
