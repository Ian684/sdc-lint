# Broken timing constraints with duplicate clock, typo ref, bad waveform, broad false path
create_clock -name sys_clk -period 10.0 [get_ports clk]
create_clock -name sys_clk_dup -period 8.0 [get_ports clk]
create_clock -name bad_clk -period 10.0 -waveform {0.0 12.0} [get_ports clk2]

set_clock_groups -asynchronous -group {sys_clk} -group {spi_clkk}
set_input_delay -clock missing_clk -max 2.0 [get_ports data_in]
set_false_path -from *
