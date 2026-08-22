"""
Temporal Generator Machine, cycle-accurate reference simulator.
Implements the v0.2 spec literally. No optimization, no shortcuts.
All lanes commit on a single edge with read-old / write-new semantics.
"""

MASK8 = 0xFF
MASK6 = 0x3F

# Instruction word layout: [5:3] opcode | [2:1] src | [0] w
OPCODES = {
    0b000: "HOLD",
    0b001: "PASS",
    0b010: "ADD",
    0b011: "NAND",
    0b100: "LOADK",
    0b101: "SUB",
    0b110: "SHL",
    0b111: "ZERO",
}
SRCS = {0b00: "W", 0b01: "K", 0b10: "S", 0b11: "E"}


def unpack(word):
    return (word >> 3) & 0b111, (word >> 1) & 0b11, word & 0b1


def pack(op, src, w):
    return ((op & 0b111) << 3) | ((src & 0b11) << 1) | (w & 0b1)


def seg_add(word, delta):
    """Segmented adder. Carry chain broken at bit 1 and bit 3.
    Each field wraps inside itself."""
    op, src, w = unpack(word)
    dop, dsrc, dw = unpack(delta)
    return pack((op + dop) & 0b111, (src + dsrc) & 0b11, (w + dw) & 0b1)


class Lane:
    def __init__(self, state=0, k=0, instr=0, d1=0, mask=1):
        self.STATE = state & MASK8
        self.K = k & MASK8
        self.INSTR = instr & MASK6
        self.D1 = d1 & MASK6
        self.MASK = mask

    def decode(self):
        op, src, w = unpack(self.INSTR)
        return OPCODES[op], SRCS[src], w


class Group:
    def __init__(self, lanes, ii=2, d2=0, phase=0,
                 west_in=0, east_in=0):
        self.lanes = lanes
        self.II = ii
        self.D2 = d2 & MASK6
        self.PHASE = phase
        self.counter = 0
        self.west_in = west_in      # source for lane 0's west port
        self.east_in = east_in      # source for last lane's east port
        self.cycle = 0

    def _read_src(self, i, src_code):
        """Neighbor reads take PRE-EDGE values. This is what makes the
        chain a spatial difference cascade rather than a serial chain."""
        if src_code == 0b00:                       # west
            return self.west_in if i == 0 else self.lanes[i - 1].STATE
        if src_code == 0b01:                       # K
            return self.lanes[i].K
        if src_code == 0b10:                       # own state
            return self.lanes[i].STATE
        if src_code == 0b11:                       # east
            last = len(self.lanes) - 1
            return self.east_in if i == last else self.lanes[i + 1].STATE

    def _alu(self, op, a, b):
        if op == 0b000:  return a                  # HOLD
        if op == 0b001:  return b                  # PASS
        if op == 0b010:  return (a + b) & MASK8    # ADD
        if op == 0b011:  return (~(a & b)) & MASK8 # NAND
        if op == 0b100:  return b                  # LOADK (src must be K)
        if op == 0b101:  return (a - b) & MASK8    # SUB
        if op == 0b110:  return (a << 1) & MASK8   # SHL
        if op == 0b111:  return 0                  # ZERO

    def step(self):
        """One clock edge. Compute everything from pre-edge state,
        then commit all of it at once."""
        new_state, new_instr, new_d1 = [], [], []

        level2_fires = (self.counter == self.II - 1)

        for i, ln in enumerate(self.lanes):
            op, src, w = unpack(ln.INSTR)
            b = self._read_src(i, src)
            result = self._alu(op, ln.STATE, b)
            new_state.append(result if w else ln.STATE)
            new_instr.append(seg_add(ln.INSTR, ln.D1))
            if level2_fires and ln.MASK:
                new_d1.append(seg_add(ln.D1, self.D2))
            else:
                new_d1.append(ln.D1)

        for i, ln in enumerate(self.lanes):
            ln.STATE = new_state[i]
            ln.INSTR = new_instr[i]
            ln.D1 = new_d1[i]

        self.counter = (self.counter + 1) % self.II
        self.cycle += 1

    def snapshot(self):
        return [(ln.STATE, ln.decode()) for ln in self.lanes]

    def state_bits(self):
        """Total live state, per spec section 5.3."""
        per_lane = 8 + 8 + 6 + 6
        group = 6 + len(self.lanes) + 3 + 3
        return per_lane * len(self.lanes) + group


def run(name, group, cycles, note=""):
    print(f"\n{'=' * 68}\n{name}\n{'=' * 68}")
    if note:
        print(note + "\n")
    hdr = "cyc |" + "".join(
        f"  L{i}: state  instr        |" for i in range(len(group.lanes)))
    print(hdr)
    print("-" * len(hdr))
    for c in range(cycles):
        row = f"{group.cycle:3d} |"
        for ln in group.lanes:
            op, src, w = ln.decode()
            row += f"  {ln.STATE:5d}  {op:<5s} {src} w{w}   |"
        print(row)
        group.step()
    row = f"{group.cycle:3d} |"
    for ln in group.lanes:
        op, src, w = ln.decode()
        row += f"  {ln.STATE:5d}  {op:<5s} {src} w{w}   |"
    print(row)
    return group


# ---------------------------------------------------------------- A: multiply
def demo_a(a=7, b=6):
    lane = Lane(state=0, k=a, instr=pack(0b010, 0b01, 1), d1=0)
    g = Group([lane], ii=2, d2=0)
    run(f"DEMONSTRATOR A -- multiply {a} x {b} by duration",
        g, b,
        f"One lane. opcode=ADD, src=K, w=1, D1=0, K={a}.\n"
        f"No multiply opcode exists. Host stops it after {b} cycles.")
    got = lane.STATE
    print(f"\nresult {got}   expected {a*b}   {'PASS' if got == a*b else 'FAIL'}")
    return got == a * b


# ------------------------------------------------------------------ B: squares
def demo_b(n=12):
    # L0 is the first-difference generator, seeded at 1, stepping by 2.
    # L1 is the accumulator, reading L0 through its WEST port.
    # Data flows west to east, so the producer must sit at the lower index.
    l0 = Lane(state=1, k=2, instr=pack(0b010, 0b01, 1), d1=0)  # ADD from K
    l1 = Lane(state=0, k=0, instr=pack(0b010, 0b00, 1), d1=0)  # ADD from west
    g = Group([l0, l1], ii=2, d2=0)
    run(f"DEMONSTRATOR B -- squares, first {n} terms",
        g, n,
        "Two lanes. L0 walks the odd numbers, the first differences of t^2.\n"
        "L1 accumulates L0's PRE-EDGE value through its west port.\n"
        "The difference cascade lives in SPACE here, not in the D1/D2 chain.")
    return [l1.STATE]


def demo_b_check(n=15):
    l0 = Lane(state=1, k=2, instr=pack(0b010, 0b01, 1), d1=0)
    l1 = Lane(state=0, k=0, instr=pack(0b010, 0b00, 1), d1=0)
    g = Group([l0, l1], ii=2, d2=0)
    seq = []
    for _ in range(n):
        g.step()
        seq.append(l1.STATE)
    expect = [(t + 1) ** 2 for t in range(n)]
    ok = seq == [e & MASK8 for e in expect]
    print(f"\ngot      {seq}")
    print(f"expected {[e & MASK8 for e in expect]}")
    print(f"{'PASS' if ok else 'FAIL'}  (8-bit wrap begins at t=16, 256 -> 0)")
    return ok


# --------------------------------------------------------------- C: w toggling
def demo_c(cycles=8):
    # D1 with w-field = 1 toggles the write-enable every cycle.
    # Period 2 from a 1-bit field, no counter.
    lane = Lane(state=0, k=5, instr=pack(0b010, 0b01, 1), d1=pack(0, 0, 1))
    g = Group([lane], ii=2, d2=0)
    run("DEMONSTRATOR C -- gating via the w field, period 2",
        g, cycles,
        "One lane. opcode=ADD, src=K, K=5. D1 sets only the w field to 1.\n"
        "w toggles every cycle, so the lane accumulates on alternate cycles.\n"
        "Period 2 from a 1-bit field. No counter, no state machine.")
    expect = 5 * (cycles // 2)
    print(f"\nresult {lane.STATE}   expected {expect}   "
          f"{'PASS' if lane.STATE == expect else 'FAIL'}")
    return lane.STATE == expect


# ------------------------------------------- C2: opcode-field period-2 pairing
def demo_c2(cycles=8):
    print(f"\n{'=' * 68}\nOPCODE FIELD, PERIOD-2 PAIRS UNDER THE v0.2 ENCODING\n{'=' * 68}")
    print("D1 opcode field = 4 gives period 2. The pair is fixed at {x, x+4}.")
    print("Available pairs under the v0.2 opcode order:\n")
    for x in range(4):
        print(f"  {{{OPCODES[x]:<5s}, {OPCODES[x+4]:<5s}}}")
    print("\nADD pairs with SHL. ADD cannot pair with HOLD.")
    print("Gating accumulation on and off is therefore NOT available in the")
    print("opcode field under this encoding. It has to come from the w bit.")


# ------------------------------------------------------- D: level 2 in action
def demo_d(cycles=12):
    # D2 drives the w field of D1. Every II cycles, D1's w increments,
    # which flips the lane between "toggle every cycle" and "hold w".
    lane = Lane(state=0, k=3, instr=pack(0b010, 0b01, 1), d1=pack(0, 0, 0))
    g = Group([lane], ii=4, d2=pack(0, 0, 1))
    run("DEMONSTRATOR D -- level 2 rewriting level 1",
        g, cycles,
        "One lane, II=4. D2 increments D1's w field every 4 cycles.\n"
        "D1.w flips between 0 and 1, so the lane alternates between\n"
        "'accumulate every cycle' and 'accumulate every other cycle'.\n"
        "The lane's RATE is a function of t. Nothing was fetched.")


# --------------------------------------------------------- E: NAND round trip
def demo_e():
    print(f"\n{'=' * 68}\nDEMONSTRATOR E -- functional completeness spot check\n{'=' * 68}")
    # NOT x  =  x NAND x  (src = own state)
    lane = Lane(state=0b10110001, k=0, instr=pack(0b011, 0b10, 1), d1=0)
    g = Group([lane], ii=2, d2=0)
    before = lane.STATE
    g.step()
    after = lane.STATE
    ok = after == (~before) & MASK8
    print(f"NOT via NAND(x,x):  {before:08b} -> {after:08b}  "
          f"{'PASS' if ok else 'FAIL'}")

    # SUB path: two's complement subtract using the SUB opcode
    lane2 = Lane(state=20, k=7, instr=pack(0b101, 0b01, 1), d1=0)
    g2 = Group([lane2], ii=2, d2=0)
    g2.step()
    ok2 = lane2.STATE == 13
    print(f"SUB 20 - 7:         {lane2.STATE}  {'PASS' if ok2 else 'FAIL'}")
    return ok and ok2


if __name__ == "__main__":
    results = {}
    results["A multiply"] = demo_a(7, 6)
    demo_b(12)
    results["B squares"] = demo_b_check(15)
    results["C w-gating"] = demo_c(8)
    demo_c2()
    demo_d(12)
    results["E completeness"] = demo_e()

    print(f"\n{'=' * 68}\nSUMMARY\n{'=' * 68}")
    for k, v in results.items():
        print(f"  {k:<18s} {'PASS' if v else 'FAIL'}")
    g = Group([Lane() for _ in range(4)], ii=2)
    print(f"\nLive state, 4-lane group: {g.state_bits()} bits")
