// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ps/1ps
module startup_tb;
    bit sys, ref24, clkout, healthy, restart, busy, hub_permit, dir, nxt;
    bit run_ref=1, run_ret=1;
    integer half_ret=8333;
    always #4000 sys = !sys;
    always #20833 if(run_ref) ref24 = !ref24;
    always #(half_ret) if(run_ret) clkout = !clkout;
    wire phy_reset, hub_reset, protect_stp, idle_oe, ready, fault;
    g2_usb_startup dut(.counts(),.windows(),.trip(),.pad_clk(clkout),.deskew_ok(1'b1),.*);
    task safe;
        if ({phy_reset,hub_reset,protect_stp,idle_oe,ready} !== 5'b11100)
            $fatal(1,"unsafe at %t",$time);
    endtask
    task boot;
        @(negedge sys); restart=1; hub_permit=0; busy=0;
        repeat(4) @(negedge sys);
        safe(); restart=0;
    endtask
    always @(negedge sys) begin
        if ($time>50000 && (fault || !healthy || phy_reset)) safe();
        if ($time>50000 && !ready && {protect_stp,idle_oe} !== 2'b10)
            $fatal(1,"unprotected startup");
        if (idle_oe && (dir || protect_stp)) $fatal(1,"ownership");
    end
    initial #100000000000 $fatal(1,"simulation deadline");
    initial begin
        #20000; healthy=1; dir=1; boot();
        hub_permit=1; // stale from a prior session
        repeat(199999) @(posedge sys);
        safe();
        @(negedge phy_reset);
        repeat(2) begin
            @(posedge clkout); #1;
            if (!protect_stp || idle_oe || ready) $fatal(1,"guard");
        end
        repeat(4) @(negedge clkout);
        if (!protect_stp || idle_oe || ready) $fatal(1,"DIR high");
        dir=0; nxt=1;
        repeat(2) @(negedge clkout);
        if (ready || idle_oe || !protect_stp) $fatal(1,"nonidle");
        nxt=0; @(posedge clkout); #1;
        if ({ready,protect_stp,idle_oe} !== 3'b101) $fatal(1,"first idle");
        repeat(6) @(negedge sys);
        if(!hub_reset) $fatal(1,"hub early");
        hub_permit=0; @(negedge sys);
        hub_permit=1; @(negedge sys);
        if(hub_reset) $fatal(1,"hub held");
        hub_permit=0; #1; if(!hub_reset) $fatal(1,"permit loss");
        @(posedge clkout); #2000; dir=1; #1;
        if ({ready,protect_stp,idle_oe} !== 3'b100) $fatal(1,"DIR veto");
        @(posedge clkout); #2000; dir=0; #1;
        if ({ready,protect_stp,idle_oe} !== 3'b100) $fatal(1,"turnaround");
        @(posedge clkout); #1;
        if ({ready,protect_stp,idle_oe} !== 3'b101) $fatal(1,"return idle");
        dir=0; @(posedge clkout); #2000; healthy=0; #1; safe();
        $display("PASS reset interval, guard, DIR/NXT idle, hub permit, asynchronous lock loss");
        healthy=1; boot(); @(negedge phy_reset);
        repeat(2) begin
            @(posedge clkout); #1;
            if ({ready,protect_stp,idle_oe} !== 3'b010) $fatal(1,"warm guard");
        end
        @(posedge clkout); #1;
        if ({ready,protect_stp,idle_oe} !== 3'b101) $fatal(1,"initial low");
        if (!idle_oe || protect_stp) $fatal(1,"warm idle");
        busy=1; run_ret=0;
        repeat(38) @(negedge sys);
        safe(); if(!fault) $fatal(1,"stopped CLKOUT");
        run_ret=1; repeat(100) @(posedge sys); safe();
        boot(); wait(ready); run_ref=0;
        repeat(38) @(negedge sys);
        safe(); if(!fault) $fatal(1,"stopped reference");
        $display("PASS stale clock shutdown, sticky fault, explicit warm restart");
        run_ref=1; boot(); wait(ready); half_ret=10000;
        repeat(25001) @(negedge sys); safe(); if(!fault) $fatal(1,"bad rate");
        half_ret=8333; boot(); wait(ready); @(negedge sys); busy=1;
        repeat(124999) @(negedge sys); if(fault) $fatal(1,"early expiry");
        @(negedge sys); safe(); if(!fault) $fatal(1,"busy expiry");
        $display("PASS 50 MHz rejection and 125000-cycle pending timeout");
        run_ret=0; boot();
        repeat(2500003) @(negedge sys); safe(); if(!fault) $fatal(1,"startup expiry");
        $display("PASS absent CLKOUT startup timeout");
        run_ret=1; dir=1; boot(); wait(!phy_reset); wait(fault); #1; safe();
        $display("PASS stuck DIR startup timeout");
        dir=0; nxt=1; boot(); wait(!phy_reset);
        repeat(2500003) @(negedge sys);
        safe(); if(!fault) $fatal(1,"stuck NXT expiry");
        nxt=0; boot(); wait(ready); #1;
        if (!idle_oe || protect_stp || fault) $fatal(1,"restart after NXT");
        $display("PASS stuck NXT timeout and protected restart");
        $finish;
    end
endmodule
