# Đề tài 7: FIFO đồng bộ và giao thức valid/ready

## Cấu trúc thư mục
- `rtl/`: Mã nguồn SystemVerilog (`fifo_sync.sv`, `top.sv`) hỗ trợ cả 2 phương án PPA (`USE_COUNTER=0` và `USE_COUNTER=1`).
- `tb/`: Testbench tự kiểm tra (`tb_fifo.sv`) kèm scoreboard, assertions bắt buộc và phủ trạng thái biên.
- `sw/`:
  - `sim_main.cpp`: Phần cứng ảo Verilator hiển thị biểu đồ độ đầy FIFO theo thời gian trên terminal.
  - `golden_model.py`: Mô hình vàng Python và quét thông lượng.
  - `vcd_toggle.py`: Đếm số bit đảo trạng thái trung bình mỗi chu kỳ từ file VCD.
  - `run_experiments.py`: Script chạy thí nghiệm bắt buộc (`DEPTH = 2..32`) và vẽ đồ thị.
- `sim/`: Thư mục chứa file biên dịch mô phỏng và `.vcd`.
- `doc/`: Đặc tả 1 trang (`spec_1page.md`), báo cáo 12 chương (`report.md`) và đồ thị thí nghiệm.
- `Makefile`: Hỗ trợ `make sim`, `make synth`, `make demo`, `make exp`, `make power`.

## Lệnh chạy nhanh (Ubuntu 24.04 / WSL2)
```bash
make sim
make synth SKY130_LIB=/duong/dan/sky130.lib
make demo
make exp
make power
```
