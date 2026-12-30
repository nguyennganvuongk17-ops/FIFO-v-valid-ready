# Đặc tả kỹ thuật 1 trang — Đề 7: FIFO và giao thức valid/ready

## 1. Mục tiêu và chức năng
Thiết kế khối **FIFO đồng bộ tham số hóa** (`fifo_sync`) làm bộ đệm trung gian giữa hai khối chạy ở tốc độ khác nhau (hoặc có độ trễ xử lý biến thiên), sử dụng **giao thức bắt tay `valid/ready`** ở cả phía ghi (upstream) và phía đọc (downstream). Ngõ ra hoạt động theo kiểu **First-Word Fall-Through (FWFT)** để giảm độ trễ đọc xuống 0 chu kỳ khi FIFO không rỗng.

## 2. Clock và Reset
- **`clk`**: Clock hệ thống, tích cực cạnh lên (`posedge`), tần số giả định 50 MHz (chu kỳ 20 ns).
- **`rst_n`**: Reset đồng bộ, tích cực mức thấp (`0`). Khi `rst_n == 0` tại cạnh lên `clk`, các con trỏ và bộ đếm về `0` (`empty = 1`, `full = 0`, `count = 0`).

## 3. Bảng tham số

| Tên tham số | Giá trị mặc định | Phạm vi hợp lệ | Ý nghĩa |
| :--- | :---: | :--- | :--- |
| `WIDTH` | `8` | Số nguyên $\ge 1$ | Độ rộng dữ liệu (bit) |
| `DEPTH` | `8` | Lũy thừa của 2 ($\ge 2$) | Số phần tử tối đa của FIFO |
| `USE_COUNTER` | `0` | `0` hoặc `1` | `0`: bit dư trên con trỏ; `1`: bộ đếm `count` |
| `ADDR_W` | `$clog2(DEPTH)` | Tự tính | Số bit địa chỉ mảng nhớ |

## 4. Bảng cổng vào/ra (`top` / `fifo_sync`)

| Cổng | Hướng | Độ rộng | Tích cực | Ý nghĩa |
| :--- | :---: | :---: | :---: | :--- |
| `clk` | vào | 1 | cạnh lên | Clock hệ thống |
| `rst_n` | vào | 1 | mức thấp | Reset đồng bộ |
| `in_valid` | vào | 1 | mức cao | Phía ghi báo `in_data` hợp lệ |
| `in_ready` | ra | 1 | mức cao | FIFO sẵn sàng nhận dữ liệu (`~full`) |
| `in_data` | vào | `WIDTH` | dữ liệu | Dữ liệu đầu vào |
| `out_valid` | ra | 1 | mức cao | FIFO có dữ liệu hợp lệ ở ngõ ra (`~empty`) |
| `out_ready` | vào | 1 | mức cao | Phía đọc sẵn sàng nhận `out_data` |
| `out_data` | ra | `WIDTH` | dữ liệu | Dữ liệu ở đầu hàng đợi (`mem[rd_addr]`) |
| `full` | ra | 1 | mức cao | Cờ báo FIFO đầy (`count == DEPTH`) |
| `empty` | ra | 1 | mức cao | Cờ báo FIFO rỗng (`count == 0`) |
| `count` | ra | `ADDR_W+1` | dữ liệu | Số phần tử hiện có trong FIFO (`0..DEPTH`) |

## 5. Luật giao thức và xử lý trường hợp biên
- **Điều kiện giao dịch**: Ghi xảy ra khi `in_valid && in_ready` tại `posedge clk`; đọc xảy ra khi `out_valid && out_ready` tại `posedge clk`.
- **Luật giữ ổn định (`valid/ready`)**: Khi `valid == 1` và `ready == 0`, bên phát phải giữ nguyên cả `valid` và `data` cho đến khi `ready == 1` ở cạnh lên `clk`.
- **Khi đầy (`full == 1`)**: `in_ready = 0`, mọi yêu cầu ghi mới bị từ chối (không ghi đè bộ nhớ, không tăng `wr_ptr`).
- **Khi rỗng (`empty == 1`)**: `out_valid = 0`, mọi yêu cầu đọc (`out_ready == 1`) không làm thay đổi `rd_ptr`.
- **Ghi và đọc cùng chu kỳ**: Khi `0 < count < DEPTH`, nếu `in_valid && in_ready` và `out_valid && out_ready` cùng xảy ra tại một cạnh `clk`, phần tử cũ tại `rd_addr` được đọc ra, phần tử mới được ghi vào `wr_addr`, cả hai con trỏ tăng 1, và `count` giữ nguyên.

## 6. Giản đồ thời gian giao dịch chính
```text
clk       : _/‾\_/‾\_/‾\_/‾\_/‾\_/‾\_/‾\_/‾\_
in_valid  : ___/‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\___________
in_ready  : ‾‾‾‾‾‾‾‾‾\_______/‾‾‾‾‾‾‾‾‾‾‾‾‾‾  (0 khi FIFO full)
in_data   : ---[ D0  |  D1   |  D1   |  D2 ]  (giu D1 khi in_ready=0)
out_valid : _______/‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\__  (bat ngay sau khi ghi D0)
out_ready : ___________/‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾\__
out_data  : -------[   D0    |   D1  | D2 ]
```
