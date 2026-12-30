#!/usr/bin/env python3
"""
Script chay thi nghiem bat buoc & PPA cho De 7 (FIFO & valid/ready):
1. Quet DEPTH = 2, 4, 8, 16, 32 trong che do burst + ben nhan dung ngau nhien
   (bang iverilog hoac verilator) -> do thong luong va so chu ky bi chan.
2. Neu co Yosys (+ sky130.lib neu co), tong hop DEPTH = 2, 4, 8, 16, 32 cho
   ca hai phuong an USE_COUNTER = 0 va USE_COUNTER = 1 -> lay so cell, dien tich, FF, ltp.
3. Ve do thi va luu ket qua CSV vao doc/figures/.
"""

import csv
import os
import re
import shutil
import subprocess
import sys


DEPTHS = [2, 4, 8, 16, 32]
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SIM_DIR = os.path.join(ROOT, "sim")
FIG_DIR = os.path.join(ROOT, "doc", "figures")


def run_cmd(cmd, cwd=ROOT):
    proc = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return proc.returncode, proc.stdout


def run_sim_sweep():
    has_iverilog = shutil.which("iverilog") and shutil.which("vvp")
    results = []

    if not has_iverilog:
        print("[WARN] Khong tim thay iverilog/vvp. Dung golden_model.py de mo phong so lieu.")
        sys.path.insert(0, os.path.join(ROOT, "sw"))
        from golden_model import simulate_burst
        for d in DEPTHS:
            r = simulate_burst(depth=d, cycles=5000, burst_len=16, idle_len=8, p_rx=60, seed=2026)
            results.append(r)
        return results

    os.makedirs(SIM_DIR, exist_ok=True)
    for d in DEPTHS:
        vvp_out = os.path.join(SIM_DIR, f"exp_d{d}.vvp")
        cmd_comp = [
            "iverilog", "-g2012",
            f"-Ptb_fifo.DEPTH={d}",
            "-Ptb_fifo.USE_COUNTER=0",
            "-o", vvp_out,
            "rtl/fifo_sync.sv", "rtl/top.sv", "tb/tb_fifo.sv"
        ]
        rc, out = run_cmd(cmd_comp)
        if rc != 0:
            print(f"[ERR] Bien dich DEPTH={d} that bai:\n{out}")
            continue

        cmd_run = [
            "vvp", vvp_out,
            "+BURST=1", "+BURST_LEN=16", "+IDLE_LEN=8",
            "+P_RX=60", "+CYCLES=5000", "+SEED=2026"
        ]
        rc, out = run_cmd(cmd_run)
        tx = int(re.search(r"Tong giao dich ghi\s*:\s*(\d+)", out).group(1))
        stall = int(re.search(r"Chu ky phat bi chan\s*:\s*(\d+)", out).group(1))
        tp = float(re.search(r"Thong luong \(tx/ck\)\s*:\s*([0-9.]+)", out).group(1))
        results.append({
            "depth": d,
            "cycles": 5000,
            "total_tx": tx,
            "tx_stall": stall,
            "throughput": tp,
        })
    return results


def run_yosys_sweep():
    if not shutil.which("yosys"):
        print("[WARN] Khong tim thay yosys. Bo qua buoc tong hop tu dong.")
        return []

    sky130 = os.environ.get("SKY130_LIB", "")
    has_lib = bool(sky130 and os.path.isfile(sky130))
    rows = []

    for mode in [0, 1]:
        for d in DEPTHS:
            script = [
                "read_verilog -sv rtl/fifo_sync.sv rtl/top.sv",
                f"chparam -set DEPTH {d} -set USE_COUNTER {mode} top",
                "synth -flatten -top top",
                "ltp -noff",
            ]
            if has_lib:
                script += [
                    f"dfflibmap -liberty {sky130}",
                    f"abc -liberty {sky130}",
                    f"stat -liberty {sky130}",
                ]
            else:
                script += ["stat"]

            rc, out = run_cmd(["yosys", "-q", "-p", "; ".join(script)])
            if rc != 0:
                print(f"[ERR] Yosys that bai (mode={mode}, depth={d})")
                continue

            m_cells = re.search(r"Number of cells:\s+(\d+)", out)
            m_area = re.search(r"Chip area for module '\\top':\s+([0-9.]+)", out)
            m_ltp = re.search(r"Longest topological path.*?\(length=(\d+)\)", out)
            m_dff = re.findall(r"sky130_fd_sc_hd__df\w+\s+(\d+)|\$_DFF_\w+\s+(\d+)", out)
            ff_count = sum(int(a or b) for a, b in m_dff)

            rows.append({
                "mode": mode,
                "mode_name": "PTR_EXT" if mode == 0 else "COUNTER",
                "depth": d,
                "cells": int(m_cells.group(1)) if m_cells else 0,
                "ff": ff_count,
                "area_um2": float(m_area.group(1)) if m_area else 0.0,
                "ltp": int(m_ltp.group(1)) if m_ltp else 0,
            })
    return rows


def plot_results(sim_rows, synth_rows):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("[WARN] Chua cai matplotlib, bo qua ve do thi.")
        return

    os.makedirs(FIG_DIR, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))

    # Do thi 1: Thong luong va chu ky bi chan theo DEPTH
    depths = [r["depth"] for r in sim_rows]
    tps = [r["throughput"] for r in sim_rows]
    stalls = [r["tx_stall"] for r in sim_rows]

    ax1 = axes[0]
    ax1.plot(depths, tps, marker="o", color="#1f77b4", label="Thong luong (tx/ck)")
    ax1.set_xlabel("DEPTH")
    ax1.set_ylabel("Thong luong (giao dich / chu ky)", color="#1f77b4")
    ax1.set_xticks(depths)
    ax1.grid(True, linestyle="--", alpha=0.4)

    ax1_r = ax1.twinx()
    ax1_r.plot(depths, stalls, marker="s", linestyle="--", color="#d62728", label="Chu ky bi chan")
    ax1_r.set_ylabel("So chu ky phat bi chan", color="#d62728")
    ax1.set_title("Thong luong & Stall theo DEPTH (Burst)")

    # Do thi 2: So cell Yosys theo DEPTH cho 2 phuong an
    ax2 = axes[1]
    if synth_rows:
        for mode, label, marker in [(0, "PA1: Bit du con tro", "o"), (1, "PA2: Bo dem count", "^")]:
            sub = [r for r in synth_rows if r["mode"] == mode]
            ax2.plot([r["depth"] for r in sub], [r["cells"] for r in sub], marker=marker, label=label)
        ax2.set_xlabel("DEPTH")
        ax2.set_ylabel("So cell (Yosys)")
        ax2.set_xticks(DEPTHS)
        ax2.legend()
        ax2.grid(True, linestyle="--", alpha=0.4)
        ax2.set_title("Chi phi dien tich (so cell) theo DEPTH")
    else:
        ax2.text(0.5, 0.5, "Chua co du lieu Yosys\n(Chay tren Linux/WSL2 co Yosys)",
                 ha="center", va="center", transform=ax2.transAxes)
        ax2.set_title("Chi phi dien tich theo DEPTH")

    plt.tight_layout()
    out_png = os.path.join(FIG_DIR, "exp_throughput_area.png")
    plt.savefig(out_png, dpi=150)
    print(f"[OK] Da luu do thi tai: {out_png}")


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    sim_rows = run_sim_sweep()
    synth_rows = run_yosys_sweep()

    sim_csv = os.path.join(FIG_DIR, "exp_throughput.csv")
    with open(sim_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["depth", "cycles", "total_tx", "tx_stall", "throughput"], extrasaction="ignore")
        w.writeheader()
        w.writerows(sim_rows)
    print(f"[OK] Da luu bang thong luong tai: {sim_csv}")

    if synth_rows:
        synth_csv = os.path.join(FIG_DIR, "exp_synth.csv")
        with open(synth_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["mode", "mode_name", "depth", "cells", "ff", "area_um2", "ltp"])
            w.writeheader()
            w.writerows(synth_rows)
        print(f"[OK] Da luu bang tong hop tai: {synth_csv}")

    plot_results(sim_rows, synth_rows)


if __name__ == "__main__":
    main()
