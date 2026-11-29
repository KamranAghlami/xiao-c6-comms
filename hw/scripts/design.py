"""Single source of truth for both boards: parts, nets, placement.

Coordinates are in mm, board-centred (origin = board centre), +y pointing
"down" in KiCad screen space.  For the carrier, -y is the XIAO's USB-C end.

Every part lists `nets` as {pad_number: net_name}; `None` = no-connect.
`sch` = (block, col, row) for the generated label-style schematic.
`pcb` = (x, y, rotation_deg, side) with side "F" (top) or "B" (bottom).
"""

from dataclasses import dataclass, field


@dataclass
class Part:
    ref: str
    lib_id: str
    value: str
    footprint: str
    nets: dict
    pcb: tuple
    sch: tuple
    fields: dict = field(default_factory=dict)
    dnp: bool = False
    in_bom: bool = True
    desc: str = ""


R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
TP = "TestPoint:TestPoint_Pad_D1.0mm"


# JLCPCB basic parts (verified against the JLC catalogue 2026-11-29)
LCSC_R = {"4.7k": "C25900", "1M": "C26083", "100k": "C25741", "33": "C25105", "0": "C17168"}
LCSC_C = {"100n": "C1525", "1u": "C52923", "10u": "C19702"}


def R(ref, value, a, b, pcb, sch, **kw):
    kw.setdefault("fields", {})["LCSC"] = LCSC_R[value]
    return Part(ref, "Device:R", value, R0402, {"1": a, "2": b}, pcb, sch, **kw)


def C(ref, value, a, b, pcb, sch, fp=C0402, **kw):
    kw.setdefault("fields", {})["LCSC"] = LCSC_C[value]
    return Part(ref, "Device:C", value, fp, {"1": a, "2": b}, pcb, sch, **kw)


# ---------------------------------------------------------------- carrier
# XIAO ESP32C6 pin map (header pad number -> function)
#   1 D0  GPIO0  ADC/LP  -> VBAT_SENSE  (battery divider)
#   2 D1  GPIO1  LP      -> ACC_INT     (accelerometer INT1, deep-sleep wake)
#   3 D2  GPIO2  LP      -> BTN         (button, active high, deep-sleep wake)
#   4 D3  GPIO21         -> AMP_SD      (amp shutdown/enable)
#   5 D4  GPIO22         -> SDA
#   6 D5  GPIO23         -> SCL
#   7 D6  GPIO16 (U0TX)  -> I2S_DOUT    (to amp DIN; toggles at boot, amp is off)
#   8 D7  GPIO17 (U0RX)  -> I2S_DIN     (from mic SD)
#   9 D8  GPIO19         -> BCLK_MCU    (-> 33R -> I2S_BCLK)
#  10 D9  GPIO20         -> WS_MCU      (-> 33R -> I2S_WS)
#  11 D10 GPIO18         -> GAIN_CTL    (amp gain strap via 100k)
#  12 3V3, 13 GND, 14 5V (unused)
#  15 VBAT link (to XIAO BAT+ pad), 16 BAT- link (to XIAO BAT- pad)

HX = 7.62  # header row offset


def hdr(n):
    """Header pad position for XIAO pad n (top view, USB at -y)."""
    if n <= 7:
        return (-HX, -7.62 + 2.54 * (n - 1))
    return (HX, 7.62 - 2.54 * (n - 8))


CARRIER = [
    Part("U1", "xiao-c6-comms:XIAO_ESP32C6", "XIAO ESP32C6",
         "xiao-c6-comms:XIAO_ESP32C6_Socket",
         {"1": "VBAT_SENSE", "2": "ACC_INT", "3": "BTN", "4": "AMP_SD",
          "5": "SDA", "6": "SCL", "7": "I2S_DOUT", "8": "I2S_DIN",
          "9": "BCLK_MCU", "10": "WS_MCU", "11": "GAIN_CTL",
          "12": "3V3", "13": "GND", "14": None, "15": "VBAT", "16": "GND"},
         (0, 0, 0, "F"), ("mcu", 0, 0), in_bom=False,
         fields={"Note": "Module on 2x 1x7 2.54 mm female headers; "
                         "pads 15/16 link to the XIAO BAT+/BAT- pads by wire or pogo pin"},
         desc="Seeed XIAO ESP32C6 (socketed, not assembled)"),

    # --- battery
    Part("J1", "Connector_Generic:Conn_01x02", "BAT (JST-GH 2p)",
         "Connector_JST:JST_GH_SM02B-GHS-TB_1x02-1MP_P1.25mm_Horizontal",
         {"1": "VBAT", "2": "GND"}, (-3.0, -7.5, 180, "B"), ("power", 0, 0),
         fields={"MPN": "SM02B-GHS-TB(LF)(SN)", "LCSC": "C54582897",
                 "Alt": "JST original C189893; LCSC part is the pin-compatible XY-SM02B-GHS-TB"},
         desc="LiPo, latching JST-GH. Pin 1 = +"),

    # --- battery monitor (VBAT/2 -> D0)
    R("R3", "1M", "VBAT", "VBAT_SENSE", (-4.6, -9.0, 0, "F"), ("power", 1, 0),
      desc="Divider top, 1%"),
    R("R4", "1M", "VBAT_SENSE", "GND", (-4.6, -7.9, 0, "F"), ("power", 2, 0),
      desc="Divider bottom, 1%"),
    C("C5", "100n", "VBAT_SENSE", "GND", (-4.6, -6.8, 0, "F"), ("power", 3, 0),
      desc="ADC reservoir"),

    # --- amplifier
    Part("U2", "Audio:MAX98357A", "MAX98357AETE+T",
         "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm_ThermalVias",
         {"1": "I2S_DOUT", "2": "GAIN", "3": "GND", "4": "AMP_SD",
          "5": None, "6": None, "7": "VBAT", "8": "VBAT", "9": "SPK_P",
          "10": "SPK_N", "11": "GND", "12": None, "13": None,
          "14": "I2S_WS", "15": "GND", "16": "I2S_BCLK", "17": "GND"},
         (2.6, -4.2, 90, "F"), ("amp", 0, 0),
         fields={"MPN": "MAX98357AETE+T", "LCSC": "C910544"},
         desc="I2S class-D mono amp, powered from VBAT"),
    C("C1", "10u", "VBAT", "GND", (5.7, -6.4, 90, "F"), ("amp", 1, 0), fp=C0603,
      desc="Amp bulk, X5R 10 V"),
    C("C2", "100n", "VBAT", "GND", (5.5, -3.95, 90, "F"), ("amp", 2, 0),
      desc="Amp HF decoupling"),
    R("R6", "100k", "AMP_SD", "GND", (3.8, -1.4, 0, "F"), ("amp", 3, 0),
      desc="Keeps amp in shutdown until FW drives AMP_SD high"),
    R("R7", "100k", "GAIN_CTL", "GAIN", (1.6, -1.4, 0, "F"), ("amp", 4, 0),
      desc="Gain strap: D10 low=15 dB, hi-Z=9 dB (latched on SD rising edge)"),
    Part("J2", "Connector_Generic:Conn_01x02", "SPK",
         "Connector_PinHeader_2.00mm:PinHeader_1x02_P2.00mm_Vertical",
         {"1": "SPK_P", "2": "SPK_N"}, (2.6, -9.5, 90, "F"), ("amp", 5, 0),
         in_bom=False, desc="Speaker wire pads (4-8 ohm)"),

    # --- accelerometer
    Part("U3", "xiao-c6-comms:LIS2DH12", "LIS2DH12TR",
         "Package_LGA:LGA-12_2x2mm_P0.5mm",
         {"1": "SCL", "2": "3V3", "3": "3V3", "4": "SDA", "5": "GND",
          "6": "GND", "7": "GND", "8": "GND", "9": "3V3", "10": "3V3",
          "11": None, "12": "ACC_INT"},
         (-3.0, 1.6, 0, "F"), ("accel", 0, 0),
         fields={"MPN": "LIS2DH12TR", "LCSC": "C110926"},
         desc="3-axis accel: wake-on-motion, sleep-on-still, tap. I2C addr 0x19"),
    C("C3", "100n", "3V3", "GND", (-1.0, 1.6, 90, "F"), ("accel", 1, 0)),
    C("C4", "1u", "3V3", "GND", (-1.0, 3.55, 90, "F"), ("accel", 2, 0)),
    R("R1", "4.7k", "3V3", "SDA", (-5.0, 4.0, 90, "F"), ("accel", 3, 0),
      desc="I2C pull-up"),
    R("R2", "4.7k", "3V3", "SCL", (-3.8, 4.0, 90, "F"), ("accel", 4, 0),
      desc="I2C pull-up"),

    # --- user input
    Part("SW1", "Switch:SW_Push", "PTS810", "Button_Switch_SMD:SW_SPST_PTS810",
         {"1": "3V3", "2": "BTN"}, (3.3, 0.4, 0, "B"), ("input", 0, 0),
         fields={"MPN": "PTS810SJM250SMTRLFS", "LCSC": "C116501"},
         desc="Wake / talk / force-sleep"),
    R("R5", "100k", "BTN", "GND", (2.3, -2.4, 0, "B"), ("input", 1, 0),
      desc="Button pull-down"),
    C("C6", "100n", "BTN", "GND", (4.4, -2.4, 0, "B"), ("input", 2, 0),
      desc="Optional HW debounce (DNP if not wanted)"),

    # --- I2S clock damping (BCLK, WS)
    R("R8", "33", "BCLK_MCU", "I2S_BCLK", (5.3, 5.08, 0, "F"), ("mic", 0, 0),
      desc="Series damping at the source (spec)"),
    R("R9", "33", "WS_MCU", "I2S_WS", (5.3, 2.54, 0, "F"), ("mic", 1, 0),
      desc="Series damping at the source (spec)"),
    # --- microphone (on board, top side; bottom port -> sound enters through the PCB hole)
    Part("U4", "Sensor_Audio:ICS-43434", "ICS-43434",
         "Sensor_Audio:InvenSense_ICS-43434-6_3.5x2.65mm",
         {"1": "I2S_WS", "2": "MIC_LR", "3": "GND", "4": "I2S_BCLK", "5": "3V3",
          "6": "I2S_DIN"},
         (3.5, 8.0, 0, "F"), ("mic", 2, 0),
         fields={"MPN": "ICS-43434", "LCSC": "",
                 "Alt": "Not in the JLC catalogue: consign or hand-place (TDK/InvenSense via Digi-Key/Mouser)"},
         desc="I2S MEMS mic, bottom port: 0.5 mm acoustic hole through the PCB, keep the "
              "bottom side around it clear"),
    C("C7", "100n", "3V3", "GND", (5.6, 7.6, 90, "F"), ("mic", 3, 0),
      desc="Mic decoupling"),
    R("R10", "0", "MIC_LR", "GND", (1.2, 7.4, 90, "F"), ("mic", 4, 0),
      desc="Channel select link: L/R=GND -> left slot"),
]

# Test pads (bottom side): 3 x 3 grid
_TP_NETS = ["I2S_BCLK", "I2S_WS", "I2S_DOUT", "I2S_DIN", "SDA", "SCL",
            "ACC_INT", "BTN", "GND"]
for i, n in enumerate(_TP_NETS):
    CARRIER.append(Part(
        f"TP{i+1}", "Connector:TestPoint", n, TP, {"1": n},
        (-5.2 + 2.1 * (i % 3), -2.0 + 2.1 * (i // 3), 0, "B"),
        ("test", i % 3, i // 3), in_bom=False, desc="Bring-up probe pad"))

CARRIER_BOARD = dict(
    name="carrier", title="XIAO ESP32C6 comms carrier", rev="A",
    w=17.8, h=21.0, corner=0.8, layers=4, parts=CARRIER,
    power_flags=["GND", "VBAT", "3V3"],
    silk=[  # (text, x, y, side, size)
        ("SPK+ SPK-", 3.6, -7.7, "B", 0.6),
        ("BAT", -3.0, -3.9, "B", 0.7),
        ("MIC", 3.5, 7.2, "B", 0.6),
    ],
)

BOARDS = {"carrier": CARRIER_BOARD}

# Net names as KiCad sees them: power-symbol nets are global ("GND"), nets named by a
# local label on the root sheet get a "/" prefix ("/SDA").
POWER_NETS = {"GND", "3V3", "VBAT"}


def kicad_net(n):
    return n if n in POWER_NETS or n.startswith("unconnected-") else "/" + n
