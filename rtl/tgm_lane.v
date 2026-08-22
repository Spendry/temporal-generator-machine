// TGM lane, synthesizable. One operation, forever:
//     STATE <- (A*STATE + B*C + D) >> E
// Every coefficient is a conditional port: two sources, one condition bit.
// RICH=1 instantiates a full multiplier. RICH=0 gives the cheap lane:
// a two-term signed-digit shift-add, per F20/F21.

`default_nettype none

module tgm_lane #(
    parameter integer W     = 16,   // datapath width
    parameter integer NCTX  = 2,    // contexts, also pipeline depth (F17)
    parameter integer NSRC  = 8,    // port source fan-in
    parameter integer RICH  = 1     // 1 = full multiplier, 0 = shift-add
)(
    input  wire                     clk,
    input  wire                     rst_n,

    // ---- port source bus: everything this lane may read
    input  wire [NSRC*W-1:0]        src_bus,     // packed neighbour/group values
    input  wire [W-1:0]             delay_in,    // delay-chain input. A PORT, not a
                                                 // hardwired neighbour. See F14.

    // ---- configuration (written by level 3 or a group generator)
    input  wire                     cfg_we,
    input  wire [2:0]               cfg_cond,    // condition select
    input  wire [W-1:0]             cfg_thresh,
    input  wire [2*3*5-1:0]         cfg_ports,   // 5 ports x 2 sources x 3-bit sel
    input  wire [W-1:0]             cfg_gen_v,   // generator seed
    input  wire [W-1:0]             cfg_gen_d1,
    input  wire [W-1:0]             cfg_gen_d2,
    input  wire [W-1:0]             cfg_state,
    input  wire                     cfg_delay_en,

    // ---- outputs
    output wire [W-1:0]             state_out,   // visible to neighbours
    output wire [W-1:0]             delay_out,   // SB, the delay-line tap
    output wire                     cond_out,    // this lane's condition bit
    output wire [W-1:0]             gen_out,     // generator value, readable as a port source
    output wire [W-1:0]             tick_out     // cycle counter, so an index CAN be time (4.6.1)
);

    // ---------------------------------------------------------------- state
    reg [W-1:0] ctx   [0:NCTX-1];
    reg [W-1:0] gen_v, gen_d1, gen_d2;
    reg [W-1:0] thresh;
    reg [2:0]   cond_sel;
    reg [29:0]  ports;           // 5 ports x 2 srcs x 3 bits
    reg [W-1:0] sa, sb;          // 2-deep delay pair (F14: input is a port)
    reg         delay_en;
    // $clog2(1) is 0, which would declare a negative-width register.
    localparam integer CIW = (NCTX > 1) ? $clog2(NCTX) : 1;
    reg [CIW-1:0] ci;            // context index, generated

    // epoch anchor for the F13 scrub. Written once, never updated.
    reg [W-1:0] anchor_v, anchor_d1, anchor_d2;
    reg [31:0]  epoch_t;

    wire [W-1:0] cur = ctx[ci];

    // ------------------------------------------------------- condition unit
    // Combinational against live state. F2: latching this overshoots by one.
    reg cond;
    always @* begin
        case (cond_sel)
            3'd0: cond = 1'b0;                                  // always
            3'd1: cond = (cur == {W{1'b0}});                    // zero
            3'd2: cond = cur[0];                                // parity
            3'd3: cond = cur[W-1];                              // negative
            3'd4: cond = ($signed(cur) <  $signed(thresh));     // less-than
            3'd5: cond = ($signed(cur) >= $signed(thresh));     // greater-equal
            default: cond = 1'b0;
        endcase
    end
    assign cond_out = cond;

    // ------------------------------------------------------------ port read
    // src_bus is passed EXPLICITLY. A function that reads an enclosing-scope
    // signal has undefined sensitivity in a continuous assignment: the assign
    // re-evaluates only when its declared arguments change, so a moving source
    // silently freezes. Simulation and synthesis can disagree about this.
    function [W-1:0] pick;
        input [NSRC*W-1:0] bus;
        input [2:0]        sel;
        integer k;
        begin
            pick = {W{1'b0}};
            for (k = 0; k < NSRC; k = k + 1)
                if (sel == k[2:0]) pick = bus[k*W +: W];
        end
    endfunction

    // Each port is two sources selected by cond. F21: this is the guard
    // generalized from gating WHETHER to selecting WHICH.
    wire [2:0] selA = cond ? ports[ 2: 0] : ports[ 5: 3];
    wire [2:0] selB = cond ? ports[ 8: 6] : ports[11: 9];
    wire [2:0] selC = cond ? ports[14:12] : ports[17:15];
    wire [2:0] selD = cond ? ports[20:18] : ports[23:21];
    wire [2:0] selE = cond ? ports[26:24] : ports[29:27];

    wire [W-1:0] pA = pick(src_bus, selA);
    wire [W-1:0] pB = pick(src_bus, selB);
    wire [W-1:0] pC = pick(src_bus, selC);
    wire [W-1:0] pD = pick(src_bus, selD);
    wire [W-1:0] pE = pick(src_bus, selE);

    // ----------------------------------------------------------- fused unit
    wire [2*W-1:0] termA, termB;

    generate
        if (RICH) begin : g_rich
            assign termA = pA * cur;
            assign termB = pB * pC;
        end else begin : g_cheap
            // Cheap lane: A restricted to {0,1,-1}, B to a two-term signed
            // digit form encoded as {sign, shift1, shift2}. Two shifts and
            // one adder replace the multiplier. F20 measured that every
            // generator, accumulator, condition and constant lane needs
            // nothing more than this.
            wire [1:0] amode = pA[1:0];
            assign termA = (amode == 2'b01) ?  {{W{1'b0}}, cur} :
                           (amode == 2'b11) ? -{{W{1'b0}}, cur} :
                                               {2*W{1'b0}};
            wire [3:0] s1 = pB[3:0];
            wire [3:0] s2 = pB[7:4];
            wire       sg = pB[8];
            wire [2*W-1:0] t1 = {{W{1'b0}}, pC} << s1;
            wire [2*W-1:0] t2 = {{W{1'b0}}, pC} << s2;
            assign termB = sg ? (t1 - t2) : (t1 + t2);
        end
    endgenerate

    wire [2*W-1:0] sum   = termA + termB + {{W{1'b0}}, pD};
    wire [W-1:0]   shifted = sum[W-1:0] >> pE[4:0];

    // ------------------------------------------------------------ generator
    // v(t) = v + d1*t + d2*t(t-1)/2. F4: the second difference must apply
    // every cycle. A guard here silently flattens the machine to degree 1.
    wire [W-1:0] gen_v_next  = gen_v  + gen_d1;
    wire [W-1:0] gen_d1_next = gen_d1 + gen_d2;

    // --------------------------------------------------------------- update
    integer i;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < NCTX; i = i + 1) ctx[i] <= {W{1'b0}};
            gen_v <= 0; gen_d1 <= 0; gen_d2 <= 0;
            sa <= 0; sb <= 0; ci <= 0; epoch_t <= 0;
            thresh <= 0; cond_sel <= 0; ports <= 0; delay_en <= 0;
            anchor_v <= 0; anchor_d1 <= 0; anchor_d2 <= 0;
        end else if (cfg_we) begin
            ctx[0]   <= cfg_state;
            gen_v    <= cfg_gen_v;
            gen_d1   <= cfg_gen_d1;
            gen_d2   <= cfg_gen_d2;
            anchor_v <= cfg_gen_v;      // immutable from here (F13)
            anchor_d1<= cfg_gen_d1;
            anchor_d2<= cfg_gen_d2;
            epoch_t  <= 0;
            thresh   <= cfg_thresh;
            cond_sel <= cfg_cond;
            ports    <= cfg_ports;
            delay_en <= cfg_delay_en;
            ci       <= 0;
        end else begin
            ctx[ci] <= shifted;
            gen_v   <= gen_v_next;
            gen_d1  <= gen_d1_next;
            epoch_t <= epoch_t + 1;
            ci      <= (ci == NCTX-1) ? 0 : ci + 1;   // F17: rotate contexts
            if (delay_en) begin
                sa <= delay_in;      // F14: never a hardwired neighbour.
                                     // A lane whose delay came from a fixed
                                     // neighbour cannot be replaced by a spare.
                sb <= sa;
            end
        end
    end

    assign state_out = cur;
    assign delay_out = sb;
    assign gen_out   = gen_v;
    assign tick_out  = epoch_t[W-1:0];

endmodule

`default_nettype wire
