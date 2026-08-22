"""
Temporal Generator Machine, v0.4 reference simulator.
Adds the state plane, a 16-bit datapath, a 4-bit opcode field, and MAC.
Transistor budget is not a constraint at this stage.
Commit semantics: read pre-edge, write post-edge, everything on one edge.
"""

W = 16
MASKD = (1 << W) - 1
MASK8 = 0xFF

# Instruction word: [7:4] opcode | [3:1] src | [0] w
# Opcode ordering is load-bearing. Pairs sitting 8 apart alternate at period 2.
OPS = {
    0b0000: "HOLD",  0b1000: "ADD",
    0b0001: "PASS",  0b1001: "MUL",
    0b0010: "NAND",  0b1010: "XOR",
    0b0011: "SUB",   0b1011: "MAC",
    0b0100: "SHL",   0b1100: "MAX",
    0b0101: "SHR",   0b1101: "MIN",
    0b0110: "LOADK", 0b1110: "CMPGT",
    0b0111: "ZERO",  0b1111: "ONE",
}
SRCS = {0: "W", 1: "K", 2: "S", 3: "E", 4: "SP", 5: "WS", 6: "Z", 7: "GR"}
SMODES = {0: "FREEZE", 1: "INTEG", 2: "COUNT", 3: "TRACK",
          4: "SHIFT2", 5: "GUARD_LT", 6: "GUARD_GE", 7: "DECAY"}
# GUARD_LT / GUARD_GE are combinational compares against THRESH, not registers.
# Latching them costs one cycle of guard latency, which overshoots by one write.
COMB_GUARDS = (5, 6)


def unpack(w_):
    return (w_ >> 4) & 0xF, (w_ >> 1) & 0x7, w_ & 0x1


def pack(op, src, w_):
    return ((op & 0xF) << 4) | ((src & 0x7) << 1) | (w_ & 0x1)


def seg_add(word, delta):
    """Carry chain broken at bit 1 and bit 4. Each field wraps in itself."""
    o, s, w_ = unpack(word)
    do, ds, dw = unpack(delta)
    return pack((o + do) & 0xF, (s + ds) & 0x7, (w_ + dw) & 0x1)


def signed(v):
    return v - (1 << W) if v & (1 << (W - 1)) else v


class Lane:
    def __init__(self, state=0, k=0, instr=0, d1=0, mask=1,
                 smode=0, sa=0, sb=0, s=0):
        self.STATE = state & MASKD
        self.K = k & MASKD
        self.INSTR = instr & MASK8
        self.D1 = d1 & MASK8
        self.MASK = mask
        # state plane
        self.SMODE = smode
        self.S = s & MASKD       # exposed state-plane value
        self.SA = sa & MASKD     # first stage of the 2-deep delay line
        self.SB = sb & MASKD     # second stage, also the exposed value in SHIFT2

    def decode(self):
        o, s, w_ = unpack(self.INSTR)
        return OPS[o], SRCS[s], w_

    def sp_value(self, thresh=0):
        """What the compute lane sees when it reads src=SP.
        GUARD modes evaluate combinationally against the live STATE."""
        if self.SMODE == 4: return self.SB
        if self.SMODE == 5: return 1 if signed(self.STATE) < signed(thresh) else 0
        if self.SMODE == 6: return 1 if signed(self.STATE) >= signed(thresh) else 0
        return self.S


class Group:
    def __init__(self, lanes, ii=2, d2=0, thresh=0, west_in=0, east_in=0,
                 stream=None):
        self.lanes = lanes
        self.II = ii
        self.D2 = d2 & MASK8
        self.THRESH = thresh & MASKD
        self.counter = 0
        self.west_in = west_in
        self.east_in = east_in
        self.stream = stream or []   # samples fed into lane 0's state plane
        self.cycle = 0
        self.gr_log = []

    # ---------------------------------------------------------------- reads
    def group_reduce(self):
        """1 if any lane holds a nonzero STATE. Loop exit in one wire."""
        return 1 if any(l.STATE != 0 for l in self.lanes) else 0

    def _src(self, i, code, gr):
        L = self.lanes
        last = len(L) - 1
        if code == 0: return self.west_in if i == 0 else L[i - 1].STATE
        if code == 1: return L[i].K
        if code == 2: return L[i].STATE
        if code == 3: return self.east_in if i == last else L[i + 1].STATE
        if code == 4: return L[i].sp_value(self.THRESH)
        if code == 5: return (self.west_in if i == 0 else L[i-1].sp_value(self.THRESH))
        if code == 6: return 0
        if code == 7: return gr

    def _alu(self, op, a, b):
        if op == 0b0000: return a
        if op == 0b0001: return b
        if op == 0b0010: return (~(a & b)) & MASKD
        if op == 0b0011: return (a - b) & MASKD
        if op == 0b0100: return (a << 1) & MASKD
        if op == 0b0101: return a >> 1
        if op == 0b0110: return b
        if op == 0b0111: return 0
        if op == 0b1000: return (a + b) & MASKD
        if op == 0b1001: return (a * b) & MASKD
        if op == 0b1010: return a ^ b
        if op == 0b1011: return None          # MAC handled with K and SP
        if op == 0b1100: return max(a, b)
        if op == 0b1101: return min(a, b)
        if op == 0b1110: return 1 if a > b else 0
        if op == 0b1111: return 1

    # ---------------------------------------------------------------- step
    def step(self):
        gr = self.group_reduce()
        self.gr_log.append(gr)
        fires = (self.counter == self.II - 1)

        ns, ni, nd, nS, nSA, nSB = [], [], [], [], [], []

        for i, L in enumerate(self.lanes):
            op, src, w_ = unpack(L.INSTR)
            b = self._src(i, src, gr)

            if op == 0b1011:                      # MAC: src + K * SP
                res = (b + L.K * L.sp_value(self.THRESH)) & MASKD
            else:
                res = self._alu(op, L.STATE, b)

            # ---- state plane feedback: gates the write only
            sp_ok = 1 if L.sp_value(self.THRESH) != 0 else 0
            w_eff = w_ and (sp_ok if L.SMODE in COMB_GUARDS else 1)
            ns.append(res if w_eff else L.STATE)

            ni.append(seg_add(L.INSTR, L.D1))
            nd.append(seg_add(L.D1, self.D2) if (fires and L.MASK) else L.D1)

            # ---- state plane update
            m = L.SMODE
            west_sp = (self.stream[self.cycle] if self.cycle < len(self.stream)
                       else 0) if i == 0 else self.lanes[i - 1].SB
            if m == 0:   nS.append(L.S)
            elif m == 1: nS.append((L.S + L.STATE) & MASKD)
            elif m == 2: nS.append((L.S + (1 if L.STATE else 0)) & MASKD)
            elif m == 3: nS.append((L.S + gr) & MASKD)
            elif m == 4: nS.append(L.S)
            elif m in COMB_GUARDS: nS.append(L.S)   # combinational, nothing to latch
            elif m == 7: nS.append(L.S >> 1)

            if m == 4:
                nSA.append(west_sp)
                nSB.append(L.SA)
            else:
                nSA.append(L.SA)
                nSB.append(L.SB)

        for i, L in enumerate(self.lanes):
            L.STATE, L.INSTR, L.D1 = ns[i], ni[i], nd[i]
            L.S, L.SA, L.SB = nS[i], nSA[i], nSB[i]

        self.counter = (self.counter + 1) % self.II
        self.cycle += 1


def trace(name, g, n, note="", show_sp=False):
    print(f"\n{'=' * 74}\n{name}\n{'=' * 74}")
    if note: print(note + "\n")
    hdr = "cyc | GR |" + "".join(
        f" L{i}:state {'sp':>6s} instr      |" if show_sp
        else f" L{i}:state instr         |" for i in range(len(g.lanes)))
    print(hdr); print("-" * len(hdr))
    for _ in range(n + 1):
        row = f"{g.cycle:3d} | {g.group_reduce():2d} |"
        for L in g.lanes:
            o, s, w_ = L.decode()
            if show_sp:
                row += f" {signed(L.STATE):7d} {signed(L.sp_value(g.THRESH)):6d} {o:<5s}{s:<2s}w{w_} |"
            else:
                row += f" {signed(L.STATE):7d} {o:<5s} {s:<2s} w{w_}  |"
        print(row)
        if _ < n: g.step()


# ============================================================ regressions
def reg_multiply(a=7, b=6):
    L = Lane(state=0, k=a, instr=pack(0b1000, 1, 1))
    g = Group([L], ii=2)
    for _ in range(b): g.step()
    return L.STATE == a * b, L.STATE


def reg_squares(n=40):
    l0 = Lane(state=1, k=2, instr=pack(0b1000, 1, 1))
    l1 = Lane(state=0, instr=pack(0b1000, 0, 1))
    g = Group([l0, l1], ii=2)
    seq = []
    for _ in range(n):
        g.step(); seq.append(l1.STATE)
    exp = [(t + 1) ** 2 for t in range(n)]
    return seq == exp, seq[-1]


def reg_wgate(n=8):
    L = Lane(state=0, k=5, instr=pack(0b1000, 1, 1), d1=pack(0, 0, 1))
    g = Group([L], ii=2)
    for _ in range(n): g.step()
    return L.STATE == 5 * (n // 2), L.STATE


def reg_hold_add_pair():
    """v0.4 reorders opcodes so HOLD and ADD sit 8 apart, period 2."""
    L = Lane(state=0, k=5, instr=pack(0b1000, 1, 1), d1=pack(0b1000, 0, 0))
    g = Group([L], ii=2)
    ops = []
    for _ in range(6):
        ops.append(L.decode()[0]); g.step()
    return ops == ["ADD", "HOLD"] * 3, ops


def reg_complete():
    L = Lane(state=0b1011000110110001, instr=pack(0b0010, 2, 1))
    g = Group([L], ii=2); before = L.STATE; g.step()
    ok1 = L.STATE == (~before) & MASKD
    L2 = Lane(state=20, k=7, instr=pack(0b0011, 1, 1))
    Group([L2], ii=2).step()
    return ok1 and L2.STATE == 13, L2.STATE


# ======================================================== new: state plane
def demo_f():
    """GUARD: the lane stops itself when it crosses THRESH.
    No host, no branch, no group window. Data-dependent predication."""
    L = Lane(state=0, k=7, instr=pack(0b1000, 1, 1), smode=5)
    g = Group([L], ii=2, thresh=50)
    trace("DEMO F -- self-halting accumulator via GUARD", g, 12,
          "One lane, ADD K=7 every cycle. S-lane in GUARD mode holds 1\n"
          "while STATE < THRESH=50 and drops to 0 once it crosses.\n"
          "w_effective = INSTR.w AND (S != 0), so the lane freezes itself.",
          show_sp=True)
    return L.STATE


def demo_g(starts=(3, 5, 8)):
    """GROUP_REDUCE as loop exit. Lanes count down at different rates.
    The host reads one bit instead of polling three registers."""
    lanes = [Lane(state=s, k=1, instr=pack(0b0011, 1, 1), smode=6)
             for s in starts]
    g = Group(lanes, ii=2, thresh=1)
    trace(f"DEMO G -- convergence detect, starts {starts}", g, 10,
          "Three lanes SUB 1 each cycle. GUARD stops each at zero.\n"
          "GR reads 1 while any lane is nonzero and falls to 0 when all\n"
          "have converged. Loop exit computed in the fabric.")
    first_zero = next((i for i, v in enumerate(g.gr_log) if v == 0), None)
    print(f"\nGR log: {g.gr_log}")
    print(f"GR falls at cycle {first_zero}, max start is {max(starts)}   "
          f"{'PASS' if first_zero == max(starts) else 'FAIL'}")
    return first_zero == max(starts)


def demo_h(coeffs=(1, 2, 3, 4), x=(5, 1, 0, 2, 7, 3, 0, 4, 6, 1, 0, 0, 0, 0, 0, 0, 0, 0)):
    """Systolic FIR. Samples march through the state plane as a 2-deep
    delay line. Partial sums march through the compute plane via MAC.
    Coefficients sit in K. No host intervention in the steady state."""
    n = len(coeffs)
    lanes = [Lane(state=0, k=coeffs[i],
                  instr=pack(0b1011, 0 if i else 6, 1),   # MAC, src W (lane0: Z)
                  smode=4) for i in range(n)]
    g = Group(lanes, ii=2, stream=list(x))
    outs = []
    for _ in range(len(x)):
        g.step()
        outs.append(lanes[-1].STATE)
    # Standard unit-delay FIR. The 2-deep delay line and the 1-lane-per-cycle
    # partial-sum march compose into a unit delay between adjacent taps.
    ref = []
    for t in range(len(x)):
        acc = 0
        for k in range(n):
            idx = t - k
            if 0 <= idx < len(x): acc += coeffs[k] * x[idx]
        ref.append(acc)
    lag = n + 1   # fill: 2 cycles of delay line + (n-1) lanes of partial sum
    got = outs[lag:]
    want = ref[:len(got)]
    ok = got == want
    print(f"\n{'=' * 74}\nDEMO H -- {n}-tap systolic FIR\n{'=' * 74}")
    print(f"coefficients {coeffs}")
    print(f"input        {list(x)}")
    print(f"machine   {got}")
    print(f"reference {want}")
    print(f"{'PASS' if ok else 'FAIL'}  (pipeline lag {lag} cycles, "
          f"valid output every cycle after fill)")
    return ok


if __name__ == "__main__":
    print("=" * 74); print("REGRESSIONS"); print("=" * 74)
    for name, fn in [("multiply", reg_multiply), ("squares to 40", reg_squares),
                     ("w-gating", reg_wgate),
                     ("HOLD/ADD period-2 pair", reg_hold_add_pair),
                     ("completeness", reg_complete)]:
        ok, val = fn()
        print(f"  {name:<24s} {'PASS' if ok else 'FAIL':<5s} {val}")

    demo_f()
    demo_g()
    demo_h()
    demo_h(coeffs=(3, 1, 4, 1, 5, 9, 2, 6),
           x=(2, 0, 7, 1, 0, 3, 8, 0, 4, 1, 6, 0, 2, 9, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))


def instruction_accounting(taps=8, samples=1000):
    """The claim worth measuring: instructions issued in the steady state."""
    print(f"\n{'=' * 74}\nINSTRUCTION ACCOUNTING -- {taps}-tap FIR, "
          f"{samples} samples\n{'=' * 74}")
    # Scalar von Neumann core, unrolled inner loop, no loop overhead counted.
    vn_per_sample = taps * 3 + 2     # load c, load x, mac, plus ptr and store
    vn = vn_per_sample * samples
    # TGM: configuration writes at setup, nothing during the steady state.
    tgm_setup = taps * 4             # K, INSTR, D1, SMODE per lane
    tgm_steady = 0
    print(f"  von Neumann, fetched+decoded : {vn:,}")
    print(f"  TGM, host writes at setup     : {tgm_setup}")
    print(f"  TGM, host writes in steady    : {tgm_steady}")
    print(f"  ratio                         : {vn / max(tgm_setup, 1):,.0f}x")
    print("\n  The TGM number does not grow with sample count. Every cycle of")
    print("  control comes from an adder that was already going to run.")


if __name__ == "__main__":
    instruction_accounting()
