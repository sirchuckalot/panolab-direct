// SPDX-License-Identifier: GPL-3.0-or-later
// Passive time comes exclusively from decoded SOFs and the USB clock.
integer uf=0, last_sof=-1, async_ep=-1, last_start=-1;
integer ss[0:6], cs[0:6], since_ss[0:6], last_cs[0:6];
integer hs_out=0, pings=0, hs_in=0, control_step=0;
reg cancel_now=0, exhaust=0;
task automatic get_bits(input integer n, output reg [23:0] bits);
    integer k;
    reg [4:0] residue;
    begin
        bits=0;
        for(k=0;k<n;k++) begin
            @(posedge usb_clk);
            if(!tx_valid || tx_last!==(k==n-1)) $fatal(1,"packet framing");
            bits[8*k+:8]=tx_byte;
        end
        residue=31;
        for(k=0;k<n*8;k++) residue=((residue^bits[k])&1) ? (residue>>1)^20 : residue>>1;
        if(residue!==6) $fatal(1,"CRC5 %h",bits);
    end
endtask
task automatic translated_data(input [7:0] pid,input integer n,off);
    integer k;
    reg [15:0] c;
    begin
        c='1; send(pid,0);
        for(k=0;k<n;k++) begin send(k+off,0); c=step(c,k+off); end
        send(~c[7:0],0); send(~c[15:8],1);
        if(tx_valid) $fatal(1,"unexpected ACK after CSPLIT");
    end
endtask
task automatic hub;
    reg [23:0] h,t;
    reg [7:0] pid;
    integer e, delta;
    begin
        forever begin
            do @(posedge usb_clk); while(!tx_valid);
            pid=tx_byte;
            if(tx_last) $fatal(1,"stray handshake");
            if(pid==8'ha5) begin
                if(last_sof>=0 && clocks-last_sof!=7500) $fatal(1,"SOF cadence");
                last_sof=clocks; uf++;
                get_bits(2,t);
                if(t[10:0]!==uf/8) $fatal(1,"frame number");
            end else if(pid==8'h78) begin
                get_bits(3,h);
                @(posedge usb_clk); pid=tx_byte;
                if(!tx_valid || tx_last) $fatal(1,"missing token");
                get_bits(2,t); e=t[10:7];
                if(e>4 || t[6:0]!=5+e%4 || h[6:0]!=3 || h[14:8]!=e%4+1 ||
                   h[15]!=(e==2) || h[16] || h[18:17]!=(e==0 ? 0 : e==2 || e==3 ? 3 : 2))
                    $fatal(1,"route %h %h",h,t);
                if(pid!==(e==0 ? (control_step==0 ? 8'h2d : control_step==3 ? 8'he1 : 8'h69) :
                          e==1 ? 8'he1 : 8'h69)) $fatal(1,"direction");
                $display("cycle %d uf %d CS=%b ep=%d pid=%h",clocks,uf,h[7],e,pid);
                if(!h[7]) begin
                    if(last_start==uf || since_ss[e]>=0) $fatal(1,"TT overlap");
                    last_start=uf; ss[e]++; since_ss[e]=uf;
                    if(e==2 || e==3) begin
                        if(uf%8!=e-2) $fatal(1,"periodic phase");
                    end else begin
                        if(async_ep!=-1) $fatal(1,"async alias");
                        async_ep=e;
                        if(e==1) data_out('hc3,8,0);
                        if(e==0 && control_step==0) data_out('hc3,8,1);
                        if(e==0 && control_step==3) data_out('h4b,0,0);
                        send('hd2,1);
                        if(e==4) cancel_now=1;
                    end
                end else begin
                    delta=uf-since_ss[e];
                    if(since_ss[e]<0 || delta<2 || delta>((e==2 || e==3) ? 4 : 8) ||
                       last_cs[e]==uf) $fatal(1,"CS window");
                    cs[e]++; last_cs[e]=uf;
                    if(exhaust) begin
                        send('h96,1);
                        if(delta==4) since_ss[e]=-1;
                    end else if((e==1 && cs[e]==1) || (e==3 && cs[e]==1)) send('h96,1);
                    else begin
                        since_ss[e]=-1;
                        if(e!=2 && e!=3) async_ep=-1;
                        case(e)
                            0: begin
                                case(control_step)
                                    1: translated_data('h4b,64,0);
                                    2: translated_data('hc3,36,64);
                                    default: send('hd2,1);
                                endcase
                                control_step++;
                            end
                            1: send(cs[e]==2 ? 8'h5a : 8'hd2,1);
                            2: if(cs[e]==1) send('h5a,1); else translated_data('hc3,8,0);
                            3: translated_data(cs[e]==2 ? 8'h4b : 8'hc3,8,0);
                            4: translated_data('hc3,8,0);
                        endcase
                    end
                end
            end else begin
                get_bits(2,t);
                $display("direct cycle %d uf %d pid=%h",clocks,uf,pid);
                case(pid)
                    8'he1: begin
                        if(t[10:7]!=5 || (hs_out && pings!=2)) $fatal(1,"PING missing");
                        data_out(hs_out ? 8'h4b : 8'hc3,8,0);
                        send(hs_out ? 8'hd2 : 8'h96,1); hs_out++;
                    end
                    8'hb4: begin pings++; send(pings==1 ? 8'h5a : 8'hd2,1); end
                    8'h69: begin
                        if(t[10:7]!=6) $fatal(1,"HS interrupt");
                        hs_in++; data_in('hc3,8,0,0);
                    end
                    default: $fatal(1,"unexpected PID %h",pid);
                endcase
            end
        end
    end
endtask
task automatic submit_tt(input integer b);
    integer k,e;
    reg [1:0] kind;
    begin
        select_bank(b); poll(2,2);
        e=b<2 ? 1-b : b;
        kind=e==0 ? 0 : e==1 || e==5 ? 2 : 1;
        bus(1,1,{kind,b[2:0],e[3:0],7'd5+{5'd0,e[1:0]}},1);
        bus(1,2,e==2 ? 8 : e==5 ? 512 : 64,1);
        bus(1,3,e==0 ? 100 : 8,1);
        if(e<5) bus(1,15,96+4*(e%4+1)+(e==2 ? 2 : 1),1);
        if(e==2) begin
            bus(1,8,1,0); bus(1,14,1,1); bus(1,8,1,0);
            bus(1,2,64,1); bus(1,14,8,1); bus(1,8,1,0); bus(1,2,8,1);
        end
        if(e==3 || e==6) bus(1,14,8,1);
        if(!e) begin
            bus(1,4,'h0680,1); bus(1,5,'h0200,1); bus(1,6,0,1); bus(1,7,100,1);
        end
        if(kind==2) for(k=0;k<8;k++) begin bus(1,512+k,k,1); poll(16,0); end
        bus(1,8,1,1);
    end
endtask
task automatic tt_test;
    integer b;
    begin
        for(b=0;b<7;b++) begin
            ss[b]=0; cs[b]=0; since_ss[b]=-1; last_cs[b]=-1;
        end
        loader_access=1; $readmemh("bridge.hex",words); upload(); loader_access=0;
        fork
            hub();
            begin
                if($test$plusargs("revoke")) begin
                    submit_tt(4);
                    wait(cancel_now);
                    bus(1,8,2,1);
                    repeat(10) @(posedge usb_clk);
                    bus(0,0,0,1);
                    if(result[3] || !result[2]) $fatal(1,"early cancel publication");
                    @(negedge usb_clk); ticking=0; sys_rst=1;
                    repeat(5) @(posedge sys_clk);
                    if(!adapter_abort || tx_valid) $fatal(1,"reset during TT");
                    sys_rst=0; ticking=1;
                    loader_access=1; upload(); loader_access=0;
                    poll(2,2); bus(0,13,0,1);
                    if(result[16:3]!=0) $fatal(1,"stale split");
                    select_bank(4); bus(1,8,2,0); bus(0,10,0,0);
                    $display("PASS pending TT reset, cancellation and ownership revocation");
                end else if($test$plusargs("exhaust")) begin
                    exhaust=1;
                    submit_tt(2);
                    check_result(6,0);
                    if(ss[2]!=1 || cs[2]!=3) $fatal(1,"unbounded NYET");
                    exhaust=0;
                    submit_tt(2);
                    check_result(0,8);
                    if(ss[2]!=2 || cs[2]!=4) $fatal(1,"TT not released");
                    $display("PASS periodic NYET deadline and reservation reuse");
                end else begin
                    for(b=0;b<7;b++) submit_tt(b);
                    wait(cancel_now); select_bank(4); bus(1,8,2,1);
                    repeat(120000) @(posedge usb_clk);
                    bus(0,13,0,1);
                    if(result[16:3]!==14'h3fff) $fatal(1,"saturation %h",result);
                    if(ss[0]!=4 || ss[1]!=2 || ss[2]!=2 || ss[3]!=2 || ss[4]!=1 ||
                       cs[1]!=3 || cs[3]!=3 || hs_out!=1 || hs_in!=1 || async_ep!=-1)
                        $fatal(1,"transfer count");
                    for(b=0;b<7;b++) begin
                        select_bank(b); bus(0,10,0,1);
                        if(result[17]) $fatal(1,"missed deadline bank %d",b);
                        check_result(b==4 ? 3 : 0,b==1 ? 100 : 8);
                    end
                    submit_tt(5); check_result(0,8);
                    if(hs_out!=2 || pings!=2) $fatal(1,"PING recovery");
                    $display("PASS mixed TT, SOF, saturation, drain, retries, PING and commits");
                end
            end
        join_any
        disable fork;
    end
endtask
