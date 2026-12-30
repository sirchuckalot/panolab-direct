# Makefile for usb_hid_host v2 (Ultra-Compact Portable USB 2.0 FS/LS + Minimal UKP Host)
#
# Quick examples:
#   make fw                                         # Default: KBD+MOUSE+GAMEPAD+XINPUT+HUB (MIDI=0, OPT=lut, BRAM_KB=auto)
#   make fw OPT=bram                                # RV32IC compressed (fits default config in 6 KB = 3 BSRAM!)
#   make fw OPT=fast                                # QERV W=4 datapath (~3.5x faster polling)
#   make fw CFG_MIDI=1                              # Add USB-MIDI support
#   make fw CFG_MSC=1 OPT=bram                      # Add USB drives (SCSI pass-through)
#   make fw CFG_KBD=0 CFG_MOUSE=0 CFG_GAMEPAD=0 CFG_XINPUT=0 CFG_HUB=0 CFG_MIDI=1  # MIDI-only (auto-sizes to 4 KB!)
#   make fw CFG_GAMEPAD=0 CFG_XINPUT=0 CFG_HID_RDESC=0                              # KBD+MOUSE+HUB boot-only (4 KB!)
#   make update-prebuilt                            # Refresh checked-in rtl/usb_hid_host_fw.hex for default config

RISCV_PREFIX  ?= riscv64-unknown-elf-
RISCV_TOOLBIN ?=

CC      := $(RISCV_PREFIX)gcc
OBJCOPY := $(RISCV_PREFIX)objcopy
OBJDUMP := $(RISCV_PREFIX)objdump
SIZE    := $(RISCV_PREFIX)size

YOSYS      ?= yosys
NEXTPNR    ?= nextpnr-himbaechel
GOWIN_PACK ?= gowin_pack
GW_SH      ?= gw_sh

IVERILOG ?= iverilog
VVP      ?= vvp

BUILD := build

# =========================================================================
# Fine-Grained Feature & Optimization Controls
# =========================================================================
# Device classes (MIDI & UART debug default OFF; others default ON)
CFG_KBD       ?= 1
CFG_MOUSE     ?= 1
CFG_GAMEPAD   ?= 1
CFG_XINPUT    ?= 1
CFG_HUB       ?= 1
CFG_MIDI      ?= 0
CFG_MSC       ?= 0
CFG_HS        ?= 0

# Fine-grained sub-features
CFG_HID_RDESC ?= $(shell if [ "$(CFG_GAMEPAD)" = "1" ] || [ "$(CFG_MOUSE)" = "1" ]; then echo 1; else echo 0; fi)
CFG_RUMBLE    ?= $(CFG_XINPUT)
CFG_UART_DBG  ?= 0

# Optimization goal: lut (RV32I W=1, smallest LUT), bram (RV32IC W=1, fewest BRAM), fast (RV32I W=4 QERV)
OPT ?= lut

ifeq ($(OPT),bram)
  CPU_W      ?= 1
  COMPRESSED ?= 1
else ifeq ($(OPT),fast)
  CPU_W      ?= 4
  COMPRESSED ?= 0
else
  CPU_W      ?= 1
  COMPRESSED ?= 0
endif

# BRAM size in KB: auto (smallest of 4/6/8 KB that fits + 512B stack) or explicit 4 / 6 / 8
BRAM_KB ?= auto

ifeq ($(COMPRESSED),1)
  MARCH := rv32ic
else
  MARCH := rv32i
endif
MABI := ilp32

CFG_FLAGS := -DCFG_KBD=$(CFG_KBD) -DCFG_MOUSE=$(CFG_MOUSE) \
             -DCFG_GAMEPAD=$(CFG_GAMEPAD) -DCFG_XINPUT=$(CFG_XINPUT) \
             -DCFG_HUB=$(CFG_HUB) -DCFG_MIDI=$(CFG_MIDI) -DCFG_MSC=$(CFG_MSC) -DCFG_HS=$(CFG_HS) \
             -DCFG_HID_RDESC=$(CFG_HID_RDESC) -DCFG_RUMBLE=$(CFG_RUMBLE) \
             -DCFG_UART_DBG=$(CFG_UART_DBG)

B_FLAG := $(if $(RISCV_TOOLBIN),-B$(RISCV_TOOLBIN),)

# High-Speed: these make the firmware about 200 bytes smaller, and it needs them
HS_FLAGS := $(if $(filter 1,$(CFG_HS)),-fno-move-loop-invariants -fno-caller-saves,)

CFLAGS := $(B_FLAG) -march=$(MARCH) -mabi=$(MABI) $(HS_FLAGS) \
          -Os -flto -msave-restore -ffreestanding -fno-builtin -fno-pic -fno-pie \
          -fno-stack-protector -ffunction-sections -fdata-sections \
          -Wall -Wextra -Wno-unused-parameter \
          -Ifw/common -Ifw/usb $(CFG_FLAGS) $(EXTRA_CFLAGS)

LDFLAGS := $(B_FLAG) -march=$(MARCH) -mabi=$(MABI) \
           -nostdlib -static -no-pie

FW_SRCS := \
	fw/common/crt0.S \
	fw/usb/usb_core.c \
	fw/usb/usb_hid.c \
	fw/usb/usb_xinput.c \
	fw/usb/usb_midi.c \
	fw/usb/usb_msc.c \
	fw/usb/usb_hub.c \
	fw/main.c

SERV_DIR := third_party/serv/rtl
SERV_SRCS := \
	$(SERV_DIR)/serv_aligner.v \
	$(SERV_DIR)/serv_alu.v \
	$(SERV_DIR)/serv_bufreg.v \
	$(SERV_DIR)/serv_bufreg2.v \
	$(SERV_DIR)/serv_compdec.v \
	$(SERV_DIR)/serv_csr.v \
	$(SERV_DIR)/serv_ctrl.v \
	$(SERV_DIR)/serv_debug.v \
	$(SERV_DIR)/serv_decode.v \
	$(SERV_DIR)/serv_immdec.v \
	$(SERV_DIR)/serv_mem_if.v \
	$(SERV_DIR)/serv_rf_if.v \
	$(SERV_DIR)/serv_rf_ram.v \
	$(SERV_DIR)/serv_rf_ram_if.v \
	$(SERV_DIR)/serv_state.v \
	$(SERV_DIR)/serv_top.v \
	$(SERV_DIR)/serv_rf_top.v

CORE_SRCS := \
	$(SERV_SRCS) \
	rtl/serv_8bit_bram.v \
	rtl/usb_sie_phy.v \
	rtl/usb_sie_ulpi.v \
	rtl/host_out_regs.v \
	rtl/usb_msc_port.v \
	rtl/uart_tx_mini.v \
	rtl/usb_hid_host_min.v \
	rtl/usb_hid_host.v

.PHONY: all fw fw-sim update-prebuilt sim-phy-sie sim-ulpi-sie sim-soc sim-hub-slow sim-hub-replug sim-minimal test-all test-ulpi test-msc test-hs test-uart test-configs \
        synth-audit bitstream-console60k flash-console60k bitstream-nano20k flash-nano20k \
        clean-fw clean

all: fw

$(BUILD):
	mkdir -p $(BUILD)

fw: | $(BUILD)
	python3 tools/build_fw.py \
	  --cc "$(CC)" --size "$(SIZE)" --objcopy "$(OBJCOPY)" --objdump "$(OBJDUMP)" \
	  --cflags "$(CFLAGS)" --ldflags "$(LDFLAGS)" --srcs "$(FW_SRCS)" \
	  --out-prefix "$(BUILD)/fw" --bram-kb "$(BRAM_KB)" \
	  --cfg-vh "$(BUILD)/usb_hid_host_cfg.vh" \
	  --cpu-w "$(CPU_W)" --compressed "$(COMPRESSED)" \
	  --cfg-kbd "$(CFG_KBD)" --cfg-mouse "$(CFG_MOUSE)" \
	  --cfg-gamepad "$(CFG_GAMEPAD)" --cfg-xinput "$(CFG_XINPUT)" \
	  --cfg-rumble "$(CFG_RUMBLE)" --cfg-midi "$(CFG_MIDI)" --cfg-msc "$(CFG_MSC)" --cfg-hs "$(CFG_HS)" \
	  --cfg-hub "$(CFG_HUB)" --cfg-uart-dbg "$(CFG_UART_DBG)"

update-prebuilt:
	$(MAKE) fw OPT=lut BRAM_KB=8 CFG_KBD=1 CFG_MOUSE=1 CFG_GAMEPAD=1 CFG_XINPUT=1 CFG_HUB=1 CFG_MIDI=0 CFG_UART_DBG=0
	cp -f $(BUILD)/fw.hex rtl/usb_hid_host_fw.hex

fw-sim: | $(BUILD)
	python3 tools/build_fw.py \
	  --cc "$(CC)" --size "$(SIZE)" --objcopy "$(OBJCOPY)" --objdump "$(OBJDUMP)" \
	  --cflags "$(CFLAGS) -DSIM_FAST" --ldflags "$(LDFLAGS)" --srcs "$(FW_SRCS)" \
	  --out-prefix "$(BUILD)/fw_sim" --bram-kb "$(BRAM_KB)" \
	  --cfg-vh "$(BUILD)/fw_sim_cfg.vh" \
	  --cpu-w "$(CPU_W)" --compressed "$(COMPRESSED)" \
	  --cfg-kbd "$(CFG_KBD)" --cfg-mouse "$(CFG_MOUSE)" \
	  --cfg-gamepad "$(CFG_GAMEPAD)" --cfg-xinput "$(CFG_XINPUT)" \
	  --cfg-rumble "$(CFG_RUMBLE)" --cfg-midi "$(CFG_MIDI)" --cfg-msc "$(CFG_MSC)" --cfg-hs "$(CFG_HS)" \
	  --cfg-hub "$(CFG_HUB)" --cfg-uart-dbg "$(CFG_UART_DBG)"

sim-phy-sie: | $(BUILD)
	$(IVERILOG) -g2012 -o $(BUILD)/tb_phy_sie.vvp rtl/serv_8bit_bram.v rtl/usb_sie_phy.v rtl/usb_sie_ulpi.v sim/usb_phy_gpio.v sim/usb3300_model.v sim/tb_phy_sie.v
	$(VVP) $(BUILD)/tb_phy_sie.vvp

# Same testbench on the ULPI engine: plain, random PHY interruptions, slow NXT
sim-ulpi-sie: | $(BUILD)
	for a in "0 1" "1 1" "1 0"; do set -- $$a; \
	  $(IVERILOG) -g2012 -P tb_phy_sie.PHY_ULPI=1 -P tb_phy_sie.INJECT=$$1 -P tb_phy_sie.BURST=$$2 \
	    -o $(BUILD)/tb_ulpi_sie.vvp rtl/serv_8bit_bram.v rtl/usb_sie_phy.v rtl/usb_sie_ulpi.v \
	    sim/usb_phy_gpio.v sim/usb3300_model.v sim/tb_phy_sie.v && \
	  $(VVP) $(BUILD)/tb_ulpi_sie.vvp || exit 1; \
	done

sim-minimal: | $(BUILD)
	$(IVERILOG) -g2012 -DSIM_FAST -o $(BUILD)/tb_minimal.vvp $(CORE_SRCS) rtl/usb_hid_host_v1.v sim/usb_phy_gpio.v sim/tb_minimal.v
	$(VVP) $(BUILD)/tb_minimal.vvp

DEV_MODE ?= 0
PHY_ULPI ?= 0

sim-soc: fw-sim
	$(IVERILOG) -g2012 -DINIT_BRAM_HEX -DSERV_CLEAR_RAM \
	  -I$(BUILD) \
	  -P tb_usb_hid_host.DEV_MODE=$(DEV_MODE) \
	  -P tb_usb_hid_host.PHY_ULPI=$(PHY_ULPI) -P tb_usb_hid_host.INJECT=$(PHY_ULPI) -P tb_usb_hid_host.HS=$(CFG_HS) \
	  -o $(BUILD)/tb_host.vvp $(CORE_SRCS) sim/usb_phy_gpio.v sim/usb3300_model.v sim/usb3300_hs_model.v sim/tb_usb_hid_host.v
	$(VVP) $(BUILD)/tb_host.vvp

# A hub with a device that is not ready in time: the mouse next to it must still work
sim-hub-slow: fw-sim
	$(IVERILOG) -g2012 -DINIT_BRAM_HEX -DSERV_CLEAR_RAM -I$(BUILD) \
	  -o $(BUILD)/tb_hub_slow.vvp $(CORE_SRCS) sim/usb_phy_gpio.v sim/tb_hub_slow_device.v
	$(VVP) $(BUILD)/tb_hub_slow.vvp

# Same hub: the mouse is pulled out and put back between two looks at the port (1), a device without a driver (2)
sim-hub-replug: fw-sim
	for n in 1 2; do \
	  $(IVERILOG) -g2012 -DINIT_BRAM_HEX -DSERV_CLEAR_RAM -I$(BUILD) -P tb_hub_slow_device.SCENE=$$n -P tb_hub_slow_device.SLOW_MS=0 \
	    -o $(BUILD)/tb_hub_replug.vvp $(CORE_SRCS) sim/usb_phy_gpio.v sim/tb_hub_slow_device.v && \
	  $(VVP) $(BUILD)/tb_hub_replug.vvp || exit 1; \
	done

test-all: sim-phy-sie sim-minimal
	$(MAKE) sim-soc CFG_MIDI=1 DEV_MODE=0
	$(MAKE) sim-soc CFG_MIDI=1 DEV_MODE=1
	$(MAKE) sim-soc CFG_MIDI=1 DEV_MODE=2
	$(MAKE) sim-soc CFG_MIDI=1 DEV_MODE=3
	$(MAKE) sim-soc CFG_MIDI=1 DEV_MODE=4
	$(MAKE) sim-soc CFG_MIDI=1 DEV_MODE=5
	$(MAKE) sim-hub-slow
	$(MAKE) sim-hub-replug

# Same six device modes and the same firmware through the ULPI engine
test-ulpi: sim-ulpi-sie
	$(MAKE) sim-soc CFG_MIDI=1 PHY_ULPI=1 DEV_MODE=0
	$(MAKE) sim-soc CFG_MIDI=1 PHY_ULPI=1 DEV_MODE=1
	$(MAKE) sim-soc CFG_MIDI=1 PHY_ULPI=1 DEV_MODE=2
	$(MAKE) sim-soc CFG_MIDI=1 PHY_ULPI=1 DEV_MODE=3
	$(MAKE) sim-soc CFG_MIDI=1 PHY_ULPI=1 DEV_MODE=4
	$(MAKE) sim-soc CFG_MIDI=1 PHY_ULPI=1 DEV_MODE=5

# Flash drive and keyboard: one device (6), then behind a hub (7). On D+/D- and on ULPI.
test-msc:
	for u in 0 1; do for d in 6 7; do \
	  $(MAKE) sim-soc OPT=bram CFG_MSC=1 PHY_ULPI=$$u DEV_MODE=$$d || exit 1; \
	done; done

# High-Speed: flash drive alone, on a hub next to a slow keyboard, and slower devices only (splits)
test-hs:
	for d in 6 7 4; do $(MAKE) sim-soc OPT=bram CFG_MSC=1 CFG_HS=1 PHY_ULPI=1 DEV_MODE=$$d || exit 1; done

# Debug UART on: the receiver in the testbench must read clean 115200 baud text on both engines
test-uart:
	$(MAKE) sim-soc OPT=bram CFG_UART_DBG=1 PHY_ULPI=0 DEV_MODE=4
	$(MAKE) sim-soc OPT=bram CFG_UART_DBG=1 PHY_ULPI=1 DEV_MODE=4

test-configs:
	# Default config (CFG_MIDI=0, OPT=lut) -> 8 KB
	$(MAKE) sim-soc DEV_MODE=4
	# Default config w/ OPT=bram -> auto-sizes to 6 KB (3 BSRAM!)
	$(MAKE) sim-soc OPT=bram DEV_MODE=4
	# MIDI-only -> auto-sizes to 4 KB (2 BSRAM) on pure RV32I!
	$(MAKE) sim-soc CFG_KBD=0 CFG_MOUSE=0 CFG_GAMEPAD=0 CFG_XINPUT=0 CFG_HUB=0 CFG_MIDI=1 DEV_MODE=3
	# Boot KBD+MOUSE+HUB (CFG_HID_RDESC=0) -> auto-sizes to 4 KB on pure RV32I!
	$(MAKE) sim-soc CFG_GAMEPAD=0 CFG_XINPUT=0 CFG_HID_RDESC=0 CFG_MIDI=0 DEV_MODE=0
	# Fast QERV (OPT=fast, W=4)
	$(MAKE) sim-soc OPT=fast DEV_MODE=2

synth-audit:
	./tools/synth_audit.sh

# =========================================================================
# Tang Console 60K (GW5AT-60B) via Gowin EDA (gw_sh)
# =========================================================================
CONSOLE60K_SRCS := \
	boards/tang-console-60k/defines.v \
	boards/tang-console-60k/gowin_pll_usb.v \
	boards/tang-console-60k/top.v

$(BUILD)/tang_console_60k.fs: $(BUILD)/fw.hex $(CORE_SRCS) $(CONSOLE60K_SRCS) boards/tang-console-60k/console60k.cst boards/tang-console-60k/console60k.sdc boards/tang-console-60k/build_gowin.tcl
	QT_QPA_PLATFORM=offscreen $(GW_SH) boards/tang-console-60k/build_gowin.tcl
	cp -f impl/pnr/tang_console_60k.fs $@

bitstream-console60k:
	$(MAKE) fw OPT=bram BRAM_KB=8 CFG_MIDI=1 CFG_UART_DBG=1
	$(MAKE) $(BUILD)/tang_console_60k.fs

flash-console60k: $(BUILD)/tang_console_60k.fs
	openFPGALoader -b tangconsole $(BUILD)/tang_console_60k.fs

# =========================================================================
# Tang Nano 20K (GW2AR-18C) via Open-Source Yosys + nextpnr-himbaechel + gowin_pack
# =========================================================================
NANO20K_SRCS := \
	boards/tang-nano-20k/gowin_pll_48m.v \
	boards/tang-nano-20k/top.v

$(BUILD)/tang_nano_20k.json: $(BUILD)/fw.hex $(CORE_SRCS) $(NANO20K_SRCS) | $(BUILD)
	$(YOSYS) -q -p "read_verilog -DINIT_BRAM_HEX $(CORE_SRCS) $(NANO20K_SRCS); synth_gowin -family gw2a -nolutram -nowidelut -noalu -top usb_hid_host_nano20k -json $@"

$(BUILD)/tang_nano_20k_pnr.json: $(BUILD)/tang_nano_20k.json boards/tang-nano-20k/nano2k.cst
	$(NEXTPNR) --json $< --write $@ --device GW2AR-LV18QN88C8/I7 --vopt family=GW2A-18C --vopt cst=boards/tang-nano-20k/nano2k.cst --freq 48

$(BUILD)/tang_nano_20k.fs: $(BUILD)/tang_nano_20k_pnr.json
	$(GOWIN_PACK) -d GW2A-18C -o $@ $<

bitstream-nano20k:
	$(MAKE) fw OPT=bram BRAM_KB=8 CFG_MIDI=1 CFG_UART_DBG=1
	$(MAKE) $(BUILD)/tang_nano_20k.fs

flash-nano20k: $(BUILD)/tang_nano_20k.fs
	openFPGALoader -b tangnano20k $(BUILD)/tang_nano_20k.fs

clean-fw:
	rm -f $(BUILD)/fw.elf $(BUILD)/fw.bin $(BUILD)/fw.hex $(BUILD)/usb_hid_host_cfg.vh

clean:
	rm -rf $(BUILD) impl
