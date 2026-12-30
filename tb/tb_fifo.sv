// ============================================================================
// Testbench: tb_fifo
// Mo ta    : Testbench tu kiem tra cho fifo_sync (ho tro ca 2 phuong an
//            USE_COUNTER=0 va USE_COUNTER=1), tuong thich Verilator 5 & Icarus.
//            Bao gom:
//              - Scoreboard doi chieu du lieu tung giao dich
//              - Assertions bat buoc (khong ghi khi day, khong doc khi rong,
//                thu tu du lieu, luat giao thuc valid/ready hai phia)
//              - Kiem tra co huong cac trang thai bien (empty, full,
//                ghi+doc khi gan day, ghi+doc khi gan rong)
//              - Kiem chung ngau nhien voi xac suat dung dieu chinh duoc
// ============================================================================
`timescale 1ns/1ps

module tb_fifo;

    parameter int WIDTH       = 8;
    parameter int DEPTH       = 8;
    parameter int USE_COUNTER = 0;
    parameter int ADDR_W      = $clog2(DEPTH);

    // Tin hieu DUT
    logic                 clk;
    logic                 rst_n;
    logic                 in_valid;
    logic                 in_ready;
    logic [WIDTH-1:0]     in_data;
    logic                 out_valid;
    logic                 out_ready;
    logic [WIDTH-1:0]     out_data;
    logic                 full;
    logic                 empty;
    logic [ADDR_W:0]      count;

    // Khoi tao DUT
    top #(
        .WIDTH       (WIDTH),
        .DEPTH       (DEPTH),
        .USE_COUNTER (USE_COUNTER)
    ) dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .in_valid  (in_valid),
        .in_ready  (in_ready),
        .in_data   (in_data),
        .out_valid (out_valid),
        .out_ready (out_ready),
        .out_data  (out_data),
        .full      (full),
        .empty     (empty),
        .count     (count)
    );

    // Tao clock 50 MHz (chu ky 20 ns)
    initial clk = 1'b0;
    always #10 clk = ~clk;

    // ------------------------------------------------------------------------
    // Scoreboard (hang doi vong tinh de tuong thich ca Icarus va Verilator)
    // ------------------------------------------------------------------------
    localparam int SB_CAP = 65536;
    logic [WIDTH-1:0] sb_mem [0:SB_CAP-1];
    int sb_wr_ptr = 0;
    int sb_rd_ptr = 0;
    int sb_count  = 0;

    longint unsigned total_tx      = 0;
    longint unsigned total_rx      = 0;
    longint unsigned total_cycles  = 0;
    longint unsigned tx_stall_cyc  = 0;
    int              err_count     = 0;

    // Bien theo doi do phu cac trang thai bien
    bit cov_empty            = 0;
    bit cov_full             = 0;
    bit cov_sim_near_full    = 0; // Ghi + doc cung luc khi count == DEPTH - 1
    bit cov_sim_near_empty   = 0; // Ghi + doc cung luc khi count == 1
    bit cov_sim_mid          = 0;

    // Bien luu trang thai chu ky truoc de kiem tra luat giao thuc valid/ready
    logic             prev_in_valid;
    logic             prev_in_ready;
    logic [WIDTH-1:0] prev_in_data;
    logic             prev_out_valid;
    logic             prev_out_ready;
    logic [WIDTH-1:0] prev_out_data;
    logic             prev_rst_n;

    // Tham so mo phong qua plusargs
    int p_tx_valid = 70;   // % xac suat ben phat muon gui khi ranh
    int p_rx_ready = 70;   // % xac suat ben nhan san sang
    int num_cycles = 5000; // So chu ky ngau nhien
    int seed       = 42;
    int burst_mode = 0;    // 0: ngau nhien deu; 1: gui theo cum (burst)
    int burst_len  = 16;
    int idle_len   = 8;

    // ------------------------------------------------------------------------
    // Kiem tra Assertions & Scoreboard tai moi canh len clock
    // ------------------------------------------------------------------------
    always @(posedge clk) begin
        if (!rst_n) begin
            prev_in_valid  <= 1'b0;
            prev_in_ready  <= 1'b0;
            prev_in_data   <= '0;
            prev_out_valid <= 1'b0;
            prev_out_ready <= 1'b0;
            prev_out_data  <= '0;
            prev_rst_n     <= 1'b0;
        end else begin
            total_cycles <= total_cycles + 1;

            // 1. Assertion: Khong ghi khi day, khong doc khi rong
            if (full && in_valid && in_ready) begin
                $display("[FAIL][t=%0t] Assertion: Ghi khi FIFO day!", $time);
                err_count++;
            end
            if (empty && out_valid && out_ready) begin
                $display("[FAIL][t=%0t] Assertion: Doc khi FIFO rong!", $time);
                err_count++;
            end

            // 2. Assertion: Luat giao thuc valid/ready (giu valid va data khi !ready)
            if (prev_rst_n) begin
                if (prev_in_valid && !prev_in_ready) begin
                    if (!in_valid || (in_data !== prev_in_data)) begin
                        $display("[FAIL][t=%0t] Assertion: Phia ghi vi pham luat valid/ready!", $time);
                        err_count++;
                    end
                end
                if (prev_out_valid && !prev_out_ready) begin
                    if (!out_valid || (out_data !== prev_out_data)) begin
                        $display("[FAIL][t=%0t] Assertion: Phia doc vi pham luat valid/ready!", $time);
                        err_count++;
                    end
                end
            end

            // 3. Kiem tra tinh nhat quan cua co trang thai
            if (count !== sb_count[ADDR_W:0]) begin
                $display("[FAIL][t=%0t] Sai count: DUT=%0d, SB=%0d", $time, count, sb_count);
                err_count++;
            end
            if (empty !== (sb_count == 0)) begin
                $display("[FAIL][t=%0t] Sai co empty: DUT=%b, SB_cnt=%0d", $time, empty, sb_count);
                err_count++;
            end
            if (full !== (sb_count == DEPTH)) begin
                $display("[FAIL][t=%0t] Sai co full: DUT=%b, SB_cnt=%0d", $time, full, sb_count);
                err_count++;
            end

            // 4. Ghi nhan do phu trang thai bien
            if (empty) cov_empty = 1'b1;
            if (full)  cov_full  = 1'b1;
            if (in_valid && in_ready && out_valid && out_ready) begin
                if (sb_count == DEPTH - 1) cov_sim_near_full  = 1'b1;
                if (sb_count == 1)         cov_sim_mid = cov_sim_mid; // dummy
                if (sb_count == 1)         cov_sim_near_empty = 1'b1;
                if (sb_count > 1 && sb_count < DEPTH - 1) cov_sim_mid = 1'b1;
            end

            // Dem chu ky ben phat bi chan
            if (in_valid && !in_ready) begin
                tx_stall_cyc <= tx_stall_cyc + 1;
            end

            // 5. Cap nhat Scoreboard
            // Kiem tra doc truoc (du lieu phai khop voi phan tu dau hang doi)
            if (out_valid && out_ready) begin
                if (sb_count == 0) begin
                    $display("[FAIL][t=%0t] Scoreboard rong nhung DUT xuat du lieu!", $time);
                    err_count++;
                end else begin
                    if (out_data !== sb_mem[sb_rd_ptr]) begin
                        $display("[FAIL][t=%0t] Sai du lieu! Nhan=0x%0h, Ky vong=0x%0h",
                                 $time, out_data, sb_mem[sb_rd_ptr]);
                        err_count++;
                    end
                    sb_rd_ptr = (sb_rd_ptr + 1) % SB_CAP;
                    sb_count--;
                    total_rx++;
                end
            end

            // Ghi du lieu moi vao scoreboard
            if (in_valid && in_ready) begin
                sb_mem[sb_wr_ptr] = in_data;
                sb_wr_ptr = (sb_wr_ptr + 1) % SB_CAP;
                sb_count++;
                total_tx++;
            end

            // Luu gia tri cho chu ky sau
            prev_in_valid  <= in_valid;
            prev_in_ready  <= in_ready;
            prev_in_data   <= in_data;
            prev_out_valid <= out_valid;
            prev_out_ready <= out_ready;
            prev_out_data  <= out_data;
            prev_rst_n     <= 1'b1;
        end
    end

    // ------------------------------------------------------------------------
    // Bo sinh so ngau nhien Xorshift32 (tuyet doi nhat quan tren moi simulator)
    // ------------------------------------------------------------------------
    int unsigned rng_state = 32'h12345678;
    function automatic int unsigned next_rand();
        rng_state ^= (rng_state << 13);
        rng_state ^= (rng_state >> 17);
        rng_state ^= (rng_state << 5);
        return rng_state;
    endfunction

    // Ham sinh du lieu & dieu khien phia phat / nhan tuan thu valid/ready
    logic [WIDTH-1:0] next_data_val;
    int burst_cnt = 0;
    int in_burst  = 1;

    task automatic step_cycle(input bit drive_valid, input bit drive_ready, input logic [WIDTH-1:0] data_in);
        @(negedge clk);
        // Phia phat: chi duoc doi valid/data neu chu ky truoc khong bi stall
        if (!(in_valid && !in_ready)) begin
            in_valid = drive_valid;
            in_data  = data_in;
        end
        out_ready = drive_ready;
        @(posedge clk);
        #1; // Cho logic to hop on dinh sau canh clock
    endtask

    // ------------------------------------------------------------------------
    // Kich ban kiem thu chinh
    // ------------------------------------------------------------------------
    initial begin
        void'($value$plusargs("P_TX=%d", p_tx_valid));
        void'($value$plusargs("P_RX=%d", p_rx_ready));
        void'($value$plusargs("CYCLES=%d", num_cycles));
        void'($value$plusargs("SEED=%d", seed));
        void'($value$plusargs("BURST=%d", burst_mode));
        void'($value$plusargs("BURST_LEN=%d", burst_len));
        void'($value$plusargs("IDLE_LEN=%d", idle_len));
        rng_state = (seed == 0) ? 32'hACE1_1234 : seed;

        if ($test$plusargs("VCD")) begin
            $dumpfile("sim/fifo.vcd");
            $dumpvars(0, tb_fifo);
        end

        // Khoi tao
        rst_n         = 1'b0;
        in_valid      = 1'b0;
        in_data       = '0;
        out_ready     = 1'b0;
        next_data_val = 'h1;

        repeat (4) @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // --------------------------------------------------------------------
        // Pha 1: Kiem tra co huong cac trang thai bien (Directed Tests)
        // --------------------------------------------------------------------
        if (burst_mode == 0) begin
            $display("=== Pha 1: Kiem tra co huong trang thai bien (DEPTH=%0d, WIDTH=%0d, USE_COUNTER=%0d) ===",
                     DEPTH, WIDTH, USE_COUNTER);

            // 1a. Kiem tra rong ban dau
            step_cycle(1'b0, 1'b0, '0);

            // 1b. Ghi + doc dong thoi khi gan rong (count == 1)
            step_cycle(1'b1, 1'b0, 8'hA1); // Nap 1 phan tu -> count = 1
            step_cycle(1'b1, 1'b1, 8'hA2); // Ghi + doc cung luc tai count = 1
            step_cycle(1'b0, 1'b1, '0);    // Doc not -> ve rong

            // 1c. Nap day FIFO den DEPTH - 1, sau do ghi + doc dong thoi khi gan day
            for (int i = 0; i < DEPTH - 1; i++) begin
                step_cycle(1'b1, 1'b0, i[WIDTH-1:0] + 8'h10);
            end
            // Bay gio count == DEPTH - 1: thuc hien ghi + doc dong thoi
            step_cycle(1'b1, 1'b1, 8'hEE);

            // 1d. Nap them 1 phan tu cho day han (full == 1)
            step_cycle(1'b1, 1'b0, 8'hFF);
            // Thu giu in_valid=1 khi dang full (kiem tra stall & giao thuc)
            step_cycle(1'b1, 1'b0, 8'h55);
            step_cycle(1'b1, 1'b0, 8'h55);

            // 1e. Xa sach FIFO ve rong
            for (int i = 0; i < DEPTH + 2; i++) begin
                step_cycle(1'b0, 1'b1, '0);
            end
        end

        // --------------------------------------------------------------------
        // Pha 2: Kiem chung ngau nhien (Constrained Random / Burst)
        // --------------------------------------------------------------------
        $display("=== Pha 2: Kiem chung ngau nhien (%0d chu ky, P_TX=%0d%%, P_RX=%0d%%, BURST=%0d, SEED=%0d) ===",
                 num_cycles, p_tx_valid, p_rx_ready, burst_mode, seed);

        for (int c = 0; c < num_cycles; c++) begin
            bit want_tx;
            bit want_rx;
            int unsigned r_tx;
            int unsigned r_rx;

            r_tx = next_rand() % 100;
            r_rx = next_rand() % 100;

            if (burst_mode == 1) begin
                if (in_burst) begin
                    want_tx = 1'b1;
                    burst_cnt++;
                    if (burst_cnt >= burst_len) begin
                        in_burst  = 0;
                        burst_cnt = 0;
                    end
                end else begin
                    want_tx = 1'b0;
                    burst_cnt++;
                    if (burst_cnt >= idle_len) begin
                        in_burst  = 1;
                        burst_cnt = 0;
                    end
                end
            end else begin
                want_tx = (r_tx < p_tx_valid);
            end

            want_rx = (r_rx < p_rx_ready);
            next_data_val = total_tx[WIDTH-1:0] + {{(WIDTH-1){1'b0}}, 1'b1};

            step_cycle(want_tx, want_rx, next_data_val);
        end

        // Xa het du lieu con lai trong FIFO
        for (int i = 0; i < DEPTH + 4; i++) begin
            step_cycle(1'b0, 1'b1, '0);
        end

        // --------------------------------------------------------------------
        // Bao cao ket qua
        // --------------------------------------------------------------------
        $display("----------------------------------------------------------------");
        $display("Ket qua mo phong (DEPTH=%0d, WIDTH=%0d, USE_COUNTER=%0d):", DEPTH, WIDTH, USE_COUNTER);
        $display("  Tong chu ky        : %0d", total_cycles);
        $display("  Tong giao dich ghi : %0d", total_tx);
        $display("  Tong giao dich doc : %0d", total_rx);
        $display("  Chu ky phat bi chan: %0d", tx_stall_cyc);
        $display("  Thong luong (tx/ck): %0.4f", real'(total_tx) / real'(total_cycles));
        $display("  Do phu bien        : empty=%b, full=%b, sim_near_empty=%b, sim_near_full=%b",
                 cov_empty, cov_full, cov_sim_near_empty, cov_sim_near_full);
        $display("  So loi             : %0d", err_count);
        $display("----------------------------------------------------------------");

        if (err_count != 0 || total_tx != total_rx || sb_count != 0) begin
            $display("STATUS: FAILED");
            $fatal(1, "Testbench phat hien loi!");
        end else if (burst_mode == 0 && !(cov_empty && cov_full && cov_sim_near_empty && cov_sim_near_full)) begin
            $display("STATUS: FAILED (Chua phu het cac trang thai bien!)");
            $fatal(1, "Thieu do phu trang thai bien!");
        end else begin
            $display("STATUS: PASSED");
        end

        $finish;
    end

endmodule
