#!/usr/bin/env python3
"""
Dem so bit dao trang thai trung binh moi chu ky tu file VCD.
Dung cho bao cao PPA (muc uoc luong cong suat dong qua hoat dong chuyen mach).
"""

import argparse
import re


def count_vcd_toggles(vcd_path: str, clk_name: str = "clk"):
    id_width = {}
    id_val = {}
    clk_ids = set()

    in_defs = True
    total_toggles = 0
    clk_edges = 0
    prev_clk = None

    with open(vcd_path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue

            if in_defs:
                if line.startswith("$var"):
                    parts = line.split()
                    # $var wire 8 ! in_data [7:0] $end
                    if len(parts) >= 5:
                        width = int(parts[2])
                        sym_id = parts[3]
                        name = parts[4]
                        id_width[sym_id] = width
                        if name == clk_name:
                            clk_ids.add(sym_id)
                elif line.startswith("$enddefinitions"):
                    in_defs = False
                continue

            if line.startswith("#") or line.startswith("$"):
                continue

            # Gia tri don bit: 0!, 1!, x!, z!
            if line[0] in ("0", "1", "x", "X", "z", "Z"):
                val = line[0]
                sym_id = line[1:]
                if sym_id in clk_ids:
                    if prev_clk == "0" and val == "1":
                        clk_edges += 1
                    prev_clk = val
                    continue
                old = id_val.get(sym_id)
                if old is not None and old != val and val in ("0", "1") and old in ("0", "1"):
                    total_toggles += 1
                id_val[sym_id] = val

            # Gia tri vector: b1010 !
            elif line[0] in ("b", "B"):
                parts = line[1:].split()
                if len(parts) == 2:
                    bits, sym_id = parts
                    w = id_width.get(sym_id, len(bits))
                    bits = bits.zfill(w)
                    old = id_val.get(sym_id)
                    if old is not None:
                        # Dem so bit thay doi giua old va bits
                        for a, b in zip(old, bits):
                            if a != b and a in ("0", "1") and b in ("0", "1"):
                                total_toggles += 1
                    id_val[sym_id] = bits

    toggles_per_cycle = (total_toggles / clk_edges) if clk_edges > 0 else 0.0
    return {
        "vcd": vcd_path,
        "signals": len(id_width),
        "clk_edges": clk_edges,
        "total_toggles": total_toggles,
        "toggles_per_cycle": toggles_per_cycle,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Dem so bit dao moi chu ky tu file VCD")
    parser.add_argument("vcd_file", help="Duong dan file VCD")
    parser.add_argument("--clk", default="clk", help="Ten tin hieu clock (mac dinh: clk)")
    args = parser.parse_args()

    res = count_vcd_toggles(args.vcd_file, args.clk)
    print(f"File VCD         : {res['vcd']}")
    print(f"So tin hieu      : {res['signals']}")
    print(f"So chu ky clock  : {res['clk_edges']}")
    print(f"Tong so bit dao  : {res['total_toggles']}")
    print(f"Bit dao / chu ky : {res['toggles_per_cycle']:.4f}")
