// SPDX-License-Identifier: GPL-3.0-or-later
// USB clock domain. One execution lane. CLAIM rotates across eligible bank owners.
module microsequencer #(parameter MULTI=0, ADAPTER_SERVICES=0)(
    output reg [2:0] scan,
    input wire [6:0] cancel_mask,
    input wire usb_clk, exec_reset, halt_request, fetch_valid,
    input wire [17:0] instruction,
    output reg [10:0] pc,
    output wire quiescent,
    output reg fault,
    input wire request_valid, resume_ready,
    output wire yielded,
    output wire request_ready,
    input wire [15:0] request_tag, cancel_tag,
    input wire cancel_valid,
    input wire [1:0] request_kind,
    input wire [2:0] request_pipe, request_bank,
    input wire [63:0] request_setup,
    input wire [9:0] request_length,
    input wire [9:0] request_mps,
    output reg [15:0] tag,
    output reg [2:0] pipe_id, bank,
    output reg [63:0] setup_bytes,
    output reg [9:0] actual,
    output wire service_valid,
    input wire service_ready,
    output wire [(ADAPTER_SERVICES ? 5 : 1):0] service_op,
    output wire [9:0] service_length,
    output reg [10:0] serial,
    input wire response_valid,
    output wire response_ready,
    input wire [15:0] response_tag,
    input wire [10:0] response_serial,
    input wire [2:0] response_code,
    input wire [9:0] response_count,
    output wire result_valid,
    input wire result_ready,
    output reg [2:0] result_code
);
    localparam FETCH=0, EXEC=1, WAIT_RESULT=2, REPORT=3;
    localparam OK=0, NAK=1, ERROR=2, CANCEL=3, REJECT=4;
    localparam SAVE=4;
    reg [2:0] state;
    reg [1:0] kind;
    reg [6:0] suspended;
    // Only EP0 modifies SETUP. Its single saved copy is shared by all banks.
    reg [63:0] saved_setup;
    reg [61:0] continuation[0:6];
    reg [10:0] link;
    reg linked, owned, matched, cancelled, more;
    reg [9:0] remaining;
    reg [9:0] mps;
    reg [2:0] retries;
    wire [4:0] op = instruction[17:13];
    wire [12:0] arg = instruction[12:0];
    wire [10:0] target = arg[10:0];
    wire [2:0] cond = instruction[13:11];
    wire cancelling = cancelled || (MULTI ? cancel_mask[bank] : cancel_valid && cancel_tag == tag) || halt_request;
    wire executing = !exec_reset && !fault && state == EXEC && fetch_valid;
    assign yielded = executing && owned && !cancelling && instruction == (13<<13);
    assign quiescent = !owned;
    assign request_ready = executing && !halt_request && !owned && pc != 2047 && instruction == (4<<13);
    // Packet-only endpoints have no allocated escapes. A capable endpoint
    // accepts {1, subop} and a zero-extended argument on the same offer.
    wire escape_op = ADAPTER_SERVICES && op == 31;
    wire [1:0] packet_op = op[1:0] - 2'd3;
    reg [(ADAPTER_SERVICES ? 5 : 1):0] issued_op;
    reg [9:0] issued_length;
    wire hold_service = state == WAIT_RESULT || state == REPORT;
    assign service_op = hold_service ? issued_op : escape_op ? {1'b1,arg[12:8]} : {4'b0,packet_op};
    assign service_length = hold_service ? issued_length : escape_op ? {2'b0,arg[7:0]} :
                            op == 7 ? 10'd8 : op == 9 ? 10'd0 :
                            remaining < mps ? remaining : mps;
    wire legal_phase = kind == 0 ? op != 10 : kind == 1 ? op == 8 : op == 10;
    wire packet_op_valid = op >= 7 && op <= 10 && arg == 0 && legal_phase &&
                           (op != 7 || setup_bytes[63:48] == remaining);
    assign service_valid = executing && owned && !cancelling && serial != 2047 &&
                           pc != 2047 && (packet_op_valid || escape_op);
    assign response_ready = !exec_reset;
    assign result_valid = !exec_reset && state == REPORT;
    wire take_branch = cond == 0 || (cond == 1 && matched) ||
                       (cond == 2 && result_code == NAK) ||
                       (cond == 3 && result_code != OK) || (cond == 4 && more) ||
                       (cond == 5 && remaining == 0);
    task trap;
        begin
            fault <= 1;
            pc <= pc;
            result_code <= ERROR;
            if (owned) state <= REPORT;
        end
    endtask
    always @(posedge usb_clk or posedge exec_reset) begin
        if (exec_reset) begin
            state <= FETCH;
            scan <= 0;
            suspended <= 0;
            pc <= 0;
            fault <= 0;
            owned <= 0;
            linked <= 0;
            cancelled <= 0;
            matched <= 0;
            more <= 0;
            result_code <= OK;
        end else if (state == SAVE) begin
            continuation[bank] <= {pc,link,linked,matched,more,remaining,actual,
                                   serial,retries,result_code};
            if (kind == 0) saved_setup <= setup_bytes;
            suspended[bank] <= 1;
            owned <= 0;
            pc <= 0;
            state <= FETCH;
        end else if (state == REPORT) begin
            if (result_ready) begin
                owned <= 0;
                cancelled <= 0;
                linked <= 0;
                state <= FETCH;
            end
        end else if (state == WAIT_RESULT) begin
            if (cancelling) cancelled <= 1;
            if (response_valid && response_tag == tag && response_serial == serial) begin
                state <= MULTI ? SAVE : FETCH;
                pc <= pc + 1'b1;
                serial <= serial + 1'b1;
                result_code <= response_code;
                more <= 0;
                if (issued_op > 3) begin
                    // Status only. No packet retry, byte commit or split resume.
                    if (response_count != 0 || (response_code != OK &&
                        response_code != REJECT && response_code != 6))
                        result_code <= ERROR;
                end else if (response_code == OK) begin
                    retries <= 0;
                    if (response_count > service_length ||
                        (issued_op != 1 && response_count != service_length))
                        result_code <= ERROR;
                    else if (issued_op == 1 || issued_op == 3) begin
                        actual <= actual + response_count;
                        remaining <= remaining - response_count;
                        more <= remaining > response_count && response_count == mps;
                    end
                end else if ((response_code == NAK || response_code == 7) && retries < 3) begin
                    retries <= retries + 1'b1;
                    result_code <= NAK; // duplicate also needs another IN
                end else if (response_code == NAK || response_code == 7)
                    result_code <= ERROR;
                // A translator or PING continuation resumes the same instruction.
                if (MULTI && issued_op <= 3 && response_code == 4 && !halt_request) begin
                    pc <= pc;
                    result_code <= OK;
                    cancelled <= 0;
                end else if (cancelling) begin
                    result_code <= CANCEL;
                    state <= REPORT;
                    pc <= 0;
                end
            end
        end else if (owned && cancelling) begin
            result_code <= CANCEL;
            state <= REPORT;
            pc <= 0;
        end else if (!fault && !halt_request) begin
            if (state == FETCH) state <= EXEC;
            else if (fetch_valid) begin
                // Default fall-through. Refetch after every PC change.
                state <= FETCH;
                pc <= pc + 1'b1;
                if (op < 2) begin
                    if (cond > 5 || (!take_branch && pc == 2047)) trap();
                    else if (take_branch) pc <= target;
                end else if (op == 3 && arg == 0 && linked) begin
                    linked <= 0;
                    pc <= link;
                end else if (pc == 2047) trap();
                else if (op == 2 && !linked && arg[12:11] == 0) begin
                    linked <= 1;
                    link <= pc + 1'b1;
                    pc <= target;
                end else if (op == 4 && !owned && arg == 0) begin
                    if (MULTI) scan <= scan == 6 ? 0 : scan + 1'b1;
                    if (!request_valid) begin
                        pc <= pc;
                        state <= EXEC;
                    end else begin
                        owned <= 1;
                        linked <= 0;
                        tag <= request_tag;
                        cancelled <= MULTI ? cancel_mask[request_bank] : cancel_valid && cancel_tag == request_tag;
                        pipe_id <= request_pipe;
                        bank <= request_bank;
                        kind <= request_kind;
                        setup_bytes <= request_setup;
                        remaining <= request_length;
                        mps <= request_mps;
                        issued_op <= 0;
                        issued_length <= 0;
                        serial <= 0;
                        retries <= 0;
                        actual <= 0;
                        more <= 0;
                        matched <= 0;
                        result_code <= OK;
                        if (MULTI && suspended[request_bank]) begin
                            {pc,link,linked,matched,more,remaining,actual,
                             serial,retries,result_code} <= continuation[request_bank];
                            if (request_kind == 0) setup_bytes <= saved_setup;
                            suspended[request_bank] <= 0;
                        end else if (request_kind == 3 || request_mps == 0 || request_mps > 512 ||
                            (request_kind == 0 && request_mps > 64) ||
                            (request_bank >= 2 && request_length > 64) ||
                            request_pipe == 7 || request_bank == 7 || request_length > 512 ||
                            (request_kind != 0 && request_length > request_mps)) begin
                            result_code <= REJECT;
                            state <= REPORT;
                            pc <= 0;
                        end
                    end
                end else if (!owned) trap();
                else if (op == 5 && arg < 3) matched <= kind == arg[1:0];
                else if (op == 6 && arg[12:11] == 0)
                    matched <= setup_bytes[arg[10:8]*8 +: 8] == arg[7:0];
                else if (op == 14 && arg[12:11] == 0)
                    setup_bytes[arg[10:8]*8 +: 8] <= arg[7:0];
                else if (op == 7 && arg == 0 && setup_bytes[63:48] != remaining) begin
                    result_code <= REJECT;
                    state <= REPORT;
                    pc <= 0;
                end else if (service_valid) begin
                    pc <= pc;
                    if (service_ready) begin
                        issued_op <= service_op;
                        issued_length <= service_length;
                        state <= WAIT_RESULT;
                    end else if (MULTI && !resume_ready) state <= SAVE;
                    else state <= EXEC;
                end else if (op == 11 && arg == 0) state <= REPORT;
                else if (op == 12 && arg == 0) result_code <= REJECT;
                else if (yielded) begin
                    if (MULTI) state <= SAVE;
                    else if (!resume_ready) begin
                        pc <= pc;
                        state <= EXEC;
                    end
                end else trap();
            end
        end
    end
endmodule
