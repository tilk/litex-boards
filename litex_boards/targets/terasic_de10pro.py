#!/usr/bin/env python3

#
# This file is part of LiteX-Boards.
#
# Copyright (c) 2026 Marek Materzok <tilk@tilk.eu>
# SPDX-License-Identifier: BSD-2-Clause
#
# Terasic DE10-Pro (Stratix 10 GX).
#
# Requires Quartus Prime Pro (Stratix 10): the IOPLL and the DDR4 EMIF are generated as Platform
# Designer systems during the build.
#
# The board has no UART: the default console is a JTAG UART (alt_jtag_atlantic, use juart-terminal
# from Quartus on the host). --uart-name=serial uses a 1.8V USB-UART on the J5 header instead.

from migen import *
from migen.genlib.cdc import MultiReg
from migen.genlib.resetsync import AsyncResetSynchronizer

from litex.gen import *

from litex_boards.platforms import terasic_de10pro

from litex.soc.interconnect     import stream
from litex.soc.interconnect     import wishbone
from litex.soc.interconnect.csr import *
from litex.soc.interconnect.avalon import Wishbone2AvalonMM

from litex.soc.integration.soc      import SoCRegion
from litex.soc.integration.soc_core import *
from litex.soc.integration.builder  import *

from litex.soc.cores.led  import LedChaser
from litex.soc.cores.uart import UART

# Platform Designer Helpers ------------------------------------------------------------------------

def _add_qsys_system(platform, name, instances, exports):
    # Platform Designer system, generated from Tcl at build time by the Quartus Pro toolchain.
    tcl = []
    tcl.append("package require qsys")
    tcl.append(f"create_system {name}")
    tcl.append("set_project_property DEVICE_FAMILY {Stratix 10}")
    tcl.append(f"set_project_property DEVICE {{{platform.device}}}")
    for inst, kind, parameters in instances:
        tcl.append(f"add_instance {inst} {kind}")
        for param, value in parameters.items():
            tcl.append(f"set_instance_parameter_value {inst} {{{param}}} {{{value}}}")
    for export, iface in exports:
        tcl.append(f"set_interface_property {export} EXPORT_OF {iface}")
    tcl.append("sync_sysinfo_parameters")
    tcl.append(f"save_system {name}.qsys")
    platform.toolchain.add_qsys_system(name, tcl)
    # Register the generated sub-IPs (<name>_<instance>.ip) in the Quartus project.
    for inst, kind, parameters in instances:
        platform.add_platform_command(f"set_global_assignment -name IP_FILE ip/{name}/{name}_{inst}.ip")

# Stratix 10 IOPLL ---------------------------------------------------------------------------------

class S10IOPLL(LiteXModule):
    """Stratix 10 IOPLL (altera_iopll generated as a Platform Designer system)."""
    def __init__(self, platform, name, clkin, clkin_freq, clkouts):
        self.reset  = Signal()
        self.locked = Signal()

        # # #

        parameters = {
            "gui_reference_clock_frequency" : clkin_freq/1e6,
            "gui_use_locked"                : "true",
            "gui_number_of_clocks"          : len(clkouts),
            "gui_en_reconf"                 : "false",
            "gui_operation_mode"            : "direct",
        }
        for i, (cd, freq) in enumerate(clkouts):
            parameters[f"gui_output_clock_frequency{i}"] = freq/1e6
        exports = [
            ("refclk", "iopll.refclk"),
            ("reset",  "iopll.reset"),
            ("locked", "iopll.locked"),
        ] + [(f"outclk{i}", f"iopll.outclk{i}") for i in range(len(clkouts))]
        _add_qsys_system(platform, name,
            instances = [("iopll", "altera_iopll", parameters)],
            exports   = exports,
        )

        ios = dict(
            i_refclk_clk     = clkin,
            i_reset_reset    = self.reset,
            o_locked_export  = self.locked,
        )
        for i, (cd, freq) in enumerate(clkouts):
            ios[f"o_outclk{i}_clk"] = cd.clk
            self.specials += AsyncResetSynchronizer(cd, ~self.locked)
        self.specials += Instance(name, **ios)

# Stratix 10 DDR4 (EMIF) ---------------------------------------------------------------------------

class S10DDR4(LiteXModule):
    """DDR4 SO-DIMM on the Stratix 10 Hard Memory Controller (altera_emif_s10).

    The EMIF (configured as Terasic's DDR4 demonstrations: DDR4-2400 4GB ECC SO-DIMM, 300MHz
    reference clock, 512-bit Avalon-MM) is generated as a Platform Designer system. The Wishbone
    bus is crossed to the EMIF user clock domain (300MHz) and each access is done as a single
    Avalon-MM transfer. Accesses wait for the calibration and return an error when it failed.
    """
    data_width = 512

    def __init__(self, platform, name, pads, refclk, size=4*GIGABYTE):
        self.bus         = wishbone.Interface(data_width=self.data_width, address_width=32, addressing="word")
        self.calibration = CSRStatus(fields=[
            CSRField("success", size=1, description="Calibration success."),
            CSRField("fail",    size=1, description="Calibration failure."),
        ])

        # # #

        self.cd_ddr4 = ClockDomain("ddr4")
        avalon_address_width = log2_int(size//(self.data_width//8))

        # EMIF IP Parameters (From Terasic DE10-Pro RTL_DDR4_x4_ECC/16GB, DDR4-2400 4GB ECC SO-DIMM).
        parameters = {
            "PROTOCOL_ENUM"                         : "PROTOCOL_DDR4",
            "PHY_DDR4_CONFIG_ENUM"                  : "CONFIG_PHY_AND_HARD_CTRL",
            "PHY_DDR4_MEM_CLK_FREQ_MHZ"             : "1200.0",
            "PHY_DDR4_RATE_ENUM"                    : "RATE_QUARTER",
            "PHY_DDR4_DEFAULT_IO"                   : "false",
            "PHY_DDR4_USER_AC_IO_STD_ENUM"          : "IO_STD_SSTL_12",
            "PHY_DDR4_USER_AC_MODE_ENUM"            : "OUT_OCT_40_CAL",
            "PHY_DDR4_USER_AC_SLEW_RATE_ENUM"       : "SLEW_RATE_FAST",
            "PHY_DDR4_USER_CK_IO_STD_ENUM"          : "IO_STD_SSTL_12",
            "PHY_DDR4_USER_CK_MODE_ENUM"            : "OUT_OCT_40_CAL",
            "PHY_DDR4_USER_CK_SLEW_RATE_ENUM"       : "SLEW_RATE_FAST",
            "PHY_DDR4_USER_DATA_IO_STD_ENUM"        : "IO_STD_POD_12",
            "PHY_DDR4_USER_DATA_OUT_MODE_ENUM"      : "OUT_OCT_34_CAL",
            "PHY_DDR4_USER_DATA_IN_MODE_ENUM"       : "IN_OCT_48_CAL",
            "PHY_DDR4_USER_PLL_REF_CLK_IO_STD_ENUM" : "IO_STD_LVDS_NO_OCT",
            "PHY_DDR4_USER_RZQ_IO_STD_ENUM"         : "IO_STD_CMOS_12",
            "MEM_DDR4_FORMAT_ENUM"                  : "MEM_FORMAT_SODIMM",
            "MEM_DDR4_DQ_WIDTH"                     : "72",
            "MEM_DDR4_RANKS_PER_DIMM"               : "1",
            "MEM_DDR4_ROW_ADDR_WIDTH"               : "15",
            "MEM_DDR4_COL_ADDR_WIDTH"               : "10",
            "MEM_DDR4_BANK_ADDR_WIDTH"              : "2",
            "MEM_DDR4_BANK_GROUP_WIDTH"             : "2",
            "MEM_DDR4_DM_EN"                        : "true",
            "MEM_DDR4_ALERT_PAR_EN"                 : "true",
            "MEM_DDR4_ALERT_N_PLACEMENT_ENUM"       : "DDR4_ALERT_N_PLACEMENT_DATA_LANES",
            "MEM_DDR4_ALERT_N_DQS_GROUP"            : "0",
            "MEM_DDR4_SPEEDBIN_ENUM"                : "DDR4_SPEEDBIN_2400",
            "MEM_DDR4_TCL"                          : "20",
            "MEM_DDR4_WTCL"                         : "16",
            "MEM_DDR4_TRCD_NS"                      : "14.16",
            "MEM_DDR4_TRP_NS"                       : "14.16",
            "MEM_DDR4_TDQSCK_PS"                    : "175",
            "MEM_DDR4_TIS_PS"                       : "62",
            "MEM_DDR4_TIH_PS"                       : "87",
            "MEM_DDR4_TQSH_CYC"                     : "0.4",
            "MEM_DDR4_VDIVW_TOTAL"                  : "130",
            "MEM_DDR4_RTT_NOM_ENUM"                 : "DDR4_RTT_NOM_RZQ_5",
            "MEM_DDR4_DRV_STR_ENUM"                 : "DDR4_DRV_STR_RZQ_7",
            "MEM_DDR4_RTT_WR_ENUM"                  : "DDR4_RTT_WR_ODT_DISABLED",
            "MEM_DDR4_RTT_PARK"                     : "DDR4_RTT_PARK_ODT_DISABLED",
            "MEM_DDR4_WRITE_DBI"                    : "false",
            "MEM_DDR4_READ_DBI"                     : "true",
            "BOARD_DDR4_IS_SKEW_WITHIN_AC_DESKEWED" : "true",
            "BOARD_DDR4_AC_TO_CK_SKEW_NS"           : "-2.10241E-4",
            "BOARD_DDR4_DQS_TO_CK_SKEW_NS"          : "-0.048363933",
            "BOARD_DDR4_MAX_CK_DELAY_NS"            : "0.565703659",
            "BOARD_DDR4_MAX_DQS_DELAY_NS"           : "0.597036059",
            "BOARD_DDR4_PKG_BRD_SKEW_WITHIN_AC_NS"  : "0.002277926",
            "BOARD_DDR4_PKG_BRD_SKEW_WITHIN_DQS_NS" : "0.001410759",
            "BOARD_DDR4_SKEW_BETWEEN_DQS_NS"        : "0.159407567",
            "CTRL_DDR4_AVL_PROTOCOL_ENUM"           : "CTRL_AVL_PROTOCOL_MM",
            "CTRL_DDR4_ECC_EN"                      : "true",
            "CTRL_DDR4_ECC_AUTO_CORRECTION_EN"      : "false",
            "CTRL_DDR4_MMR_EN"                      : "false",
        }
        _add_qsys_system(platform, name,
            instances = [("emif", "altera_emif_s10", parameters)],
            exports   = [
                ("pll_ref_clk",      "emif.pll_ref_clk"),
                ("oct",              "emif.oct"),
                ("mem",              "emif.mem"),
                ("status",           "emif.status"),
                ("emif_usr_clk",     "emif.emif_usr_clk"),
                ("emif_usr_reset_n", "emif.emif_usr_reset_n"),
                ("ctrl_amm_0",       "emif.ctrl_amm_0"),
            ],
        )

        # Clocking / Reset.
        usr_reset_n = Signal()
        self.specials += AsyncResetSynchronizer(self.cd_ddr4, ~usr_reset_n)

        # Calibration Status (ddr4 -> sys).
        cal_success = Signal()
        cal_fail    = Signal()
        cal_status  = Signal(2)
        status      = Signal(2)
        self.specials += MultiReg(Cat(cal_success, cal_fail), cal_status, "ddr4")
        self.specials += MultiReg(cal_status, status)
        self.comb += [
            self.calibration.fields.success.eq(status[0]),
            self.calibration.fields.fail.eq(status[1]),
        ]

        # Wishbone Clock Domain Crossing (sys -> ddr4).
        local_bus = wishbone.Interface(data_width=self.data_width, address_width=32, addressing="word")
        self.cdc  = wishbone.ClockDomainCrossing(self.bus, local_bus, cd_to="ddr4")

        # Wishbone -> Avalon-MM (Error when the calibration failed, wait while it is not done).
        self.bridge = bridge = ClockDomainsRenamer("ddr4")(Wishbone2AvalonMM(
            data_width           = self.data_width,
            avalon_address_width = avalon_address_width,
        ))
        avl = bridge.w2a_avl
        self.comb += [
            local_bus.connect(bridge.w2a_wb, omit={"adr", "cyc", "err"}),
            bridge.w2a_wb.adr.eq(local_bus.adr[:avalon_address_width]),
            bridge.w2a_wb.cyc.eq(local_bus.cyc & (cal_status == 0b01)),
            local_bus.err.eq(local_bus.cyc & local_bus.stb & cal_status[1]),
        ]

        # EMIF.
        amm_ready = Signal()
        self.comb += avl.waitrequest.eq(~amm_ready)
        self.specials += Instance(name,
            # Clk / Rst.
            i_pll_ref_clk_clk                 = refclk,
            o_emif_usr_clk_clk                = self.cd_ddr4.clk,
            o_emif_usr_reset_n_reset_n        = usr_reset_n,

            # Calibration.
            i_oct_oct_rzqin                   = pads.rzq,
            o_status_local_cal_success        = cal_success,
            o_status_local_cal_fail           = cal_fail,

            # Avalon-MM.
            o_ctrl_amm_0_waitrequest_n        = amm_ready,
            i_ctrl_amm_0_read                 = avl.read,
            i_ctrl_amm_0_write                = avl.write,
            i_ctrl_amm_0_address              = avl.address,
            o_ctrl_amm_0_readdata             = avl.readdata,
            i_ctrl_amm_0_writedata            = avl.writedata,
            i_ctrl_amm_0_burstcount           = Constant(1, 7),
            i_ctrl_amm_0_byteenable           = avl.byteenable,
            o_ctrl_amm_0_readdatavalid        = avl.readdatavalid,

            # DDR4.
            o_mem_mem_ck                      = pads.ck_p,
            o_mem_mem_ck_n                    = pads.ck_n,
            o_mem_mem_a                       = pads.a,
            o_mem_mem_act_n                   = pads.act_n,
            o_mem_mem_ba                      = pads.ba,
            o_mem_mem_bg                      = pads.bg,
            o_mem_mem_cke                     = pads.cke,
            o_mem_mem_cs_n                    = pads.cs_n,
            o_mem_mem_odt                     = pads.odt,
            o_mem_mem_reset_n                 = pads.reset_n,
            o_mem_mem_par                     = pads.par,
            i_mem_mem_alert_n                 = pads.alert_n,
            io_mem_mem_dqs                    = pads.dqs_p,
            io_mem_mem_dqs_n                  = pads.dqs_n,
            io_mem_mem_dq                     = pads.dq,
            io_mem_mem_dbi_n                  = pads.dbi_n,
        )

# JTAG UART (alt_jtag_atlantic) --------------------------------------------------------------------

class JTAGAtlanticPHY(LiteXModule):
    """UART PHY over the Intel JTAG UART link (alt_jtag_atlantic, juart-terminal on the host)."""
    def __init__(self, fifo_depth=64):
        self.sink   = sink   = stream.Endpoint([("data", 8)]) # FPGA -> Host.
        self.source = source = stream.Endpoint([("data", 8)]) # Host -> FPGA.

        # # #

        # FPGA -> Host: the link requests a byte with r_ena, the byte is presented on the next cycle
        # with r_val.
        r_ena = Signal()
        r_val = Signal()
        r_dat = Signal(8)
        self.comb += sink.ready.eq(r_ena)
        self.sync += [
            r_val.eq(r_ena & sink.valid),
            r_dat.eq(sink.data),
        ]

        # Host -> FPGA: the link writes a byte with t_ena when t_dav (space available) is set.
        self.rx_fifo = rx_fifo = stream.SyncFIFO([("data", 8)], fifo_depth)
        t_ena = Signal()
        t_dav = Signal()
        t_dat = Signal(8)
        self.comb += [
            rx_fifo.sink.valid.eq(t_ena),
            rx_fifo.sink.data.eq(t_dat),
            rx_fifo.source.connect(source),
        ]
        self.sync += t_dav.eq(rx_fifo.level < (fifo_depth - 2))

        self.specials += Instance("alt_jtag_atlantic",
            p_INSTANCE_ID             = Constant(0, 32),
            p_LOG2_RXFIFO_DEPTH       = Constant(log2_int(fifo_depth), 32),
            p_LOG2_TXFIFO_DEPTH       = Constant(log2_int(fifo_depth), 32),
            p_SLD_AUTO_INSTANCE_INDEX = "YES",
            i_clk     = ClockSignal("sys"),
            i_rst_n   = ~ResetSignal("sys"),
            o_r_ena   = r_ena,
            i_r_val   = r_val,
            i_r_dat   = r_dat,
            o_t_ena   = t_ena,
            i_t_dav   = t_dav,
            o_t_dat   = t_dat,
            o_t_pause = Open(),
        )

# CRG ----------------------------------------------------------------------------------------------

class _CRG(LiteXModule):
    def __init__(self, platform, sys_clk_freq):
        self.rst    = Signal()
        self.cd_sys = ClockDomain()

        # # #

        # Clk / Rst.
        clk50 = platform.request("clk50")
        rst_n = platform.request("cpu_reset_n")

        # Reset Release (Hold reset until the whole device has entered user mode).
        ninit_done = Signal()
        _add_qsys_system(platform, "s10_rst_release",
            instances = [("rst_release", "altera_s10_user_rst_clkgate", {})],
            exports   = [("ninit_done", "rst_release.ninit_done")],
        )
        self.specials += Instance("s10_rst_release", o_ninit_done_ninit_done=ninit_done)

        # PLL.
        self.pll = pll = S10IOPLL(platform, "s10_sys_pll",
            clkin      = clk50,
            clkin_freq = 50e6,
            clkouts    = [(self.cd_sys, sys_clk_freq)],
        )
        self.comb += pll.reset.eq(ninit_done | ~rst_n | self.rst)

# BaseSoC ------------------------------------------------------------------------------------------

class BaseSoC(SoCCore):
    def __init__(self, sys_clk_freq=100e6, variant="gx280",
        with_ddr4       = False,
        ddr4_size       = 1*GIGABYTE,
        with_led_chaser = True,
        **kwargs):
        platform = terasic_de10pro.Platform(variant=variant)

        # CRG --------------------------------------------------------------------------------------
        self.crg = _CRG(platform, sys_clk_freq)

        # SoCCore ----------------------------------------------------------------------------------
        with_jtag_atlantic = (kwargs.get("uart_name", "jtag_uart") == "jtag_uart")
        if with_jtag_atlantic:
            kwargs["with_uart"] = False
        if with_ddr4:
            kwargs["integrated_main_ram_size"] = 0
        SoCCore.__init__(self, platform, sys_clk_freq, ident="LiteX SoC on Terasic DE10-Pro", **kwargs)

        # JTAG UART --------------------------------------------------------------------------------
        if with_jtag_atlantic:
            self.uart_phy = JTAGAtlanticPHY()
            self.uart     = UART(self.uart_phy, tx_fifo_depth=16, rx_fifo_depth=16)
            if self.irq.enabled:
                self.irq.add("uart", use_loc_if_exists=True)
            else:
                self.add_constant("UART_POLLING")

        # DDR4 SDRAM -------------------------------------------------------------------------------
        if with_ddr4 and not self.integrated_main_ram_size:
            self.ddr4 = S10DDR4(platform, "s10_ddr4",
                pads        = platform.request("ddr4", 0),
                refclk      = platform.request("ddr4_refclk", 0),
            )
            # L2 Cache (Full 512-bit lines towards the EMIF).
            main_ram_bus = wishbone.Interface(data_width=self.bus.data_width, address_width=self.bus.address_width, addressing="word")
            self.l2_cache = wishbone.Cache(
                cachesize = 8*KILOBYTE//4,
                master    = main_ram_bus,
                slave     = self.ddr4.bus,
            )
            self.bus.add_slave("main_ram", main_ram_bus, SoCRegion(origin=self.mem_map["main_ram"], size=ddr4_size))
            platform.toolchain.additional_sdc_commands.append(
                "set_clock_groups -asynchronous "
                "-group [get_clocks {*s10_sys_pll*}] "
                "-group [get_clocks {*s10_ddr4*}]")

        # Leds -------------------------------------------------------------------------------------
        if with_led_chaser:
            self.leds = LedChaser(
                pads         = platform.request_all("user_led_n"),
                sys_clk_freq = sys_clk_freq,
                polarity     = 1)

# Build --------------------------------------------------------------------------------------------

def main():
    from litex.build.parser import LiteXArgumentParser
    parser = LiteXArgumentParser(platform=terasic_de10pro.Platform, description="LiteX SoC on Terasic DE10-Pro.")
    parser.add_target_argument("--sys-clk-freq", default=100e6, type=float, help="System clock frequency.")
    parser.add_target_argument("--variant",      default="gx280",
        choices = sorted(terasic_de10pro._variants),
        help    = "Board FPGA variant.")
    parser.add_target_argument("--with-ddr4",    action="store_true", help="Enable DDR4 SO-DIMM (Port A) as main RAM.")

    # Overrides defaults.
    parser.set_defaults(synth_tool="quartus_syn")
    parser.set_defaults(conv_tool="quartus_pfg")
    parser.set_defaults(uart_name="jtag_uart")
    args = parser.parse_args()

    soc = BaseSoC(
        sys_clk_freq = args.sys_clk_freq,
        variant      = args.variant,
        with_ddr4    = args.with_ddr4,
        **parser.soc_argdict
    )
    builder = Builder(soc, **parser.builder_argdict)
    if args.build:
        builder.build(**parser.toolchain_argdict)

    if args.load:
        prog = soc.platform.create_programmer()
        prog.load_bitstream(builder.get_bitstream_filename(mode="sram"))

if __name__ == "__main__":
    main()
