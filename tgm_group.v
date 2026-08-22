// TGM-0r group. N lanes, canonical source slots, configuration shift-in.
// This is the interconnect layer. tgm_lane.v is the compute layer.
//
// SOURCE SLOT MAP (identical in tgm7.py, so cocotb can compare directly):
//   0  west neighbour STATE     (lane 0 takes group_west_in)
//   1  own K constant
//   2  own STATE
//   3  constant zero             <- needed by A and E in almost every config
//   4  own delay tap SB
//   5  own generator value
//   6  cycle counter            <- index CAN be time (paper 4.6.1)
//   7  referenced lane STATE    <- per-lane ref_sel, this is the gather port
//
// The east neighbour is reachable through slot 7, so a dedicated east slot
// would waste an encoding. The delay chain has its OWN reference register,
// separate from slot 7, because a spare must be splicable into both the
// partial-sum chain and the delay chain independently (F14).
//
// Slot 7 is what makes defect remap work (F14) and what makes a random
// access unit a wiring pattern rather than new hardware.

`default_nettype none

module tgm_group #(
    parameter integer W     = 16,
    parameter integer NLANE = 12,
    parameter integer NCTX  = 2,
    parameter integer RICHMASK = 12'b0000_1000_0000  // which lanes get a multiplier
)(
    input  wire                    clk,
    input  wire                    rst_n,

    input  wire [W-1:0]            group_west_in,   // stream input
    input  wire [W-1:0]            group_east_in,

    // configuration, one lane at a time
    input  wire                    cfg_we,
    input  wire [$clog2(NLANE)-1:0] cfg_lane,
    input  wire [2:0]              cfg_cond,
    input  wire [W-1:0]            cfg_thresh,
    input  wire [29:0]             cfg_ports,
    input  wire [W-1:0]            cfg_k,
    input  wire [W-1:0]            cfg_gen_v,
    input  wire [W-1:0]            cfg_gen_d1,
    input  wire [W-1:0]            cfg_gen_d2,
    input  wire [W-1:0]            cfg_state,
    input  wire                    cfg_delay_en,
    input  wire [$clog2(NLANE)-1:0] cfg_ref_sel,   // drives slot 7
    input  wire [$clog2(NLANE)-1:0] cfg_dref_sel,  // drives the delay chain

    output wire [NLANE*W-1:0]      states,          // every lane, for readout
    output wire [NLANE-1:0]        conds,
    output wire                    group_reduce     // 1 while any lane nonzero
);

    wire [W-1:0] st   [0:NLANE-1];
    wire [W-1:0] dly  [0:NLANE-1];
    wire [W-1:0] gen  [0:NLANE-1];
    wire [W-1:0] tick [0:NLANE-1];
    wire         cnd  [0:NLANE-1];

    reg  [W-1:0] k_reg   [0:NLANE-1];
    reg  [$clog2(NLANE)-1:0] ref_reg  [0:NLANE-1];
    reg  [$clog2(NLANE)-1:0] dref_reg [0:NLANE-1];

    integer c;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (c = 0; c < NLANE; c = c + 1) begin
                k_reg[c]   <= {W{1'b0}};
                ref_reg[c]  <= {$clog2(NLANE){1'b0}};
                dref_reg[c] <= {$clog2(NLANE){1'b0}};
            end
        end else if (cfg_we) begin
            k_reg[cfg_lane]   <= cfg_k;
            ref_reg[cfg_lane]  <= cfg_ref_sel;
            dref_reg[cfg_lane] <= cfg_dref_sel;
        end
    end

    genvar i;
    generate
        for (i = 0; i < NLANE; i = i + 1) begin : g_lane

            // generate-if, not a ternary: a ternary still elaborates the
            // out-of-range index and yields x.
            wire [W-1:0] s_west;
            if (i == 0) assign s_west = group_west_in;
            else        assign s_west = st[i-1];

            wire [W-1:0] s_ref = st[ref_reg[i]];
            // The delay chain is fed from a REFERENCED lane's tap, so a spare
            // can be spliced into it. This is the whole of F14.
            wire [W-1:0] s_dly;
            if (i == 0) assign s_dly = group_west_in;
            else        assign s_dly = dly[dref_reg[i]];

            // Slot order must match the map above and tgm7.py.
            wire [8*W-1:0] bus = { s_ref, tick[i], gen[i], dly[i],
                                   {W{1'b0}}, st[i], k_reg[i], s_west };

            tgm_lane #(.W(W), .NCTX(NCTX), .NSRC(8),
                       .RICH(RICHMASK[i])) u_lane (
                .clk(clk), .rst_n(rst_n),
                .src_bus(bus), .delay_in(s_dly),
                .cfg_we(cfg_we && (cfg_lane == i)),
                .cfg_cond(cfg_cond), .cfg_thresh(cfg_thresh),
                .cfg_ports(cfg_ports), .cfg_gen_v(cfg_gen_v),
                .cfg_gen_d1(cfg_gen_d1), .cfg_gen_d2(cfg_gen_d2),
                .cfg_state(cfg_state), .cfg_delay_en(cfg_delay_en),
                .state_out(st[i]), .delay_out(dly[i]),
                .cond_out(cnd[i]), .gen_out(gen[i]), .tick_out(tick[i]));

            assign states[i*W +: W] = st[i];
            assign conds[i]         = cnd[i];
        end
    endgenerate

    // GROUP_REDUCE: loop exit computed in the fabric, one wire (paper F6/F16)
    wire [NLANE-1:0] nz;
    generate
        for (i = 0; i < NLANE; i = i + 1) begin : g_nz
            assign nz[i] = |st[i];
        end
    endgenerate
    assign group_reduce = |nz;

endmodule

`default_nettype wire
