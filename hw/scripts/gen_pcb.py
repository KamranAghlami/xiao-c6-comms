"""Build the placed (unrouted) PCB for a board from design.py using pcbnew.

usage: gen_pcb.py <board> [--dsn out.dsn]

Run inside the KiCad container after gen_sch.py (needs the .kicad_pro).
"""

import argparse
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from design import BOARDS, kicad_net  # noqa: E402
from gen_sch import nc_net, uid as sch_uid  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.normpath(os.path.join(HERE, ".."))
KFP = os.environ.get("KICAD_FOOTPRINT_DIR", "/usr/share/kicad/footprints")
OX, OY = 100.0, 100.0  # board centre on the KiCad sheet

USER_LAYERS = """\t\t(9 "F.Adhes" user "F.Adhesive")\n\t\t(11 "B.Adhes" user "B.Adhesive")
\t\t(13 "F.Paste" user)\n\t\t(15 "B.Paste" user)\n\t\t(5 "F.SilkS" user "F.Silkscreen")
\t\t(7 "B.SilkS" user "B.Silkscreen")\n\t\t(1 "F.Mask" user)\n\t\t(3 "B.Mask" user)
\t\t(17 "Dwgs.User" user "User.Drawings")\n\t\t(19 "Cmts.User" user "User.Comments")
\t\t(21 "Eco1.User" user "User.Eco1")\n\t\t(23 "Eco2.User" user "User.Eco2")
\t\t(25 "Edge.Cuts" user)\n\t\t(27 "Margin" user)\n\t\t(31 "F.CrtYd" user "F.Courtyard")
\t\t(29 "B.CrtYd" user "B.Courtyard")\n\t\t(35 "F.Fab" user)\n\t\t(33 "B.Fab" user)
"""


def skeleton(path, layers):
    cu = '\t\t(0 "F.Cu" signal)\n'
    if layers == 4:
        cu += '\t\t(4 "In1.Cu" power)\n\t\t(6 "In2.Cu" signal)\n'
    cu += '\t\t(2 "B.Cu" signal)\n'
    stack = ""
    if layers == 4:
        stack = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 1.265) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints no)
\t\t)
"""
    with open(path, "w") as f:
        f.write(f"""(kicad_pcb
\t(version 20241229)
\t(generator "pcbnew")
\t(generator_version "9.0")
\t(general\n\t\t(thickness 1.6)\n\t\t(legacy_teardrops no)\n\t)
\t(paper "A4")
\t(layers
{cu}{USER_LAYERS}\t)
\t(setup
{stack}\t\t(pad_to_mask_clearance 0)
\t\t(allow_soldermask_bridges_in_footprints no)
\t\t(tenting front back)
\t\t(aux_axis_origin {OX} {OY})
\t\t(grid_origin {OX} {OY})
\t)
\t(net 0 "")
)
""")


def mm(x, y):
    return pcbnew.VECTOR2I_MM(OX + x, OY + y)


def outline(board, w, h, r):
    x0, y0, x1, y1 = -w / 2, -h / 2, w / 2, h / 2

    def seg(a, b):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(mm(*a)); s.SetEnd(mm(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.05))
        board.Add(s)

    def arc(c, start_ang):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(mm(*c))
        a = math.radians(start_ang)
        s.SetStart(mm(c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.05))
        board.Add(s)

    seg((x0 + r, y0), (x1 - r, y0)); seg((x1, y0 + r), (x1, y1 - r))
    seg((x1 - r, y1), (x0 + r, y1)); seg((x0, y1 - r), (x0, y0 + r))
    arc((x1 - r, y0 + r), 270); arc((x1 - r, y1 - r), 0)
    arc((x0 + r, y1 - r), 90); arc((x0 + r, y0 + r), 180)


def zone(board, net, layer, w, h, inset=0.3, name=None, prio=0, conn=None):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetAssignedPriority(prio)
    x0, y0 = -w / 2 + inset, -h / 2 + inset
    pts = [(x0, y0), (-x0, y0), (-x0, -y0), (x0, -y0)]
    ol = z.Outline()
    ol.NewOutline()
    for p in pts:
        ol.Append(mm(*p))
    z.SetPadConnection(conn if conn is not None else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetMinThickness(pcbnew.FromMM(0.15))
    z.SetThermalReliefGap(pcbnew.FromMM(0.2))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
    z.SetLocalClearance(pcbnew.FromMM(0.2))
    if name:
        z.SetZoneName(name)
    board.Add(z)
    return z


VIA_D, VIA_DRILL = 0.5, 0.25


def _rect_dist(px, py, box):
    dx = max(box.GetLeft() - px, 0, px - box.GetRight())
    dy = max(box.GetTop() - py, 0, py - box.GetBottom())
    return pcbnew.ToMM(int(math.hypot(dx, dy)))


def fanout(board, netname="GND", w=0.25, clear=0.18, edge=0.45):
    """Short stub + via from every SMD pad on `netname` down to the plane."""
    net = board.FindNet(netname)
    pads = list(board.GetPads())
    bb = board.GetBoardEdgesBoundingBox()
    vias = []
    holes = [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), pcbnew.ToMM(p.GetDrillSize().x) / 2)
             for p in pads if p.GetDrillSize().x > 0]
    placed = 0
    for pad in pads:
        if pad.GetNetname() != netname or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        if pad.GetParentFootprint().GetReference().startswith("TP"):
            continue
        fp = pad.GetParentFootprint()
        lyr = pcbnew.B_Cu if pad.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu
        cx, cy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
        px, py = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
        base = math.atan2(py - cy, px - cx) if (px, py) != (cx, cy) else 0.0
        pad_r = max(pcbnew.ToMM(pad.GetBoundingBox().GetWidth()), pcbnew.ToMM(pad.GetBoundingBox().GetHeight())) / 2
        best = None
        for dist in (0.55, 0.7, 0.85, 1.0, 1.2, 1.4):
            for dang in (0, 30, -30, 60, -60, 90, -90, 135, -135, 180):
                a = base + math.radians(dang)
                vx, vy = px + math.cos(a) * (pad_r * 0.5 + dist), py + math.sin(a) * (pad_r * 0.5 + dist)
                ok = True
                # board edge
                if not (pcbnew.ToMM(bb.GetLeft()) + edge + VIA_D / 2 < vx < pcbnew.ToMM(bb.GetRight()) - edge - VIA_D / 2
                        and pcbnew.ToMM(bb.GetTop()) + edge + VIA_D / 2 < vy < pcbnew.ToMM(bb.GetBottom()) - edge - VIA_D / 2):
                    continue
                for q in pads:
                    if q.GetNetname() == netname:
                        continue
                    qb = q.GetBoundingBox()
                    if _rect_dist(pcbnew.FromMM(vx), pcbnew.FromMM(vy), qb) < VIA_D / 2 + clear:
                        ok = False; break
                    # stub midpoint / quarter points on the pad's layer
                    if q.IsOnLayer(lyr):
                        for f in (0.33, 0.66, 1.0):
                            sx, sy = px + (vx - px) * f, py + (vy - py) * f
                            if _rect_dist(pcbnew.FromMM(sx), pcbnew.FromMM(sy), qb) < w / 2 + clear:
                                ok = False; break
                        if not ok:
                            break
                if ok:
                    for hx, hy, hr in holes:
                        if math.hypot(vx - hx, vy - hy) < hr + VIA_DRILL / 2 + 0.3:
                            ok = False; break
                if ok:
                    for ux, uy in vias:
                        if math.hypot(vx - ux, vy - uy) < VIA_D + 0.2:
                            ok = False; break
                if ok:
                    best = (vx, vy); break
            if best:
                break
        if not best:
            print(f"  fanout: no room for {fp.GetReference()}.{pad.GetNumber()}")
            continue
        vx, vy = best
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I_MM(vx, vy)); v.SetWidth(pcbnew.FromMM(VIA_D))
        v.SetDrill(pcbnew.FromMM(VIA_DRILL)); v.SetNet(net); v.SetLocked(True)
        board.Add(v)
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pad.GetPosition()); tr.SetEnd(pcbnew.VECTOR2I_MM(vx, vy))
        tr.SetWidth(pcbnew.FromMM(w)); tr.SetLayer(lyr); tr.SetNet(net); tr.SetLocked(True)
        board.Add(tr)
        vias.append((vx, vy)); holes.append((vx, vy, VIA_DRILL / 2))
        placed += 1
    print(f"  fanout {netname}: {placed} vias")


def fp_libdir(lib):
    if lib == "xiao-c6-comms":
        return os.path.join(HW, "lib", "xiao-c6-comms.pretty")
    return os.path.join(KFP, lib + ".pretty")


def build(name):
    b = BOARDS[name]
    out = os.path.join(HW, name)
    path = os.path.join(out, f"{name}.kicad_pcb")
    skeleton(path, b["layers"])
    board = pcbnew.LoadBoard(path)

    nets = {}

    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(board, kicad_net(n))
            board.Add(ni)
            nets[n] = ni
        return nets[n]

    for p in b["parts"]:
        for n in p.nets.values():
            if n:
                net(n)

    outline(board, b["w"], b["h"], b["corner"])

    for p in b["parts"]:
        lib, fpname = p.footprint.split(":")
        fp = pcbnew.FootprintLoad(fp_libdir(lib), fpname)
        assert fp, p.footprint
        fp.SetParent(board)
        fp.SetFPID(pcbnew.LIB_ID(lib, fpname))
        fp.SetReference(p.ref)
        fp.SetValue(p.value)
        fp.SetPath(pcbnew.KIID_PATH("/" + sch_uid(name, "sym", p.ref)))
        fp.SetSheetname("/")
        fp.SetSheetfile(f"{name}.kicad_sch")
        if not p.in_bom:
            fp.SetExcludedFromBOM(True)
        if not p.in_bom:  # XIAO socket, wire pads, test pads: no assembly
            fp.SetExcludedFromPosFiles(True)
        for k, v in p.fields.items():
            fp.SetField(k, v)
            f = fp.GetFieldByName(k)
            if f:
                f.SetVisible(False)
        x, y, rot, side = p.pcb
        board.Add(fp)
        fp.SetPosition(mm(x, y))
        fp.SetOrientationDegrees(rot)
        if side == "B":
            fp.Flip(mm(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num in p.nets and p.nets[num]:
                pad.SetNet(net(p.nets[num]))
            elif num in p.nets:
                pad.SetNet(net(nc_net(p.ref, p.lib_id, num)))
            elif num in ("", "MP"):
                pass
            elif num not in p.nets:
                raise SystemExit(f"{p.ref}: pad {num} missing from design")
        # silk reference off (board is tiny and mostly hidden under the XIAO); fab keeps ${REFERENCE}
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)

    for text, x, y, side, size in b.get("silk", []):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(mm(x, y))
        t.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I_MM(size, size))
        t.SetTextThickness(pcbnew.FromMM(0.1))
        if side == "B":
            t.SetMirrored(True)
        board.Add(t)

    # Ground plane on In1 (power layer -> exported to Specctra as a plane)
    gnd = nets["GND"]
    if b["layers"] == 4:
        zone(board, gnd, pcbnew.In1_Cu, b["w"], b["h"], name="GND_In1")
        fanout(board, "GND")

    board.BuildConnectivity()
    pcbnew.SaveBoard(path, board)
    return board, path


def add_pours(path, layers):
    """Add GND pours on the remaining copper layers and fill all zones."""
    board = pcbnew.LoadBoard(path)
    name = os.path.basename(path).split(".")[0]
    b = BOARDS[name]
    gnd = board.FindNet("GND")
    have = {z.GetLayer() for z in board.Zones()}
    lyr = [pcbnew.F_Cu, pcbnew.B_Cu] + ([pcbnew.In1_Cu, pcbnew.In2_Cu] if layers == 4 else [])
    for L in lyr:
        if L not in have:
            zone(board, gnd, L, b["w"], b["h"], name=f"GND_{board.GetLayerName(L)}",
                 conn=pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(path, board)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("--dsn")
    ap.add_argument("--ses", help="import routed session into the board")
    ap.add_argument("--pours", action="store_true", help="add + fill GND pours")
    a = ap.parse_args()
    path = os.path.join(HW, a.board, f"{a.board}.kicad_pcb")
    if a.ses:
        board = pcbnew.LoadBoard(path)
        ok = pcbnew.ImportSpecctraSES(board, a.ses)
        print("SES import:", ok)
        pcbnew.SaveBoard(path, board)
    elif a.pours:
        add_pours(path, BOARDS[a.board]["layers"])
    else:
        board, path = build(a.board)
        print("placed:", path)
        if a.dsn:
            print("DSN export:", pcbnew.ExportSpecctraDSN(board, a.dsn))
