-- SPDX-License-Identifier: GPL-3.0-or-later
-- Check the byte side of the real UART including both FIFO pointers.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
entity tb_companion_uart is end;
architecture sim of tb_companion_uart is
    signal clk, rd, wr, take, valid : std_logic := '0';
    signal rst : std_logic := '1';
    signal ready, send, cleared : std_logic;
    signal addr : std_logic_vector(1 downto 0) := "11";
    signal din, dout, tx, rx : std_logic_vector(7 downto 0) := x"00";
begin
    clk <= not clk after 17.778 ns;
    dut: entity work.uart generic map (PORT0_BYTES => 1)
      port map(i_CLK=>clk, i_CLK_n=>not clk, i_reset=>rst, i_reset_hard=>rst,
        i_uart_reg=>addr, i_uart_rd=>rd, i_uart_wr=>wr, i_cpu_d=>din, o_cpu_d=>dout,
        i_Rx_0=>'1',i_Rx_1=>'1',i_Tx_0_cts_n=>'0',i_Tx_1_cts_n=>'0',
        i_port_rx=>rx,i_port_valid=>valid,o_port_ready=>ready,
        o_port_tx=>tx,o_port_valid=>send,i_port_take=>take,o_port_reset=>cleared);
    process
        procedure tick(n : natural := 1) is
        begin
            for i in 1 to n loop wait until rising_edge(clk); end loop;
            wait for 1 ns;
        end;
    begin
        tick(5); rst <= '0'; tick(6);
        assert cleared = '0' and ready = '1' and send = '0' severity failure;
        for j in 0 to 3 loop
            for i in 0 to 31 loop
                addr <= "11"; din <= std_logic_vector(to_unsigned(32*j+i,8));
                wr <= '1'; tick(3); wr <= '0'; tick(3);
            end loop;
            for i in 0 to 31 loop
                assert send='1' and tx=std_logic_vector(to_unsigned(32*j+i,8))
                  report "TX FIFO order" severity failure;
                take <= '1'; tick; take <= '0'; tick(3);
            end loop;
            assert send='0' report "TX FIFO stuck" severity failure;
        end loop;
        for j in 0 to 2 loop
            for i in 0 to 255 loop
                assert ready='1' severity failure;
                valid <= '1'; rx <= std_logic_vector(to_unsigned(i,8)); tick;
                valid <= '0'; tick(2);
            end loop;
            addr <= "00"; tick(3);
            for i in 0 to 255 loop
                rd <= '1'; tick(2);
                assert dout=std_logic_vector(to_unsigned(i,8)) report "RX FIFO order" severity failure;
                rd <= '0'; tick(4);
            end loop;
            addr <= "11"; tick(3);
            assert dout(0)='0' report "RX FIFO stuck" severity failure;
        end loop;
        report "PASS UART0 byte path, TX/RX backpressure and wrap";
        std.env.finish;
    end process;
end;
