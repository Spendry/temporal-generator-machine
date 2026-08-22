`timescale 1ns/1ps
module tb;
  localparam W=16, NSRC=8;
  reg clk=0, rst_n=0; always #5 clk=~clk;
  integer errs=0, i;

  reg  [NSRC*W-1:0] src1, src2;
  reg  cfg_we=0, cfg_we2=0, cfg_delay_en=0;
  reg  [2:0] cfg_cond=0;
  reg  [W-1:0] cfg_thresh=0, cfg_gv=0, cfg_gd1=0, cfg_gd2=0, cfg_state=0;
  reg  [29:0] cfg_ports=0;
  wire [W-1:0] st1, dl1, st2, dl2, g1, g2, k1, k2; wire c1, c2;

  tgm_lane #(.W(W),.NCTX(1),.NSRC(NSRC),.RICH(1)) d1 (
    .clk(clk),.rst_n(rst_n),.src_bus(src1), .delay_in(16'd0),.cfg_we(cfg_we),.cfg_cond(cfg_cond),
    .cfg_thresh(cfg_thresh),.cfg_ports(cfg_ports),.cfg_gen_v(cfg_gv),
    .cfg_gen_d1(cfg_gd1),.cfg_gen_d2(cfg_gd2),.cfg_state(cfg_state),
    .cfg_delay_en(cfg_delay_en),.state_out(st1),.delay_out(dl1),.cond_out(c1),.gen_out(g1),.tick_out(k1));

  tgm_lane #(.W(W),.NCTX(2),.NSRC(NSRC),.RICH(1)) d2 (
    .clk(clk),.rst_n(rst_n),.src_bus(src2), .delay_in(16'd0),.cfg_we(cfg_we2),.cfg_cond(cfg_cond),
    .cfg_thresh(cfg_thresh),.cfg_ports(cfg_ports),.cfg_gen_v(cfg_gv),
    .cfg_gen_d1(cfg_gd1),.cfg_gen_d2(cfg_gd2),.cfg_state(cfg_state),
    .cfg_delay_en(cfg_delay_en),.state_out(st2),.delay_out(dl2),.cond_out(c2),.gen_out(g2),.tick_out(k2));

  // slot map: 0=zero 1=lit1 2=self 3=zero 4=GEN 5=zero 6=lit3 7=lit7
  always @(*) begin
    src1 = { 16'd7, 16'd3, 16'd0, g1,  k1,  st1, 16'd1, 16'd0 };
    src2 = { 16'd7, 16'd3, 16'd0, g2,  k2,  st2, 16'd1, 16'd0 };
  end

  function [29:0] P; input [2:0] a,b,c,d,e;
    begin P = {e,e,d,d,c,c,b,b,a,a}; end endfunction

  task cfg; input [29:0] pk; input [2:0] cd; input [W-1:0] th,gv,gd1,gd2,s0;
  begin
    @(negedge clk); cfg_ports=pk; cfg_cond=cd; cfg_thresh=th;
    cfg_gv=gv; cfg_gd1=gd1; cfg_gd2=gd2; cfg_state=s0; cfg_we=1; cfg_we2=1;
    @(negedge clk); cfg_we=0; cfg_we2=0;
  end endtask

  task chk; input [255:0] nm; input [W-1:0] got, want; begin
    if (got!==want) begin errs=errs+1;
      $display("  %-30s FAIL  got %0d want %0d", nm, got, want); end
    else $display("  %-30s PASS  %0d", nm, got); end
  endtask

  initial begin
    #12 rst_n=1;

    // multiply by duration: A=lit1, B=zero, C=zero, D=lit7, E=zero
    cfg(P(3'd1,3'd0,3'd0,3'd7,3'd0), 3'd0, 0, 0,0,0, 0);
    for(i=0;i<6;i=i+1) @(negedge clk);
    chk("T1 multiply 7x6", st1, 16'd42);

    // squares: D = generator, v=1 d1=2  -> 1,4,9,16,25,36,49
    cfg(P(3'd1,3'd0,3'd0,3'd4,3'd0), 3'd0, 0, 16'd1,16'd2,16'd0, 0);
    for(i=0;i<7;i=i+1) @(negedge clk);
    chk("T2 squares, 7th term", st1, 16'd49);

    // cubes: v=1 d1=6 d2=6 -> 1,8,27,64,125.  F4 lives in this line.
    cfg(P(3'd1,3'd0,3'd0,3'd4,3'd0), 3'd0, 0, 16'd1,16'd6,16'd6, 0);
    for(i=0;i<5;i=i+1) @(negedge clk);
    chk("T3 cubes, 5th term", st1, 16'd125);

    // self-halt: cond = less-than 50. D = 7 while below, 0 once at or above.
    cfg({3'd0,3'd0, 3'd0,3'd7, 3'd0,3'd0, 3'd0,3'd0, 3'd1,3'd1}, 3'd4,
        16'd50, 0,0,0, 0);
    for(i=0;i<14;i=i+1) @(negedge clk);
    chk("T4 self-halt at 50", st1, 16'd56);

    // context rotation (F17): NCTX=2 advances each context every 2 cycles
    cfg(P(3'd1,3'd0,3'd0,3'd7,3'd0), 3'd0, 0, 0,0,0, 0);
    for(i=0;i<6;i=i+1) @(negedge clk);
    chk("T5 NCTX=2 after 6 cyc", st2, 16'd21);
    for(i=0;i<6;i=i+1) @(negedge clk);
    chk("T6 NCTX=2 after 12 cyc", st2, 16'd42);

    // T7 index-as-time: STATE = 3*tick + 5, read at whatever tick we are on
    cfg({3'd0,3'd0, 3'd0,3'd0, 3'd3,3'd3, 3'd6,3'd6, 3'd0,3'd0}, 3'd0, 0, 0,0,0, 16'd0);
    for(i=0;i<1;i=i+1) @(negedge clk);
    chk("T7 index=time, 3*t at t=0", st1, 16'd0);
    for(i=0;i<4;i=i+1) @(negedge clk);
    chk("T7b index=time, 3*t at t=4", st1, 16'd12);

    $display("\n  %0d error(s)", errs);
    if (errs==0) $display("  RTL matches the Python reference.");
    $finish;
  end
endmodule
