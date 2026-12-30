// ============================================================================
// File : sw/sim_main.cpp
// Mo ta: Phan cung ao Verilator cho De 7 (FIFO & valid/ready)
//        - Noi truc tiep vao cac cong cua module `top`
//        - Mo phong ben phat gui theo cum (burst) va ben nhan dung ngau nhien
//        - Hien thi bieu do do day FIFO theo thoi gian tren terminal + thong luong
// ============================================================================
#include "Vtop.h"
#include "verilated.h"

#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <queue>
#include <random>
#include <string>
#include <thread>
#include <vector>

#ifndef FIFO_DEPTH
#define FIFO_DEPTH 8
#endif

static void print_usage(const char* prog) {
    std::cout << "Su dung: " << prog << " [tuy chon]\n"
              << "  --cycles N     So chu ky mo phong (mac dinh: 80)\n"
              << "  --burst B      Do dai cum phat (mac dinh: 10)\n"
              << "  --idle I       Khoang nghi giua cac cum (mac dinh: 4)\n"
              << "  --p_rx P       Xac suat ben nhan san sang % (mac dinh: 60)\n"
              << "  --delay_ms M   Thoi gian tre moi chu ky ms (mac dinh: 40, 0 = chay nhanh)\n"
              << "  --seed S       Hat giong ngau nhien (mac dinh: 2026)\n";
}

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);

    int cycles   = 80;
    int burst_l  = 10;
    int idle_l   = 4;
    int p_rx     = 60;
    int delay_ms = 40;
    uint32_t seed = 2026;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--cycles" && i + 1 < argc) cycles = std::atoi(argv[++i]);
        else if (arg == "--burst" && i + 1 < argc) burst_l = std::atoi(argv[++i]);
        else if (arg == "--idle" && i + 1 < argc) idle_l = std::atoi(argv[++i]);
        else if (arg == "--p_rx" && i + 1 < argc) p_rx = std::atoi(argv[++i]);
        else if (arg == "--delay_ms" && i + 1 < argc) delay_ms = std::atoi(argv[++i]);
        else if (arg == "--seed" && i + 1 < argc) seed = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (arg == "--help" || arg == "-h") {
            print_usage(argv[0]);
            return 0;
        }
    }

    Vtop* top = new Vtop;
    std::mt19937 rng(seed);
    std::uniform_int_distribution<int> dist100(0, 99);
    std::queue<uint8_t> golden_q;

    // Reset dong bo 4 chu ky
    top->clk       = 0;
    top->rst_n     = 0;
    top->in_valid  = 0;
    top->in_data   = 0;
    top->out_ready = 0;

    for (int r = 0; r < 4; ++r) {
        top->clk = 0; top->eval();
        top->clk = 1; top->eval();
    }
    top->rst_n = 1;
    top->clk   = 0;
    top->eval();

    long long total_tx     = 0;
    long long total_rx     = 0;
    long long tx_stalls    = 0;
    long long full_cycles  = 0;
    long long empty_cycles = 0;
    long long err_count    = 0;

    int burst_cnt = 0;
    bool in_burst = true;
    uint8_t next_byte = 1;

    const int HIST_W = 48;
    std::vector<int> history;

    std::cout << "\n=== PHAN CUNG AO: FIFO & VALID/READY (DEPTH=" << FIFO_DEPTH << ") ===\n";
    std::cout << "Kich ban: Burst=" << burst_l << ", Idle=" << idle_l
              << ", P_rx_ready=" << p_rx << "%, Cycles=" << cycles << "\n\n";

    for (int cyc = 1; cyc <= cycles; ++cyc) {
        // 1. Chuan bi tin hieu ngo vao truoc canh len clock
        // Tuan thu luat valid/ready: chi doi in_valid/in_data neu chu ky truoc khong stall
        bool stalled_prev = (top->in_valid && !top->in_ready);
        if (!stalled_prev) {
            bool want_tx = false;
            if (in_burst) {
                want_tx = true;
                if (++burst_cnt >= burst_l) {
                    in_burst = false;
                    burst_cnt = 0;
                }
            } else {
                want_tx = false;
                if (++burst_cnt >= idle_l) {
                    in_burst = true;
                    burst_cnt = 0;
                }
            }
            top->in_valid = want_tx ? 1 : 0;
            top->in_data  = next_byte;
        }
        top->out_ready = (dist100(rng) < p_rx) ? 1 : 0;

        // Danh gia logic to hop truoc canh len (in_ready, out_valid, out_data)
        top->clk = 0;
        top->eval();

        bool wr_fire = (top->in_valid && top->in_ready);
        bool rd_fire = (top->out_valid && top->out_ready);
        bool tx_stall = (top->in_valid && !top->in_ready);

        // Kiem tra du lieu doc ra voi mo hinh vang
        if (rd_fire) {
            if (golden_q.empty()) {
                err_count++;
            } else {
                uint8_t exp = golden_q.front();
                golden_q.pop();
                if (static_cast<uint8_t>(top->out_data) != exp) {
                    err_count++;
                }
                total_rx++;
            }
        }
        if (wr_fire) {
            golden_q.push(static_cast<uint8_t>(top->in_data));
            next_byte++;
            total_tx++;
        }
        if (tx_stall) tx_stalls++;

        // 2. Canh len clock
        top->clk = 1;
        top->eval();

        int cnt = static_cast<int>(top->count);
        if (top->full)  full_cycles++;
        if (top->empty) empty_cycles++;

        history.push_back(cnt);
        if (static_cast<int>(history.size()) > HIST_W) {
            history.erase(history.begin());
        }

        // 3. Ve bieu do do day FIFO theo thoi gian tren terminal
        double throughput = static_cast<double>(total_tx) / static_cast<double>(cyc);
        int bar_len = 24;
        int filled = (cnt * bar_len) / FIFO_DEPTH;

        std::cout << "\r[Cyc " << std::setw(3) << cyc << "/" << cycles << "] "
                  << "Muc day: [";
        for (int b = 0; b < bar_len; ++b) {
            std::cout << (b < filled ? '#' : '.');
        }
        std::cout << "] " << std::setw(2) << cnt << "/" << FIFO_DEPTH << " "
                  << (top->full ? "FULL " : (top->empty ? "EMPTY" : "OK   "))
                  << " | TX:" << std::setw(3) << total_tx
                  << " RX:" << std::setw(3) << total_rx
                  << " | Stall:" << std::setw(3) << tx_stalls
                  << " | TP:" << std::fixed << std::setprecision(3) << throughput
                  << " tx/ck" << std::flush;

        if (delay_ms > 0) {
            std::this_thread::sleep_for(std::chrono::milliseconds(delay_ms));
        }
    }

    // In bieu do lich su do day FIFO theo thoi gian (hang doc = muc day, cot ngang = thoi gian)
    std::cout << "\n\n--- BIEU DO DO DAY FIFO THEO THOI GIAN (" << history.size() << " chu ky cuoi) ---\n";
    for (int level = FIFO_DEPTH; level >= 1; --level) {
        std::cout << std::setw(2) << level << " | ";
        for (int v : history) {
            std::cout << (v >= level ? '*' : ' ');
        }
        std::cout << "\n";
    }
    std::cout << " 0 +-";
    for (size_t i = 0; i < history.size(); ++i) std::cout << '-';
    std::cout << "-> t (chu ky)\n";

    double final_tp = static_cast<double>(total_tx) / static_cast<double>(cycles);
    std::cout << "\n--- TONG KET DEMO ---\n";
    std::cout << "  Tong chu ky        : " << cycles << "\n";
    std::cout << "  Tong giao dich ghi : " << total_tx << "\n";
    std::cout << "  Tong giao dich doc : " << total_rx << "\n";
    std::cout << "  Chu ky bi chan     : " << tx_stalls << "\n";
    std::cout << "  Chu ky FULL / EMPTY: " << full_cycles << " / " << empty_cycles << "\n";
    std::cout << "  Thong luong do duoc: " << std::fixed << std::setprecision(4) << final_tp << " giao dich/chu ky\n";
    std::cout << "  Loi doi chieu      : " << err_count << "\n";

    top->final();
    delete top;
    return (err_count == 0) ? 0 : 1;
}
