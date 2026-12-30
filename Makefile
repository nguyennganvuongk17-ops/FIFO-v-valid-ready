# Makefile — De tai 7: FIFO dong bo va giao thuc valid/ready
# Cac lenh bat buoc: make sim, make synth, make demo

WIDTH       ?= 8
DEPTH       ?= 8
USE_COUNTER ?= 0
SKY130_LIB  ?= sky130.lib

RTL_SRCS    := rtl/fifo_sync.sv rtl/top.sv
TB_SRC      := tb/tb_fifo.sv
CPP_SRC     := sw/sim_main.cpp

.PHONY: all sim sim_verilator synth synth_both demo exp power clean

all: sim

# ----------------------------------------------------------------------------
# 1. make sim: Chay testbench tu kiem tra cho ca 2 phuong an (Icarus Verilog)
# ----------------------------------------------------------------------------
sim:
	@mkdir -p sim
	@echo "=== [1/2] Mo phong Phuong an 1: Bit du tren con tro (USE_COUNTER=0) ==="
	iverilog -g2012 -Ptb_fifo.WIDTH=$(WIDTH) -Ptb_fifo.DEPTH=$(DEPTH) -Ptb_fifo.USE_COUNTER=0 \
		-o sim/tb_pa1.vvp $(RTL_SRCS) $(TB_SRC)
	vvp sim/tb_pa1.vvp +VCD +CYCLES=5000 +P_TX=70 +P_RX=70 +SEED=42
	@echo ""
	@echo "=== [2/2] Mo phong Phuong an 2: Bo dem phan tu (USE_COUNTER=1) ==="
	iverilog -g2012 -Ptb_fifo.WIDTH=$(WIDTH) -Ptb_fifo.DEPTH=$(DEPTH) -Ptb_fifo.USE_COUNTER=1 \
		-o sim/tb_pa2.vvp $(RTL_SRCS) $(TB_SRC)
	vvp sim/tb_pa2.vvp +CYCLES=5000 +P_TX=70 +P_RX=70 +SEED=42

# Tuy chon chay bang Verilator 5 (--binary)
sim_verilator:
	@mkdir -p sim
	verilator --binary --trace -j 0 -Wall \
		-GWIDTH=$(WIDTH) -GDEPTH=$(DEPTH) -GUSE_COUNTER=$(USE_COUNTER) \
		--top-module tb_fifo $(RTL_SRCS) $(TB_SRC) --Mdir sim/obj_tb
	./sim/obj_tb/Vtb_fifo +VCD +CYCLES=5000 +P_TX=70 +P_RX=70 +SEED=42

# ----------------------------------------------------------------------------
# 2. make synth: Tong hop Yosys & anh xa thu vien SKY130
# ----------------------------------------------------------------------------
synth:
	@if [ ! -f "$(SKY130_LIB)" ]; then \
		echo "[CANH BAO] Khong tim thay $(SKY130_LIB). Dang chay tong hop generic (chua map cell SKY130)."; \
		echo "De map SKY130, hay dat: make synth SKY130_LIB=/duong/dan/sky130.lib"; \
		yosys -p "read_verilog -sv $(RTL_SRCS); chparam -set WIDTH $(WIDTH) -set DEPTH $(DEPTH) -set USE_COUNTER $(USE_COUNTER) top; synth -flatten -top top; ltp -noff; stat"; \
	else \
		yosys -p "read_verilog -sv $(RTL_SRCS); chparam -set WIDTH $(WIDTH) -set DEPTH $(DEPTH) -set USE_COUNTER $(USE_COUNTER) top; synth -flatten -top top; ltp -noff; dfflibmap -liberty $(SKY130_LIB); abc -liberty $(SKY130_LIB); stat -liberty $(SKY130_LIB)"; \
	fi

# Tong hop so sanh nhanh ca 2 phuong an
synth_both:
	@$(MAKE) synth USE_COUNTER=0
	@$(MAKE) synth USE_COUNTER=1

# ----------------------------------------------------------------------------
# 3. make demo: Phan cung ao Verilator ve bieu do do day FIFO tren terminal
# ----------------------------------------------------------------------------
demo:
	@mkdir -p sim
	verilator --cc --exe --build -j 0 -Wall \
		-CFLAGS "-std=c++17 -DFIFO_DEPTH=$(DEPTH)" \
		-GWIDTH=$(WIDTH) -GDEPTH=$(DEPTH) -GUSE_COUNTER=$(USE_COUNTER) \
		--top-module top $(RTL_SRCS) $(CPP_SRC) --Mdir sim/obj_demo
	./sim/obj_demo/Vtop --cycles 80 --burst 10 --idle 4 --p_rx 60 --delay_ms 35

# ----------------------------------------------------------------------------
# 4. Thi nghiem bat buoc & do cong suat chuyen mach VCD
# ----------------------------------------------------------------------------
exp:
	python3 sw/run_experiments.py

power:
	@mkdir -p sim
	iverilog -g2012 -Ptb_fifo.WIDTH=$(WIDTH) -Ptb_fifo.DEPTH=$(DEPTH) -Ptb_fifo.USE_COUNTER=0 \
		-o sim/pwr_pa1.vvp $(RTL_SRCS) $(TB_SRC)
	vvp sim/pwr_pa1.vvp +VCD +BURST=1 +BURST_LEN=16 +IDLE_LEN=8 +P_RX=60 +CYCLES=2000 +SEED=2026
	cp sim/fifo.vcd sim/pwr_pa1.vcd
	iverilog -g2012 -Ptb_fifo.WIDTH=$(WIDTH) -Ptb_fifo.DEPTH=$(DEPTH) -Ptb_fifo.USE_COUNTER=1 \
		-o sim/pwr_pa2.vvp $(RTL_SRCS) $(TB_SRC)
	vvp sim/pwr_pa2.vvp +VCD +BURST=1 +BURST_LEN=16 +IDLE_LEN=8 +P_RX=60 +CYCLES=2000 +SEED=2026
	cp sim/fifo.vcd sim/pwr_pa2.vcd
	python3 sw/vcd_toggle.py sim/pwr_pa1.vcd
	python3 sw/vcd_toggle.py sim/pwr_pa2.vcd

clean:
	rm -rf sim/*.vvp sim/*.vcd sim/obj_tb sim/obj_demo obj_dir
