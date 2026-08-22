`timescale 1ns/1ps
// TGM-0r acceptance: 4-tap FIR, then the SAME FIR after killing a lane.
module tb_group;
  localparam W=16, NL=12;
  reg clk=0, rst_n=0; always #5 clk=~clk;
  integer errs=0, i, j;

  reg [W-1:0] west=0, east=0;
  reg cfg_we=0, cfg_delay_en=0;
  reg [3:0] cfg_lane=0, cfg_ref=0, cfg_dref=0;
  reg [2:0] cfg_cond=0;
  reg [W-1:0] cfg_thresh=0, cfg_k=0, cfg_gv=0, cfg_gd1=0, cfg_gd2=0, cfg_state=0;
  reg [29:0] cfg_ports=0;
  wire [NL*W-1:0] states; wire [NL-1:0] conds; wire gr;

  tgm_group #(.W(W),.NLANE(NL),.NCTX(1),.RICHMASK(12'hFFF)) dut (
    .clk(clk),.rst_n(rst_n),.group_west_in(west),.group_east_in(east),
    .cfg_we(cfg_we),.cfg_lane(cfg_lane),.cfg_cond(cfg_cond),
    .cfg_thresh(cfg_thresh),.cfg_ports(cfg_ports),.cfg_k(cfg_k),
    .cfg_gen_v(cfg_gv),.cfg_gen_d1(cfg_gd1),.cfg_gen_d2(cfg_gd2),
    .cfg_state(cfg_state),.cfg_delay_en(cfg_delay_en),.cfg_ref_sel(cfg_ref),.cfg_dref_sel(cfg_dref),
    .states(states),.conds(conds),.group_reduce(gr));

  function [29:0] P; input [2:0] a,b,c,d,e;
    begin P = {e,e,d,d,c,c,b,b,a,a}; end endfunction

  // slots: 0=west 1=K 2=self 3=east 4=delay 5=gen 6=tick 7=ref
  task wr; input [3:0] ln; input [29:0] pk; input [W-1:0] kk;
          input dly; input [3:0] rf; input [3:0] drf;
  begin
    @(negedge clk); cfg_lane=ln; cfg_ports=pk; cfg_k=kk; cfg_delay_en=dly;
    cfg_ref=rf; cfg_dref=drf; cfg_cond=0; cfg_thresh=0; cfg_gv=0; cfg_gd1=0; cfg_gd2=0;
    cfg_state=0; cfg_we=1; @(negedge clk); cfg_we=0;
  end endtask

  // 4-tap FIR: lane i does STATE = K_i*delay_i + (west or ref)
  // A=zero(no self), B=K(slot1), C=delay(slot4), D=west(slot0) or ref(slot7)
  task fir_normal;
  begin
    //     lane  A     B     C     D     E      K    dly ref dref
    wr(0, P(3'd3,3'd1,3'd4,3'd3,3'd3), 16'd3, 1'b1, 4'd0, 4'd0);
    wr(1, P(3'd3,3'd1,3'd4,3'd0,3'd3), 16'd1, 1'b1, 4'd0, 4'd0);
    wr(2, P(3'd3,3'd1,3'd4,3'd0,3'd3), 16'd4, 1'b1, 4'd0, 4'd1);
    wr(3, P(3'd3,3'd1,3'd4,3'd0,3'd3), 16'd1, 1'b1, 4'd0, 4'd2);
  end endtask

  // defect: lane 2 dead. Lane 8 becomes the spare, taking lane 1's partial
  // sum by ref. Lane 3 takes the spare by ref. Coefficients copied verbatim.
  task fir_remap;
  begin
    wr(2, P(3'd3,3'd3,3'd3,3'd3,3'd3), 16'd0, 1'b0, 4'd0, 4'd0); // silenced
    wr(8, P(3'd3,3'd1,3'd4,3'd7,3'd3), 16'd4, 1'b1, 4'd1, 4'd1); // spare
    wr(3, P(3'd3,3'd1,3'd4,3'd7,3'd3), 16'd1, 1'b1, 4'd8, 4'd8); // reads spare
  end endtask

  reg [W-1:0] xs [0:13];
  reg [W-1:0] out1 [0:13];
  initial begin
    xs[0]=2; xs[1]=0; xs[2]=7; xs[3]=1; xs[4]=0; xs[5]=3; xs[6]=8;
    xs[7]=0; xs[8]=4; xs[9]=1; xs[10]=0; xs[11]=0; xs[12]=0; xs[13]=0;
  end

  initial begin
    #12 rst_n=1;
    fir_normal;
    for (i=0;i<14;i=i+1) begin
      west = xs[i]; @(negedge clk);
      out1[i] = states[3*W +: W];
    end
    $display("  FIR normal  :");
    for (i=0;i<14;i=i+1) $write(" %0d", out1[i]); $display("");

    // reset and rerun with the remap
    rst_n=0; @(negedge clk); @(negedge clk); rst_n=1; @(negedge clk);
    fir_normal; fir_remap;
    $display("  FIR remapped:");
    for (i=0;i<14;i=i+1) begin
      west = xs[i]; @(negedge clk);
      if (states[3*W +: W] !== out1[i]) errs=errs+1;
      $write(" %0d", states[3*W +: W]);
    end
    $display("");
    // check against the mathematical reference, not just self-consistency
    begin : refchk
      integer n,k,acc,rerr; rerr=0;
      for (n=0;n<9;n=n+1) begin
        acc=0;
        for (k=0;k<4;k=k+1)
          if (n-k >= 0) acc = acc + ((k==0)?3:(k==1)?1:(k==2)?4:1) * xs[n-k];
        if (out1[n+5] !== acc[W-1:0]) begin
          rerr=rerr+1;
          $display("  y[%0d] got %0d want %0d", n, out1[n+5], acc); end
      end
      if (rerr==0) $display("  FIR exact against y[n]=3x[n]+x[n-1]+4x[n-2]+x[n-3], lag 5");
      else errs=errs+rerr;
    end
    if (errs==0) $display("\n  PASS  FIR exact, and identical with lane 2 dead.");
    else $display("\n  FAIL  %0d mismatches", errs);
    $display("  group_reduce = %0b", gr);
    $finish;
  end
endmodule
