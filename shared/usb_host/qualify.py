# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply register timing corrections only to the generated private RTL."""


def qualify(source: bytes, *, board_pads=False) -> bytes:
    rtl = source.decode()

    def change(old, new):
        nonlocal rtl
        if rtl.count(old) != 1:
            raise ValueError(f"unexpected register RTL anchor {old!r}")
        rtl = rtl.replace(old, new)

    # DIR immediately vetoes drive. Wait for a sampled low before driving
    # again, then require an owned idle sample before accepting a request.
    change("assign cmd_ready=(state==IDLE)&&!phy_dir;", """reg owned;
always @(posedge clk) owned <= !rst && !phy_dir;
assign cmd_ready=(state==IDLE) && link_data_oe && !phy_nxt;""")
    change("assign link_data_oe=!phy_dir", "assign link_data_oe=!rst && owned && !phy_dir")
    change("assign link_stp=!phy_dir", "assign link_stp=!rst && !phy_dir")
    change("if(cmd_valid&&!phy_dir)", "if(cmd_valid && cmd_ready)")
    # A held write spanning reset cannot constitute a fresh request.
    change("state<=IDLE;address", "state<=(cmd_valid && cmd_write) ? DROP_VALID : IDLE;address")
    start = rtl.index("  SEND_CMD: if")
    end = rtl.index("  RESPONSE: if", start)
    # Timeout wins even at A/W. Still release after A and terminate an
    # accepted write at W. An errored write must be treated as uncertain.
    change(rtl[start:end], """  SEND_CMD, WRITE_DATA: begin
    if(phy_dir || (timed_out && !phy_nxt)) begin
      rsp_error<=1;
      state<=RESPONSE;
    end else if(phy_nxt) begin
      rsp_error<=rsp_error || timed_out;
      if(state==WRITE_DATA) state<=WRITE_STP;
      else state<=is_write ? WRITE_DATA : READ_DIR;
    end
  end
  WRITE_STP: begin
    rsp_error<=rsp_error || timed_out || phy_dir;
    state<=CHECK_IDLE;
  end
  READ_DIR, READ_CAPTURE: begin
    if(!phy_dir || phy_nxt || timed_out) begin
      rsp_error<=1;
      state<=RESPONSE;
    end else if(state==READ_DIR) state<=READ_CAPTURE;
    else begin
      rsp_rdata<=phy_data_in;
      state<=READ_RELEASE;
    end
  end
  READ_RELEASE: begin
    if(phy_dir || phy_nxt || timed_out) begin
      rsp_error<=1;
      state<=RESPONSE;
    end else state<=CHECK_IDLE;
  end
  CHECK_IDLE: begin
    rsp_error<=rsp_error || timed_out || phy_dir || phy_nxt || !link_data_oe;
    state<=RESPONSE;
  end
""")
    change("WRITE_IDLE=4", "CHECK_IDLE=4")
    if board_pads:
        # The BSP applies raw DIR at the pads. Internal handshake and CHECK_IDLE
        # still use the full bus ownership predicate, including immediate DIR.
        change("TIMEOUT_CYCLES=1024", "TIMEOUT_CYCLES=1024, parameter PAD_INTENT=0")
        change("output reg [7:0] link_data_out", '(* IOB="TRUE" *) output reg [7:0] link_data_out')
        change("assign link_data_oe=", "wire bus_owned=")
        change("&& link_data_oe &&", "&& bus_owned &&")
        change("|| !link_data_oe;", "|| !bus_owned;")
        start = rtl.index("assign link_stp=")
        end = rtl.index("always @(posedge clk)", start)
        change(rtl[start:end], """// The BSP samples these intents on the same edge as the DATA launch.
// The standalone link consumes the corresponding registered outputs.
wire drive_next = !rst && !phy_dir && !(state==SEND_CMD && phy_nxt && !is_write);
wire stop_next = !rst && state==WRITE_DATA && phy_nxt && !phy_dir;
reg drive_q, stop_q;
always @(posedge clk) begin
 drive_q <= drive_next;
 stop_q <= stop_next;
end
assign link_data_oe=PAD_INTENT ? drive_next : drive_q;
assign link_stp=PAD_INTENT ? stop_next : stop_q;
// No independent asynchronous SR on the DATA FF sharing OLOGIC with T.
always @(posedge clk) begin
 if(rst) link_data_out<=0;
 else case(state)
  IDLE: link_data_out <= cmd_valid && cmd_ready ?
                         {1'b1,!cmd_write,cmd_addr} : 8'h00;
  SEND_CMD: if(phy_dir || phy_nxt || timed_out)
      link_data_out <= !phy_dir && phy_nxt && is_write ? write_data : 8'h00;
  WRITE_DATA: if(phy_dir || phy_nxt || timed_out) link_data_out<=0;
  default: link_data_out<=0;
 endcase
end
""")
    return rtl.encode()
