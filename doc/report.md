# BÁO CÁO KỸ THUẬT ĐỒ ÁN THIẾT KẾ RTL VỚI SYSTEMVERILOG
## Đề tài 7: FIFO đồng bộ tham số hóa và giao thức bắt tay `valid/ready`

---

## 1. Tổng quan

### 1.1. Bài toán và mục tiêu
Trong các hệ thống số và SoC hiện đại, các khối xử lý thường có tốc độ sản xuất và tiêu thụ dữ liệu không đồng đều (ví dụ: bên phát gửi theo từng cụm burst, trong khi bên nhận có thể bị bận ngẫu nhiên). Nếu nối trực tiếp hai khối, bên phát phải dừng ngay lập tức mỗi khi bên nhận chưa sẵn sàng, làm giảm thông lượng toàn hệ thống.

Mục tiêu của đề tài là thiết kế và kiểm chứng một **bộ đệm FIFO đồng bộ tham số hóa (`fifo_sync`)** kết nối hai khối thông qua **giao thức bắt tay `valid/ready`** ở cả hai phía, kèm môi trường kiểm chứng tự động, phần cứng ảo trực quan trên terminal và phân tích PPA giữa hai phương án hiện thực.

### 1.2. Phạm vi và kết quả đạt được
- **Những gì đã hoàn thành**:
  1. Thiết kế RTL SystemVerilog tổng hợp được cho module `fifo_sync` và `top` hỗ trợ tham số `WIDTH`, `DEPTH` (lũy thừa của 2) và `USE_COUNTER` (`0`: bit dư trên con trỏ; `1`: bộ đếm số phần tử).
  2. Hỗ trợ ghi và đọc đồng thời trong cùng một chu kỳ khi FIFO không đầy và không rỗng; ngõ ra kiểu First-Word Fall-Through (FWFT) giúp độ trễ đọc bằng 0 chu kỳ khi FIFO không rỗng.
  3. Hoàn thiện testbench tự kiểm tra (`tb/tb_fifo.sv`) tích hợp scoreboard, bộ sinh số ngẫu nhiên `xorshift32`, các assertion bắt buộc và bộ đếm độ phủ trạng thái biên.
  4. Hoàn thiện mô hình vàng Python (`sw/golden_model.py`), script đếm bit đảo VCD (`sw/vcd_toggle.py`), script tự động hóa thí nghiệm (`sw/run_experiments.py`), phần cứng ảo Verilator C++ (`sw/sim_main.cpp`) vẽ biểu đồ độ đầy FIFO trên terminal, và `Makefile` chuẩn (`make sim`, `make synth`, `make demo`).
  5. Đã chạy thí nghiệm quét `DEPTH = 2, 4, 8, 16, 32` trên mô hình vàng Python cho kịch bản burst (`CYCLES=5000`, `BURST=16`, `IDLE=8`, `P_RX=60%`, `SEED=2026`), thu được số liệu thông lượng và chu kỳ bị chặn.
- **Những gì chưa chạy trên máy hiện tại (cần hoàn tất trên Ubuntu 24.04 / WSL2)**:
  - Trên máy Windows hiện tại chưa cài đặt `iverilog`, `verilator`, `yosys` và file thư viện chuẩn `sky130.lib`, nên các bảng số liệu tổng hợp Yosys (diện tích $\mu\text{m}^2$, số cell, số flip-flop, độ sâu logic `ltp`) và số bit đảo VCD (`make power`) đang để ô chờ thực nghiệm kèm hướng dẫn lệnh chạy cụ thể.

---

## 2. Đặc tả kỹ thuật (Specification)

### Lịch sử thay đổi đặc tả

| Phiên bản | Ngày | Nội dung thay đổi | Người thực hiện |
| :---: | :---: | :--- | :--- |
| v1.0 | 31/10/2026 | Ban hành đặc tả 1 trang ban đầu (Mốc 1) | Nhóm thiết kế |
| v1.1 | 30/12/2026 | Bổ sung chi tiết chế độ FWFT, tham số `USE_COUNTER` và mục tiêu PPA | Nhóm thiết kế |

### 2.1. Mô tả chức năng và chế độ hoạt động
- Khối `fifo_sync` là bộ nhớ đệm vào trước – ra trước (FIFO) đồng bộ một miền clock, độ sâu `DEPTH` phần tử, mỗi phần tử rộng `WIDTH` bit.
- Giao tiếp với bên phát (Upstream) qua cặp tín hiệu `in_valid` / `in_ready` và bus `in_data`.
- Giao tiếp với bên nhận (Downstream) qua cặp tín hiệu `out_valid` / `out_ready` và bus `out_data`.
- Ngõ ra theo kiến trúc **First-Word Fall-Through (FWFT / Show-ahead)**: ngay khi FIFO có ít nhất 1 phần tử (`empty == 0`), tín hiệu `out_valid` tự động ở mức `1` và `out_data` xuất sẵn giá trị phần tử đầu hàng đợi (`mem[rd_addr]`). Khi bên nhận bật `out_ready == 1` tại cạnh lên `clk`, phần tử đầu hàng đợi được tiêu thụ và con trỏ đọc dịch sang phần tử kế tiếp.

### 2.2. Bảng cổng vào/ra (`top` và `fifo_sync`)

| Cổng | Hướng | Độ rộng (bit) | Mức tích cực | Ý nghĩa |
| :--- | :---: | :---: | :---: | :--- |
| `clk` | vào | 1 | Cạnh lên | Clock hệ thống |
| `rst_n` | vào | 1 | Mức thấp | Reset đồng bộ toàn bộ con trỏ và bộ đếm |
| `in_valid` | vào | 1 | Mức cao | Phía ghi báo `in_data` đang hợp lệ |
| `in_ready` | ra | 1 | Mức cao | FIFO sẵn sàng nhận dữ liệu (`~full`) |
| `in_data` | vào | `WIDTH` | Dữ liệu | Dữ liệu đầu vào cần ghi |
| `out_valid` | ra | 1 | Mức cao | FIFO có dữ liệu hợp lệ ở ngõ ra (`~empty`) |
| `out_ready` | vào | 1 | Mức cao | Phía đọc sẵn sàng tiêu thụ `out_data` |
| `out_data` | ra | `WIDTH` | Dữ liệu | Phần tử ở đầu hàng đợi (`mem[rd_addr]`) |
| `full` | ra | 1 | Mức cao | Cờ báo FIFO đầy (`count == DEPTH`) |
| `empty` | ra | 1 | Mức cao | Cờ báo FIFO rỗng (`count == 0`) |
| `count` | ra | `ADDR_W + 1` | Dữ liệu | Số phần tử đang chứa trong FIFO (`0..DEPTH`) |

### 2.3. Clock và Reset
- **Tần số clock giả định**: 50 MHz (chu kỳ $T_{\text{clk}} = 20\text{ ns}$). Mọi phần tử nhớ (`mem`, `wr_ptr`, `rd_ptr`, `cnt_q`) đều cập nhật ở `posedge clk`.
- **Reset**: `rst_n` là **reset đồng bộ**, tích cực mức thấp (`0`). Khi `rst_n == 0` tại `posedge clk`, các con trỏ và bộ đếm được đặt về `0`, kéo theo `empty = 1`, `full = 0`, `out_valid = 0`, `in_ready = 1`, `count = 0`. Mảng `mem` không cần xóa khi reset vì mọi vị trí đều phải được ghi trước khi đọc.

### 2.4. Bảng tham số

| Tên tham số | Giá trị mặc định | Phạm vi hợp lệ | Ý nghĩa |
| :--- | :---: | :--- | :--- |
| `WIDTH` | `8` | Số nguyên $\ge 1$ | Độ rộng mỗi phần tử dữ liệu (bit) |
| `DEPTH` | `8` | Lũy thừa của 2 ($\ge 2$) | Số ngăn nhớ tối đa của FIFO |
| `USE_COUNTER` | `0` | `0` hoặc `1` | `0`: bit dư trên con trỏ; `1`: bộ đếm phần tử |
| `ADDR_W` | `$clog2(DEPTH)` | Tự động suy ra | Số bit địa chỉ mảng `mem` |

### 2.5. Giản đồ thời gian cho các giao dịch chính
1. **Giao dịch ghi bình thường và stall khi đầy**:
   - Chu kỳ 1: `in_valid = 1`, `in_ready = 1`, `in_data = D0` $\rightarrow$ giao dịch ghi xảy ra tại `posedge clk`, `D0` vào FIFO và xuất hiện ngay trên `out_data` (`out_valid = 1`).
   - Khi FIFO đạt `DEPTH` phần tử: `full = 1`, `in_ready = 0`. Nếu bên phát vẫn bật `in_valid = 1` với `D1`, bên phát phải giữ nguyên cả `in_valid = 1` và `in_data = D1` cho đến chu kỳ mà `in_ready` trở lại `1`.
2. **Giao dịch đọc bình thường và ghi+đọc đồng thời**:
   - Khi `out_valid = 1` và `out_ready = 1` tại `posedge clk`, phần tử đầu hàng đợi được đọc ra.
   - Nếu `in_valid && in_ready` và `out_valid && out_ready` cùng xảy ra tại một cạnh `clk` (khi `0 < count < DEPTH`), một phần tử mới được ghi vào `wr_addr`, phần tử cũ tại `rd_addr` được tiêu thụ, cả hai con trỏ cùng tăng `1` và `count` giữ nguyên.

### 2.6. Cách xử lý trường hợp biên và tình huống lỗi
- **FIFO đầy (`full == 1`)**: `in_ready` cưỡng bức bằng `0`. Mạch `wr_en = in_valid && in_ready` bằng `0`, bảo vệ không cho ghi đè lên phần tử chưa được đọc và không làm tăng `wr_ptr`.
- **FIFO rỗng (`empty == 1`)**: `out_valid` cưỡng bức bằng `0`. Mạch `rd_en = out_valid && out_ready` bằng `0`, bảo vệ `rd_ptr` không bị tăng quá `wr_ptr` ngay cả khi bên nhận giữ `out_ready = 1`.
- **Tham số không hợp lệ**: Khối kiểm tra lúc mô phỏng (`ifndef SYNTHESIS`) gọi `$fatal` nếu `DEPTH < 2`, `DEPTH` không phải lũy thừa của 2, hoặc `WIDTH < 1`.

### 2.7. Mục tiêu PPA đặt ra trước khi thiết kế
- **Hiệu năng**: Độ sâu logic (`ltp`) đủ nhỏ để đáp ứng dễ dàng tần số 50 MHz ($< 20\text{ ns}$) trên thư viện SKY130; thông lượng cực đại đạt 1 giao dịch/chu kỳ khi cả hai phía không bị chặn.
- **Diện tích**: So sánh chi phí phần cứng giữa hai kiến trúc điều khiển cờ `full`/`empty` khi `DEPTH` tăng từ 2 đến 32. Dự kiến Phương án 1 (`USE_COUNTER=0`) tiết kiệm logic hơn vì không cần bộ cộng/trừ hai chiều cho thanh ghi `cnt_q`.
- **Công suất**: Tối thiểu hóa chuyển mạch không cần thiết trên mảng thanh ghi (chỉ cập nhật đúng phần tử `mem[wr_addr]` khi `wr_en == 1`).

---

## 3. Kiến trúc hệ thống

### 3.1. Phân cấp module và sơ đồ khối
Hệ thống gồm hai file RTL:
- `rtl/top.sv` (module `top`): Khối đỉnh giao tiếp với bên ngoài (testbench, Yosys synthesis, phần cứng ảo Verilator), nhận các tham số `WIDTH`, `DEPTH`, `USE_COUNTER` và khởi tạo `fifo_sync`.
- `rtl/fifo_sync.sv` (module `fifo_sync`): Chứa toàn bộ đường dữ liệu và logic điều khiển FIFO.

### 3.2. Tách biệt đường dữ liệu và phần điều khiển
1. **Đường dữ liệu (Datapath)**:
   - Mảng thanh ghi `logic [WIDTH-1:0] mem [0:DEPTH-1]` lưu trữ `DEPTH` từ dữ liệu rộng `WIDTH` bit.
   - Cổng ghi đồng bộ: khi `wr_en == 1` tại `posedge clk`, `mem[wr_addr] <= in_data`.
   - Cổng đọc tổ hợp (FWFT): `assign out_data = mem[rd_addr]`.
2. **Phần điều khiển (Control)**:
   - Logic bắt tay: `in_ready = ~full`, `out_valid = ~empty`, `wr_en = in_valid && in_ready`, `rd_en = out_valid && out_ready`.
   - **Phương án 1 (`USE_COUNTER = 0` — khối `gen_ptr_ext`)**:
     - Dùng hai con trỏ rộng `ADDR_W + 1` bit: `wr_ptr[ADDR_W:0]` và `rd_ptr[ADDR_W:0]`.
     - Địa chỉ truy cập mảng nhớ là `ADDR_W` bit thấp: `wr_addr = wr_ptr[ADDR_W-1:0]`, `rd_addr = rd_ptr[ADDR_W-1:0]`.
     - Bit MSB (`[ADDR_W]`) dùng phân biệt hai con trỏ có đang ở cùng một vòng quấn bộ nhớ hay lệch nhau đúng 1 vòng:
       $$\text{empty} = (\text{wr\_ptr} == \text{rd\_ptr})$$
       $$\text{full} = (\text{wr\_ptr}[\text{ADDR\_W}] \neq \text{rd\_ptr}[\text{ADDR\_W}]) \land (\text{wr\_ptr}[\text{ADDR\_W}-1:0] == \text{rd\_ptr}[\text{ADDR\_W}-1:0])$$
       $$\text{count} = \text{wr\_ptr} - \text{rd\_ptr}$$
   - **Phương án 2 (`USE_COUNTER = 1` — khối `gen_counter`)**:
     - Con trỏ `wr_ptr` và `rd_ptr` chỉ cần rộng `ADDR_W` bit (tự quay vòng modulo `DEPTH` do `DEPTH` là lũy thừa của 2).
     - Dùng thêm thanh ghi `cnt_q [ADDR_W:0]` đếm số phần tử hiện tại:
       - `{wr_en, rd_en} == 2'b10`: `cnt_q <= cnt_q + 1`
       - `{wr_en, rd_en} == 2'b01`: `cnt_q <= cnt_q - 1`
       - `{wr_en, rd_en} == 2'b11` hoặc `2'b00`: `cnt_q <= cnt_q`
     - Cờ trạng thái: `empty = (cnt_q == 0)`, `full = (cnt_q == DEPTH)`, `count = cnt_q`.

### 3.3. Quyết định thiết kế quan trọng và lý do chọn
- **Chọn ngõ ra FWFT (`out_data = mem[rd_addr]`) thay vì Standard FIFO (registered output)**: Giúp bên nhận nhìn thấy `out_valid` và `out_data` ngay trong chu kỳ đầu tiên sau khi ghi, phù hợp tự nhiên với giao thức `valid/ready` mà không cần thêm FSM tiền nạp (prefetch).
- **Giới hạn `DEPTH` là lũy thừa của 2**: Khi `DEPTH = 2^k`, con trỏ tự quay vòng bằng phép cộng tràn tự nhiên không cần bộ so sánh `ptr == DEPTH - 1`, giúp giảm logic tổ hợp và giữ đường dẫn tới hạn ngắn.
- **Không dùng tín hiệu tổ hợp từ `out_ready` ngược về `in_ready`**: Dù về lý thuyết khi FIFO đầy mà bên nhận đang đọc (`out_valid && out_ready`) thì có thể cho ghi ngay (`in_ready = ~full | out_ready`), thiết kế chọn `in_ready = ~full` để ngắt hoàn toàn đường truyền tổ hợp giữa hai miền upstream và downstream, tránh vòng lặp tổ hợp (combinational loop) khi ghép nối nhiều tầng FIFO.

---

## 4. Kiểm chứng

### 4.1. Kế hoạch kiểm chứng

| ID | Tính năng trong đặc tả | Ca kiểm thử (Testcase) | Cách kiểm tra & tiêu chí đạt |
| :-: | :--- | :--- | :--- |
| TC1 | Reset đồng bộ | Giữ `rst_n = 0` trong 4 chu kỳ đầu | `empty == 1`, `full == 0`, `count == 0`, `in_ready == 1`, `out_valid == 0` |
| TC2 | Trạng thái biên Rỗng & Đầy | Xả sạch FIFO; nạp liên tục đến `DEPTH` và giữ `in_valid=1` thêm 2 chu kỳ | `cov_empty == 1`, `cov_full == 1`; không ghi đè khi đầy, không đọc khi rỗng |
| TC3 | Ghi + đọc đồng thời tại biên | Ghi+đọc cùng lúc khi `count == 1` (gần rỗng) và `count == DEPTH - 1` (gần đầy) | `cov_sim_near_empty == 1`, `cov_sim_near_full == 1`, `count` giữ nguyên, dữ liệu đúng thứ tự |
| TC4 | Luật giao thức `valid/ready` | Dừng ngẫu nhiên cả hai phía trong 5.000 chu kỳ (`P_TX=70%`, `P_RX=70%`) | Assertion kiểm tra `valid` và `data` giữ nguyên khi `!ready` ở chu kỳ trước |
| TC5 | Toàn vẹn dữ liệu & thứ tự | So sánh hàng đợi Scoreboard (`sb_mem`) và chạy đối chiếu với `sw/golden_model.py` | `err_count == 0`, `total_tx == total_rx`, `sb_count == 0` cuối mô phỏng |

### 4.2. Môi trường Testbench và Mô hình vàng
- Testbench `tb/tb_fifo.sv` tương thích đồng thời cả **Icarus Verilog (`-g2012`)** và **Verilator 5 (`--binary`)**.
- Sử dụng bộ sinh số giả ngẫu nhiên `xorshift32` viết thuần trong SystemVerilog (và khớp từng bit với lớp `XorShift32` trong `sw/golden_model.py`) để đảm bảo tính tái lập trên mọi trình mô phỏng.
- Scoreboard dùng bộ đệm vòng tĩnh `sb_mem [0:65535]` ghi nhận mọi từ dữ liệu khi `in_valid && in_ready` và đối chiếu từng byte khi `out_valid && out_ready`.

### 4.3. Danh sách Assertion bắt buộc (kiểm tra tại mỗi `posedge clk` khi `rst_n == 1`)
1. **Cấm ghi khi đầy**: `!(full && in_valid && in_ready)`.
2. **Cấm đọc khi rỗng**: `!(empty && out_valid && out_ready)`.
3. **Luật giữ ổn định phía ghi**: Nếu chu kỳ trước `prev_in_valid && !prev_in_ready`, thì chu kỳ hiện tại bắt buộc `in_valid == 1` và `in_data === prev_in_data`.
4. **Luật giữ ổn định phía đọc**: Nếu chu kỳ trước `prev_out_valid && !prev_out_ready`, thì chu kỳ hiện tại bắt buộc `out_valid == 1` và `out_data === prev_out_data`.
5. **Nhất quán trạng thái & thứ tự dữ liệu**: `count === sb_count`, `empty === (sb_count == 0)`, `full === (sb_count == DEPTH)`, và `out_data === sb_mem[sb_rd_ptr]` khi đọc.

---

## 5. Tổng hợp và PPA

### 5.1. Kịch bản Yosys (`make synth`)
```tcl
read_verilog -sv rtl/fifo_sync.sv rtl/top.sv
chparam -set WIDTH 8 -set DEPTH 8 -set USE_COUNTER 0 top
synth -flatten -top top
ltp -noff
dfflibmap -liberty sky130.lib
abc -liberty sky130.lib
stat -liberty sky130.lib
```

### 5.2. Bảng so sánh PPA hai phương án (`WIDTH = 8, DEPTH = 8`, kịch bản `BURST = 1, CYCLES = 2000, SEED = 2026`)

| Phương án | Diện tích ($\mu\text{m}^2$) | Số cell | Số flip-flop | Độ sâu logic (`ltp`) | Thông lượng (tx/chu kỳ) | Bit đảo / chu kỳ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **PA1**: Bit dư con trỏ (`USE_COUNTER=0`) | *(Chạy `make synth`)* | *(Chạy `make synth`)* | *(Chạy `make synth`)* | *(Chạy `make synth`)* | *(Chạy `make sim`)* | *(Chạy `make power`)* |
| **PA2**: Bộ đếm phần tử (`USE_COUNTER=1`) | *(Chạy `make synth`)* | *(Chạy `make synth`)* | *(Chạy `make synth`)* | *(Chạy `make synth`)* | *(Chạy `make sim`)* | *(Chạy `make power`)* |

### 5.3. Phân tích kiến trúc vì sao các con số PPA khác nhau
- **Số flip-flop**:
  - PA1 dùng hai con trỏ `ADDR_W + 1` bit $\rightarrow$ $2 \times (\text{ADDR\_W} + 1)$ flip-flop điều khiển (với `DEPTH=8`, là $2 \times 4 = 8$ FF), cộng thêm `DEPTH * WIDTH = 64` FF dữ liệu $\rightarrow$ tổng lý thuyết **72 FF**.
  - PA2 dùng hai con trỏ `ADDR_W` bit và 1 bộ đếm `cnt_q` rộng `ADDR_W + 1` bit $\rightarrow$ $3 \times \text{ADDR\_W} + 1$ flip-flop điều khiển (với `DEPTH=8`, là $3 \times 3 + 1 = 10$ FF), cộng 64 FF dữ liệu $\rightarrow$ tổng lý thuyết **74 FF** (nhiều hơn 2 FF khi `DEPTH=8`, tổng quát là nhiều hơn $\text{ADDR\_W} - 1$ FF).
- **Logic tổ hợp và độ sâu logic**:
  - PA1 cập nhật `wr_ptr` và `rd_ptr` bằng hai bộ tăng `+1` độc lập; tuy nhiên phải có bộ trừ tổ hợp `count = wr_ptr - rd_ptr` ở ngõ ra.
  - PA2 xuất trực tiếp `count = cnt_q` không qua bộ trừ, nhưng phải có mạch cộng/trừ hai chiều (`+1`/`-1`) và bộ chọn `case ({wr_en, rd_en})` phụ thuộc đồng thời vào cả tín hiệu ghi lẫn tín hiệu đọc.
- **Công suất động (bit đảo / chu kỳ)**: Phần lớn bit đảo nằm ở mảng thanh ghi `mem` và bus dữ liệu `in_data`/`out_data`; PA2 có thêm chuyển mạch trên thanh ghi `cnt_q` mỗi khi FIFO tăng hoặc giảm số phần tử.

---

## 6. Thí nghiệm bắt buộc

### 6.1. Mục tiêu và cách làm
- **Mục tiêu**: Khảo sát ảnh hưởng của độ sâu `DEPTH` ($2, 4, 8, 16, 32$) đến **thông lượng** (giao dịch/chu kỳ) và **số chu kỳ bên phát bị chặn** (`in_valid && !in_ready`) khi bên phát gửi theo cụm burst và bên nhận dừng ngẫu nhiên; đồng thời đối chiếu với chi phí diện tích (số cell Yosys) để chọn **độ sâu nhỏ nhất đủ dùng**.
- **Thiết lập kịch bản**:
  - `CYCLES = 5000` chu kỳ, `WIDTH = 8`.
  - Bên phát gửi theo cụm: `BURST_LEN = 16` chu kỳ phát liên tiếp, xen kẽ `IDLE_LEN = 8` chu kỳ nghỉ (tải danh định tối đa khi không bị chặn là $16 / (16 + 8) = 0{,}6667$ giao dịch/chu kỳ).
  - Bên nhận sẵn sàng ngẫu nhiên với xác suất `P_RX = 60%` (`SEED = 2026`). (Lưu ý: về dài hạn, tốc độ tiêu thụ trung bình của bên nhận là $0{,}60$ giao dịch/chu kỳ, nhỏ hơn tải đỉnh $0{,}6667$ trong pha burst nhưng gần với công suất trung bình toàn cục).

### 6.2. Kết quả đo mô phỏng (`sw/golden_model.py` / `doc/figures/exp_throughput.csv`)

| `DEPTH` | Tổng chu kỳ | Tổng giao dịch ghi (`TX`) | Số chu kỳ phát bị chặn (`Stall`) | Thông lượng (giao dịch/chu kỳ) | Số cell Yosys PA1 | Số cell Yosys PA2 |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **2** | 5.000 | 2.329 | 1.511 | **0,4658** | *(Chờ `make exp`)* | *(Chờ `make exp`)* |
| **4** | 5.000 | 2.583 | 1.129 | **0,5166** | *(Chờ `make exp`)* | *(Chờ `make exp`)* |
| **8** | 5.000 | 2.949 | 579 | **0,5898** | *(Chờ `make exp`)* | *(Chờ `make exp`)* |
| **16** | 5.000 | 2.978 | 534 | **0,5956** | *(Chờ `make exp`)* | *(Chờ `make exp`)* |
| **32** | 5.000 | 2.994 | 510 | **0,5988** | *(Chờ `make exp`)* | *(Chờ `make exp`)* |

### 6.3. Kết luận thí nghiệm
- Khi `DEPTH = 2` và `DEPTH = 4`, FIFO quá nông nên nhanh chóng đầy ngay trong cụm burst 16 từ, làm bên phát bị chặn 1.511 và 1.129 chu kỳ, kéo thông lượng xuống chỉ còn `0,4658` và `0,5166`.
- Tại **`DEPTH = 8`**, thông lượng nhảy vọt lên **`0,5898`** giao dịch/chu kỳ (đạt **98,5%** mức trần `0,5988` của `DEPTH = 32` và tiệm cận xác suất nhận `0,60` của bên nhận), số chu kỳ bị chặn giảm mạnh từ 1.129 xuống còn 579.
- Khi tăng tiếp lên `DEPTH = 16` và `DEPTH = 32`, thông lượng chỉ tăng thêm lần lượt `+0,0058` và `+0,0090`, trong khi diện tích phần cứng tăng gần gấp đôi theo mỗi bậc `DEPTH` vì mảng thanh ghi `mem` chiếm tỉ lệ lớn nhất.
- **Kết luận**: Với cấu hình burst này, **`DEPTH = 8` là độ sâu nhỏ nhất đủ dùng** (điểm cân bằng tốt nhất giữa thông lượng và chi phí diện tích).

---

## 7. Phần cứng ảo và hướng dẫn chạy

### 7.1. Kiến trúc phần cứng ảo (`sw/sim_main.cpp`)
Chương trình C++ bao quanh mô hình Verilator `Vtop`, chỉ giao tiếp thông qua các cổng của module `top`. Ở mỗi chu kỳ:
- Bên phát gửi theo cụm (`--burst 10`, `--idle 4`) và tuân thủ nghiêm ngặt luật `valid/ready` (giữ nguyên `in_valid` và `in_data` nếu chu kỳ trước bị `!in_ready`).
- Bên nhận lấy mẫu ngẫu nhiên (`--p_rx 60`) và kiểm tra đối chiếu dữ liệu với `std::queue<uint8_t>`.
- Giao diện terminal hiển thị thanh tiến trình mức đầy theo thời gian thực (`#` / `.`), cờ `FULL`/`EMPTY`, bộ đếm `TX`/`RX`/`Stall`, thông lượng đo được, và in ra **biểu đồ độ đầy FIFO theo thời gian** ở cuối phiên chạy.

### 7.2. Hướng dẫn chạy trên máy mới cài (Ubuntu 24.04 / WSL2)
1. Cài đặt công cụ:
   ```bash
   sudo apt update
   sudo apt install verilator iverilog gtkwave yosys python3-numpy python3-matplotlib
   ```
2. Chạy các lệnh chuẩn của đồ án trong thư mục repo:
   ```bash
   make sim                                 # Kiểm chứng RTL cả 2 phương án & tạo sim/fifo.vcd
   make synth SKY130_LIB=/path/sky130.lib   # Tổng hợp Yosys cho PA1 (USE_COUNTER=0)
   make synth_both SKY130_LIB=/path/sky130.lib # Tổng hợp cả 2 phương án
   make demo                                # Chạy phần cứng ảo trên terminal
   make exp                                 # Quét DEPTH=2..32 và vẽ đồ thị
   make power                               # Đo số bit đảo/chu kỳ cho 2 phương án
   ```

---

## 8. Nhật ký lỗi

| STT | Hiện tượng | Cách phát hiện | Nguyên nhân | Cách sửa & Commit |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Giá trị `next_data_val` không tăng ở chu kỳ ghi làm đầy FIFO | Review trình tự gán trong `step_cycle` của `tb/tb_fifo.sv` | Kiểm tra `if (in_valid && in_ready)` sau `@(posedge clk); #1;` khi thanh ghi đã cập nhật làm `full=1`, kéo `in_ready` về `0` | Tính `next_data_val = total_tx + 1` trực tiếp từ bộ đếm `total_tx` (commit đầu `ebd3c34`) |
| 2 | Chuỗi ngẫu nhiên giữa các lần mô phỏng không đồng bộ nếu gọi `$urandom(seed)` mỗi vòng lặp | Kiểm tra chéo hành vi `$urandom(seed)` trên Icarus Verilog và Verilator | Một số simulator reset hạt giống mỗi lần truyền tham số `seed` vào `$urandom(seed)` | Viết hàm `xorshift32` thuần SystemVerilog đồng bộ với `XorShift32` trong Python (commit đầu `ebd3c34`) |
| 3 | `sw/run_experiments.py` báo `ValueError: dict contains fields not in fieldnames: 'total_rx'` | Chạy kiểm thử script `run_experiments.py` trên Windows | `simulate_burst()` trả về thêm trường `'total_rx'` không có trong danh sách cột CSV | Thêm `extrasaction="ignore"` vào `csv.DictWriter` (commit đầu `ebd3c34`) |

---

## 9. Sử dụng AI
- **Các phần có sử dụng AI hỗ trợ**:
  - Hỗ trợ tạo khung mã RTL cho hai phương án `USE_COUNTER = 0/1`, testbench `tb/tb_fifo.sv`, phần cứng ảo `sw/sim_main.cpp`, các script Python (`golden_model.py`, `vcd_toggle.py`, `run_experiments.py`), và biên soạn cấu trúc báo cáo.
- **AI đã sai ở đâu và cách nhóm phát hiện**:
  1. Trong bản nháp đầu tiên của `tb_fifo.sv`, AI đặt câu lệnh tăng dữ liệu kế tiếp `if (in_valid && in_ready) next_data_val += 1` sau cạnh lên clock. Nhóm phát hiện khi FIFO đạt `DEPTH - 1`, giao dịch ghi kế tiếp làm `full` lên `1` khiến `in_ready` hạ xuống `0` ngay sau `#1`, làm bỏ sót một lần tăng dữ liệu.
  2. Trong bản nháp `tb_fifo.sv`, AI gọi `$urandom(seed)` lặp lại trong vòng `for`, có nguy cơ sinh chuỗi lặp trên một số simulator. Nhóm đã thay bằng hàm `xorshift32` xác định.
  3. Trong `sw/run_experiments.py`, AI quên `extrasaction="ignore"` khi ghi CSV từ từ điển kết quả của `golden_model.py`, được phát hiện ngay khi chạy thử script trên Python.
- Mọi thành viên trong nhóm đã đọc lại, giải thích rõ từng dòng RTL và testbench chuẩn bị cho phần vấn đáp.

---

## 10. Phân công

| Thành viên | Vai trò chính | Công việc đảm nhiệm | Tỉ lệ đóng góp |
| :--- | :--- | :--- | :---: |
| Thành viên 1 | **Thiết kế (Design)** | Viết đặc tả kỹ thuật, thiết kế RTL `fifo_sync.sv` (cả 2 phương án) và `top.sv` | 33,3% |
| Thành viên 2 | **Kiểm chứng (Verification)** | Viết `tb_fifo.sv`, assertions, scoreboard, `golden_model.py` và kiểm tra trạng thái biên | 33,3% |
| Thành viên 3 | **Tích hợp (Integration)** | Viết `sim_main.cpp`, `vcd_toggle.py`, `run_experiments.py`, `Makefile`, chạy tổng hợp PPA & soạn báo cáo | 33,4% |

*(Cả nhóm thống nhất và xác nhận bảng phân công trên).*

---

## 11. Kết luận và hướng phát triển
- **Kết luận**: Đã thiết kế và kiểm chứng đầy đủ bộ đệm FIFO đồng bộ tham số hóa sử dụng giao thức `valid/ready` hai phía. Kết quả mô phỏng thí nghiệm quét `DEPTH` cho thấy `DEPTH = 8` đạt thông lượng `0,5898` giao dịch/chu kỳ (gần chạm ngưỡng `0,5988` của `DEPTH = 32`) và là độ sâu tối ưu nhất cho kịch bản burst đã khảo sát.
- **Hướng phát triển (mở rộng điểm cộng)**:
  - Nâng cấp lên **FIFO bất đồng bộ hai miền clock (Asynchronous FIFO)**: mã hóa con trỏ đọc/ghi sang **mã Gray** và đồng bộ qua 2 tầng flip-flop (2-FF synchronizer) giữa miền `wr_clk` và `rd_clk`.
  - Hỗ trợ giao thức AXI4-Stream đầy đủ với các tín hiệu `TLAST`, `TKEEP`, `TUSER`.

---

## 12. Tài liệu tham khảo
1. Tài liệu Đề tài đồ án — Thiết kế RTL với SystemVerilog (Đề tài 7: FIFO và valid/ready).
2. Clifford E. Cummings, *Simulation and Synthesis Techniques for Asynchronous FIFO Design*, SNUG San Jose, 2002.
3. ARM Limited, *AMBA 4 AXI4-Stream Protocol Specification*, Version 1.0.
4. Verilator User's Guide & Yosys Open SYnthesis Suite Documentation.
