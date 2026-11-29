"""Generate a label-style schematic + project files for each board.

Every symbol pin gets a net label at its connection point, so connectivity is
exactly what design.py says.  Run inside the KiCad container.

usage: gen_sch.py [carrier|mic ...]
"""

import json
import os
import sys
import uuid
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
from design import BOARDS  # noqa: E402
from sexp import S, Sym, dumps, find, find_all, loads  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.normpath(os.path.join(HERE, ".."))
KSYM = os.environ.get("KICAD_SYMBOL_DIR", "/usr/share/kicad/symbols")
NS = uuid.UUID("0f3e5a52-23f4-4c55-8a3b-9b5d5f8e0a10")
G = 2.54

_libcache = {}


def uid(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


def lib_path(lib):
    if lib == "xiao-c6-comms":
        return os.path.join(HW, "lib", "xiao-c6-comms.kicad_sym")
    return os.path.join(KSYM, lib + ".kicad_sym")


def get_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib not in _libcache:
        _libcache[lib] = loads(open(lib_path(lib)).read())
    for x in _libcache[lib]:
        if isinstance(x, list) and x[:2] == ["symbol", name]:
            assert not find(x, "extends"), f"{lib_id} is derived; flatten it first"
            s = loads(dumps(x))
            s[1] = lib_id
            return s
    raise KeyError(lib_id)


def sym_pins(sym):
    """[(number, x, y, angle, type)] in symbol coords (y up)."""
    out = []
    for unit in find_all(sym, "symbol"):
        nm = unit[1]
        parts = nm.rsplit("_", 2)
        if parts[-2] not in ("0", "1") or parts[-1] not in ("0", "1"):
            continue
        for p in find_all(unit, "pin"):
            at = find(p, "at")
            num = find(p, "number")[1]
            out.append((num, float(at[1]), float(at[2]), int(float(at[3])) if len(at) > 3 else 0,
                        str(p[1])))
    return out


def pin_names(lib_id):
    out = {}
    for unit in find_all(get_symbol(lib_id), "symbol"):
        for p in find_all(unit, "pin"):
            out[find(p, "number")[1]] = find(p, "name")[1]
    return out


def nc_net(ref, lib_id, num):
    """Net name KiCad gives an unconnected pin (keeps PCB/schematic parity)."""
    return f"unconnected-({ref}-{pin_names(lib_id).get(num, '')}-Pad{num})"


def font(hide=False, justify=None):
    e = S("effects", S("font", S("size", 1.27, 1.27)))
    if justify:
        e.append(S("justify", *[Sym(j) for j in justify]))
    if hide:
        e.append(S("hide", Sym("yes")))
    return e


def snap(v):
    return round(v / 1.27) * 1.27


class Sheet:
    def __init__(self, board):
        self.b = board
        self.name = board["name"]
        self.root = uid(self.name, "root")
        self.lib_symbols = {}
        self.items = []

    def place(self, ref, lib_id, value, x, y, fields, footprint="", in_bom=True, dnp=False,
              datasheet="~", desc=""):
        sym = get_symbol(lib_id)
        self.lib_symbols[lib_id] = sym
        su = uid(self.name, "sym", ref)
        pins = sym_pins(sym)
        ys = [p[2] for p in pins] or [0]
        xs = [p[1] for p in pins] or [0]
        vertical = all(abs(px) < 0.01 for px in xs) and len(pins) > 1
        hide_ref = ref.startswith("#")
        if vertical:  # 2-pin parts: text beside the body
            rp = S("at", x + 2.54, y - 1.27, 0)
            vp = S("at", x + 2.54, y + 1.27, 0)
            j = ["left"]
        else:
            top_lbl = 6 if any(a == 270 for *_, a, _t in pins) else 0
            bot_lbl = 6 if any(a == 90 for *_, a, _t in pins) else 0
            rp = S("at", x, snap(y - max(ys) - 2.54 - top_lbl), 0)
            vp = S("at", x, snap(y - min(ys) + 2.54 + bot_lbl), 0)
            j = None
        props = [
            S("property", "Reference", ref, rp, font(hide=hide_ref, justify=j)),
            S("property", "Value", value, vp, font(hide=hide_ref, justify=j)),
            S("property", "Footprint", footprint, S("at", x, y, 0), font(hide=True)),
            S("property", "Datasheet", datasheet, S("at", x, y, 0), font(hide=True)),
            S("property", "Description", desc, S("at", x, y, 0), font(hide=True)),
        ]
        for k, v in fields.items():
            props.append(S("property", k, v, S("at", x, y, 0), font(hide=True)))
        node = S("symbol", S("lib_id", lib_id), S("at", x, y, 0), S("unit", 1),
                 S("exclude_from_sim", Sym("no")), S("in_bom", Sym("yes" if in_bom else "no")),
                 S("on_board", Sym("yes")), S("dnp", Sym("yes" if dnp else "no")),
                 S("uuid", su), *props)
        for num, *_ in pins:
            node.append(S("pin", num, S("uuid", uid(self.name, ref, "pin", num))))
        node.append(S("instances", S("project", self.name,
                                     S("path", "/" + self.root, S("reference", ref), S("unit", 1)))))
        self.items.append(node)
        return su, [(n, x + px, y - py, a, t) for n, px, py, a, t in pins]

    def label(self, net, x, y, pin_angle):
        # pin angle: direction from the connection point towards the body
        ang = {0: 180, 180: 0, 90: 270, 270: 90}[pin_angle]
        just = ["left", "bottom"] if ang in (0, 90) else ["right", "bottom"]
        self.items.append(S("global_label", net, S("shape", Sym("passive")), S("at", x, y, ang),
                            S("fields_autoplaced", Sym("yes")), font(justify=[just[0]]),
                            S("uuid", uid(self.name, "lbl", net, x, y)),
                            S("property", "Intersheetrefs", "${INTERSHEET_REFS}", S("at", x, y, 0),
                              font(hide=True))))

    def nc(self, x, y):
        self.items.append(S("no_connect", S("at", x, y), S("uuid", uid(self.name, "nc", x, y))))

    def text(self, s, x, y, size=2.0):
        self.items.append(S("text", s, S("exclude_from_sim", Sym("no")), S("at", x, y, 0),
                            S("effects", S("font", S("size", size, size), S("bold", Sym("yes"))),
                              S("justify", Sym("left"), Sym("bottom"))),
                            S("uuid", uid(self.name, "txt", s))))

    def dump(self, path):
        b = self.b
        root = S("kicad_sch", S("version", 20250114), S("generator", "eeschema"),
                 S("generator_version", "9.0"), S("uuid", self.root), S("paper", "A4"),
                 S("title_block", S("title", b["title"]), S("date", str(date.today())),
                   S("rev", b["rev"]), S("comment", 1, "Generated by hw/scripts/gen_sch.py from design.py")),
                 S("lib_symbols", *self.lib_symbols.values()),
                 *self.items,
                 S("sheet_instances", S("path", "/", S("page", "1"))),
                 S("embedded_fonts", Sym("no")))
        with open(path, "w") as f:
            f.write(dumps(root) + "\n")


BLOCK_TITLES = {
    "mcu": "XIAO ESP32C6 (socketed)", "power": "Battery + VBAT monitor",
    "amp": "Speaker amplifier (MAX98357A)", "accel": "Accelerometer (wake / sleep / tap)",
    "input": "Button", "mic": "Microphone", "test": "Test pads", "flags": "Power flags",
}


def label_len(net):
    return 1.0 * len(net) + 5


def build(board):
    sh = Sheet(board)
    parts = board["parts"]
    blocks = []
    for p in parts:
        if p.sch[0] not in blocks:
            blocks.append(p.sch[0])
    blocks.append("flags")
    # shelf-pack blocks on A3 (420 x 297), margins 20
    x0, y0, shelf_h = 15.24, 25.4, 0
    for blk in blocks:
        members = [p for p in parts if p.sch[0] == blk]
        if blk == "flags":
            members = [None] * len(board["power_flags"])
        # measure
        sizes = []
        for p in members:
            lib_id = "power:PWR_FLAG" if p is None else p.lib_id
            pins = sym_pins(get_symbol(lib_id))
            nets = {} if p is None else p.nets
            lw = max([label_len(nets.get(n) or "") for n, px, *_ in pins if px < 0] + [0])
            rw = max([label_len(nets.get(n) or "") for n, px, *_ in pins if px > 0] + [0])
            xs = [q[1] for q in pins] + [0]
            ys = [q[2] for q in pins] + [0]
            tb = max([label_len(nets.get(n) or "") for n, px, py, a, _ in pins if a in (90, 270)] + [0])
            w = (max(xs) - min(xs)) + lw + rw + (12 if all(abs(v) < 0.01 for v in xs) else 6)
            h = (max(ys) - min(ys)) + 2 * tb + 8
            sizes.append((w, h, lw - min(xs), max(ys) + tb + 4))
        bw = sum(s[0] for s in sizes)
        bh = max(s[1] for s in sizes) + 6
        if x0 + bw > 280:
            x0, y0, shelf_h = 15.24, y0 + shelf_h, 0
        sh.text(BLOCK_TITLES.get(blk, blk), x0, y0)
        cx = x0
        for p, (w, h, ox, oy) in zip(members, sizes):
            px, py = snap(cx + ox), snap(y0 + 3 + oy)
            cx += w
            if p is None:
                continue
            fields = dict(p.fields)
            if p.desc:
                fields.setdefault("Notes", p.desc)
            _, pins = sh.place(p.ref, p.lib_id, p.value, px, py, fields, footprint=p.footprint,
                               in_bom=p.in_bom, dnp=p.dnp, desc=p.desc)
            for n, x, y, a, _t in pins:
                net = p.nets.get(n, "__missing__")
                assert net != "__missing__", f"{p.ref} pin {n} not in design"
                if net is None:
                    sh.nc(x, y)
                else:
                    sh.label(net, x, y, a)
        if blk == "flags":
            cx = x0
            for i, net in enumerate(board["power_flags"]):
                w, h, ox, oy = sizes[i]
                px, py = snap(cx + ox + 5), snap(y0 + 3 + oy)
                _, pins = sh.place(f"#FLG0{i+1}", "power:PWR_FLAG", "PWR_FLAG", px, py, {})
                for n, x, y, a, _t in pins:
                    sh.label(net, x, y, 270)  # PWR_FLAG pin points down; label below
                cx += w + 10
            bw = cx - x0
        x0 += bw + 10
        shelf_h = max(shelf_h, bh + 8)
    return sh


NETCLASSES = {
    "carrier": [("Power", 0.4, ["GND", "VBAT", "3V3"]), ("Speaker", 0.4, ["SPK_*"])],
    "mic": [("Power", 0.3, ["GND", "3V3"])],
}


def project_json(name):
    classes = [dict(name="Default", clearance=0.15, track_width=0.15, via_diameter=0.6, via_drill=0.3,
                    microvia_diameter=0.3, microvia_drill=0.1, diff_pair_gap=0.25, diff_pair_via_gap=0.25,
                    diff_pair_width=0.2, bus_width=12, wire_width=6, line_style=0,
                    pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)",
                    priority=2147483647)]
    patterns = []
    for i, (cn, w, pats) in enumerate(NETCLASSES[name]):
        c = dict(classes[0]); c.update(name=cn, track_width=w, priority=i)
        classes.append(c)
        patterns += [dict(netclass=cn, pattern=p) for p in pats]
    return {
        "board": {"design_settings": {
            "defaults": {"board_outline_line_width": 0.05, "copper_line_width": 0.2,
                         "silk_line_width": 0.12, "silk_text_size_h": 0.8, "silk_text_size_v": 0.8,
                         "silk_text_thickness": 0.12},
            "rules": {"min_clearance": 0.127, "min_track_width": 0.127, "min_via_diameter": 0.45,
                      "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.1,
                      "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.25,
                      "min_hole_clearance": 0.2, "min_silk_clearance": 0.0,
                      "min_text_height": 0.5, "min_text_thickness": 0.08,
                      "solder_mask_to_copper_clearance": 0.0},
            "rule_severities": {"silk_overlap": "ignore", "silk_over_copper": "ignore",
                                "silk_edge_clearance": "ignore", "lib_footprint_issues": "ignore",
                                "lib_footprint_mismatch": "ignore", "text_height": "ignore",
                                "text_thickness": "ignore", "courtyards_overlap": "error"},
            "track_widths": [0.0, 0.15, 0.25, 0.4, 0.6],
            "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}],
        }},
        "erc": {"rule_severities": {"lib_symbol_issues": "ignore", "lib_symbol_mismatch": "ignore",
                                    "footprint_link_issues": "ignore"}},
        "meta": {"filename": f"{name}.kicad_pro", "version": 3},
        "net_settings": {"classes": classes, "meta": {"version": 4}, "net_colors": None,
                         "netclass_assignments": None, "netclass_patterns": patterns},
        "pcbnew": {"page_layout_descr_file": ""},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [[uid(name, "root"), "Root"]],
        "text_variables": {},
    }


def write_project(name, outdir):
    with open(os.path.join(outdir, f"{name}.kicad_pro"), "w") as f:
        json.dump(project_json(name), f, indent=2)
    with open(os.path.join(outdir, "sym-lib-table"), "w") as f:
        f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "xiao-c6-comms")(type "KiCad")'
                '(uri "${KIPRJMOD}/../lib/xiao-c6-comms.kicad_sym")(options "")(descr "project lib"))\n)\n')
    with open(os.path.join(outdir, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "xiao-c6-comms")(type "KiCad")'
                '(uri "${KIPRJMOD}/../lib/xiao-c6-comms.pretty")(options "")(descr "project lib"))\n)\n')


if __name__ == "__main__":
    names = sys.argv[1:] or list(BOARDS)
    for n in names:
        out = os.path.join(HW, n)
        os.makedirs(out, exist_ok=True)
        write_project(n, out)
        build(BOARDS[n]).dump(os.path.join(out, f"{n}.kicad_sch"))
        print("schematic written:", n)
