// This file is part of MiSTeward.
// SPDX-License-Identifier: GPL-3.0-or-later
// The keyboard, mouse and gamepad outputs of usb_hid_host, in its own clock: values change first, then one pulse.
module hid_model (
    output reg         usbclk = 0,
    output reg  [2:0]  dev_type = 0,
    output reg  [1:0]  dev_idx = 0,
    output reg         kbd_report = 0, mouse_report = 0, pad_report = 0,
    output wire [7:0]  kbd_modifiers, kbd_key1, kbd_key2, kbd_key3, kbd_key4, kbd_key5, kbd_key6,
    output wire [7:0]  mouse_btn, mouse_wheel,
    output wire [11:0] mouse_dx, mouse_dy,
    output wire [3:0]  pad_dpad,
    output wire [11:0] pad_btns,
    output wire [7:0]  pad_lx, pad_ly, pad_rx, pad_ry, pad_lt, pad_rt
);
    always #8.333 usbclk = ~usbclk;
    reg [31:0] k0 = 0, m0 = 0, p0 = 0, p1 = 0;
    reg [23:0] k1 = 0;
    reg [7:0]  m1 = 0;
    assign {kbd_key3, kbd_key2, kbd_key1, kbd_modifiers} = k0;
    assign {kbd_key6, kbd_key5, kbd_key4} = k1;
    assign {mouse_dy, mouse_dx, mouse_btn} = m0;
    assign mouse_wheel = m1;
    assign {pad_btns, pad_dpad, pad_ly, pad_lx} = p0;
    assign {pad_rt, pad_lt, pad_ry, pad_rx} = p1;

    task keys(input [7:0] modifiers, key1, key2);
        @(posedge usbclk); dev_type <= 1; dev_idx <= 1; k0 <= {8'd0, key2, key1, modifiers}; k1 <= 0;
        @(posedge usbclk); kbd_report <= 1;
        @(posedge usbclk); kbd_report <= 0; #200000;
    endtask
    task tap(input [7:0] key1);
        keys(0, key1, 0); keys(0, 0, 0);
    endtask
    task mouse(input [7:0] btn, input integer dx, dy, wheel);
        @(posedge usbclk); dev_type <= 2; dev_idx <= 3; m0 <= {dy[11:0], dx[11:0], btn}; m1 <= wheel[7:0];
        @(posedge usbclk); mouse_report <= 1;
        @(posedge usbclk); mouse_report <= 0; #200000;
    endtask
    task pad(input [1:0] idx, input xinput, input [3:0] dpad, input [11:0] btns, input integer lx, ly);
        @(posedge usbclk); dev_type <= xinput ? 4 : 3; dev_idx <= idx; p0 <= {btns, dpad, ly[7:0], lx[7:0]};
        @(posedge usbclk); pad_report <= 1;
        @(posedge usbclk); pad_report <= 0; #200000;
    endtask

    // More than fits into the hardware's own memory, all of it has to wait until the file is in
    task while_loading;
        keys(0, 8'h04, 0);                          // A
        for (int i = 0; i < 3; i++) mouse(0, 5, -3, 0);
        mouse(1, 0, 0, 0); mouse(0, 0, 0, 0);
        pad(2, 0, 4'b0001, 12'h004, 0, 0);          // Right and the right button
        for (int i = 0; i < 20; i++) pad(2, 0, 4'b0001, 12'h004, i, -i);     // A stick trembles
        pad(2, 0, 0, 0, 0, 0);
        keys(0, 0, 0);
        if (!tb.core_model.download) $fatal(1, "the file was in before the keys were pressed");
    endtask

    task play;
        keys(8'h02, 0, 0); keys(8'h02, 8'h05, 0); keys(0, 0, 0);            // Shift, Shift and B, both released at once
        tap(8'h45);                                                         // F12: the core must not see it
        keys(0, 8'h4f, 0); keys(0, 8'h4f, 8'h14); keys(0, 8'h01, 8'h01);    // Right arrow, then Q as well, then too many
        keys(0, 8'h14, 0); keys(0, 0, 0);
        tap(8'h46); tap(8'h48);                                             // Print screen, Pause
        mouse(8'h0a, 300, 280, -2); mouse(0, -3, -4, 1);
        pad(2, 0, 0, 0, -100, -100);                                        // Stick to the left and up
        pad(2, 0, 0, 12'h102, 10, 10); pad(2, 0, 0, 0, 0, 0);               // Lower button and Start
        pad(0, 1, 0, 0, 0, 100);                                            // Another kind of gamepad: up is positive
        pad(0, 1, 0, 12'h084, 0, 0); pad(0, 1, 0, 0, 0, 0);                 // Right button and Select
    endtask
endmodule
