"""Where each part sits on the schematic sheet and how it is wired (A3, mm, y down).

Conventions: power via GND / 3V3 / VBAT symbols, real wires inside a block, net labels
only for signals that leave a block.  gen_sch.Sheet.verify() checks the result against
design.py, so a wrong wire here fails generation instead of silently changing the board.
"""

G = 2.54


def carrier(s):
    # ------------------------------------------------------------ XIAO (left)
    s.box(15.24, 101.6, 142.24, 175.26, "XIAO ESP32C6 (plugs in on 2x7 headers)")
    s.sym("U1", 63.5, 139.7)
    for n in (1, 2, 3, 4, 5, 6, 7):                      # D0..D6 -> labels
        s.pin_label("U1", n, length=5.08)
    end, _ = s.stub("U1", 15, 5.08)                     # BAT+ link pad -> VBAT
    s.power("VBAT", end, "left")
    s.pin_power("U1", 13, length=20.32)                 # GND
    s.pin_power("U1", 12, length=20.32)                 # 3V3
    s.pin_power("U1", 16, length=5.08)                  # BAT- link pad -> GND
    s.pin_label("U1", 11, length=5.08)                  # D10 -> GAIN_CTL
    s.pin_label("U1", 8, length=5.08)                   # D7  -> I2S_DIN
    s.pin_label("U1", 10, length=5.08)                  # D9 -> WS_MCU
    s.pin_label("U1", 9, length=5.08)                   # D8 -> BCLK_MCU
    # 33R damping on the I2S clocks, at the source
    for y, r in ((113.03, "R9"), (123.19, "R8")):
        s.sym(r, 119.38, y, 90)
        s.pin_label(r, 1, length=2.54)
        s.pin_label(r, 2, length=2.54)
    s.note("I2S clock damping", 104.14, 106.68)
    s.note("D0-D2 are the only LP GPIOs on the XIAO:\nVBAT_SENSE, ACC_INT, BTN can wake deep sleep.\n"
           "D6/D7 are UART0 TX/RX (boot log on D6 is\nharmless, the amp is in shutdown).",
           20.32, 157.48)

    # ------------------------------------------------------------ battery + monitor (top left)
    s.box(15.24, 22.86, 142.24, 96.52, "Battery + VBAT monitor")
    s.sym("J1", 40.64, 50.8)
    s.wire(s.P("J1", 1), (25.4, 50.8))
    s.power("VBAT", (25.4, 50.8))
    s.wire(s.P("J1", 2), (30.48, 53.34))
    s.power("GND", (30.48, 53.34))
    s.note("JST-GH 2p, latching\npin 1 = +", 22.86, 60.96)
    # divider
    s.sym("R3", 76.2, 49.53)
    s.sym("R4", 76.2, 62.23)
    s.sym("C5", 91.44, 62.23)
    s.pin_power("R3", 1, length=2.54)
    s.wire(s.P("R3", 2), s.P("R4", 1))
    s.wire(s.P("R4", 1), s.P("C5", 1))
    s.pin_power("R4", 2)
    s.pin_power("C5", 2)
    end = (s.P("C5", 1)[0] + 12.7, s.P("C5", 1)[1])
    s.wire(s.P("C5", 1), end)
    s.label("VBAT_SENSE", end, "right")
    s.note("VBAT/2 -> D0 (ADC1_CH0)\n4.2 V -> 2.1 V, ~2 uA drain", 22.86, 76.2)

    # ------------------------------------------------------------ amplifier (top middle)
    s.box(147.32, 22.86, 271.78, 96.52, "Speaker amplifier (MAX98357A)")
    s.sym("U2", 205.74, 63.5)
    s.pin_label("U2", 1, length=5.08)                   # DIN   <- I2S_DOUT
    s.pin_label("U2", 16, length=5.08)                  # BCLK
    s.pin_label("U2", 14, length=5.08)                  # LRCLK <- I2S_WS
    # SD_MODE with pull-down
    sx, sy = s.P("U2", 4)
    s.sym("R6", 162.56, sy + 3.81)
    s.wire((sx, sy), s.P("R6", 1))
    s.pin_power("R6", 2)
    s.label("AMP_SD", s.P("R6", 1), "left")
    # GAIN via 100k from D10
    gx, gy = s.P("U2", 2)
    s.sym("R7", gx - 5.08 - 3.81, gy, 90)
    s.wire((gx, gy), s.P("R7", 2))
    s.wire_label("GAIN", (gx - 4.445, gy))
    s.pin_label("R7", 1, length=2.54)
    s.note("D10 low  -> 15 dB\nD10 hi-Z ->  9 dB\n(set before raising AMP_SD)", 152.4, 86.36)
    # supply + decoupling
    vx, vy = s.P("U2", 7)
    rail = 40.64
    s.wire((vx, vy), (vx, rail))
    s.power("VBAT", (vx, rail), "left")
    s.sym("C1", 226.06, rail + 3.81)
    s.sym("C2", 236.22, rail + 3.81)
    s.wire((vx, rail), s.P("C1", 1), s.P("C2", 1))
    s.pin_power("C1", 2)
    s.pin_power("C2", 2)
    # ground + exposed pad
    s.pin_power("U2", 3)
    s.pin_power("U2", 17)
    # speaker
    s.sym("J2", 259.08, 55.88)
    s.wire(s.P("U2", 9), s.P("J2", 1))
    s.wire(s.P("U2", 10), s.P("J2", 2))
    s.wire_label("SPK_P", (s.P("U2", 9)[0] + 22.86, s.P("U2", 9)[1]))
    s.wire_label("SPK_N", (s.P("U2", 10)[0] + 22.86, s.P("U2", 10)[1]))
    s.note("Speaker 4-8 ohm\n(wire pads)", 250.19, 60.96)

    # ------------------------------------------------------------ accelerometer (middle)
    s.box(147.32, 101.6, 271.78, 175.26, "Accelerometer: wake on motion / sleep when still / tap")
    s.sym("U3", 215.9, 139.7)
    s.pin_label("U3", 4, length=12.7)                   # SDA
    s.pin_label("U3", 1, length=12.7)                   # SCL
    s.pin_power("U3", 2, length=2.54)                   # CS  -> 3V3 (I2C mode)
    s.pin_power("U3", 3, length=2.54)                   # SA0 -> 3V3 (addr 0x19)
    s.pin_label("U3", 12, length=5.08)                  # INT1 -> ACC_INT
    s.pin_power("U3", 5, length=2.54)                   # RES -> GND
    s.pin_power("U3", 6)                                # GND
    ax, ay = s.P("U3", 9)
    bx, by = s.P("U3", 10)
    rail = ay - 5.08
    s.wire((ax, ay), (ax, rail))
    s.wire((bx, by), (bx, rail))
    s.wire((ax, rail), (bx, rail))
    s.sym("C3", bx + 12.7, rail + 3.81)
    s.sym("C4", bx + 22.86, rail + 3.81)
    s.wire((bx, rail), s.P("C3", 1), s.P("C4", 1))
    s.power("3V3", (ax, rail), "left")
    s.pin_power("C3", 2)
    s.pin_power("C4", 2)
    # I2C pull-ups
    s.sym("R1", 165.1, 123.19)
    s.sym("R2", 177.8, 123.19)
    for r in ("R1", "R2"):
        s.pin_power(r, 1)
        s.pin_label(r, 2, length=2.54)
    s.note("I2C pull-ups", 152.4, 109.22)
    s.note("LIS2DH12: I2C addr 0x19\nINT1 = motion / tap -> D1 (deep-sleep wake)", 152.4, 160.02)

    # ------------------------------------------------------------ microphone (right middle)
    s.box(276.86, 101.6, 403.86, 175.26, "Microphone (ICS-43434, bottom port)")
    s.sym("U4", 330.2, 139.7)
    lx, ly = s.P("U4", 2)
    s.sym("R10", lx - 12.7, ly + 3.81)
    s.wire((lx, ly), s.P("R10", 1))
    s.wire_label("MIC_LR", (lx - 10.16, ly))
    s.pin_power("R10", 2)
    s.note("L/R = GND -> left slot\n(0R link)", 281.94, 154.94)
    vx, vy = s.P("U4", 5)
    rail = vy - 7.62
    s.wire((vx, vy), (vx, rail))
    s.power("3V3", (vx, rail), "left")
    s.sym("C7", vx + 30.48, rail + 3.81)
    s.wire((vx, rail), s.P("C7", 1))
    s.pin_power("C7", 2)
    s.pin_power("U4", 3)
    for n in (1, 4, 6):
        s.pin_label("U4", n, length=5.08)
    s.note("0.5 mm acoustic hole through the PCB\nunder the port: keep the bottom face open",
           322.58, 157.48)

    # ------------------------------------------------------------ button (top right)
    s.box(276.86, 22.86, 403.86, 96.52, "Button: wake / talk / force sleep")
    s.sym("SW1", 307.34, 50.8)
    s.pin_power("SW1", 1, length=2.54)
    s.sym("R5", 325.12, 50.8 + 3.81)
    s.sym("C6", 337.82, 50.8 + 3.81)
    s.wire(s.P("SW1", 2), s.P("R5", 1), s.P("C6", 1))
    s.pin_power("R5", 2)
    s.pin_power("C6", 2)
    end = (s.P("C6", 1)[0] + 12.7, s.P("C6", 1)[1])
    s.wire(s.P("C6", 1), end)
    s.label("BTN", end, "right")
    s.note("Active high, 100k pull-down.\nC6 = optional debounce (DNP if unwanted).", 284.48, 71.12)

    # ------------------------------------------------------------ test pads + flags (bottom)
    s.box(15.24, 180.34, 271.78, 215.9, "Test pads (bottom side)")
    for i in range(9):
        ref = f"TP{i + 1}"
        x = 30.48 + i * 25.4
        s.sym(ref, x, 193.04)
        net = s.parts[ref].nets["1"]
        if net == "GND":
            s.pin_power(ref, 1)
        else:
            s.pin_label(ref, 1, length=2.54)
    s.box(276.86, 180.34, 403.86, 215.9, "Power flags")
    for i, net in enumerate(("GND", "VBAT", "3V3")):
        x = 294.64 + i * 25.4
        top, bot = (x, 193.04), (x, 198.12)
        s.wire(top, bot)
        if net == "GND":
            s.flag(top, i + 1)
            s.power(net, bot, "down")
        else:
            s.power(net, top, "up")
            s.flag(bot, i + 1, 180)
