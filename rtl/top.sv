// ============================================================================
// Module: top
// Mo ta : Module dinh cho tong hop Yosys va mo phong phan cung ao Verilator.
//         Boc module fifo_sync voi cac tham so mac dinh co the ghi de khi
//         tong hop (chparam) hoac bien dich (-G...).
// ============================================================================
module top #(
    parameter int WIDTH       = 8,
    parameter int DEPTH       = 8,
    parameter int USE_COUNTER = 0,
    parameter int ADDR_W      = $clog2(DEPTH)
) (
    input  logic                 clk,
    input  logic                 rst_n,

    input  logic                 in_valid,
    output logic                 in_ready,
    input  logic [WIDTH-1:0]     in_data,

    output logic                 out_valid,
    input  logic                 out_ready,
    output logic [WIDTH-1:0]     out_data,

    output logic                 full,
    output logic                 empty,
    output logic [ADDR_W:0]      count
);

    fifo_sync #(
        .WIDTH       (WIDTH),
        .DEPTH       (DEPTH),
        .USE_COUNTER (USE_COUNTER)
    ) u_fifo (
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

endmodule
