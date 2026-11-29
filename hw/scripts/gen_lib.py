"""Generate the project-local symbol + footprint library (hw/lib).

Run inside the KiCad container (needs /usr/share/kicad/symbols).
"""

import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))
from sexp import S, Sym, dumps, find, loads  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "lib")
KSYM = os.environ.get("KICAD_SYMBOL_DIR", "/usr/share/kicad/symbols")
NS = uuid.UUID("6c1c2b8e-7a51-4f0e-9a43-6d1d3a0c6c01")


def uid(key):
    return str(uuid.uuid5(NS, key))


def font(size=1.27, hide=False, justify=None):
    e = S("effects", S("font", S("size", size, size)))
    if justify:
        e.append(S("justify", *[Sym(j) for j in justify]))
    if hide:
        e.append(S("hide", Sym("yes")))
    return e


def prop(name, value, x=0.0, y=0.0, hide=False):
    return S("property", name, value, S("at", x, y, 0), font(hide=hide))


def pin(ptype, num, name, x, y, ang, length=2.54):
    return S("pin", Sym(ptype), Sym("line"), S("at", x, y, ang), S("length", length),
             S("name", name, font()), S("number", str(num), font()))


def xiao_symbol():
    left = [(1, "D0/A0"), (2, "D1/A1"), (3, "D2/A2"), (4, "D3"), (5, "D4/SDA"),
            (6, "D5/SCL"), (7, "D6/TX"), (15, "BAT+")]
    right = [(14, "5V"), (13, "GND"), (12, "3V3"), (11, "D10"), (10, "D9"),
             (9, "D8"), (8, "D7/RX"), (16, "BAT-")]
    types = {14: "passive", 13: "power_in", 12: "passive", 15: "passive", 16: "passive"}
    top = 8.89
    pins = []
    for i, (n, nm) in enumerate(left):
        pins.append(pin(types.get(n, "bidirectional"), n, nm, -12.7, top - 2.54 * i, 0))
    for i, (n, nm) in enumerate(right):
        pins.append(pin(types.get(n, "bidirectional"), n, nm, 12.7, top - 2.54 * i, 180))
    body = S("symbol", "XIAO_ESP32C6_0_1",
             S("rectangle", S("start", -10.16, 11.43), S("end", 10.16, -11.43),
               S("stroke", S("width", 0.254), S("type", Sym("default"))),
               S("fill", S("type", Sym("background")))))
    unit = S("symbol", "XIAO_ESP32C6_1_1", *pins)
    return S("symbol", "XIAO_ESP32C6",
             S("pin_names", S("offset", 1.016)),
             S("exclude_from_sim", Sym("no")), S("in_bom", Sym("yes")), S("on_board", Sym("yes")),
             prop("Reference", "U", 0, 13.97),
             prop("Value", "XIAO ESP32C6", 0, -13.97),
             prop("Footprint", "xiao-c6-comms:XIAO_ESP32C6_Socket", 0, 0, True),
             prop("Datasheet", "https://wiki.seeedstudio.com/xiao_esp32c6_getting_started/", 0, 0, True),
             prop("Description", "Seeed Studio XIAO ESP32C6 on 2x7 2.54 mm headers, "
                  "plus BAT+/BAT- link pads", 0, 0, True),
             body, unit)


def lib_symbol(libfile, name):
    t = loads(open(os.path.join(KSYM, libfile)).read())
    for x in t:
        if isinstance(x, list) and x[:2] == ["symbol", name]:
            return x
    raise KeyError(name)


def lis2dh12_symbol():
    s = lib_symbol("Sensor_Motion.kicad_sym", "LIS2HH12")
    s = loads(dumps(s).replace('"LIS2HH12', '"LIS2DH12'))
    for p in s:
        if isinstance(p, list) and p[:1] == ["property"]:
            if p[1] == "Value":
                p[2] = "LIS2DH12"
            elif p[1] == "Datasheet":
                p[2] = "https://www.st.com/resource/en/datasheet/lis2dh12.pdf"
            elif p[1] == "Description":
                p[2] = "3-axis accelerometer, ultra-low-power, I2C/SPI (pin-compatible with LIS2HH12/LIS2DE12)"
    return s


def write_symbols():
    lib = S("kicad_symbol_lib", S("version", 20241209), S("generator", "xiao_c6_gen"),
            S("generator_version", "9.0"), xiao_symbol(), lis2dh12_symbol())
    with open(os.path.join(LIB, "xiao-c6-comms.kicad_sym"), "w") as f:
        f.write(dumps(lib) + "\n")


# ------------------------------------------------------------- footprint
HDR_DRILL, HDR_PAD = 1.0, 1.7
BAT_DRILL, BAT_PAD = 0.9, 1.5
BAT_POS = {"15": (-1.79, 5.53), "16": (0.75, 5.53)}  # from Seeed XIAO-ESP32-C6-SMD pads 23/24


def fp_line(x1, y1, x2, y2, layer, w=0.12):
    return S("fp_line", S("start", x1, y1), S("end", x2, y2),
             S("stroke", S("width", w), S("type", Sym("solid"))), S("layer", layer),
             S("uuid", uid(f"fpl{x1}{y1}{x2}{y2}{layer}")))


def fp_rect(x1, y1, x2, y2, layer, w=0.1):
    return S("fp_rect", S("start", x1, y1), S("end", x2, y2),
             S("stroke", S("width", w), S("type", Sym("solid"))), S("fill", Sym("no")),
             S("layer", layer), S("uuid", uid(f"fpr{x1}{y1}{layer}")))


def fp_text(kind, text, x, y, layer, hide=False, size=1.0):
    e = S("effects", S("font", S("size", size, size), S("thickness", 0.15)))
    p = S("property", kind, text, S("at", x, y, 0), S("layer", layer))
    if hide:
        p.append(S("hide", Sym("yes")))
    p += [S("uuid", uid("fpt" + kind)), e]
    return p


def tht(num, x, y, size, drill, shape="circle"):
    return S("pad", str(num), Sym("thru_hole"), Sym(shape), S("at", x, y), S("size", size, size),
             S("drill", drill), S("layers", "*.Cu", "*.Mask"), S("remove_unused_layers", Sym("no")),
             S("uuid", uid(f"pad{num}")))


def write_xiao_fp():
    from design import hdr
    items = [Sym("footprint"), "XIAO_ESP32C6_Socket", S("version", 20241229),
             S("generator", "xiao_c6_gen"), S("generator_version", "9.0"), S("layer", "F.Cu"),
             S("descr", "Seeed XIAO ESP32C6 socket: 2x 1x7 2.54 mm female headers (rows 15.24 mm apart) "
                        "+ BAT+/BAT- link holes under the XIAO battery pads (wire or pogo pin)"),
             S("tags", "XIAO ESP32C6 socket"),
             fp_text("Reference", "REF**", 0, -11.5, "F.SilkS", hide=True),
             fp_text("Value", "XIAO_ESP32C6_Socket", 0, 11.5, "F.Fab", hide=True),
             S("attr", Sym("through_hole"))]
    # module outline / courtyard
    items.append(fp_rect(-8.9, -10.5, 8.9, 10.5, "F.Fab"))
    # courtyard only around the header rows: parts may sit under the module
    for sx in (-1, 1):
        items.append(fp_rect(sx * 6.6, -8.7, sx * 8.9, 8.7, "F.CrtYd", 0.05))
    # USB-C overhang marker (fab) + pin-1 mark (silk)
    items.append(fp_rect(-4.5, -11.6, 4.5, -10.5, "F.Fab"))
    items.append(fp_line(-8.6, -8.4, -6.7, -8.4, "F.SilkS"))
    # BAT link labels on fab
    for n in range(1, 15):
        x, y = hdr(n)
        items.append(tht(n, x, y, HDR_PAD, HDR_DRILL, "rect" if n == 1 else "circle"))
    for n, (x, y) in BAT_POS.items():
        items.append(tht(n, x, y, BAT_PAD, BAT_DRILL))
    items.append(S("embedded_fonts", Sym("no")))
    with open(os.path.join(LIB, "xiao-c6-comms.pretty", "XIAO_ESP32C6_Socket.kicad_mod"), "w") as f:
        f.write(dumps(items) + "\n")


if __name__ == "__main__":
    os.makedirs(os.path.join(LIB, "xiao-c6-comms.pretty"), exist_ok=True)
    write_symbols()
    write_xiao_fp()
    print("lib written")
