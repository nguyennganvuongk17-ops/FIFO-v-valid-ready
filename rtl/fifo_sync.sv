// ============================================================================
// Module: fifo_sync
// Mo ta : FIFO dong bo tham so hoa voi giao thuc bat tay valid/ready hai phia
//         Ho tro 2 phuong an tinh co day/rong (chon qua tham so USE_COUNTER):
//           - USE_COUNTER = 0: Dung 1 bit du (MSB) tren con tro doc/ghi
//           - USE_COUNTER = 1: Dung bo dem so phan tu (count)
// Ghi chu: Ngo ra theo kieu First-Word Fall-Through (FWFT / show-ahead),
//          out_valid = !empty, out_data luon san sang tai mem[rd_idx].
// ============================================================================
module fifo_sync #(
    parameter int WIDTH       = 8,   // Do rong du lieu (bit)
    parameter int DEPTH       = 8,   // Do sau FIFO (bat buoc la luy thua cua 2, >= 2)
    parameter int USE_COUNTER = 0,   // 0: bit du tren con tro; 1: bo dem phan tu
    parameter int ADDR_W      = $clog2(DEPTH)
) (
    input  logic                 clk,
    input  logic                 rst_n,      // Reset dong bo, tich cuc muc thap

    // Giao tiep phia ghi (Upstream / Producer)
    input  logic                 in_valid,
    output logic                 in_ready,
    input  logic [WIDTH-1:0]     in_data,

    // Giao tiep phia doc (Downstream / Consumer)
    output logic                 out_valid,
    input  logic                 out_ready,
    output logic [WIDTH-1:0]     out_data,

    // Tin hieu trang thai
    output logic                 full,
    output logic                 empty,
    output logic [ADDR_W:0]      count
);

    // Kiem tra tham so hop le khi bien dich/mo phong
`ifndef SYNTHESIS
    initial begin
        if (DEPTH < 2 || (DEPTH & (DEPTH - 1)) != 0) begin
            $fatal(1, "fifo_sync: DEPTH (%0d) phai la luy thua cua 2 va >= 2", DEPTH);
        end
        if (WIDTH < 1) begin
            $fatal(1, "fifo_sync: WIDTH (%0d) phai >= 1", WIDTH);
        end
    end
`endif

    // Mang thanh ghi luu du lieu
    logic [WIDTH-1:0] mem [0:DEPTH-1];

    // Tin hieu bat tay noi bo: giao dich chi xay ra khi valid && ready
    logic wr_en;
    logic rd_en;

    assign in_ready  = ~full;
    assign out_valid = ~empty;

    assign wr_en = in_valid  && in_ready;
    assign rd_en = out_valid && out_ready;

    // ------------------------------------------------------------------------
    // Hai phuong an quan ly con tro & co day/rong
    // ------------------------------------------------------------------------
    generate
        if (USE_COUNTER == 0) begin : gen_ptr_ext
            // Phuong an 1: Con tro co them 1 bit du o MSB (tong cong ADDR_W+1 bit)
            logic [ADDR_W:0] wr_ptr;
            logic [ADDR_W:0] rd_ptr;

            wire [ADDR_W-1:0] wr_addr = wr_ptr[ADDR_W-1:0];
            wire [ADDR_W-1:0] rd_addr = rd_ptr[ADDR_W-1:0];

            assign empty = (wr_ptr == rd_ptr);
            assign full  = (wr_ptr[ADDR_W] != rd_ptr[ADDR_W]) &&
                           (wr_ptr[ADDR_W-1:0] == rd_ptr[ADDR_W-1:0]);
            assign count = wr_ptr - rd_ptr;
            assign out_data = mem[rd_addr];

            always_ff @(posedge clk) begin
                if (!rst_n) begin
                    wr_ptr <= '0;
                    rd_ptr <= '0;
                end else begin
                    if (wr_en) begin
                        mem[wr_addr] <= in_data;
                        wr_ptr       <= wr_ptr + {{ADDR_W{1'b0}}, 1'b1};
                    end
                    if (rd_en) begin
                        rd_ptr       <= rd_ptr + {{ADDR_W{1'b0}}, 1'b1};
                    end
                end
            end
        end else begin : gen_counter
            // Phuong an 2: Con tro ADDR_W bit + bo dem so phan tu (ADDR_W+1 bit)
            logic [ADDR_W-1:0] wr_ptr;
            logic [ADDR_W-1:0] rd_ptr;
            logic [ADDR_W:0]   cnt_q;

            localparam logic [ADDR_W:0] DEPTH_VAL = DEPTH[ADDR_W:0];

            assign empty    = (cnt_q == '0);
            assign full     = (cnt_q == DEPTH_VAL);
            assign count    = cnt_q;
            assign out_data = mem[rd_ptr];

            always_ff @(posedge clk) begin
                if (!rst_n) begin
                    wr_ptr <= '0;
                    rd_ptr <= '0;
                    cnt_q  <= '0;
                end else begin
                    if (wr_en) begin
                        mem[wr_ptr] <= in_data;
                        wr_ptr      <= wr_ptr + {{(ADDR_W-1){1'b0}}, 1'b1};
                    end
                    if (rd_en) begin
                        rd_ptr      <= rd_ptr + {{(ADDR_W-1){1'b0}}, 1'b1};
                    end

                    // Cap nhat bo dem: ghi+doc dong thoi thi giu nguyen
                    case ({wr_en, rd_en})
                        2'b10:   cnt_q <= cnt_q + {{ADDR_W{1'b0}}, 1'b1};
                        2'b01:   cnt_q <= cnt_q - {{ADDR_W{1'b0}}, 1'b1};
                        default: cnt_q <= cnt_q;
                    endcase
                end
            end
        end
    endgenerate

endmodule
