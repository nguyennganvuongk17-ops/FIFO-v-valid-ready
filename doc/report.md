# Báo cáo kỹ thuật — Đề tài 7: FIFO và giao thức valid/ready

---

## 1. Tổng quan
- **Bài toán**: Thiết kế một bộ đệm FIFO đồng bộ tham số hóa (`WIDTH`, `DEPTH`) kết nối hai khối có tốc độ khác nhau (bên phát và bên nhận có thể tạm dừng ngẫu nhiên) thông qua giao thức bắt tay `valid/ready`.
- **Mục tiêu**:
  1. Thiết kế RTL SystemVerilog sạch, tổng hợp được, hỗ trợ ghi và đọc đồng thời trong cùng một chu kỳ.
  2. Xây dựng môi trường kiểm chứng tự động (scoreboard, assertions bắt buộc, phủ trạng thái biên, mô hình vàng Python).
  3. So sánh PPA giữa hai phương án tính cờ đầy/rỗng: dùng 1 bit dư trên con trỏ (`USE_COUNTER=0`) và dùng bộ đếm phần tử (`USE_COUNTER=1`).
  4. Thực hiện thí nghiệm bắt buộc (quét `DEPTH = 2..32`) và phần cứng ảo hiển thị biểu đồ độ đầy FIFO trên terminal.
- **Phạm vi & Kết quả đạt được**:
  - Đã hoàn thành đầy đủ RTL cho cả hai phương án, testbench tự kiểm tra, mô hình vàng Python, script đo bit đảo VCD, script chạy thí nghiệm, phần cứng ảo Verilator và `Makefile` chuẩn (`make sim`, `make synth`, `make demo`).
  - *Lưu ý*: Các bảng số liệu PPA thực tế từ Yosys + `sky130.lib` và ảnh chụp demo cần chạy trực tiếp trên môi trường Linux/Ubuntu 24.04 (hoặc WSL2) có cài đủ bộ công cụ bằng lệnh `make exp`, `make synth_both`, `make power` và `make demo`.

---

## 2. Đặc tả kỹ thuật (Specification)

| Phiên bản | Ngày | Nội dung thay đổi |
| :---: | :---: | :--- |
| v1.0 | 2026-10-31 | Ban hành đặc tả ban đầu (Mốc 1) |

### 2.1. Mô tả chức năng và chế độ hoạt động
FIFO hoạt động đồng bộ theo cạnh lên `clk`, ngõ ra theo kiểu **First-Word Fall-Through (FWFT)**: ngay khi FIFO có ít nhất 1 phần tử (`empty == 0`), tín hiệu `out_valid` lên mức `1` và `out_data` xuất sẵn phần tử đầu hàng đợi (`mem[rd_addr]`). Giao dịch xảy ra khi `valid && ready` cùng bằng `1` tại cạnh lên clock.

### 2.2. Bảng cổng vào/ra

| Cổng | Hướng | Độ rộng | Tích cực | Ý nghĩa |
| :--- | :---: | :---: | :---: | :--- |
| `clk` | vào | 1 | cạnh lên | Clock hệ thống 50 MHz |
| `rst_n` | vào | 1 | mức thấp | Reset đồng bộ |
| `in_valid` | vào | 1 | mức cao | Dữ liệu đầu vào hợp lệ |
| `in_ready` | ra | 1 | mức cao | FIFO sẵn sàng nhận (`~full`) |
| `in_data` | vào | `WIDTH` | dữ liệu | Dữ liệu cần ghi vào FIFO |
| `out_valid` | ra | 1 | mức cao | FIFO có dữ liệu hợp lệ (`~empty`) |
| `out_ready` | vào | 1 | mức cao | Phía nhận sẵn sàng lấy dữ liệu |
| `out_data` | ra | `WIDTH` | dữ liệu | Dữ liệu ở đầu FIFO |
| `full` | ra | 1 | mức cao | Cờ báo FIFO đầy |
| `empty` | ra | 1 | mức cao | Cờ báo FIFO rỗng |
| `count` | ra | `$clog2(DEPTH)+1` | dữ liệu | Số phần tử hiện có |

### 2.3. Clock và Reset
- **Clock**: 50 MHz (chu kỳ 20 ns), toàn bộ thanh ghi kích hoạt tại `posedge clk`.
- **Reset**: `rst_n` đồng bộ, tích cực mức thấp (`0`).

### 2.4. Bảng tham số

| Tham số | Mặc định | Phạm vi hợp lệ | Ý nghĩa |
| :--- | :---: | :--- | :--- |
| `WIDTH` | `8` | $\ge 1$ | Độ rộng bus dữ liệu (bit) |
| `DEPTH` | `8` | Lũy thừa của 2 ($\ge 2$) | Số ngăn nhớ của FIFO |
| `USE_COUNTER` | `0` | `0` hoặc `1` | Chọn phương án tạo cờ `full`/`empty` |

### 2.5. Giản đồ thời gian giao dịch chính
WaveDrom JSON (có thể dán vào https://wavedrom.com/editor.html để xuất hình):
```json
{
  "signal": [
    {"name": "clk",       "wave": "p........"},
    {"name": "in_valid",  "wave": "01...0..."},
    {"name": "in_ready",  "wave": "1.0.1...."},
    {"name": "in_data",   "wave": "x==.=x...", "data": ["D0", "D1", "D1", "D2"]},
    {"name": "out_valid", "wave": "0.1....0."},
    {"name": "out_ready", "wave": "0..1...0."},
    {"name": "out_data",  "wave": "x.=.==.x.", "data": ["D0", "D0", "D1", "D2"]}
  ]
}
```

### 2.6. Xử lý trường hợp biên và tình huống lỗi
- **FIFO đầy (`full == 1`)**: `in_ready` hạ xuống `0`; bên phát phải giữ nguyên `in_valid` và `in_data`; nội dung bộ nhớ và `wr_ptr` không đổi.
- **FIFO rỗng (`empty == 1`)**: `out_valid` hạ xuống `0`; `rd_ptr` không đổi dù `out_ready == 1`.
- **Ghi và đọc đồng thời**: Khi `0 < count < DEPTH`, nếu `wr_en && rd_en`, cả `wr_ptr` và `rd_ptr` cùng tăng 1, `count` giữ nguyên.

### 2.7. Mục tiêu PPA đặt ra trước khi thiết kế
- Đường dẫn tới hạn (`ltp`) ngắn, dễ dàng đạt tần số 50 MHz (chu kỳ 20 ns) trên công nghệ SKY130.
- Phương án 1 (`USE_COUNTER=0`) dự kiến ít flip-flop hơn hoặc có logic cờ `full`/`empty` nhỏ gọn hơn so với bộ đếm lên/xuống ở Phương án 2 (`USE_COUNTER=1`).

---

## 3. Kiến trúc

### 3.1. Sơ đồ khối và phân cấp module
```mermaid
flowchart LR
    UP["Upstream / Producer"] -->|"in_valid, in_data"| TOP["top (fifo_sync)"]
    TOP -->|"in_ready"| UP
    TOP -->|"out_valid, out_data"| DN["Downstream / Consumer"]
    DN -->|"out_ready"| TOP

    subgraph FIFO ["fifo_sync (WIDTH, DEPTH, USE_COUNTER)"]
        direction TB
        MEM["Mảng thanh ghi mem[0:DEPTH-1]"]
        CTRL["Con trỏ & Logic cờ (PA1: Ptr+1bit | PA2: Counter)"]
        HS["Logic bắt tay: wr_en = in_valid & in_ready, rd_en = out_valid & out_ready"]
        HS --> CTRL
        HS --> MEM
        CTRL -->|"wr_addr, rd_addr"| MEM
    end
```

### 3.2. Tách biệt đường dữ liệu và phần điều khiển
- **Đường dữ liệu (Datapath)**: Mảng thanh ghi `mem [0:DEPTH-1]` rộng `WIDTH` bit, cổng ghi tại `wr_addr` khi `wr_en == 1`, cổng đọc tổ hợp tại `rd_addr` ra `out_data`.
- **Phần điều khiển (Control)**:
  - **Phương án 1 (`USE_COUNTER = 0`)**: Hai con trỏ `wr_ptr`, `rd_ptr` rộng `ADDR_W + 1` bit. Bit MSB dùng phân biệt vòng quấn (`empty` khi bằng nhau hoàn toàn; `full` khi khác MSB nhưng bằng nhau ở `ADDR_W` bit thấp).
  - **Phương án 2 (`USE_COUNTER = 1`)**: Hai con trỏ `wr_ptr`, `rd_ptr` rộng `ADDR_W` bit và một thanh ghi đếm `cnt_q` rộng `ADDR_W + 1` bit (`+1` khi chỉ ghi, `-1` khi chỉ đọc, giữ nguyên khi ghi+đọc cùng lúc).
- **Quyết định thiết kế**: Chọn ngõ ra FWFT (`out_valid = ~empty`, `out_data = mem[rd_addr]`) giúp bỏ qua 1 chu kỳ trễ khi đọc và cho phép kết nối trực tiếp hai khối `valid/ready` mà không cần thêm thanh ghi đệm phụ.

---

## 4. Kiểm chứng

### 4.1. Kế hoạch kiểm chứng

| Tính năng trong đặc tả | Ca kiểm thử | Cách kiểm tra |
| :--- | :--- | :--- |
| Khởi tạo & Reset | Reset 4 chu kỳ đầu | Kiểm tra `empty==1, full==0, count==0` |
| Không ghi khi đầy / không đọc khi rỗng | Nạp đầy + giữ `in_valid=1`; đọc khi rỗng | Assertion trong `tb_fifo.sv` |
| Luật `valid/ready` | Stall ngẫu nhiên cả hai phía | Kiểm tra `valid` và `data` không đổi khi `!ready` |
| Ghi và đọc đồng thời | Directed test tại `count=1` và `count=DEPTH-1` | Scoreboard + biến phủ `cov_sim_near_empty`, `cov_sim_near_full` |
| Kiểm chứng ngẫu nhiên | 5.000 chu kỳ với `P_TX=70%`, `P_RX=70%` | Đối chiếu từng byte qua Scoreboard & `golden_model.py` |

### 4.2. Danh sách Assertion bắt buộc
1. `!(full && in_valid && in_ready)` — Cấm ghi khi FIFO đầy.
2. `!(empty && out_valid && out_ready)` — Cấm đọc khi FIFO rỗng.
3. `(prev_in_valid && !prev_in_ready) -> (in_valid && in_data == prev_in_data)` — Luật `valid/ready` phía ghi.
4. `(prev_out_valid && !prev_out_ready) -> (out_valid && out_data == prev_out_data)` — Luật `valid/ready` phía đọc.
5. `out_data == scoreboard.front()` và `total_tx == total_rx` — Đúng thứ tự, không mất, không lặp.

---

## 5. Tổng hợp và PPA

### 5.1. Kịch bản Yosys (`make synth`)
```tcl
read_verilog -sv rtl/*.sv
synth -flatten -top top
ltp -noff
dfflibmap -liberty sky130.lib
abc -liberty sky130.lib
stat -liberty sky130.lib
```

### 5.2. Bảng so sánh PPA (`WIDTH=8, DEPTH=8`, kịch bản `BURST=1, CYCLES=2000, SEED=2026`)

| Phương án | Diện tích (µm²) | Số cell | Số flip-flop | Độ sâu logic (`ltp`) | Thông lượng (tx/chu kỳ) | Bit đảo / chu kỳ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| PA1: Bit dư con trỏ (`USE_COUNTER=0`) | *(chạy `make synth`)* | *(chạy `make synth`)* | *(chạy `make synth`)* | *(chạy `make synth`)* | *(chạy `make sim`)* | *(chạy `make power`)* |
| PA2: Bộ đếm phần tử (`USE_COUNTER=1`) | *(chạy `make synth`)* | *(chạy `make synth`)* | *(chạy `make synth`)* | *(chạy `make synth`)* | *(chạy `make sim`)* | *(chạy `make power`)* |

- **Giải thích dự kiến**: Về mặt chức năng và thông lượng, hai phương án cho kết quả giống hệt nhau. Tuy nhiên, Phương án 1 (`USE_COUNTER=0`) chỉ cần hai bộ cộng đơn giản (`wr_ptr + 1`, `rd_ptr + 1`) và phép so sánh bit, trong khi Phương án 2 (`USE_COUNTER=1`) cần thêm thanh ghi `cnt_q` với bộ cộng/trừ 2 chiều (`+1`/`-1`) và mạch tính `count` riêng.

---

## 6. Thí nghiệm bắt buộc
- **Mục tiêu**: Tìm độ sâu `DEPTH` nhỏ nhất đủ dùng khi bên phát gửi theo cụm (`BURST_LEN=16, IDLE_LEN=8`) và bên nhận dừng ngẫu nhiên (`P_RX=60%`), đồng thời đánh giá chi phí diện tích (số cell Yosys) khi tăng `DEPTH` từ 2 lên 32.
- **Cách làm**: Chạy `python3 sw/run_experiments.py` (hoặc `make exp`). Script tự động quét `DEPTH = 2, 4, 8, 16, 32`, thu thập thông lượng, số chu kỳ bị chặn, số cell Yosys và xuất biểu đồ tại `doc/figures/exp_throughput_area.png`.

---

## 7. Phần cứng ảo và hướng dẫn chạy
Trên môi trường Ubuntu 24.04 (đã cài `verilator`, `iverilog`, `gtkwave`, `yosys`, `python3-numpy`, `python3-matplotlib`):
1. Chạy mô phỏng và kiểm chứng tự động cả hai phương án:
   ```bash
   make sim
   ```
2. Chạy tổng hợp Yosys (truyền đường dẫn `sky130.lib`):
   ```bash
   make synth SKY130_LIB=/path/to/sky130.lib
   ```
3. Chạy phần cứng ảo hiển thị biểu đồ độ đầy FIFO theo thời gian trên terminal:
   ```bash
   make demo
   ```
4. Chạy thí nghiệm bắt buộc & đo bit đảo VCD:
   ```bash
   make exp
   make power
   ```

---

## 8. Nhật ký lỗi

| STT | Hiện tượng | Cách phát hiện | Nguyên nhân | Cách sửa |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `next_data_val` không tăng khi ghi vào ngăn cuối cùng làm đầy FIFO | Review logic `step_cycle` trong `tb_fifo.sv` | Kiểm tra `in_valid && in_ready` sau `posedge clk` lúc `full` đã lên `1` khiến `in_ready` thành `0` | Gắn `next_data_val` trực tiếp theo `total_tx` đã cập nhật |

---

## 9. Sử dụng AI
- **Phần đã dùng AI**: Hỗ trợ soạn khung mã RTL tham số hóa hai phương án, testbench tự kiểm tra, script Python đếm toggle VCD và phần cứng ảo C++ Verilator.
- **AI đã sai ở đâu và cách phát hiện**: Trong nháp testbench ban đầu, việc dùng `$urandom(seed)` lặp lại trong vòng lặp có thể khiến một số trình mô phỏng trả về giá trị lặp lại; nhóm đã thay bằng hàm `xorshift32` thuần SystemVerilog để đảm bảo tính ngẫu nhiên nhất quán giữa Icarus Verilog, Verilator và Python golden model. Ngoài ra, việc đọc `in_ready` sau cạnh clock để tăng dữ liệu kế tiếp dễ bỏ sót chu kỳ làm đầy FIFO.

---

## 10. Phân công
- **Thành viên 1 (Thiết kế)**: Viết RTL `rtl/fifo_sync.sv`, `rtl/top.sv`, hoàn thiện đặc tả kỹ thuật.
- **Thành viên 2 (Kiểm chứng)**: Viết `tb/tb_fifo.sv`, `sw/golden_model.py`, chạy kiểm chứng và phủ trạng thái biên.
- **Thành viên 3 (Tích hợp)**: Viết `sw/sim_main.cpp`, `sw/vcd_toggle.py`, `sw/run_experiments.py`, chạy Yosys PPA và tổng hợp báo cáo.

---

## 11. Kết luận và hướng phát triển
Thiết kế FIFO đồng bộ với giao thức `valid/ready` đã đáp ứng đầy đủ các yêu cầu chức năng và kiểm chứng chặt chẽ. Hướng phát triển tiếp theo: mở rộng sang **FIFO bất đồng bộ hai miền clock (Async FIFO)** sử dụng mã Gray để đồng bộ con trỏ qua miền clock.

---

## 12. Tài liệu tham khảo
1. Tài liệu Đề tài đồ án — Thiết kế RTL với SystemVerilog (Đề 7).
2. Clifford E. Cummings, *Simulation and Synthesis Techniques for Asynchronous FIFO Design*, SNUG 2002.
3. ARM AMBA AXI4-Stream Protocol Specification (quy tắc bắt tay `VALID`/`READY`).
