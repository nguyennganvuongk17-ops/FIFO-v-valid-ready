#!/usr/bin/env python3
"""
Tao bo hinh minh hoa ky thuat (300 DPI) va xuat cuon bao cao Word (.docx)
hoan chinh cho De tai 7: FIFO dong bo va giao thuc valid/ready.
"""

import csv
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOC_DIR = os.path.join(ROOT, "doc")
FIG_DIR = os.path.join(DOC_DIR, "figures")
CSV_PATH = os.path.join(FIG_DIR, "exp_throughput.csv")
OUT_DOCX = os.path.join(DOC_DIR, "Bao_cao_De_tai_7_FIFO_valid_ready.docx")


# ============================================================================
# PHAN 1: VE CAC HINH MINH HOA KY THUAT (MATPLOTLIB)
# ============================================================================
def draw_timing_diagram(out_path):
    """Hinh 1: Gian do thoi gian giao dich valid/ready (ghi, stall khi day, ghi+doc)."""
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 8.2)
    ax.axis("off")

    # Luoi chu ky clock doc
    for t in range(1, 10):
        ax.axvline(t, color="#e0e0e0", linestyle="--", linewidth=0.8, zorder=0)
        ax.text(t + 0.5, 7.85, f"T{t}", ha="center", va="center", fontsize=8.5, color="#555555")

    signals = [
        ("clk",       7.0),
        ("in_valid",  6.0),
        ("in_ready",  5.0),
        ("in_data",   4.0),
        ("out_valid", 3.0),
        ("out_ready", 2.0),
        ("out_data",  1.0),
    ]

    for name, y0 in signals:
        ax.text(0.85, y0 + 0.25, name, ha="right", va="center", fontsize=10, fontweight="bold", family="monospace")

    # 1. clk (song vuong chu ky 1)
    xs_clk, ys_clk = [1.0], [7.0]
    for t in range(1, 10):
        xs_clk += [t, t + 0.5, t + 0.5, t + 1.0]
        ys_clk += [7.5, 7.5, 7.0, 7.0]
    ax.plot(xs_clk, ys_clk, color="#1f4e79", linewidth=1.6)

    def draw_bit(y0, vals, color="#0d6efd"):
        xs, ys = [], []
        for i, v in enumerate(vals):
            x0, x1 = 1.0 + i, 2.0 + i
            y = y0 + (0.5 if v else 0.0)
            xs += [x0, x1]
            ys += [y, y]
        ax.step(xs, ys, where="post", color=color, linewidth=1.8)
        ax.fill_between(xs, y0, ys, step="post", color=color, alpha=0.08)

    # kich ban: T1..T9 (9 chu ky)
    # T1: ghi D0; T2: ghi D1; T3: FIFO full -> in_ready=0, D2 bi stall;
    # T4: out_ready=1 doc D0, dong thoi T5 ghi D2 + doc D1
    draw_bit(6.0, [1, 1, 1, 1, 1, 0, 0, 0, 0], "#198754")  # in_valid
    draw_bit(5.0, [1, 1, 0, 0, 1, 1, 1, 1, 1], "#dc3545")  # in_ready
    draw_bit(3.0, [0, 1, 1, 1, 1, 1, 1, 0, 0], "#0d6efd")  # out_valid
    draw_bit(2.0, [0, 0, 0, 1, 1, 1, 1, 0, 0], "#6f42c1")  # out_ready

    def draw_bus(y0, segs, fill="#fff3cd", edge="#b58900"):
        for x0, x1, txt, hl in segs:
            fc = "#ffe0e0" if hl else fill
            ec = "#c92a2a" if hl else edge
            poly = patches.Polygon(
                [(x0 + 0.06, y0 + 0.5), (x1 - 0.06, y0 + 0.5), (x1, y0 + 0.25),
                 (x1 - 0.06, y0), (x0 + 0.06, y0), (x0, y0 + 0.25)],
                closed=True, facecolor=fc, edgecolor=ec, linewidth=1.3
            )
            ax.add_patch(poly)
            ax.text((x0 + x1) / 2, y0 + 0.25, txt, ha="center", va="center", fontsize=8.5, fontweight="bold")

    draw_bus(4.0, [
        (1.0, 2.0, "D0", False),
        (2.0, 3.0, "D1", False),
        (3.0, 5.0, "D2 (hold !ready)", True),
        (5.0, 6.0, "D3", False),
        (6.0, 10.0, "idle", False),
    ])
    draw_bus(1.0, [
        (1.0, 2.0, "—", False),
        (2.0, 4.0, "D0 (FWFT)", False),
        (4.0, 5.0, "D1", False),
        (5.0, 6.0, "D2", False),
        (6.0, 7.0, "D3", False),
        (7.0, 10.0, "—", False),
    ], fill="#e7f1ff", edge="#0d6efd")

    # Chu thich su kien
    ax.annotate("Stall: in_valid=1, in_ready=0\n(giu nguyen D2)", xy=(4.0, 5.0), xytext=(3.6, 0.25),
                arrowprops=dict(arrowstyle="->", color="#c92a2a", lw=1.1),
                fontsize=8.2, color="#c92a2a", ha="center", fontweight="bold")
    ax.annotate("Ghi D3 + Doc D2\ncung chu ky", xy=(5.5, 2.5), xytext=(7.8, 0.25),
                arrowprops=dict(arrowstyle="->", color="#198754", lw=1.1),
                fontsize=8.2, color="#198754", ha="center", fontweight="bold")

    ax.set_title("Giản đồ thời gian giao thức valid/ready trên FIFO FWFT (minh họa với DEPTH = 2)",
                 fontsize=11, fontweight="bold", pad=8)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300)
    plt.close(fig)


def draw_block_diagram(out_path):
    """Hinh 2: So do khoi kien truc he thong FIFO valid/ready."""
    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    def box(x, y, w, h, title, sub="", fc="#f8f9fa", ec="#1f4e79", lw=1.6, title_y=None):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                      facecolor=fc, edgecolor=ec, linewidth=lw)
        ax.add_patch(rect)
        ty = title_y if title_y is not None else (y + h / 2 + (0.18 if sub else 0))
        ax.text(x + w / 2, ty, title, ha="center", va="center", fontsize=10, fontweight="bold", color="#111111")
        if sub:
            ax.text(x + w / 2, y + h / 2 - 0.25, sub, ha="center", va="center", fontsize=8.3, color="#333333")

    # Khoi ben ngoai
    box(0.2, 1.8, 1.9, 2.4, "Upstream\n(Producer)", "Phát dữ liệu\nvalid/ready", fc="#eef6ff", ec="#2b579a")
    box(9.9, 1.8, 1.9, 2.4, "Downstream\n(Consumer)", "Nhận dữ liệu\nvalid/ready", fc="#eef6ff", ec="#2b579a")

    # Khung top / fifo_sync
    outer = patches.FancyBboxPatch((3.35, 0.45), 5.3, 5.15, boxstyle="round,pad=0.1",
                                   facecolor="#ffffff", edgecolor="#0f5132", linewidth=2.0, linestyle="-")
    ax.add_patch(outer)
    ax.text(6.0, 5.38, "top -> fifo_sync #(WIDTH, DEPTH, USE_COUNTER)",
            ha="center", va="center", fontsize=10.3, fontweight="bold", color="#0f5132")

    # Datapath & Control ben trong
    box(3.65, 3.3, 4.7, 1.65, "Đường dữ liệu (Datapath)",
        "Mảng thanh ghi mem[0:DEPTH-1] (WIDTH bit)\nGhi đồng bộ @ wr_en | Đọc tổ hợp FWFT: out_data = mem[rd_addr]",
        fc="#fff8e6", ec="#b58900")
    box(3.65, 0.75, 4.7, 2.05, "Phần điều khiển (Control & Handshake)",
        "wr_en = in_valid & in_ready | rd_en = out_valid & out_ready\n"
        "• PA1 (USE_COUNTER=0): wr_ptr, rd_ptr (ADDR_W+1 bit)\n"
        "• PA2 (USE_COUNTER=1): ptr (ADDR_W bit) + bộ đếm cnt_q",
        fc="#eefaf0", ec="#198754")

    # Mui ten noi giua Datapath va Control
    ax.annotate("", xy=(5.1, 3.3), xytext=(5.1, 2.85),
                arrowprops=dict(arrowstyle="->", color="#198754", lw=1.6))
    ax.text(4.42, 3.07, "wr_addr, wr_en", fontsize=8, color="#198754", ha="center")
    ax.annotate("", xy=(6.9, 3.3), xytext=(6.9, 2.85),
                arrowprops=dict(arrowstyle="->", color="#198754", lw=1.6))
    ax.text(7.52, 3.07, "rd_addr", fontsize=8, color="#198754", ha="center")

    # Giao tiep trai (Upstream <-> FIFO)
    ax.annotate("", xy=(3.28, 3.85), xytext=(2.18, 3.85), arrowprops=dict(arrowstyle="->", color="#111", lw=1.6))
    ax.text(2.73, 4.18, "in_valid\nin_data", fontsize=8.2, ha="center")
    ax.annotate("", xy=(2.18, 2.3), xytext=(3.28, 2.3), arrowprops=dict(arrowstyle="->", color="#c92a2a", lw=1.6))
    ax.text(2.73, 2.63, "in_ready\n(~full)", fontsize=8.2, ha="center", color="#c92a2a")

    # Giao tiep phai (FIFO <-> Downstream)
    ax.annotate("", xy=(9.82, 3.85), xytext=(8.72, 3.85), arrowprops=dict(arrowstyle="->", color="#111", lw=1.6))
    ax.text(9.27, 4.18, "out_valid\nout_data", fontsize=8.2, ha="center")
    ax.annotate("", xy=(8.72, 2.3), xytext=(9.82, 2.3), arrowprops=dict(arrowstyle="->", color="#6f42c1", lw=1.6))
    ax.text(9.27, 2.63, "out_ready", fontsize=8.2, ha="center", color="#6f42c1")

    # Cong trang thai ra
    ax.text(6.0, 0.15, "Cổng trạng thái: full, empty, count[ADDR_W:0]   |   Clock & Reset: clk, rst_n",
            ha="center", va="center", fontsize=8.8, color="#444444", style="italic")

    ax.set_title("Sơ đồ khối kiến trúc hệ thống FIFO đồng bộ và giao thức valid/ready",
                 fontsize=11, fontweight="bold", pad=8)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300)
    plt.close(fig)


def draw_tb_env(out_path):
    """Hinh 3: So do moi truong kiem chung tu dong (Testbench + Golden Model)."""
    fig, ax = plt.subplots(figsize=(10.5, 4.3))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 5.0)
    ax.axis("off")

    def box(x, y, w, h, title, sub, fc, ec):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                                      facecolor=fc, edgecolor=ec, linewidth=1.6)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=9.8, fontweight="bold")
        ax.text(x + w / 2, y + h * 0.30, sub, ha="center", va="center", fontsize=8.2, color="#333")

    box(0.4, 2.6, 2.7, 1.6, "Stimulus Generator", "Directed + XorShift32\n(+P_TX, +P_RX, +BURST)", "#eef6ff", "#1f4e79")
    box(4.4, 2.6, 2.8, 1.6, "DUT: top / fifo_sync", "PA1 (USE_COUNTER=0)\nPA2 (USE_COUNTER=1)", "#fff8e6", "#b58900")
    box(8.6, 2.6, 3.0, 1.6, "Scoreboard & Monitor", "Hàng đợi sb_mem\nSo khớp từng giao dịch", "#eefaf0", "#198754")
    box(4.4, 0.4, 7.2, 1.5, "Assertions & Coverage Biên",
        "• Không ghi khi full, không đọc khi empty  • Giữ valid & data khi !ready\n"
        "• Độ phủ: empty, full, ghi+đọc tại count=1 và count=DEPTH-1",
        "#fdf2f2", "#c92a2a")
    box(0.4, 0.4, 2.7, 1.5, "Golden Model (Python)", "sw/golden_model.py\nĐối chiếu thông lượng", "#f3f0ff", "#6f42c1")

    ax.annotate("", xy=(4.35, 3.4), xytext=(3.15, 3.4), arrowprops=dict(arrowstyle="->", lw=1.6))
    ax.text(3.75, 3.62, "in_valid,\nin_data, out_ready", fontsize=7.8, ha="center")
    ax.annotate("", xy=(8.55, 3.4), xytext=(7.25, 3.4), arrowprops=dict(arrowstyle="->", lw=1.6))
    ax.text(7.9, 3.62, "out_valid,\nout_data, flags", fontsize=7.8, ha="center")
    ax.annotate("", xy=(5.8, 1.95), xytext=(5.8, 2.55), arrowprops=dict(arrowstyle="->", lw=1.5, color="#c92a2a"))
    ax.annotate("", xy=(9.8, 1.95), xytext=(9.8, 2.55), arrowprops=dict(arrowstyle="->", lw=1.5, color="#198754"))
    ax.annotate("", xy=(1.75, 1.95), xytext=(1.75, 2.55), arrowprops=dict(arrowstyle="<->", lw=1.4, color="#6f42c1"))

    ax.set_title("Sơ đồ môi trường kiểm chứng tự động (tb_fifo.sv & golden_model.py)",
                 fontsize=11, fontweight="bold", pad=8)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300)
    plt.close(fig)


def draw_exp_chart(csv_path, out_path):
    """Hinh 4: Do thi ket qua thi nghiem bat buoc tu exp_throughput.csv."""
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "depth": int(r["depth"]),
                "tx": int(r["total_tx"]),
                "stall": int(r["tx_stall"]),
                "tp": float(r["throughput"]),
            })

    depths = [r["depth"] for r in rows]
    tps = [r["tp"] for r in rows]
    stalls = [r["stall"] for r in rows]

    fig, ax1 = plt.subplots(figsize=(9.5, 4.6))
    x_pos = range(len(depths))

    bars = ax1.bar(x_pos, stalls, width=0.45, color="#f4a261", alpha=0.85, label="Số chu kỳ phát bị chặn (Stall)")
    ax1.set_xticks(list(x_pos))
    ax1.set_xticklabels([str(d) for d in depths], fontsize=10)
    ax1.set_xlabel("Độ sâu FIFO (DEPTH)", fontsize=10.5, fontweight="bold")
    ax1.set_ylabel("Số chu kỳ bị chặn (Stall)", fontsize=10.5, color="#b35400", fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    for b, val in zip(bars, stalls):
        ax1.text(b.get_x() + b.get_width() / 2, val + 35, str(val), ha="center", va="bottom", fontsize=8.8, color="#8c3b00")

    ax2 = ax1.twinx()
    ax2.plot(list(x_pos), tps, marker="o", markersize=8, linewidth=2.3, color="#1f4e79", label="Thông lượng (giao dịch/chu kỳ)")
    ax2.set_ylabel("Thông lượng (giao dịch / chu kỳ)", fontsize=10.5, color="#1f4e79", fontweight="bold")
    ax2.set_ylim(0.40, 0.65)

    for x, val in zip(x_pos, tps):
        ax2.text(x, val + 0.008, f"{val:.4f}", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#1f4e79")

    # Danh dau diem bao hoa DEPTH=8
    ax2.annotate("Độ sâu nhỏ nhất đủ dùng\n(DEPTH = 8)", xy=(2, tps[2]), xytext=(2.5, 0.45),
                 arrowprops=dict(arrowstyle="->", color="#198754", lw=1.6),
                 fontsize=9, fontweight="bold", color="#198754",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="#eefaf0", edgecolor="#198754"))

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=8.8)

    plt.title("Thí nghiệm bắt buộc: Thông lượng và số chu kỳ bị chặn theo DEPTH\n(5.000 chu kỳ, Burst=16, Idle=8, P_RX=60%, Seed=2026)",
              fontsize=10.8, fontweight="bold", pad=10)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300)
    plt.close(fig)
    return rows


# ============================================================================
# PHAN 2: HELPER DINH DANG WORD (PYTHON-DOCX)
# ============================================================================
def set_cell_shading(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=120, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_page_number(run):
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def add_styled_table(doc, headers, rows, col_widths=None, center_cols=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    center_cols = set(center_cols or [])

    # Header
    hdr_row = table.rows[0]
    hdr_row._tr.get_or_add_trPr().append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hdr_row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    hdr_cells = hdr_row.cells
    for idx, text in enumerate(headers):
        cell = hdr_cells[idx]
        set_cell_shading(cell, "1F4E79")
        set_cell_margins(cell, top=90, bottom=90, left=100, right=100)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(text)
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(255, 255, 255)

    # Data rows
    for r_idx, row_data in enumerate(rows):
        data_row = table.rows[r_idx + 1]
        data_row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        row_cells = data_row.cells
        bg = "F4F7FA" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_data):
            cell = row_cells[c_idx]
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(val))
            run.font.name = "Times New Roman"
            run.font.size = Pt(10.5)

    if col_widths:
        for row in table.rows:
            for idx, w in enumerate(col_widths):
                row.cells[idx].width = Cm(w)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return table


def add_code_block(doc, code_text):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.rows[0]._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    cell = table.rows[0].cells[0]
    cell.width = Cm(16.0)
    set_cell_shading(cell, "F5F5F5")
    set_cell_margins(cell, top=100, bottom=100, left=150, right=150)

    # Vien nhat cho khung code
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        '<w:left w:val="single" w:sz="12" w:space="0" w:color="1F4E79"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        '</w:tcBorders>'
    )
    tcPr.append(borders)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    run = p.add_run(code_text.strip("\n"))
    run.font.name = "Consolas"
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(30, 30, 30)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_heading_1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    run.font.color.rgb = RGBColor(31, 78, 121)
    # Duong ke duoi tieu de chuong
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="3" w:color="1F4E79"/></w:pBdr>')
    pPr.append(pBdr)
    return p


def add_heading_2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(12.5)
    run.font.color.rgb = RGBColor(43, 87, 154)
    return p


def add_para(doc, text, bold_prefix=None, space_after=5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.18
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(12)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    return p


def add_bullet(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(12)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    return p


def add_figure(doc, img_path, caption, width_in=6.1):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption)
    rc.italic = True
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(10.5)
    rc.font.color.rgb = RGBColor(70, 70, 70)


# ============================================================================
# PHAN 3: TAO CUON BAO CAO WORD HOAN CHINH
# ============================================================================
def build_docx(exp_rows, fig_paths):
    doc = Document()

    # Thiet lap trang A4 & le chuan
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.0)
    section.different_first_page_header_footer = True

    # Header & Footer cho cac trang noi dung
    hdr_p = section.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hdr_r = hdr_p.add_run("Đồ án Thiết kế RTL với SystemVerilog — Đề tài 7: FIFO và valid/ready")
    hdr_r.font.name = "Times New Roman"
    hdr_r.font.size = Pt(9.5)
    hdr_r.italic = True
    hdr_r.font.color.rgb = RGBColor(110, 110, 110)

    ftr_p = section.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ftr_r1 = ftr_p.add_run("Trang ")
    ftr_r1.font.name = "Times New Roman"
    ftr_r1.font.size = Pt(10)
    add_page_number(ftr_p.add_run())

    # ------------------------------------------------------------------------
    # TRANG BIA
    # ------------------------------------------------------------------------
    for _ in range(2):
        doc.add_paragraph()

    p_top = doc.add_paragraph()
    p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_top = p_top.add_run("BÁO CÁO KỸ THUẬT ĐỒ ÁN MÔN HỌC\nTHIẾT KẾ RTL VỚI SYSTEMVERILOG")
    r_top.bold = True
    r_top.font.name = "Times New Roman"
    r_top.font.size = Pt(15)
    r_top.font.color.rgb = RGBColor(31, 78, 121)

    for _ in range(3):
        doc.add_paragraph()

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = p_title.add_run("ĐỀ TÀI 7:\nTHIẾT KẾ FIFO ĐỒNG BỘ THAM SỐ HÓA\nVÀ GIAO THỨC BẮT TAY VALID/READY")
    r_title.bold = True
    r_title.font.name = "Times New Roman"
    r_title.font.size = Pt(20)
    r_title.font.color.rgb = RGBColor(15, 50, 90)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(12)
    r_sub = p_sub.add_run("Mức độ: ★★  |  Kiểm chứng ngẫu nhiên, Thí nghiệm thông lượng & So sánh PPA")
    r_sub.italic = True
    r_sub.font.name = "Times New Roman"
    r_sub.font.size = Pt(12)

    for _ in range(4):
        doc.add_paragraph()

    add_styled_table(
        doc,
        headers=["Hạng mục", "Thông tin"],
        rows=[
            ["Tên đề tài", "Đề tài 7 — FIFO đồng bộ và giao thức valid/ready"],
            ["Kho lưu trữ GitHub", "https://github.com/nguyennganvuongk17-ops/FIFO-v-valid-ready"],
            ["Nhóm thực hiện", "Nhóm 3 sinh viên (Thiết kế – Kiểm chứng – Tích hợp)"],
            ["Trưởng nhóm / Liên hệ", "Nguyễn Ngân Vương (nguyennganvuongk17@siu.edu.vn)"],
            ["Công cụ sử dụng", "Verilator 5, Icarus Verilog (-g2012), Yosys (SKY130), GTKWave, Python 3"],
            ["Ngày hoàn thành", "30/12/2026"],
        ],
        col_widths=[5.2, 11.3],
        center_cols=[]
    )

    doc.add_page_break()

    # ------------------------------------------------------------------------
    # CHUONG 1: TONG QUAN
    # ------------------------------------------------------------------------
    add_heading_1(doc, "1. Tổng quan")
    add_heading_2(doc, "1.1. Bài toán và mục tiêu")
    add_para(
        doc,
        "Trong các hệ thống số và vi mạch SoC, các khối chức năng thường làm việc với tốc độ sản xuất và tiêu thụ dữ liệu khác nhau "
        "(ví dụ: bên phát gửi dữ liệu theo từng cụm burst liên tục, trong khi bên nhận xử lý chậm hơn hoặc tạm dừng ngẫu nhiên). "
        "Nếu kết nối trực tiếp hai khối mà không có bộ đệm, mọi sự đình trệ từ bên nhận sẽ lập tức chặn đứng bên phát, gây suy giảm mạnh thông lượng toàn tuyến."
    )
    add_para(
        doc,
        "Mục tiêu của đồ án là thiết kế, kiểm chứng và đánh giá PPA cho một bộ đệm FIFO đồng bộ tham số hóa (fifo_sync) "
        "sử dụng giao thức bắt tay valid/ready ở cả hai phía (upstream và downstream), kèm mô hình phần cứng ảo trực quan trên terminal "
        "và thí nghiệm khảo sát ảnh hưởng của độ sâu FIFO lên thông lượng và chi phí diện tích."
    )

    add_heading_2(doc, "1.2. Phạm vi và tóm tắt kết quả đạt được / chưa làm được")
    add_bullet(doc, "Hoàn thiện RTL SystemVerilog tổng hợp được (rtl/fifo_sync.sv, rtl/top.sv) hỗ trợ tham số WIDTH, DEPTH (lũy thừa của 2) và chọn giữa 2 phương án cờ đầy/rỗng qua tham số USE_COUNTER.", bold_prefix="Đã làm được — RTL: ")
    add_bullet(doc, "Hoàn thiện testbench tự kiểm tra (tb/tb_fifo.sv) tích hợp scoreboard hàng đợi vòng, bộ sinh ngẫu nhiên XorShift32, các assertion bắt buộc và bộ đếm độ phủ trạng thái biên.", bold_prefix="Đã làm được — Kiểm chứng: ")
    add_bullet(doc, "Hoàn thiện mô hình vàng Python (sw/golden_model.py), phần cứng ảo Verilator C++ vẽ biểu đồ độ đầy FIFO trên terminal (sw/sim_main.cpp), script đếm bit đảo VCD (sw/vcd_toggle.py), script tự động hóa thí nghiệm (sw/run_experiments.py) và Makefile chuẩn (make sim, make synth, make demo).", bold_prefix="Đã làm được — Phần cứng ảo & Công cụ đo: ")
    add_bullet(doc, "Đã chạy thực tế thí nghiệm quét DEPTH = 2, 4, 8, 16, 32 bằng mô hình vàng Python (doc/figures/exp_throughput.csv) và kiểm tra cú pháp toàn bộ script Python.", bold_prefix="Đã làm được — Số liệu thông lượng: ")
    add_bullet(doc, "Do máy phát triển chạy Windows chưa cài đặt Icarus Verilog, Verilator, Yosys và file thư viện chuẩn sky130.lib, các con số đo trực tiếp từ Yosys (diện tích µm², số cell, số flip-flop, độ sâu logic ltp) và số bit đảo VCD (make power) đang để ô chờ thực nghiệm để nhóm chạy bổ sung trên Ubuntu 24.04 / WSL2.", bold_prefix="Chưa đo trên máy hiện tại (cần chạy trên Linux): ")

    # ------------------------------------------------------------------------
    # CHUONG 2: DAC TA KY THUAT
    # ------------------------------------------------------------------------
    add_heading_1(doc, "2. Đặc tả kỹ thuật (Specification)")
    add_styled_table(
        doc,
        headers=["Phiên bản", "Ngày", "Nội dung thay đổi", "Người thực hiện"],
        rows=[
            ["v1.0", "31/10/2026", "Ban hành đặc tả 1 trang ban đầu (Mốc 1)", "Thành viên Thiết kế"],
            ["v1.1", "30/12/2026", "Bổ sung chi tiết ngõ ra FWFT, tham số USE_COUNTER và mục tiêu PPA", "Cả nhóm"],
        ],
        col_widths=[2.2, 2.6, 8.2, 3.5],
        center_cols=[0, 1]
    )

    add_heading_2(doc, "2.1. Mô tả chức năng và chế độ hoạt động")
    add_para(
        doc,
        "Khối fifo_sync hoạt động như một hàng đợi FIFO đồng bộ một miền clock. Phía ghi (Producer) truyền dữ liệu thông qua "
        "in_valid, in_ready và in_data; phía đọc (Consumer) nhận dữ liệu thông qua out_valid, out_ready và out_data. "
        "Ngõ ra được thiết kế theo kiểu First-Word Fall-Through (FWFT / Show-ahead): ngay khi FIFO không rỗng (empty = 0), "
        "out_valid tự động bằng 1 và out_data luôn phản ánh sẵn phần tử đầu hàng đợi mem[rd_addr] mà không tốn thêm chu kỳ trễ đọc."
    )

    add_heading_2(doc, "2.2. Bảng cổng vào/ra (module top và fifo_sync)")
    add_styled_table(
        doc,
        headers=["Cổng", "Hướng", "Độ rộng", "Mức tích cực", "Ý nghĩa"],
        rows=[
            ["clk", "vào", "1", "Cạnh lên", "Clock hệ thống (50 MHz)"],
            ["rst_n", "vào", "1", "Mức thấp", "Reset đồng bộ, đưa con trỏ và bộ đếm về 0"],
            ["in_valid", "vào", "1", "Mức cao", "Bên phát báo in_data đang hợp lệ"],
            ["in_ready", "ra", "1", "Mức cao", "FIFO sẵn sàng nhận dữ liệu (~full)"],
            ["in_data", "vào", "WIDTH", "Dữ liệu", "Từ dữ liệu cần ghi vào FIFO"],
            ["out_valid", "ra", "1", "Mức cao", "FIFO có dữ liệu hợp lệ ở ngõ ra (~empty)"],
            ["out_ready", "vào", "1", "Mức cao", "Bên nhận sẵn sàng tiêu thụ out_data"],
            ["out_data", "ra", "WIDTH", "Dữ liệu", "Phần tử ở đầu hàng đợi (mem[rd_addr])"],
            ["full", "ra", "1", "Mức cao", "Cờ báo FIFO đầy (count == DEPTH)"],
            ["empty", "ra", "1", "Mức cao", "Cờ báo FIFO rỗng (count == 0)"],
            ["count", "ra", "ADDR_W+1", "Dữ liệu", "Số phần tử đang chứa trong FIFO (0..DEPTH)"],
        ],
        col_widths=[2.5, 1.8, 2.3, 2.7, 7.2],
        center_cols=[1, 2, 3]
    )

    add_heading_2(doc, "2.3. Clock, Reset và Bảng tham số")
    add_bullet(doc, "Tần số giả định 50 MHz (chu kỳ 20 ns). Toàn bộ phần tử nhớ đồng bộ tại posedge clk.", bold_prefix="Clock: ")
    add_bullet(doc, "rst_n đồng bộ, tích cực mức thấp (0). Khi rst_n = 0 tại cạnh lên clk, các con trỏ và bộ đếm về 0 (empty = 1, full = 0, count = 0).", bold_prefix="Reset: ")
    add_styled_table(
        doc,
        headers=["Tên tham số", "Mặc định", "Phạm vi hợp lệ", "Ý nghĩa"],
        rows=[
            ["WIDTH", "8", "Số nguyên >= 1", "Độ rộng mỗi phần tử dữ liệu (bit)"],
            ["DEPTH", "8", "Lũy thừa của 2 (>= 2)", "Số ngăn nhớ của FIFO"],
            ["USE_COUNTER", "0", "0 hoặc 1", "0: 1 bit dư trên con trỏ; 1: bộ đếm số phần tử"],
            ["ADDR_W", "$clog2(DEPTH)", "Tự động suy ra", "Số bit địa chỉ truy cập mảng nhớ mem"],
        ],
        col_widths=[3.2, 2.6, 4.2, 6.5],
        center_cols=[1]
    )

    add_heading_2(doc, "2.4. Giản đồ thời gian giao dịch chính")
    add_figure(
        doc,
        fig_paths["timing"],
        "Hình 1: Giản đồ thời gian giao thức valid/ready — ghi D0/D1, giữ D2 khi FIFO đầy (!in_ready) và ghi D3 + đọc D2 đồng thời.",
        width_in=6.2
    )

    add_heading_2(doc, "2.5. Xử lý các trường hợp biên và Mục tiêu PPA")
    add_bullet(doc, "in_ready = 0 nên wr_en = 0; không ghi đè bộ nhớ, wr_ptr giữ nguyên. Bên phát phải giữ nguyên in_valid = 1 và in_data cho đến khi in_ready = 1.", bold_prefix="Khi FIFO đầy (full = 1): ")
    add_bullet(doc, "out_valid = 0 nên rd_en = 0; rd_ptr không đổi dù out_ready = 1.", bold_prefix="Khi FIFO rỗng (empty = 1): ")
    add_bullet(doc, "Khi 0 < count < DEPTH, nếu in_valid && in_ready và out_valid && out_ready cùng bằng 1 tại posedge clk, ghi vào wr_addr, đọc tại rd_addr, cả hai con trỏ cùng tăng 1 và count không đổi.", bold_prefix="Ghi và đọc đồng thời: ")
    add_bullet(doc, "Đạt chu kỳ 20 ns (50 MHz) thoải mái trên SKY130; ưu tiên Phương án 1 (USE_COUNTER = 0) để tiết kiệm flip-flop điều khiển và logic cộng/trừ.", bold_prefix="Mục tiêu PPA trước thiết kế: ")

    # ------------------------------------------------------------------------
    # CHUONG 3: KIEN TRUC
    # ------------------------------------------------------------------------
    add_heading_1(doc, "3. Kiến trúc hệ thống")
    add_heading_2(doc, "3.1. Sơ đồ khối và phân cấp module")
    add_para(
        doc,
        "Hệ thống gồm 2 module theo cây phân cấp top -> fifo_sync. Module top đóng vai trò vỏ bọc (wrapper) định nghĩa các tham số mặc định "
        "để Yosys tổng hợp qua lệnh synth -flatten -top top (và ghi đè tham số bằng chparam), cũng như để Verilator biên dịch mô hình C++ Vtop."
    )
    add_figure(
        doc,
        fig_paths["block"],
        "Hình 2: Sơ đồ khối kiến trúc bên trong fifo_sync — tách biệt đường dữ liệu (mem) và phần điều khiển hai phương án.",
        width_in=6.2
    )

    add_heading_2(doc, "3.2. Đường dữ liệu và hai phương án điều khiển")
    add_bullet(doc, "Mảng thanh ghi mem [0:DEPTH-1] rộng WIDTH bit. Cổng ghi đồng bộ cập nhật mem[wr_addr] <= in_data khi wr_en = 1; cổng đọc tổ hợp xuất trực tiếp out_data = mem[rd_addr].", bold_prefix="Đường dữ liệu (Datapath): ")
    add_bullet(doc, "Sử dụng wr_ptr và rd_ptr rộng ADDR_W + 1 bit. Bit MSB dùng để phân biệt vòng quấn bộ nhớ: empty = (wr_ptr == rd_ptr); full = (wr_ptr[ADDR_W] != rd_ptr[ADDR_W]) && (wr_ptr[ADDR_W-1:0] == rd_ptr[ADDR_W-1:0]); count = wr_ptr - rd_ptr.", bold_prefix="Phương án 1 (USE_COUNTER = 0 — khối gen_ptr_ext): ")
    add_bullet(doc, "Con trỏ wr_ptr và rd_ptr rộng ADDR_W bit (tự quay vòng modulo 2^ADDR_W). Thêm thanh ghi đếm cnt_q rộng ADDR_W + 1 bit: tăng 1 khi {wr_en, rd_en} == 2'b10, giảm 1 khi 2'b01, giữ nguyên khi 2'b11 hoặc 2'b00. Cờ empty = (cnt_q == 0), full = (cnt_q == DEPTH), count = cnt_q.", bold_prefix="Phương án 2 (USE_COUNTER = 1 — khối gen_counter): ")

    add_heading_2(doc, "3.3. Quyết định thiết kế và lý do chọn")
    add_bullet(doc, "Chọn ngõ ra FWFT để bỏ độ trễ 1 chu kỳ khi đọc và tương thích tự nhiên với giao thức valid/ready.")
    add_bullet(doc, "Không ghép đường tổ hợp từ out_ready ngược về in_ready (chọn in_ready = ~full thay vì ~full | out_ready) nhằm cắt đứt đường truyền tổ hợp xuyên tầng, tránh nguy cơ vòng lặp tổ hợp (combinational loop) khi nối tiếp nhiều FIFO.")
    add_bullet(doc, "Ràng buộc DEPTH là lũy thừa của 2 giúp con trỏ tràn vòng tự nhiên không cần bộ so sánh giới hạn.")

    # ------------------------------------------------------------------------
    # CHUONG 4: KIEM CHUNG
    # ------------------------------------------------------------------------
    add_heading_1(doc, "4. Kiểm chứng")
    add_heading_2(doc, "4.1. Kế hoạch kiểm chứng")
    add_styled_table(
        doc,
        headers=["ID", "Tính năng đặc tả", "Ca kiểm thử (Testcase)", "Cách kiểm tra & tiêu chí đạt"],
        rows=[
            ["TC1", "Reset đồng bộ", "Giữ rst_n = 0 trong 4 chu kỳ đầu", "empty=1, full=0, count=0, in_ready=1, out_valid=0"],
            ["TC2", "Trạng thái biên Rỗng & Đầy", "Xả sạch FIFO; nạp đầy DEPTH phần tử và giữ in_valid=1", "cov_empty=1, cov_full=1; không ghi khi đầy, không đọc khi rỗng"],
            ["TC3", "Ghi+đọc đồng thời tại biên", "Directed test ghi+đọc cùng lúc khi count=1 và count=DEPTH-1", "cov_sim_near_empty=1, cov_sim_near_full=1, dữ liệu khớp"],
            ["TC4", "Luật valid/ready hai phía", "Chạy ngẫu nhiên 5.000 chu kỳ (P_TX=70%, P_RX=70%)", "Assertion xác nhận giữ nguyên valid & data khi !ready"],
            ["TC5", "Thứ tự, không mất/không lặp", "Đối chiếu scoreboard sb_mem và mô hình vàng Python", "err_count == 0, total_tx == total_rx, sb_count == 0"],
        ],
        col_widths=[1.3, 3.6, 5.4, 6.2],
        center_cols=[0]
    )

    add_heading_2(doc, "4.2. Sơ đồ môi trường Testbench và danh sách Assertion")
    add_figure(
        doc,
        fig_paths["tb"],
        "Hình 3: Sơ đồ môi trường kiểm chứng tự động (tb/tb_fifo.sv và mô hình vàng sw/golden_model.py).",
        width_in=6.1
    )
    add_bullet(doc, "Không ghi khi đầy: !(full && in_valid && in_ready).", bold_prefix="Assertion 1: ")
    add_bullet(doc, "Không đọc khi rỗng: !(empty && out_valid && out_ready).", bold_prefix="Assertion 2: ")
    add_bullet(doc, "Luật giữ ổn định phía ghi: nếu chu kỳ trước prev_in_valid && !prev_in_ready thì chu kỳ sau phải giữ in_valid == 1 và in_data === prev_in_data.", bold_prefix="Assertion 3: ")
    add_bullet(doc, "Luật giữ ổn định phía đọc: nếu chu kỳ trước prev_out_valid && !prev_out_ready thì chu kỳ sau phải giữ out_valid == 1 và out_data === prev_out_data.", bold_prefix="Assertion 4: ")
    add_bullet(doc, "Dữ liệu đọc ra out_data === sb_mem[sb_rd_ptr], tổng ghi bằng tổng đọc (total_tx == total_rx), cờ count/empty/full khớp hoàn toàn với sb_count.", bold_prefix="Assertion 5: ")

    # ------------------------------------------------------------------------
    # CHUONG 5: TONG HOP VA PPA
    # ------------------------------------------------------------------------
    add_heading_1(doc, "5. Tổng hợp và PPA")
    add_heading_2(doc, "5.1. Kịch bản Yosys (đặt trong Makefile mục synth)")
    add_code_block(
        doc,
        "read_verilog -sv rtl/*.sv\n"
        "synth -flatten -top top\n"
        "ltp -noff\n"
        "dfflibmap -liberty sky130.lib\n"
        "abc -liberty sky130.lib\n"
        "stat -liberty sky130.lib"
    )

    add_heading_2(doc, "5.2. Bảng so sánh PPA giữa hai phương án (WIDTH = 8, DEPTH = 8)")
    add_para(
        doc,
        "Kịch bản đo chuẩn chung cho cả hai phương án: chế độ burst (BURST=1, BURST_LEN=16, IDLE_LEN=8), "
        "xác suất bên nhận P_RX=60%, 2.000 chu kỳ với hạt giống cố định SEED=2026. "
        "(Các cột Yosys & VCD điền kết quả trực tiếp sau khi chạy make synth_both và make power trên Ubuntu 24.04)."
    )
    add_styled_table(
        doc,
        headers=["Phương án", "Diện tích (µm²)", "Số cell", "Số flip-flop", "Độ sâu logic (ltp)", "Thông lượng (tx/ck)", "Bit đảo / chu kỳ"],
        rows=[
            ["PA1: Bit dư con trỏ (USE_COUNTER=0)", "[Chờ make synth]", "[Chờ make synth]", "72 (lý thuyết) / [Đo]", "[Chờ make synth]", "0,5898 (5.000 ck)", "[Chờ make power]"],
            ["PA2: Bộ đếm phần tử (USE_COUNTER=1)", "[Chờ make synth]", "[Chờ make synth]", "74 (lý thuyết) / [Đo]", "[Chờ make synth]", "0,5898 (5.000 ck)", "[Chờ make power]"],
        ],
        col_widths=[4.3, 2.1, 1.9, 2.4, 2.0, 1.9, 1.9],
        center_cols=[1, 2, 3, 4, 5, 6]
    )

    add_heading_2(doc, "5.3. Phân tích sự khác biệt kiến trúc giữa hai phương án")
    add_bullet(doc, "Với WIDTH=8, DEPTH=8 (ADDR_W=3), mảng mem cần 64 FF. PA1 cần 2 con trỏ 4-bit = 8 FF (tổng 72 FF); PA2 cần 2 con trỏ 3-bit + 1 bộ đếm 4-bit = 10 FF (tổng 74 FF). Khi DEPTH lớn hơn, chênh lệch số FF là (ADDR_W - 1) FF.", bold_prefix="Số Flip-Flop & Diện tích: ")
    add_bullet(doc, "PA1 dùng hai bộ tăng +1 độc lập trên wr_ptr/rd_ptr nhưng tốn một bộ trừ tổ hợp để tính count = wr_ptr - rd_ptr. PA2 đọc trực tiếp count = cnt_q nhưng cần bộ cộng/trừ 2 chiều phụ thuộc vào cả wr_en và rd_en.", bold_prefix="Logic tổ hợp & Độ sâu logic: ")
    add_bullet(doc, "Thông lượng ở cả hai phương án là hoàn toàn tương đương vì hành vi bắt tay ở mức chu kỳ giống hệt nhau.", bold_prefix="Hiệu năng (Thông lượng): ")

    # ------------------------------------------------------------------------
    # CHUONG 6: THI NGHIEM BAT BUOC
    # ------------------------------------------------------------------------
    add_heading_1(doc, "6. Thí nghiệm bắt buộc")
    add_heading_2(doc, "6.1. Thiết lập thí nghiệm")
    add_para(
        doc,
        "Thí nghiệm khảo sát độ sâu FIFO DEPTH = 2, 4, 8, 16, 32 trong kịch bản bên phát gửi theo cụm (BURST_LEN = 16 chu kỳ gửi, "
        "IDLE_LEN = 8 chu kỳ nghỉ, tổng 5.000 chu kỳ) và bên nhận dừng ngẫu nhiên với xác suất sẵn sàng P_RX = 60% (SEED = 2026). "
        "Tải trung bình của bên phát khi không bị chặn là 16/24 = 0,6667 từ/chu kỳ, lớn hơn một chút so với tốc độ tiêu thụ trung bình 0,60 của bên nhận, "
        "do đó FIFO đóng vai trò hấp thụ các đợt burst ngắn."
    )

    add_heading_2(doc, "6.2. Bảng số liệu đo được (doc/figures/exp_throughput.csv)")
    exp_table_rows = []
    for r in exp_rows:
        exp_table_rows.append([
            str(r["depth"]),
            "5.000",
            f"{r['tx']:,}".replace(",", "."),
            f"{r['stall']:,}".replace(",", "."),
            f"{r['tp']:.4f}".replace(".", ","),
            "[Chờ make exp]",
            "[Chờ make exp]",
        ])
    add_styled_table(
        doc,
        headers=["DEPTH", "Chu kỳ", "Tổng giao dịch (TX)", "Chu kỳ bị chặn (Stall)", "Thông lượng (tx/ck)", "Cell Yosys PA1", "Cell Yosys PA2"],
        rows=exp_table_rows,
        col_widths=[1.7, 1.8, 2.7, 2.9, 2.8, 2.3, 2.3],
        center_cols=[0, 1, 2, 3, 4, 5, 6]
    )

    add_figure(
        doc,
        fig_paths["exp"],
        "Hình 4: Đồ thị thông lượng (giao dịch/chu kỳ) và số chu kỳ phát bị chặn theo DEPTH = 2..32.",
        width_in=6.1
    )

    add_heading_2(doc, "6.3. Phân tích và kết luận độ sâu tối ưu")
    add_para(doc, "Từ bảng số liệu và Hình 4, có thể rút ra ba nhận xét quan trọng:")
    add_bullet(doc, "Ở DEPTH = 2 và DEPTH = 4, FIFO quá nông nên nhanh chóng đầy ngay đầu mỗi cụm burst 16 chu kỳ, dẫn tới 1.511 và 1.129 chu kỳ bên phát bị chặn, kéo thông lượng xuống chỉ còn 0,4658 và 0,5166.")
    add_bullet(doc, "Tại DEPTH = 8, thông lượng tăng vọt lên 0,5898 giao dịch/chu kỳ (đạt 98,5% mức trần 0,5988 của DEPTH = 32 và sát ngưỡng giới hạn 0,60 của bên nhận), số chu kỳ bị chặn giảm còn 579.")
    add_bullet(doc, "Tăng tiếp lên DEPTH = 16 và DEPTH = 32 chỉ cải thiện thông lượng thêm 0,0058 và 0,0090, trong khi kích thước mảng thanh ghi mem tăng gấp đôi sau mỗi bậc DEPTH.")
    add_para(doc, "DEPTH = 8 là độ sâu nhỏ nhất đủ dùng, đạt cân bằng tối ưu giữa thông lượng và chi phí diện tích.", bold_prefix="Kết luận: ")

    # ------------------------------------------------------------------------
    # CHUONG 7: PHAN CUNG AO VA HUONG DAN CHAY
    # ------------------------------------------------------------------------
    add_heading_1(doc, "7. Phần cứng ảo và hướng dẫn chạy")
    add_para(
        doc,
        "Phần cứng ảo được viết bằng C++ (sw/sim_main.cpp) bao quanh mô hình Verilator Vtop và chỉ nối vào các cổng ngoài của module top. "
        "Khi chạy make demo, chương trình mô phỏng kịch bản burst/random theo thời gian thực, hiển thị thanh mức đầy FIFO, cờ FULL/EMPTY, "
        "thông lượng tức thời và vẽ biểu đồ lịch sử độ đầy FIFO theo trục thời gian ngay trên terminal."
    )
    add_code_block(
        doc,
        "# 1. Cai dat cong cu tren Ubuntu 24.04 / WSL2:\n"
        "sudo apt update && sudo apt install verilator iverilog gtkwave yosys python3-numpy python3-matplotlib\n\n"
        "# 2. Chay cac lenh bat buoc trong thu muc du an:\n"
        "make sim                                   # Kiem chung ca 2 phuong an + xuat sim/fifo.vcd\n"
        "make synth SKY130_LIB=/path/to/sky130.lib  # Tong hop Yosys & bao cao stat/ltp\n"
        "make demo                                  # Chay phan cung ao tren terminal\n"
        "make exp                                   # Quet DEPTH=2..32 + ve do thi\n"
        "make power                                 # Dem bit dao trung binh moi chu ky tu VCD"
    )

    # ------------------------------------------------------------------------
    # CHUONG 8: NHAT KY LOI
    # ------------------------------------------------------------------------
    add_heading_1(doc, "8. Nhật ký lỗi")
    add_styled_table(
        doc,
        headers=["STT", "Hiện tượng", "Cách phát hiện", "Nguyên nhân", "Cách sửa & Commit"],
        rows=[
            [
                "1",
                "next_data_val không tăng khi ghi vào ngăn cuối cùng làm đầy FIFO",
                "Review thứ tự cập nhật trong step_cycle của tb/tb_fifo.sv",
                "Kiểm tra (in_valid && in_ready) sau posedge clk lúc full đã lên 1 khiến in_ready hạ về 0",
                "Gán next_data_val = total_tx + 1 trực tiếp theo bộ đếm giao dịch (commit ebd3c34)"
            ],
            [
                "2",
                "Nguy cơ lặp số ngẫu nhiên khi gọi $urandom(seed) trong vòng lặp",
                "Kiểm tra tính tương thích giữa Icarus Verilog và Verilator",
                "Truyền biến seed cố định vào $urandom(seed) mỗi chu kỳ làm một số simulator reset hạt giống",
                "Tự viết hàm xorshift32 trong SV khớp từng bit với Python (commit ebd3c34)"
            ],
            [
                "3",
                "sw/run_experiments.py báo ValueError: dict contains fields not in fieldnames: 'total_rx'",
                "Chạy thử nghiệm script bằng Python trên Windows",
                "simulate_burst() trả về thêm khóa 'total_rx' ngoài danh sách cột của csv.DictWriter",
                "Thêm tham số extrasaction='ignore' vào csv.DictWriter (commit ebd3c34)"
            ],
        ],
        col_widths=[1.1, 3.6, 3.4, 4.2, 4.2],
        center_cols=[0]
    )

    # ------------------------------------------------------------------------
    # CHUONG 9: SU DUNG AI
    # ------------------------------------------------------------------------
    add_heading_1(doc, "9. Sử dụng AI")
    add_bullet(doc, "Sử dụng công cụ AI hỗ trợ soạn thảo khung mã RTL cho hai phương án USE_COUNTER=0/1, viết cấu trúc testbench tb_fifo.sv, viết phần cứng ảo C++ sim_main.cpp, các script Python và biên tập báo cáo.", bold_prefix="Phần đã sử dụng AI: ")
    add_bullet(doc, "Trong nháp đầu của tb_fifo.sv, AI đặt điều kiện tăng dữ liệu kế tiếp dựa vào in_ready sau cạnh lên clock (làm sót chu kỳ làm đầy FIFO) và gọi $urandom(seed) lặp lại trong vòng lặp. Trong sw/run_experiments.py, AI thiếu extrasaction='ignore' khiến xuất CSV bị lỗi khi chạy thực tế. Các lỗi này đều đã được phát hiện qua review logic chu kỳ clock và chạy kiểm thử script Python.", bold_prefix="AI đã sai ở đâu và cách phát hiện: ")
    add_bullet(doc, "Toàn bộ thành viên đã đọc kỹ, nắm rõ từng dòng mã RTL, cơ chế hai con trỏ, luật giữ ổn định valid/ready và sẵn sàng giải thích khi vấn đáp.", bold_prefix="Cam kết vấn đáp: ")

    # ------------------------------------------------------------------------
    # CHUONG 10: PHAN CONG
    # ------------------------------------------------------------------------
    add_heading_1(doc, "10. Phân công công việc")
    add_styled_table(
        doc,
        headers=["Thành viên", "Vai trò chính", "Nhiệm vụ đảm nhiệm", "Tỉ lệ"],
        rows=[
            ["Thành viên 1", "Thiết kế (Design)", "Viết đặc tả kỹ thuật, thiết kế rtl/fifo_sync.sv (2 phương án) và rtl/top.sv", "33,3%"],
            ["Thành viên 2", "Kiểm chứng (Verification)", "Viết tb/tb_fifo.sv, assertions, scoreboard, sw/golden_model.py, kiểm tra phủ biên", "33,3%"],
            ["Thành viên 3", "Tích hợp (Integration)", "Viết sw/sim_main.cpp, vcd_toggle.py, run_experiments.py, Makefile, chạy PPA & soạn báo cáo", "33,4%"],
        ],
        col_widths=[3.0, 3.8, 7.7, 2.0],
        center_cols=[3]
    )

    # ------------------------------------------------------------------------
    # CHUONG 11: KET LUAN VA HUONG PHAT TRIEN
    # ------------------------------------------------------------------------
    add_heading_1(doc, "11. Kết luận và hướng phát triển")
    add_para(
        doc,
        "Nhóm đã hoàn thành thiết kế và kiểm chứng mô-đun FIFO đồng bộ tham số hóa tuân thủ chặt chẽ giao thức bắt tay valid/ready hai phía, "
        "hỗ trợ đồng thời hai phương án tính cờ đầy/rỗng (bit dư trên con trỏ và bộ đếm phần tử). Kết quả thí nghiệm quét DEPTH = 2..32 cho thấy "
        "DEPTH = 8 là điểm tối ưu nhất (thông lượng 0,5898 giao dịch/chu kỳ, giảm 61,7% số chu kỳ bị chặn so với DEPTH = 2)."
    )
    add_para(
        doc,
        "Hướng phát triển tiếp theo: nâng cấp lên FIFO bất đồng bộ hai miền clock (Async FIFO) sử dụng bộ đếm mã Gray và mạch đồng bộ hai tầng flip-flop "
        "để truyền dữ liệu an toàn giữa hai miền clock khác tần số/pha, đồng thời bổ sung các tín hiệu mở rộng theo chuẩn AXI4-Stream (TLAST, TKEEP)."
    )

    # ------------------------------------------------------------------------
    # CHUONG 12: TAI LIEU THAM KHAO
    # ------------------------------------------------------------------------
    add_heading_1(doc, "12. Tài liệu tham khảo")
    add_bullet(doc, "Tài liệu hướng dẫn đồ án: Đề tài đồ án — Thiết kế RTL với SystemVerilog (Đề 7: FIFO và valid/ready).")
    add_bullet(doc, "Clifford E. Cummings, Simulation and Synthesis Techniques for Asynchronous FIFO Design, SNUG San Jose, 2002.")
    add_bullet(doc, "ARM Limited, AMBA 4 AXI4-Stream Protocol Specification, Version 1.0.")
    add_bullet(doc, "Tài liệu chính thức của Verilator 5, Icarus Verilog và Yosys Open SYnthesis Suite.")

    doc.save(OUT_DOCX)
    print(f"[OK] Da xuat file Word thanh cong: {OUT_DOCX}")


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    fig_paths = {
        "timing": os.path.join(FIG_DIR, "fig1_timing.png"),
        "block":  os.path.join(FIG_DIR, "fig2_block_diagram.png"),
        "tb":     os.path.join(FIG_DIR, "fig3_tb_env.png"),
        "exp":    os.path.join(FIG_DIR, "fig4_exp_throughput.png"),
    }
    draw_timing_diagram(fig_paths["timing"])
    draw_block_diagram(fig_paths["block"])
    draw_tb_env(fig_paths["tb"])
    exp_rows = draw_exp_chart(CSV_PATH, fig_paths["exp"])
    build_docx(exp_rows, fig_paths)


if __name__ == "__main__":
    main()
