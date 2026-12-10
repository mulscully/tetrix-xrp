# Builds the V2 schematic (EasyEDA Standard JSON) from the V1 schematic export.
# Every connection is a net label on a short wire at the pin, taken from the routed V2 PCB,
# so the schematic and the board have the same nets. Run from the reference folder:
#   python make_v2_sch.py
import json, re

SRC = "SCH_XRP-HAT-1_2026-11-19.json"
PCB = "PCB_XRP-HAT-V2_from-Claude_2026-11-19.json"
OUT = "SCH_XRP-HAT-V2_from-Claude_2026-11-19.json"

d = json.load(open(SRC, encoding="utf-8"))
ds = d["schematics"][0]["dataStr"]
used = set(re.findall(r"gge[0-9a-zA-Z]+", json.dumps(d)))
_n = [30000]
def gid():
    while True:
        _n[0] += 1
        g = f"gge{_n[0]}"
        if g not in used:
            used.add(g); return g

# --- netlist from the routed PCB: {designator: {pin: net}} ---
pcb = json.load(open(PCB, encoding="utf-8"))
nets = {}
for s in pcb["shape"]:
    if not s.startswith("LIB"):
        continue
    parts = s.split("#@$")
    ref = [p.split("~")[10] for p in parts if p.startswith("TEXT~P")][0]
    nets[ref] = {p.split("~")[8]: p.split("~")[7] for p in parts if p.startswith("PAD")
                 and p.split("~")[7] and not p.split("~")[7].startswith("U1_")}

def label(x, y, net, left):
    """Net label whose tip is at (x, y); left=True points left (sits left of a pin)."""
    k = -1 if left else 1
    pl = f"{x} {y} {x+5*k} {y+5} {x+20*k} {y+5} {x+20*k} {y-5} {x+5*k} {y-5} {x} {y}"
    anchor = "end" if left else "start"
    return (f"F~part_netLabel_netPort~{x}~{y}~0~{gid()}~~0^^{x}~{y}^^{net}~#0000FF~{x+22*k}~{y+3.6}~0~"
            f"{anchor}~1~Times New Roman~8pt~flag_{gid()}^^PL~{pl}~#0000FF~1~0~transparent~{gid()}~0")

def wire(x1, y1, x2, y2):
    return f"W~{x1} {y1} {x2} {y2}~#008800~1~0~none~{gid()}~0"

def header(px, py0, n, ref, name, pkg):
    """1xN header symbol; pin ends at (px, py0 + 10*i), pins point left."""
    sub = [f"LIB~{px+20}~{py0+5*(n-1)}~package`{pkg}`spicePre`U`spiceSymbolName`{pkg}`~~0~{gid()}~~~0~~yes~yes~~~",
           f"T~N~{px+12}~{py0-13}~0~#000080~Arial~~~~~comment~{name}~1~start~{gid()}~0~pinpart",
           f"T~P~{px+12}~{py0-22}~0~#000080~Arial~~~~~comment~{ref}~1~start~{gid()}~0~pinpart",
           f"R~{px+20}~{py0-10}~~~10~{10*(n+1)}~#000000~1~0~none~{gid()}~0~"]
    for i in range(n):
        y, p = py0 + 10 * i, i + 1
        sub.append(f"P~show~0~{p}~{px}~{y}~180~{gid()}~0^^{px}~{y}^^M {px} {y} h 20~#880000^^"
                   f"0~{px+22}~{y+3}~0~{p}~start~~~#0000FF^^1~{px+15}~{y-1}~0~{p}~end~~~#0000FF^^"
                   f"0~{px+17}~{y}^^0~M {px+20} {y+3} L {px+23} {y} L {px+20} {y-3}")
    return "#@$".join(sub)

# --- keep the frame and the V1 symbols; drop every V1 wire and net label ---
shapes = [s for s in ds["shape"] if s.startswith("LIB")]

# frame text, U1 renamed "XRP" to match the PCB
FRAME = {"Sheet_1": "XRP Interface Board V2", "1.0": "V2", "2026-04-22": "2026-11-19",
         "Your Company": "MPRobotics 1168"}
out = []
for s in shapes:
    parts = s.split("#@$")
    for i, p in enumerate(parts):
        f = p.split("~")
        if f[0] == "T" and f[1] == "L" and f[12] in FRAME:
            f[12] = FRAME[f[12]]
        if f[0] == "T" and f[1] == "P" and f[12] == "U1":
            f[12] = "XRP"
        parts[i] = "~".join(f)
    out.append("#@$".join(parts))
shapes = out

# pin ends of the existing symbols: {ref: {pin: (x, y, side)}}
pins = {}
for s in shapes:
    parts = s.split("#@$")
    refs = [p.split("~")[12] for p in parts if p.startswith("T~P")]
    if not refs:
        continue
    for p in parts:
        if p.startswith("P~"):
            a = p.split("^^")[0].split("~")
            pins.setdefault(refs[0], {})[a[3]] = (float(a[4]), float(a[5]), a[6])

# new connectors in a column to the right
NEW = [("U2", "Encoder header (J5)", "PINHEADER1X5", 5, -545),
       ("CN5", "AUX 3.3V ONLY", "PINHEADER1X6", 6, -455),
       ("CN6", "ANALOG 3.3V ONLY", "PINHEADER1X4", 4, -365),
       ("CN4", "LED (RGB_OUT)", "PINHEADER1X3", 3, -295)]
PX = 860
for ref, name, pkg, n, y0 in NEW:
    shapes.append(header(PX, y0, n, ref, name, pkg))
    pins[ref] = {str(i + 1): (PX, y0 + 10 * i, "180") for i in range(n)}

def fmt(v): return int(v) if v == int(v) else v
for ref, pmap in nets.items():
    for pin, net in pmap.items():
        x, y, rot = pins[ref][pin]
        x, y = fmt(x), fmt(y)
        left = rot == "180"           # pin sticks out to the left, so the label goes left
        L = 25 if ref == "XRP" else 20
        x2 = x - L if left else x + L
        shapes.append(wire(x, y, x2, y))
        shapes.append(label(x2, y, net, left))

# a short note on the sheet
NOTE = ["V2 changes from V1: encoders moved to GP12-15 (CN1 = GP15/GP14, CN2 = GP13/GP12) through U2 on XRP header J5.",
        "CN3 plugs straight into the MDD10A. CN5 AUX and CN6 ANALOG are 3.3 V only. CN4 LED uses RGB_OUT (5V strip)."]
for i, t in enumerate(NOTE):
    shapes.append(f"T~L~40~{-760+14*i}~0~#0000FF~Arial~~~~~comment~{t}~1~start~{gid()}~0~")

ds["shape"] = shapes
d["title"] = "XRP HAT V2"
json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
print("wrote", OUT, len(shapes), "shapes")
