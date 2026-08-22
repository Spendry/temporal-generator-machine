`timescale 1ns/1ps
// tb_group.v -- the composed machine against the E1 world, plus live
// pokes at the window, census and fork while the cell runs. Sampling
// convention: outputs read BEFORE the edge (registered state pre-edge),
// the same convention the CSV batteries use.
module tb_group;
    reg clk=0, rst_n=0;
    always #5 clk = ~clk;

    reg in_valid=0; reg signed [31:0] in_x=0; reg signed [31:0] thresh=100;
    reg wr_valid=0; reg [15:0] wr_addr=0;
    reg rd_valid=0; reg [15:0] rd_addr=0; reg wr_clear=0;
    reg cen_new=0, cen_valid=0, cen_ovf=0; reg signed [31:0] cen_x=0;
    reg fk_start=0, fk_step=0, fk_cond_valid=0, fk_cond=0;
    reg [15:0] fk_due=0; reg [3:0] fk_budget=4'd2;
    wire signed [16:0] slack; wire fork_now, park, ring_full, wake_valid;
    wire [3:0] parked; wire signed [31:0] wake_val;
    reg signed [31:0] s_olo=0, s_mlo0=0, s_nlo=0, s_mlo1=0,
                      s_nhi=0, s_mhi0=0, s_ohi=0, s_mhi1=0;
    wire seam_valid, seam_ok; wire [1:0] seam_broken;
    reg signed [31:0] fk_start_val=0, fk_a0=1, fk_a1=3;

    wire locked, demote, hold, pred_valid, rd_stale, win_bail;
    wire cls_valid, cen_bail, join_valid, mem_gr_valid;
    wire signed [31:0] pred, join_val, acc;
    wire [7:0] crossings;
    wire [7:0] k; wire [1:0] cls; wire [15:0] mem_gr_fin;

    janus_group DUT (
        .clk(clk), .rst_n(rst_n),
        .in_valid(in_valid), .in_x(in_x), .thresh(thresh),
        .acc(acc), .crossings(crossings),
        .wr_valid(wr_valid), .wr_addr(wr_addr),
        .rd_valid(rd_valid), .rd_addr(rd_addr), .wr_clear(wr_clear),
        .cen_new(cen_new), .cen_valid(cen_valid), .cen_x(cen_x), .cen_ovf(cen_ovf),
        .fk_start(fk_start), .fk_start_val(fk_start_val), .fk_step(fk_step),
        .fk_a0(fk_a0), .fk_a1(fk_a1),
        .fk_cond_valid(fk_cond_valid), .fk_cond(fk_cond),
        .fk_due(fk_due), .fk_budget(fk_budget),
        .slack(slack), .fork_now(fork_now), .park(park), .ring_full(ring_full),
        .parked(parked), .wake_valid(wake_valid), .wake_val(wake_val),
        .seam_old_lo(s_olo), .seam_mem_lo0(s_mlo0),
        .seam_new_lo(s_nlo), .seam_mem_lo1(s_mlo1),
        .seam_new_hi(s_nhi), .seam_mem_hi0(s_mhi0),
        .seam_old_hi(s_ohi), .seam_mem_hi1(s_mhi1),
        .seam_valid(seam_valid), .seam_ok(seam_ok), .seam_broken(seam_broken),
        .locked(locked), .demote(demote), .hold(hold),
        .pred(pred), .pred_valid(pred_valid), .k(k),
        .rd_stale(rd_stale), .win_bail(win_bail),
        .cls_valid(cls_valid), .cls(cls), .cen_bail(cen_bail),
        .join_valid(join_valid), .join_val(join_val),
        .mem_gr_valid(mem_gr_valid), .mem_gr_fin(mem_gr_fin)
    );

    integer t, pass, fail, fh;
    integer lock_t, relock_t, demote_t, k_at39, k_after, joins, mem_reqs;
    integer sum_expect;
    reg was_locked; reg stale_seen; integer seen_cls;
    reg signed [31:0] world;

    task chk(input [511:0] name, input ok);
      begin
        if (ok) begin pass=pass+1; $display("  PASS  %0s", name); end
        else    begin fail=fail+1; $display("  FAIL  %0s", name); end
      end
    endtask

    function signed [31:0] stream(input integer i);
      begin
        if (i < 40) stream = 3 + 5*i + 2*((i*(i-1))/2);
        else        stream = 1000 - 7*(i-40) + 3*(((i-40)*(i-41))/2);
      end
    endfunction

    initial begin
      sum_expect=0;
      pass=0; fail=0; lock_t=-1; relock_t=-1; demote_t=-1;
      k_at39=0; k_after=0; joins=0; mem_reqs=0; was_locked=0; stale_seen=0; seen_cls=-1;
      fh = $fopen("/tmp/jgroup.csv","w");
      $fdisplay(fh, "in_valid,in_x,locked,demote,k");
      repeat (3) @(posedge clk);
      rst_n = 1;
      @(posedge clk); #1;   // align, and clear the edge: inputs are
                            // applied after it, never on it (a value
                            // applied at the edge is sampled twice)

      for (t=0; t<80; t=t+1) begin
        world   = stream(t); sum_expect = sum_expect + world;
        in_valid = 1; in_x = world;

        // live pokes riding alongside the stream
        wr_valid = (t==10 || t==11); wr_addr = (t==10) ? 16'd100 : 16'd139;
        rd_valid = (t>=12 && t<=14); rd_addr = 16'd120;
        cen_new   = (t==2);
        cen_valid = (t>2 && t<=18); cen_x = 1000 + 7*(t-3);
        fk_start  = (t==5); fk_start_val = 10;
        fk_step   = (t>5 && t<=11);
        fk_cond_valid = (t==12); fk_cond = 1;

        // combinational signals settle before the edge; registered state
        // is read after it -- the same split the CSV batteries use.
        @(negedge clk); #1;
        $fdisplay(fh, "1,%0d,%0d,%0d,%0d", world, locked, demote, k);
        if (demote && demote_t < 0) demote_t = t-1;
        if (demote) mem_reqs = mem_reqs + 1;
        if (t==13 && rd_stale) stale_seen = 1;
        @(posedge clk); #1;
        if (locked && !was_locked) begin
          // v5 registers the cell's outputs: the machine locks at t, and
          // announces it at t+1.
          if (lock_t < 0) lock_t = t-1; else if (relock_t < 0) relock_t = t-1;
        end
        if (t==39) k_at39 = k;
        if (t==45) k_after = k;
        if (join_valid) joins = joins + 1;
        if (cls_valid) seen_cls = cls;
        was_locked = locked;
      end
      in_valid=0;

      $display("\n=== composed group ===");
      chk("cell locks at t=3 through the group",            lock_t==3);
      chk("one demotion, at the world change t=40",         demote_t==40);
      chk("re-locks at t=43 (three ticks of refit)",        relock_t==43);
      chk("k climbed to the cap while she was right",       k_at39==16);
      chk("k halved itself on her betrayal",                k_after<16 && k_after>=8);
      chk("census classified the affine array",             seen_cls==2);
      chk("fork joined a future that already ran",          joins>=1);
      chk("memory was asked exactly once: at the miss",     mem_reqs==1);
      chk("no spurious window bail",                        win_bail==0);
      chk("the touch's accumulator saw every sample once",  acc==sum_expect);
      chk("the touch's comparator counted the crossing",    crossings==1);
      chk("window flagged the mutated read",               stale_seen==1);
      $fclose(fh);
      // ---- the criticality unit and the ring, on the same machine -----
      // A fork whose consumer is a long way off can wait; one whose deadline
      // is imminent cannot. The difference is a subtraction, and the machine
      // holds both numbers already.
      @(negedge clk);
      fk_start=1; fk_start_val=77; fk_due=16'd900; fk_budget=4'd0; #1;
      chk("a distant deadline parks rather than forks", park===1'b1 && fork_now===1'b0);
      chk("its slack is positive",                      slack > 0);
      @(posedge clk); #1;
      chk("the parked fork is holding in the ring",     parked===4'd1);

      @(negedge clk);
      fk_due=16'd1; #1;
      chk("an imminent deadline forks instead",         fork_now===1'b1 && park===1'b0);
      @(posedge clk); #1;
      fk_start=0;

      @(negedge clk); fk_cond_valid=1; @(posedge clk); #1;
      chk("resolving wakes the parked fork",            wake_valid===1'b1);
      chk("it came back with its generator base",       wake_val===77);
      @(negedge clk); @(posedge clk); #1;               // one wake per resolve
      fk_cond_valid=0;
      chk("the ring drained",                           parked===4'd0);

      // ---- the seam check, on the lane -------------------------------
      // A repair whose seams meet is accepted with four comparisons; one
      // that is misaligned is rejected by the same four.
      @(negedge clk);
      s_olo=1000; s_mlo0=1000; s_nlo=2000; s_mlo1=2000;
      s_nhi=3000; s_mhi0=3000; s_ohi=4000; s_mhi1=4000;
      wr_clear=1; @(posedge clk); #1; wr_clear=0;
      chk("a repair with matching seams is accepted", seam_valid===1'b1 && seam_ok===1'b1);

      @(negedge clk);
      s_mlo1=2001;                      // the low seam no longer meets
      wr_clear=1; @(posedge clk); #1; wr_clear=0;
      chk("a misaligned repair is rejected",          seam_ok===1'b0);
      chk("and the low seam is named",                seam_broken[0]===1'b1);

      $display("\n  %0d/%0d pass", pass, pass+fail);
      if (fail==0) $display("  GROUP PASS"); else $display("  GROUP FAIL");
      $finish;
    end
endmodule
