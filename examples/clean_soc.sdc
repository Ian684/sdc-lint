# Clean SoC timing constraints
create_clock -name sys_clk -period 10.000 [get_ports clk_100m]
create_clock -name spi_clk -period 40.000 [get_ports spi_sck]

create_generated_clock -name clk_div2 \
    -source [get_ports clk_100m] \
    -master_clock sys_clk \
    -divide_by 2 \
    [get_pins u_clkgen/div2_reg/Q]

set_clock_groups -asynchronous -group {sys_clk clk_div2} -group {spi_clk}

set_input_delay  -clock sys_clk -max 2.0 [get_ports {uart_rx rst_n}]
set_output_delay -clock sys_clk -max 1.5 [get_ports {uart_tx led[*]}]
set_false_path -from [get_ports rst_n] -to [all_registers]
