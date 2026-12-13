    // ---------------- SDRAM model
    reg [31:0] mem [0:2097151];
    reg [10:0] row [0:3];
    reg [20:0] raddr; reg [1:0] rpipe = 0; reg drive = 0; reg [31:0] dout;
    assign dq = drive ? dout : 32'bz;
    real last_act [0:3]; real last_ref; integer i;
    initial begin for (i = 0; i < 4; i = i + 1) last_act[i] = -1000; last_ref = -1; end
    integer refreshes = 0;
    always @(posedge sclk) begin
        rpipe <= {rpipe[0], 1'b0};
        if (drive) drive <= #2.5 1'b0;
        if (rpipe[1]) begin dout <= #5.4 mem[raddr]; drive <= #5.4 1'b1; end
        if (!cs_n) case ({ras_n, cas_n, we_n})
            3'b011: begin
                if ($realtime - last_act[sba] < 6 * 11.852 - 0.1) begin $display("FAIL tRC bank %0d %0.1f ns", sba, $realtime - last_act[sba]); $finish; end
                row[sba] <= sa; last_act[sba] = $realtime;
            end
            3'b101, 3'b100: begin
                if ($realtime - last_act[sba] < 2 * 11.852 - 0.1) begin $display("FAIL tRCD"); $finish; end
                if (!sa[10]) begin $display("FAIL no auto-precharge"); $finish; end
                if ({ras_n, cas_n, we_n} == 3'b101) begin raddr <= {sba, row[sba], sa[7:0]}; rpipe[0] <= 1'b1; end
                else begin : wr
                    reg [31:0] w; w = mem[{sba, row[sba], sa[7:0]}];
                    if (!dqm[0]) w[7:0] = dq[7:0];   if (!dqm[1]) w[15:8] = dq[15:8];
                    if (!dqm[2]) w[23:16] = dq[23:16]; if (!dqm[3]) w[31:24] = dq[31:24];
                    mem[{sba, row[sba], sa[7:0]}] = w;
                end
            end
            3'b001: begin
                if (last_ref > 0 && $realtime - last_ref > 2 * 7800.0) begin $display("FAIL refresh gap %0.1f ns", $realtime - last_ref); $finish; end
                last_ref = $realtime; refreshes = refreshes + 1;
            end
        endcase
    end
