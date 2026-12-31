// SPDX-License-Identifier: GPL-3.0-or-later
// In place of a core's PLL, for the simulation: every clock of the core is the clock of the simulation. Pac-Man's picture
// part only looks at the beginning of each pixel, so it does not need its clock of twice the speed.
module pll (input refclk, input rst, output outclk_0, output outclk_1, output outclk_2, output locked);
    assign outclk_0 = refclk, outclk_1 = refclk, outclk_2 = refclk, locked = ~rst;
endmodule
