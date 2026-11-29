"""Generate the wired schematic + project files from design.py.

Parts come from design.py; *where* they sit on the sheet and how they are wired is
described in sch_layout.py.  Before writing, the drawing's connectivity is derived
from the wires/labels/power symbols and checked against design.py's nets, so the
picture can never disagree with the board.  Run inside the KiCad container.

usage: gen_sch.py [carrier]
"""

import json
import math
import os
import sys
import uuid
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
from design import BOARDS  # noqa: E402
import sch_layout  # noqa: E402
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



# --------------------------------------------------------------------------- drawing
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
POWER = {  # net -> (lib_id, natural direction)
    "GND": ("power:GND", "down"),
    "3V3": ("power:+3V3", "up"),
    "VBAT": ("power:+BATT", "up"),
}
ROT_FOR = {  # natural dir -> {wanted dir: rotation}
    "up": {"up": 0, "left": 90, "down": 180, "right": 270},
    "down": {"down": 0, "right": 90, "up": 180, "left": 270},
}


def _rot(x, y, r):
    """Rotate a screen-space vector CCW by r degrees (KiCad schematic convention)."""
    r %= 360
    return {0: (x, y), 90: (y, -x), 180: (-x, -y), 270: (-y, x)}[r]


def _r(v):
    return round(v, 3)


def _vec_dir(v):
    for k, d in DIRS.items():
        if d == v:
            return k
    raise ValueError(v)


class Sheet:
    def __init__(self, board):
        self.b = board
        self.name = board["name"]
        self.root = uid(self.name, "root")
        self.parts = {p.ref: p for p in board["parts"]}
        self.lib_symbols = {}
        self.items = []
        self.pins = {}  # (ref, num) -> (x, y, outward_dir)
        self.wires = []  # ((x1,y1),(x2,y2))
        self.names = []  # (net, (x, y))
        self.placed = set()
        self.npwr = 0

    # ---- symbols
    def _emit_symbol(self, ref, lib_id, value, x, y, rot, fields, footprint="", in_bom=True, dnp=False,
                     desc="", hide_ref=False, ref_at=None, val_at=None, hide_val=False):
        sym = get_symbol(lib_id)
        self.lib_symbols[lib_id] = sym
        pins = sym_pins(sym)
        props = [
            S("property", "Reference", ref, S("at", *ref_at, 0), font(hide=hide_ref, justify=["left"] if ref_at[2] else None)),
            S("property", "Value", value, S("at", *val_at, 0), font(hide=hide_val, justify=["left"] if val_at[2] else None)),
            S("property", "Footprint", footprint, S("at", x, y, 0), font(hide=True)),
            S("property", "Datasheet", "~", S("at", x, y, 0), font(hide=True)),
            S("property", "Description", desc, S("at", x, y, 0), font(hide=True)),
        ]
        for k, v in fields.items():
            props.append(S("property", k, v, S("at", x, y, 0), font(hide=True)))
        for p in props[:2]:
            at = p[3]
            del at[3:]  # drop the justify flag smuggled in ref_at/val_at
            at.append(90 if rot in (90, 270) else 0)  # keep text horizontal on rotated parts
        node = S("symbol", S("lib_id", lib_id), S("at", x, y, rot), S("unit", 1),
                 S("exclude_from_sim", Sym("no")), S("in_bom", Sym("yes" if in_bom else "no")),
                 S("on_board", Sym("yes")), S("dnp", Sym("yes" if dnp else "no")),
                 S("uuid", uid(self.name, "sym", ref)), *props)
        for num, *_ in pins:
            node.append(S("pin", num, S("uuid", uid(self.name, ref, "pin", num))))
        node.append(S("instances", S("project", self.name,
                                     S("path", "/" + self.root, S("reference", ref), S("unit", 1)))))
        self.items.append(node)
        out = {}
        for num, px, py, a, _t in pins:
            dx, dy = _rot(px, -py, rot)
            body = (round(math.cos(math.radians(a))), -round(math.sin(math.radians(a))))
            bx, by = _rot(body[0], body[1], rot)
            out[num] = (_r(x + dx), _r(y + dy), _vec_dir((-bx, -by)))
        return out

    def sym(self, ref, x, y, rot=0, label_side="right"):
        """Place a design part. Reference/value go beside 2-pin parts, above/below ICs."""
        p = self.parts[ref]
        sym = get_symbol(p.lib_id)
        xs = [q[1] for q in sym_pins(sym)]
        two_pin = len(sym_pins(sym)) <= 2
        if two_pin and rot in (0, 180) and all(abs(v) < 0.01 for v in xs):  # vertical R/C
            ref_at, val_at = (x + 2.54, y - 1.27, 1), (x + 2.54, y + 1.27, 1)
            if label_side == "left":
                ref_at, val_at = (x - 7.0, y - 1.27, 1), (x - 7.0, y + 1.27, 1)
        elif two_pin and p.lib_id.startswith("Connector_Generic"):
            ref_at, val_at = (x + 3.81, y - 1.27, 1), (x + 3.81, y + 3.81, 1)
        elif two_pin:
            ref_at, val_at = (x, y - 3.0, 0), (x, y + 3.2, 0)
        else:
            box = self._body(sym)
            ref_at = (x + box[1] + 1.27, y + box[2] - 1.27, 1)
            val_at = (x + box[1] + 1.27, y + box[3] + 2.54, 1)
        fields = dict(p.fields)
        pins = self._emit_symbol(ref, p.lib_id, p.value, x, y, rot, fields, p.footprint, p.in_bom,
                                 p.dnp, p.desc, ref_at=ref_at, val_at=val_at)
        for n, v in pins.items():
            self.pins[(ref, n)] = v
        self.placed.add(ref)
        for n, net in p.nets.items():
            if net is None:
                self.nc(ref, n)

    @staticmethod
    def _body(sym):
        for u in find_all(sym, "symbol"):
            r = find(u, "rectangle")
            if r:
                (x1, y1), (x2, y2) = find(r, "start")[1:3], find(r, "end")[1:3]
                xs, ys = sorted([float(x1), float(x2)]), sorted([-float(y1), -float(y2)])
                return xs[0], xs[1], ys[0], ys[1]
        return (-2.54, 2.54, -2.54, 2.54)

    def P(self, ref, num):
        x, y, _ = self.pins[(ref, str(num))]
        return (x, y)

    # ---- connections
    def wire(self, *pts):
        pts = [(_r(a), _r(b)) for a, b in pts]
        for a, b in zip(pts, pts[1:]):
            assert a[0] == b[0] or a[1] == b[1], f"non-orthogonal wire {a}->{b}"
            if a == b:
                continue
            self.wires.append((a, b))
            self.items.append(S("wire", S("pts", S("xy", *a), S("xy", *b)),
                                S("stroke", S("width", 0), S("type", Sym("default"))),
                                S("uuid", uid(self.name, "w", a, b))))

    def route(self, a, b, mode="hv"):
        """L-shaped wire a->b: 'hv' = horizontal first, 'vh' = vertical first."""
        corner = (b[0], a[1]) if mode == "hv" else (a[0], b[1])
        self.wire(a, corner, b)

    def stub(self, ref, num, length=2.54):
        x, y, d = self.pins[(ref, str(num))]
        dx, dy = DIRS[d]
        end = (_r(x + dx * length), _r(y + dy * length))
        self.wire((x, y), end)
        return end, d

    def label(self, net, pt, d):
        ang = {"right": 0, "up": 90, "left": 180, "down": 270}[d]
        just = "left" if d in ("right", "up") else "right"
        x, y = pt
        self.names.append((net, (_r(x), _r(y))))
        self.items.append(S("label", net, S("at", x, y, ang), S("fields_autoplaced", Sym("yes")),
                            font(justify=[just, "bottom"]), S("uuid", uid(self.name, "lbl", net, x, y))))

    def wire_label(self, net, pt):
        """Local label sitting on an existing wire (text above it)."""
        self.label(net, pt, "right")

    def power(self, net, pt, d=None):
        lib_id, natural = POWER[net]
        d = d or natural
        rot = ROT_FOR[natural][d]
        self.npwr += 1
        ref = f"#PWR{self.npwr:02d}"
        dx, dy = DIRS[d]
        vx, vy = pt[0] + dx * 5.0, pt[1] + dy * 5.0
        self._emit_symbol(ref, lib_id, net, pt[0], pt[1], rot, {}, hide_ref=True,
                          ref_at=(pt[0], pt[1], 0), val_at=(_r(vx), _r(vy), 0), hide_val=(net == "GND"))
        self.names.append((net, (_r(pt[0]), _r(pt[1]))))

    def flag(self, pt, i, rot=0):
        vy = pt[1] - 3.8 if rot == 0 else pt[1] + 4.5
        self._emit_symbol(f"#FLG0{i}", "power:PWR_FLAG", "PWR_FLAG", pt[0], pt[1], rot, {}, hide_ref=True,
                          ref_at=(pt[0], pt[1], 0), val_at=(pt[0], vy, 0))

    # ---- helpers that combine the above
    def pin_label(self, ref, num, net=None, length=2.54):
        end, d = self.stub(ref, num, length)
        self.label(net or self.parts[ref].nets[str(num)], end, d)

    def pin_power(self, ref, num, net=None, length=0.0):
        x, y, d = self.pins[(ref, str(num))]
        net = net or self.parts[ref].nets[str(num)]
        if length:
            (x, y), d = self.stub(ref, num, length)
        nat = POWER[net][1]
        self.power(net, (x, y), d if d in ROT_FOR[nat] else nat)

    def nc(self, ref, num):
        x, y, _ = self.pins[(ref, str(num))]
        self.items.append(S("no_connect", S("at", x, y), S("uuid", uid(self.name, "nc", ref, num))))

    def text(self, s, x, y, size=2.0):
        self.items.append(S("text", s, S("exclude_from_sim", Sym("no")), S("at", x, y, 0),
                            S("effects", S("font", S("size", size, size), S("bold", Sym("yes"))),
                              S("justify", Sym("left"), Sym("bottom"))),
                            S("uuid", uid(self.name, "txt", s))))

    def note(self, s, x, y):
        self.items.append(S("text", s, S("exclude_from_sim", Sym("no")), S("at", x, y, 0),
                            S("effects", S("font", S("size", 1.27, 1.27)), S("justify", Sym("left"), Sym("top"))),
                            S("uuid", uid(self.name, "note", s[:40], x, y))))

    def box(self, x1, y1, x2, y2, title):
        self.items.append(S("rectangle", S("start", x1, y1), S("end", x2, y2),
                            S("stroke", S("width", 0), S("type", Sym("dash"))), S("fill", S("type", Sym("none"))),
                            S("uuid", uid(self.name, "box", title))))
        self.text(title, x1 + 1.27, y1 + 3.81, 1.8)

    # ---- verification
    def verify(self):
        """Derive nets from the drawing and compare with design.py."""
        missing = set(self.parts) - self.placed
        assert not missing, f"parts not placed on the sheet: {sorted(missing)}"
        parent = {}

        def f(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def u(a, b):
            parent[f(a)] = f(b)

        pin_at = {}
        for key, (x, y, _) in self.pins.items():
            pin_at.setdefault((x, y), []).append(key)
        name_pts = {p for _, p in self.names}
        points = set(pin_at) | name_pts
        for a, b in self.wires:
            u(("pt", a), ("pt", b))
            for q in points | {e for w in self.wires for e in w}:
                if q in (a, b):
                    continue
                on = (a[0] == b[0] == q[0] and min(a[1], b[1]) < q[1] < max(a[1], b[1])) or \
                     (a[1] == b[1] == q[1] and min(a[0], b[0]) < q[0] < max(a[0], b[0]))
                if on and q in name_pts and q not in pin_at:
                    u(("pt", q), ("pt", a))  # a label dropped on a wire names that wire
                    continue
                assert not on, f"point {q} {pin_at.get(q, '')} lies inside wire {a}->{b} (ambiguous T)"
        for pt, keys in pin_at.items():
            for k in keys:
                u(("pin", k), ("pt", pt))
        for net, pt in self.names:
            u(("net", net), ("pt", pt))
        groups = {}
        for key in self.pins:
            groups.setdefault(f(("pin", key)), set()).add(key)
        names = {}
        for net, _ in self.names:
            names.setdefault(f(("net", net)), set()).add(net)
        drawn = {}
        for root, keys in groups.items():
            nn = names.get(root, set())
            assert len(nn) <= 1, f"shorted nets {nn}: {sorted(keys)}"
            drawn[next(iter(nn)) if nn else "?" + str(sorted(keys))] = drawn.get(
                next(iter(nn)) if nn else "?" + str(sorted(keys)), set()) | keys
        want = {}
        for p in self.parts.values():
            for n, net in p.nets.items():
                if net:
                    want.setdefault(net, set()).add((p.ref, n))
        errors = []
        for net, keys in want.items():
            if drawn.get(net, set()) != keys:
                got = drawn.get(net, set())
                errors.append(f"{net}: missing {sorted(keys - got)} extra {sorted(got - keys)}")
        for net, keys in drawn.items():
            if net not in want and any(k[0] in self.parts and self.parts[k[0]].nets.get(k[1]) for k in keys):
                errors.append(f"unexpected net {net}: {sorted(keys)}")
        assert not errors, "schematic drawing != design:\n  " + "\n  ".join(errors)

    def dump(self, path):
        b = self.b
        root = S("kicad_sch", S("version", 20250114), S("generator", "eeschema"),
                 S("generator_version", "9.0"), S("uuid", self.root), S("paper", "A3"),
                 S("title_block", S("title", b["title"]), S("date", str(date.today())),
                   S("rev", b["rev"]), S("comment", 1, "Generated by hw/scripts/gen_sch.py (layout: sch_layout.py)")),
                 S("lib_symbols", *self.lib_symbols.values()),
                 *self.items,
                 S("sheet_instances", S("path", "/", S("page", "1"))),
                 S("embedded_fonts", Sym("no")))
        with open(path, "w") as f:
            f.write(dumps(root) + "\n")


def build(board):
    sh = Sheet(board)
    getattr(sch_layout, board["name"])(sh)
    sh.verify()
    return sh


NETCLASSES = {
    "carrier": [("Power", 0.4, ["GND", "VBAT", "3V3"]), ("Speaker", 0.4, ["/SPK_*"])],
}


def project_json(name):
    classes = [dict(name="Default", clearance=0.15, track_width=0.15, via_diameter=0.5, via_drill=0.25,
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
            "rules": {"min_clearance": 0.127, "min_track_width": 0.1, "min_via_diameter": 0.45,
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
            "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.5, "drill": 0.25}],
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
