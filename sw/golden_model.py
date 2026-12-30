#!/usr/bin/env python3
"""
Mo hinh vang (Golden Model) bang Python cho FIFO dong bo & giao thuc valid/ready.
Dung de doi chieu hanh vi, kiem tra kich ban ngau nhien/burst va uoc tinh thong luong.
"""

from collections import deque
import argparse


class XorShift32:
    def __init__(self, seed: int = 42):
        self.state = (seed if seed != 0 else 0xACE11234) & 0xFFFFFFFF

    def next(self) -> int:
        x = self.state
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= (x >> 17) & 0xFFFFFFFF
        x ^= (x << 5) & 0xFFFFFFFF
        self.state = x
        return x


class GoldenFIFO:
    def __init__(self, depth: int = 8, width: int = 8):
        if depth < 2 or (depth & (depth - 1)) != 0:
            raise ValueError(f"DEPTH ({depth}) phai la luy thua cua 2 va >= 2")
        self.depth = depth
        self.mask = (1 << width) - 1
        self.q = deque()

    @property
    def full(self) -> bool:
        return len(self.q) == self.depth

    @property
    def empty(self) -> bool:
        return len(self.q) == 0

    @property
    def in_ready(self) -> bool:
        return not self.full

    @property
    def out_valid(self) -> bool:
        return not self.empty

    @property
    def out_data(self):
        return self.q[0] if not self.empty else 0

    def step(self, in_valid: bool, in_data: int, out_ready: bool):
        wr_fire = in_valid and self.in_ready
        rd_fire = self.out_valid and out_ready
        rd_val = self.out_data if rd_fire else None

        if rd_fire:
            self.q.popleft()
        if wr_fire:
            self.q.append(in_data & self.mask)

        return wr_fire, rd_fire, rd_val


def simulate_burst(depth: int, cycles: int = 5000, burst_len: int = 16,
                   idle_len: int = 8, p_rx: int = 70, seed: int = 42):
    fifo = GoldenFIFO(depth=depth, width=8)
    rng = XorShift32(seed)

    in_valid = False
    in_data = 1
    in_burst = True
    burst_cnt = 0

    total_tx = 0
    total_rx = 0
    tx_stall = 0
    expected_q = deque()

    for _ in range(cycles):
        _ = rng.next()  # bo qua r_tx de khop thu tu voi tb_fifo.sv
        r_rx = rng.next() % 100

        if not (in_valid and not fifo.in_ready):
            if in_burst:
                in_valid = True
                burst_cnt += 1
                if burst_cnt >= burst_len:
                    in_burst = False
                    burst_cnt = 0
            else:
                in_valid = False
                burst_cnt += 1
                if burst_cnt >= idle_len:
                    in_burst = True
                    burst_cnt = 0
            in_data = (total_tx + 1) & 0xFF

        out_ready = (r_rx < p_rx)
        if in_valid and not fifo.in_ready:
            tx_stall += 1

        wr_fire, rd_fire, rd_val = fifo.step(in_valid, in_data, out_ready)
        if rd_fire:
            exp = expected_q.popleft()
            assert rd_val == exp, f"Sai du lieu: {rd_val} != {exp}"
            total_rx += 1
        if wr_fire:
            expected_q.append(in_data)
            total_tx += 1

    return {
        "depth": depth,
        "cycles": cycles,
        "total_tx": total_tx,
        "total_rx": total_rx,
        "tx_stall": tx_stall,
        "throughput": total_tx / cycles,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Golden model FIFO valid/ready")
    parser.add_argument("--cycles", type=int, default=5000)
    parser.add_argument("--burst", type=int, default=16)
    parser.add_argument("--idle", type=int, default=8)
    parser.add_argument("--p_rx", type=int, default=60)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    print(f"Golden Model Sweep (cycles={args.cycles}, burst={args.burst}, idle={args.idle}, p_rx={args.p_rx}%)")
    print(f"{'DEPTH':>5} | {'TX':>6} | {'Stall':>6} | {'Throughput':>10}")
    print("-" * 36)
    for d in [2, 4, 8, 16, 32]:
        res = simulate_burst(d, args.cycles, args.burst, args.idle, args.p_rx, args.seed)
        print(f"{d:>5} | {res['total_tx']:>6} | {res['tx_stall']:>6} | {res['throughput']:>10.4f}")
