-- SPDX-License-Identifier: GPL-3.0-or-later
-- Intel's memory as cores declare it. What it does is in altsyncram.v
library ieee;
use ieee.std_logic_1164.all;

package altera_mf_components is
    component altsyncram
        generic (
            address_reg_b, clock_enable_input_a, clock_enable_input_b, clock_enable_output_a, clock_enable_output_b,
            indata_reg_b, intended_device_family, lpm_type, operation_mode, outdata_aclr_a, outdata_aclr_b, outdata_reg_a,
            outdata_reg_b, power_up_uninitialized, read_during_write_mode_port_a, read_during_write_mode_port_b,
            wrcontrol_wraddress_reg_b : string := "UNUSED";
            numwords_a, numwords_b, widthad_a, widthad_b, width_a, width_b, width_byteena_a, width_byteena_b : natural := 1);
        port (
            address_a : in  std_logic_vector(widthad_a - 1 downto 0);
            address_b : in  std_logic_vector(widthad_b - 1 downto 0) := (others => '0');
            clock0    : in  std_logic := '1';
            clock1    : in  std_logic := '1';
            clocken0  : in  std_logic := '1';
            clocken1  : in  std_logic := '1';
            data_a    : in  std_logic_vector(width_a - 1 downto 0) := (others => '0');
            data_b    : in  std_logic_vector(width_b - 1 downto 0) := (others => '0');
            wren_a    : in  std_logic := '0';
            wren_b    : in  std_logic := '0';
            q_a       : out std_logic_vector(width_a - 1 downto 0);
            q_b       : out std_logic_vector(width_b - 1 downto 0));
    end component;
end package;
