#
# This file is part of LiteX-Boards.
#
# Copyright (c) 2026 Marek Materzok <tilk@tilk.eu>
# SPDX-License-Identifier: BSD-2-Clause
#
# Terasic DE10-Pro (Stratix 10 GX), pinout from the DE10-Pro v1.1.1 System CD Golden_Top and the
# DE10-Pro User Manual.

from litex.build.generic_platform import *
from litex.build.altera import AlteraPlatform
from litex.build.altera.programmer import USBBlaster

# Variants -----------------------------------------------------------------------------------------

_variants = {
    "gx280": "1SG280HU2F50E2VG", # DE10-Pro-GH2E2-280 (DE10-Pro-GX-280-4G, -8G...).
    "gx165": "1SG165HU2F50E2VG", # DE10-Pro-GH2E2-165.
}

# IOs ----------------------------------------------------------------------------------------------

_io = [
    # Clk / Rst.
    ("clk50",  0, Pins("BF21"), IOStandard("1.2 V")), # CLK_50_B3C.
    ("clk50",  1, Pins("AW38"), IOStandard("1.2 V")), # CLK_50_B2C.
    ("clk50",  2, Pins("J25"),  IOStandard("1.2 V")), # CLK_50_B2L.
    ("clk50",  3, Pins("J20"),  IOStandard("1.2 V")), # CLK_50_B3L.
    ("clk50",  4, Pins("M24"),  IOStandard("1.8 V")), # CLK_50_B3I.
    ("clk100", 0, Pins("U24"),  IOStandard("1.8 V")), # CLK_100_B3I.
    ("cpu_reset_n", 0, Pins("BF27"), IOStandard("1.8 V")),

    # External clock input (U.FL J3/J2).
    ("ufl_clkin", 0,
        Subsignal("p", Pins("AN27")),
        Subsignal("n", Pins("AN28")),
        IOStandard("1.8 V"),
    ),

    # Leds (Active low).
    ("user_led_n", 0, Pins("B24"), IOStandard("1.8 V")),
    ("user_led_n", 1, Pins("A24"), IOStandard("1.8 V")),
    ("user_led_n", 2, Pins("A25"), IOStandard("1.8 V")),
    ("user_led_n", 3, Pins("A26"), IOStandard("1.8 V")),

    # Buttons (Active low).
    ("user_btn_n", 0, Pins("D24"), IOStandard("1.8 V")),
    ("user_btn_n", 1, Pins("D23"), IOStandard("1.8 V")),

    # Switches.
    ("user_sw", 0, Pins("C23"), IOStandard("1.8 V")),
    ("user_sw", 1, Pins("B23"), IOStandard("1.8 V")),

    # Serial (No on-board UART: external 1.8V USB-UART on J5 GPIO_P0/GPIO_P1).
    ("serial", 0,
        Subsignal("tx", Pins("BB25")), # GPIO_P0.
        Subsignal("rx", Pins("BC26")), # GPIO_P1.
        IOStandard("1.8 V"),
    ),

    # Programmable clock generators (Si5340A: U20 QSFP28A/D and DDR4A/B, U28 QSFP28B/C and DDR4C/D).
    ("si5340", 0,
        Subsignal("scl",   Pins("BJ25")),
        Subsignal("sda",   Pins("BJ26")),
        Subsignal("intr",  Pins("BH26")),
        Subsignal("oe_n",  Pins("BH25")),
        Subsignal("rst_n", Pins("BH27")),
        IOStandard("1.8 V"),
    ),
    ("si5340", 1,
        Subsignal("scl",   Pins("G22")),
        Subsignal("sda",   Pins("H22")),
        Subsignal("intr",  Pins("H23")),
        Subsignal("oe_n",  Pins("G23")),
        Subsignal("rst_n", Pins("G24")),
        IOStandard("1.8 V"),
    ),

    # System Management (Fan control, Power monitor, Temperature sensor).
    ("fan", 0,
        Subsignal("scl",     Pins("BD26")),
        Subsignal("sda",     Pins("BE27")),
        Subsignal("alert_n", Pins("BE26")),
        IOStandard("1.8 V"),
    ),
    ("power_monitor", 0,
        Subsignal("scl",     Pins("F24")),
        Subsignal("sda",     Pins("F22")),
        Subsignal("alert_n", Pins("E24")),
        IOStandard("1.8 V"),
    ),
    ("temp", 0,
        Subsignal("scl", Pins("E22")),
        Subsignal("sda", Pins("E23")),
        IOStandard("1.8 V"),
    ),

    # Flash (128MB, shared with the MAX V CPLD that configures the FPGA through AVST x8).
    ("flash", 0,
        Subsignal("clk",       Pins("U23")),
        Subsignal("a",         Pins(
            "V22  P23  K22  R21  K24  K23  R24  AR28",
            "AR27 AN26 AP26 AN25 AU27 AP28 AT27 AY28",
            "AY26 AP30 AW25 BB27 AT26 AP31 P24  AV26",
            "AV27 AP29 N22")), # A[27:1].
        Subsignal("d",         Pins(
            "N23 R22 U20 L22 J23 U22 V23 V21",
            "M23 R23 T20 V24 M22 T22 T21 J24")),
        Subsignal("ce_n",      Pins("AR26")),
        Subsignal("we_n",      Pins("AT25")),
        Subsignal("oe_n",      Pins("AV25")),
        Subsignal("adv_n",     Pins("AU25")),
        Subsignal("reset_n",   Pins("AP25")),
        Subsignal("rdy_bsy_n", Pins("AW26")),
        IOStandard("1.8 V"),
    ),

    # DDR4 SO-DIMMs (72-bit with ECC). The EMIF IP owns the detailed memory IO constraints.
    # (Reference clocks: only the P pin is assigned, Quartus places the N pin of the LVDS pair).
    ("ddr4_refclk", 0, Pins("M35"), IOStandard("LVDS")), # 300MHz (Si5340A), N: N35.
    ("ddr4", 0,
        Subsignal("a",       Pins(
            "K38 L37 M37 M38 J39 J38 K39 L39",
            "P37 R37 N37 P38 P35 K36 K37 N36 P36"),
            IOStandard("SSTL-12")),
        Subsignal("ba",      Pins("L36 T35"), IOStandard("SSTL-12")),
        Subsignal("bg",      Pins("R36 D40"), IOStandard("SSTL-12")),
        Subsignal("ck_p",    Pins("F39"),     IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("ck_n",    Pins("G39"),     IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("cke",     Pins("L40"),     IOStandard("SSTL-12")),
        Subsignal("cs_n",    Pins("G38"),     IOStandard("SSTL-12")),
        Subsignal("odt",     Pins("G40"),     IOStandard("SSTL-12")),
        Subsignal("act_n",   Pins("H38"),     IOStandard("SSTL-12")),
        Subsignal("par",     Pins("H40"),     IOStandard("SSTL-12")),
        Subsignal("alert_n", Pins("A38"),     IOStandard("1.2-V")),
        Subsignal("reset_n", Pins("E40"),     IOStandard("1.2-V")),
        Subsignal("dq",      Pins(
            "A37 B37 B35 C37 B38 C38 C35 D36",
            "H37 E39 E37 D35 E38 D38 D34 F37",
            "F35 J36 J35 E34 G35 H36 H35 H33",
            "N32 M33 K34 M34 N33 N31 K33 K32",
            "M25 P25 T25 R26 L25 N27 U25 P26",
            "U27 T29 V25 U29 U28 T30 V26 U30",
            "F25 K27 L27 H26 H25 H27 M27 G25",
            "D26 B27 G27 B25 C27 C26 F27 D25",
            "R31 T34 R34 P33 T31 U33 V32 U32"),
            IOStandard("1.2-V POD")),
        Subsignal("dqs_p",   Pins("A36 E36 G33 L32 T26 V28 J26 E26 R32"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dqs_n",   Pins("A35 F36 G34 L31 R27 V27 K26 F26 T32"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dbi_n",   Pins("C36 D39 F34 J34 N25 V30 L26 E27 U34"), IOStandard("1.2-V POD")),
        Subsignal("rzq",     Pins("P34"),     IOStandard("1.2-V")),
        Subsignal("event_n", Pins("J33"),     IOStandard("1.2 V")),
        Subsignal("scl",     Pins("L24"),     IOStandard("1.8 V")),
        Subsignal("sda",     Pins("T24"),     IOStandard("1.8 V")),
    ),

    ("ddr4_refclk", 1, Pins("J16"), IOStandard("LVDS")), # 300MHz (Si5340A), N: H16.
    ("ddr4", 1,
        Subsignal("a",       Pins(
            "C16 D16 A14 A15 B14 B13 A16 B15",
            "C15 D15 E16 F16 L14 H15 J15 G15 F15"),
            IOStandard("SSTL-12")),
        Subsignal("ba",      Pins("H17 K14"), IOStandard("SSTL-12")),
        Subsignal("bg",      Pins("J14 G13"), IOStandard("SSTL-12")),
        Subsignal("ck_p",    Pins("E14"),     IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("ck_n",    Pins("D14"),     IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("cke",     Pins("C13"),     IOStandard("SSTL-12")),
        Subsignal("cs_n",    Pins("E13"),     IOStandard("SSTL-12")),
        Subsignal("odt",     Pins("G14"),     IOStandard("SSTL-12")),
        Subsignal("act_n",   Pins("D13"),     IOStandard("SSTL-12")),
        Subsignal("par",     Pins("A12"),     IOStandard("SSTL-12")),
        Subsignal("alert_n", Pins("T15"),     IOStandard("1.2-V")),
        Subsignal("reset_n", Pins("H13"),     IOStandard("1.2-V")),
        Subsignal("dq",      Pins(
            "T16 V18 R19 U18 U19 W18 R18 V17",
            "P16 P14 P15 R13 R17 N13 R14 M13",
            "J11 K10 K11 J13 K13 L10 K12 H11",
            "F10 E10 H10 F12 G10 F11 E11 E12",
            "N20 H21 P21 K19 K21 J21 N21 L19",
            "H18 G19 J18 G20 G18 F19 K18 H20",
            "E17 D21 E18 C22 D19 F17 D18 C21",
            "B20 B18 B22 A17 B19 A20 A22 A19",
            "P18 K16 M15 M18 N16 L16 N18 M17"),
            IOStandard("1.2-V POD")),
        Subsignal("dqs_p",   Pins("U17 P12 L12 H12 M20 F20 D20 C17 L17"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dqs_n",   Pins("T17 P13 M12 G12 L20 F21 C20 C18 K17"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dbi_n",   Pins("T19 M14 J10 D11 L21 J19 E19 A21 N15"), IOStandard("1.2-V POD")),
        Subsignal("rzq",     Pins("L15"),     IOStandard("1.2-V")),
        Subsignal("event_n", Pins("L11"),     IOStandard("1.2 V")),
        Subsignal("scl",     Pins("D10"),     IOStandard("1.2 V")),
        Subsignal("sda",     Pins("P20"),     IOStandard("1.2 V")),
    ),

    ("ddr4_refclk", 2, Pins("BH33"), IOStandard("LVDS")), # 300MHz (Si5340A), N: BG33.
    ("ddr4", 2,
        Subsignal("a",       Pins(
            "AY34 BA34 BA36 AY36 AW34 AW35 BB35 BA35",
            "AW33 AY33 AW36 AV36 BJ36 BE33 BE34 BH35 BG35"),
            IOStandard("SSTL-12")),
        Subsignal("ba",      Pins("BJ34 BG34"), IOStandard("SSTL-12")),
        Subsignal("bg",      Pins("BF34 AU34"), IOStandard("SSTL-12")),
        Subsignal("ck_p",    Pins("AV33"),      IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("ck_n",    Pins("AV32"),      IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("cke",     Pins("AT35"),      IOStandard("SSTL-12")),
        Subsignal("cs_n",    Pins("AV35"),      IOStandard("SSTL-12")),
        Subsignal("odt",     Pins("AR32"),      IOStandard("SSTL-12")),
        Subsignal("act_n",   Pins("AU35"),      IOStandard("SSTL-12")),
        Subsignal("par",     Pins("AT32"),      IOStandard("SSTL-12")),
        Subsignal("alert_n", Pins("AP34"),      IOStandard("1.2-V")),
        Subsignal("reset_n", Pins("AU33"),      IOStandard("1.2-V")),
        Subsignal("dq",      Pins(
            "AP35 AT38 AP36 AR33 AN33 AR37 AR36 AR34",
            "AU38 AV40 AW40 AV37 AU37 AW39 AV38 BA37",
            "BD40 BF39 BG38 BH36 BE38 BE39 BG37 BH37",
            "BB38 BB39 BC38 BC37 BA40 AY40 BC40 BB37",
            "BF29 BE28 BJ28 BJ30 BE32 BG32 BH28 BJ29",
            "BE31 BD29 BF31 BG30 BF30 BE29 BG29 BH30",
            "BA31 BC32 BB30 AW31 BC31 AY32 BB29 BA30",
            "AU28 AT29 AW29 AY29 AT30 AU29 AU30 BA29",
            "BD36 BF35 BC36 BD33 BE36 BF36 BB34 BB33"),
            IOStandard("1.2-V POD")),
        Subsignal("dqs_p",   Pins("AT37 AY38 BF37 BD39 BH31 BC30 BA32 AW28 BD34"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dqs_n",   Pins("AT36 AY39 BE37 BD38 BJ31 BD30 BB32 AV28 BD35"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dbi_n",   Pins("AP33 AY37 BE40 BB40 BF32 BD31 AW30 AV30 BC35"), IOStandard("1.2-V POD")),
        Subsignal("rzq",     Pins("BJ35"),      IOStandard("1.2-V")),
        Subsignal("event_n", Pins("AY31"),      IOStandard("1.2 V")),
        Subsignal("scl",     Pins("BB28"),      IOStandard("1.2 V")),
        Subsignal("sda",     Pins("BH32"),      IOStandard("1.2 V")),
    ),

    ("ddr4_refclk", 3, Pins("AT17"), IOStandard("LVDS")), # 300MHz (Si5340A), N: AU17.
    ("ddr4", 3,
        Subsignal("a",       Pins(
            "AY11 AW11 BA10 BA11 BA12 AY12 AV11 AV12",
            "AW13 AY13 AW10 AV10 AN18 AR17 AR16 AT15 AT16"),
            IOStandard("SSTL-12")),
        Subsignal("ba",      Pins("AU14 AP18"), IOStandard("SSTL-12")),
        Subsignal("bg",      Pins("AR18 BF11"), IOStandard("SSTL-12")),
        Subsignal("ck_p",    Pins("BC12"),      IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("ck_n",    Pins("BB12"),      IOStandard("DIFFERENTIAL 1.2-V SSTL")),
        Subsignal("cke",     Pins("BC10"),      IOStandard("SSTL-12")),
        Subsignal("cs_n",    Pins("BE10"),      IOStandard("SSTL-12")),
        Subsignal("odt",     Pins("BE12"),      IOStandard("SSTL-12")),
        Subsignal("act_n",   Pins("BD10"),      IOStandard("SSTL-12")),
        Subsignal("par",     Pins("BC11"),      IOStandard("SSTL-12")),
        Subsignal("alert_n", Pins("BH18"),      IOStandard("1.2-V")),
        Subsignal("reset_n", Pins("BF10"),      IOStandard("1.2-V")),
        Subsignal("dq",      Pins(
            "BF17 BG19 BH20 BG17 BG18 BH17 BH21 BJ18",
            "BD20 BB18 BD19 BE18 BE21 BC18 BD18 BG20",
            "AT19 AR21 AU20 AV20 AR19 AT21 AT20 AP20",
            "BC20 BD21 BA21 BA19 AW19 AW20 BA20 BB19",
            "AY16 AV17 BB17 AY17 AV16 AW16 BC17 BA17",
            "BC15 BA16 AV15 BC13 AW14 BA15 AW15 BB13",
            "BJ16 BH12 BJ14 BF12 BG13 BH16 BJ13 BG12",
            "BF14 BD15 BD16 BC16 BD14 BF15 BE13 BG15",
            "AT12 AP15 AT14 AR14 AP13 AP16 AU12 AV13"),
            IOStandard("1.2-V POD")),
        Subsignal("dqs_p",   Pins("BJ19 BE19 AN21 AW21 AW18 BA14 BJ15 BF16 AP12"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dqs_n",   Pins("BJ20 BF19 AP21 AY21 AV18 BB14 BH15 BE16 AR13"), IOStandard("DIFFERENTIAL 1.2-V POD")),
        Subsignal("dbi_n",   Pins("BE17 BF20 AN20 BC21 AY18 AY14 BG14 BD13 AU13"), IOStandard("1.2-V POD")),
        Subsignal("rzq",     Pins("AN17"),      IOStandard("1.2-V")),
        Subsignal("event_n", Pins("BH13"),      IOStandard("1.2 V")),
        Subsignal("scl",     Pins("BE14"),      IOStandard("1.2 V")),
        Subsignal("sda",     Pins("AY19"),      IOStandard("1.2 V")),
    ),

    # PCIe (x16 edge connector).
    ("pcie_x16", 0,
        Subsignal("clk_p",  Pins("AM41")),
        Subsignal("clk_n",  Pins("AM40")),
        Subsignal("rx_p",   Pins(
            "BH41 BJ43 BG43 BE43 BC43 BD45 BA43 BB45",
            "AW43 AY45 AU43 AV45 AR43 AT45 AP45 AN43")),
        Subsignal("rx_n",   Pins(
            "BH40 BJ42 BG42 BE42 BC42 BD44 BA42 BB44",
            "AW42 AY44 AU42 AV44 AR42 AT44 AP44 AN42")),
        Subsignal("tx_p",   Pins(
            "BJ46 BF45 BG47 BE47 BF49 BC47 BD49 BA47",
            "BB49 AW47 AY49 AU47 AV49 AR47 AT49 AP49")),
        Subsignal("tx_n",   Pins(
            "BJ45 BF44 BG46 BE46 BF48 BC46 BD48 BA46",
            "BB48 AW46 AY48 AU46 AV48 AR46 AT48 AP48")),
        Subsignal("rst_n",  Pins("AJ34"), IOStandard("3.0-V LVTTL")),
        Subsignal("wake_n", Pins("BC33"), IOStandard("1.2 V")),
        Subsignal("smbclk", Pins("BA39"), IOStandard("1.2 V")),
        Subsignal("smbdat", Pins("BF40"), IOStandard("1.2 V")),
    ),

    # QSFP28.
    ("qsfp28", 0,
        Subsignal("clk_p", Pins("T41")),
        Subsignal("clk_n", Pins("T40")),
        Subsignal("tx_p",  Pins("F49 G47 E47 C47")),
        Subsignal("tx_n",  Pins("F48 G46 E46 C46")),
        Subsignal("rx_p",  Pins("G43 D45 C43 A43")),
        Subsignal("rx_n",  Pins("G42 D44 C42 A42")),
    ),
    ("qsfp28_ctl", 0,
        Subsignal("int_n",     Pins("AB35")),
        Subsignal("lp_mode",   Pins("AB36")),
        Subsignal("mod_prs_n", Pins("AB34")),
        Subsignal("mod_sel_n", Pins("AD35")),
        Subsignal("rst_n",     Pins("AC33")),
        Subsignal("scl",       Pins("AC36")),
        Subsignal("sda",       Pins("AC35")),
        IOStandard("3.0-V LVTTL"),
    ),
    ("qsfp28", 1,
        Subsignal("clk_p", Pins("AM38")),
        Subsignal("clk_n", Pins("AM37")),
        Subsignal("tx_p",  Pins("AK49 AL47 AJ47 AF49")),
        Subsignal("tx_n",  Pins("AK48 AL46 AJ46 AF48")),
        Subsignal("rx_p",  Pins("AL43 AH45 AF45 AG43")),
        Subsignal("rx_n",  Pins("AL42 AH44 AF44 AG42")),
    ),
    ("qsfp28_ctl", 1,
        Subsignal("int_n",     Pins("AF17")),
        Subsignal("lp_mode",   Pins("AF34")),
        Subsignal("mod_prs_n", Pins("AH17")),
        Subsignal("mod_sel_n", Pins("AJ33")),
        Subsignal("rst_n",     Pins("AG34")),
        Subsignal("scl",       Pins("AH32")),
        Subsignal("sda",       Pins("AE36")),
        IOStandard("3.0-V LVTTL"),
    ),
    ("qsfp28", 2,
        Subsignal("clk_p", Pins("AM12")),
        Subsignal("clk_n", Pins("AM13")),
        Subsignal("tx_p",  Pins("AK1 AL3 AJ3 AF1")),
        Subsignal("tx_n",  Pins("AK2 AL4 AJ4 AF2")),
        Subsignal("rx_p",  Pins("AL7 AH5 AF5 AG7")),
        Subsignal("rx_n",  Pins("AL8 AH6 AF6 AG8")),
    ),
    ("qsfp28_ctl", 2,
        Subsignal("int_n",     Pins("AF16")),
        Subsignal("lp_mode",   Pins("AE16")),
        Subsignal("mod_prs_n", Pins("AH16")),
        Subsignal("mod_sel_n", Pins("AE14")),
        Subsignal("rst_n",     Pins("AD15")),
        Subsignal("scl",       Pins("AD16")),
        Subsignal("sda",       Pins("AF15")),
        IOStandard("3.0-V LVTTL"),
    ),
    ("qsfp28", 3,
        Subsignal("clk_p", Pins("T9")),
        Subsignal("clk_n", Pins("T10")),
        Subsignal("tx_p",  Pins("F1 G3 E3 C3")),
        Subsignal("tx_n",  Pins("F2 G4 E4 C4")),
        Subsignal("rx_p",  Pins("G7 D5 C7 A7")),
        Subsignal("rx_n",  Pins("G8 D6 C8 A8")),
    ),
    ("qsfp28_ctl", 3,
        Subsignal("int_n",     Pins("AD14")),
        Subsignal("lp_mode",   Pins("AB15")),
        Subsignal("mod_prs_n", Pins("AC15")),
        Subsignal("mod_sel_n", Pins("AB12")),
        Subsignal("rst_n",     Pins("AB13")),
        Subsignal("scl",       Pins("AB14")),
        Subsignal("sda",       Pins("AC14")),
        IOStandard("3.0-V LVTTL"),
    ),
]

# Connectors ---------------------------------------------------------------------------------------

_connectors = [
    # 2x5 Timing Expansion Header J5: GPIO_P0..3, GPIO_CLK0..1 (1.8V).
    ("j5", "BB25 BC26 BC25 BA25 BA27 BA26"),
]

# Platform -----------------------------------------------------------------------------------------

class Platform(AlteraPlatform):
    default_clk_name   = "clk50"
    default_clk_period = 1e9/50e6

    def __init__(self, variant="gx280", toolchain="quartus"):
        if variant not in _variants:
            raise ValueError(f"Unsupported variant {variant!r}, available: {', '.join(_variants)}")
        self.variant = variant
        AlteraPlatform.__init__(self, _variants[variant], _io, _connectors, toolchain=toolchain)
        self.create_svf = False # Not supported for Stratix 10.

        # Power management (SmartVID regulator through PMBus, as the Golden_Top design).
        self.add_platform_command("set_global_assignment -name USE_PWRMGT_SCL SDM_IO0")
        self.add_platform_command("set_global_assignment -name USE_PWRMGT_SDA SDM_IO12")
        self.add_platform_command("set_global_assignment -name VID_OPERATION_MODE \"PMBUS MASTER\"")
        self.add_platform_command("set_global_assignment -name PWRMGT_BUS_SPEED_MODE \"400 KHZ\"")
        self.add_platform_command("set_global_assignment -name PWRMGT_SLAVE_DEVICE_TYPE OTHER")
        self.add_platform_command("set_global_assignment -name PWRMGT_SLAVE_DEVICE0_ADDRESS 4F")
        for i in range(1, 8):
            self.add_platform_command(f"set_global_assignment -name PWRMGT_SLAVE_DEVICE{i}_ADDRESS 00")
        self.add_platform_command("set_global_assignment -name PWRMGT_PAGE_COMMAND_ENABLE ON")
        self.add_platform_command("set_global_assignment -name PWRMGT_VOLTAGE_OUTPUT_FORMAT \"AUTO DISCOVERY\"")
        self.add_platform_command("set_global_assignment -name PWRMGT_TRANSLATED_VOLTAGE_VALUE_UNIT VOLTS")

        # Configuration (AVST x8 from the MAX V CPLD).
        self.add_platform_command("set_global_assignment -name STRATIXV_CONFIGURATION_SCHEME \"AVST X8\"")
        self.add_platform_command("set_global_assignment -name USE_CONF_DONE SDM_IO16")
        self.add_platform_command("set_global_assignment -name DEVICE_INITIALIZATION_CLOCK OSC_CLK_1_125MHZ")
        self.add_platform_command("set_global_assignment -name MIN_CORE_JUNCTION_TEMP 0")
        self.add_platform_command("set_global_assignment -name MAX_CORE_JUNCTION_TEMP 100")

        # Calculate clock uncertainties.
        self.toolchain.additional_sdc_commands.append("derive_clock_uncertainty")

    def create_programmer(self):
        return USBBlaster(cable_name="DE10-Pro") # On-board USB Blaster II.

    def do_finalize(self, fragment):
        AlteraPlatform.do_finalize(self, fragment)
        for i in range(5):
            self.add_period_constraint(self.lookup_request("clk50", i, loose=True), 1e9/50e6)
        self.add_period_constraint(self.lookup_request("clk100", 0, loose=True), 1e9/100e6)
