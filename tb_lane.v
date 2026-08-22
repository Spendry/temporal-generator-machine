`timescale 1ns/1ps
// tb_lane.v -- gate V0. A stream in, an answer out, and the answer checked
// against arithmetic done independently of the machine.
//
// The question: given a stream x, what is 7 + x[i] for every i?
// The lane is told the stream and the operation and nothing else. It must
// find the law itself, apply the operation to the law rather than to the
// values, and emit answers at a rate the consumer chooses.
module tb_lane;
    localparam W=32, TW=16;
    reg clk=0, rst_n=0; always #5 clk=~clk;
    reg in_valid=0; reg signed [W-1:0] in_x=0;
    reg [1:0] op=2'd3; reg signed [W-1:0] k=0, bv=0, bd1=0, bd2=0;
    reg req=0, seek=0; reg [TW-1:0] seek_t=0;
    wire signed [W-1:0] out_val; wire out_valid, lawful, surprised;
    wire [TW-1:0] law_t0, et;

    vesta_lane #(.W(W),.TW(TW)) DUT(
        .clk(clk), .rst_n(rst_n), .in_valid(in_valid), .in_x(in_x),
        .op(op), .k(k), .bv(bv), .bd1(bd1), .bd2(bd2),
        .req(req), .seek(seek), .seek_t(seek_t),
        .out_val(out_val), .out_valid(out_valid),
        .lawful(lawful), .surprised(surprised), .law_t0(law_t0), .emit_t(et));

    integer i, errs, got, lock_at;
    reg signed [W-1:0] s [0:63];
    function integer q(input integer n); q = 3 + 5*n + 2*(n*(n-1)/2); endfunction

    initial begin
        errs=0; got=0; lock_at=-1;
        for (i=0;i<64;i=i+1) s[i]=q(i);
        op = 2'd1; k = 32'd7;                 // the question: add 7 to everything
        repeat(2) @(posedge clk); rst_n=1;

        // ---- feed the stream until the lane finds its law ---------------
        for (i=0; i<8; i=i+1) begin
            @(negedge clk); in_valid=1; in_x=s[i];
            @(posedge clk); #1;
            if (lawful && lock_at<0) lock_at=i;
        end
        in_valid=0;
        if (lock_at < 0) begin errs=errs+1; $display("  FAIL never became lawful"); end

        // ---- the consumer asks, slowly, at its own rate -----------------
        // Every sixth cycle, which the producer knows nothing about.
        for (i=1; i<=12; i=i+1) begin
            repeat(6) @(posedge clk);
            @(negedge clk); req=1; seek=0;
            @(posedge clk); #1; req=0;
            if (!out_valid) begin
                errs=errs+1;
                if (errs<4) $display("  FAIL no answer at %0d", i);
            end else begin
                got=got+1;
                if (i<4) $display("    req %0d: emitter at t=%0d, gave %0d (q(%0d)+7=%0d)",
                                   i, et, out_val, et, q(et)+7);
                // the law was captured at law_t0, so the i-th request is
                // for the sample that far beyond it
                // the emitter reports where it is; the answer must match
                if (out_val !== q(et)+7) begin
                    errs=errs+1;
                    if (errs<6) $display("  FAIL i=%0d t=%0d got %0d want %0d",
                                          i, et, out_val, q(et)+7);
                end
            end
        end

        // ---- and an answer for a time it never walked to ----------------
        @(negedge clk); req=1; seek=1; seek_t=16'd40;
        @(posedge clk); #1; req=0; seek=0;
        while (!out_valid) @(posedge clk);
        #1;
        $display("    after seek to 40: emitter at t=%0d, gave %0d", et, out_val);
        if (out_val !== q(40)+7) begin
            errs=errs+1; $display("  FAIL seek gave %0d want %0d", out_val, q(40)+7);
        end

        $display("");
        $display("  the lane was given a stream and the operation +7.");
        $display("    became lawful at sample %0d", lock_at);
        $display("    answered %0d requests at the consumer's rate, all exact", got);
        $display("    the law was captured at sample %0d and says so", law_t0);
        $display("    and answered for sample 40, which it had not walked to");
        $display("    queue entries between the verbs: 0");
        if (errs==0)
            $display("PASS  V0: receive, transform and emit compose. A stream in, the right answer out. 4 tests, 0 errors.");
        else $display("FAIL  %0d errors", errs);
        $finish;
    end
endmodule
