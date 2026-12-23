// SPDX-License-Identifier: GPL-3.0-or-later
    // Abstract qualification latch. Each endpoint understands only its own
    // private key. Portable check 1 requires that qualification and cookie A5.
    integer accepted;
    task automatic packet_first;
        begin
            submit(1,8);
            issue(1,8,0);
            repeat(8) begin
                @(negedge usb_clk);
                if ({pc,service_op,service_length,serial,service_valid,result_valid,
                     quiescent,fault} !== {11'd1,6'd1,10'd8,11'd0,4'b0})
                    $fatal(1,"interrupted packet");
            end
            reply(0,0,5,0);
        end
    endtask

    task automatic take_escape(input [12:0] payload, input integer id);
        begin
            wait(service_valid || fault || result_valid);
            $display("serial %0d offer +%0d",id,cycles-started-1);
            if (cycles-started-1 != (id==1 ? 22 : 41))
                $fatal(1,"escape latency");
            repeat(2) begin
                @(negedge usb_clk);
                if ({service_valid,service_op,service_length,serial,tag,actual} !==
                    {1'b1,1'b1,payload[12:8],2'b0,payload[7:0],id[10:0],request_tag,10'd5})
                    $fatal(1,"escape payload or ownership");
            end
            service_ready=1;
            @(negedge usb_clk); service_ready=0;
            accepted=cycles;
        end
    endtask

    task automatic qualify_case(input bit endpoint_b, input [12:0] key,
                                input integer mode, expected);
        reg qualified;
        integer status;
        begin
            packet_first();
            take_escape(key,1);
            qualified=0;
            if (mode==1) begin
                cancel_tag=request_tag; cancel_valid=1;
                @(negedge usb_clk); cancel_valid=0;
            end
            // Wrong generation, then wrong serial, both claiming success.
            reply(1,0,0,1); reply(0,0,0,0);
            if (pc!==8 || serial!==1 || actual!==5 || result_valid || service_valid)
                $fatal(1,"stale completion");
            if (service_op !== (endpoint_b ? 6'h3d : 6'h30)) status=4;
            else if (service_length !== (endpoint_b ? 10'hc3 : 10'h3c)) status=2;
            else if (mode==2) status=2; // qualification failed
            else if (mode==3) begin
                // No event by the adapter deadline.
                while(cycles-accepted<12) @(negedge usb_clk);
                status=6;
            end else begin qualified=1; status=0; end
            reply(1,status,0,0);
            if(cycles-accepted != (mode==3 ? 16 : mode==1 ? 13 : 12)) $fatal(1,"adapter deadline");
            if(qualified && mode!=1) begin
                take_escape(13'h1a5,2);
                reply(2,qualified && service_op==33 && service_length==165 &&
                      mode!=4 ? 0 : 2,0,0);
            end
            wait(result_valid || service_valid || fault);
            if (!result_valid || fault || service_valid) $fatal(1,"mandatory failure bypass");
            $display("mode %0d result %0d +%0d",mode,result_code,cycles-started-1);
            if (cycles-started-1 != (mode==1 ? 37 : mode==3 ? 46 : qualified ? 49 : 42))
                $fatal(1,"publication latency");
            retire(expected,5);
        end
    endtask

    task automatic run_witness;
        begin
            $readmemh("a.hex",words); upload();
            if (!WITNESS) begin
                submit(1,8); issue(1,8,0); reply(0,0,5,0);
                wait(fault || service_valid || result_valid);
                @(negedge usb_clk);
                if ({fault,pc,result_valid,result_code,actual,service_valid} !==
                    {1'b1,11'd8,1'b1,3'd2,10'd5,1'b0}) $fatal(1,"production escape");
                $display("PASS unallocated production escape");
            end else begin
                qualify_case(0,13'h103c,0,0);
                qualify_case(0,13'h103c,4,2); // portable check fails
                qualify_case(1,13'h103c,0,4);
                qualify_case(0,13'h103c,2,2);
                qualify_case(0,13'h103c,3,6);
                qualify_case(0,13'h103c,1,3);
                packet_first(); take_escape(13'h103c,1);
                sys_rst=1; #40;
                if(!exec_reset || !quiescent || result_valid || service_valid || response_ready)
                    $fatal(1,"escape reset");
                sys_rst=0;
                $readmemh("b.hex",words); upload();
                qualify_case(1,13'h1dc3,0,0);
                access(1,0,4,1);
                words[8]=18'h3fdc2; upload(); // malformed private argument
                qualify_case(1,13'h1dc2,0,2);
                $display("PASS abstract A/B mandatory qualification, cancellation, stale, timeout, illegal");
            end
        end
    endtask
