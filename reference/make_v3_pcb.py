"""Build the V3 starting PCB (EasyEDA Standard JSON) from the routed V2 PCB.
Units in the file: 1 unit = 10 mil = 0.254 mm, Y grows downward.
Bracket mm <-> EasyEDA mm (see V2_board_layout_notes.md):
    bracket X = -7.625 - (x_e - 1037.46),  bracket Y = 43.89 + (y_e - 787.02)

Changes (V3_board_notes.md):
  1. Outline: a power strip on the U2 edge, bracket X -44.6 .. +1.7, out to bracket Y 6.0
     (stops at X -44.6, the same step-back as the barrel-jack notch, so the XRP's buttons stay clear).
  2. CN6 ANALOG becomes 1x3 (GND, 3V3, GP44): pad 4 (GP45), its "IO45" label and the GP45 track removed.
     U1 pad 24 keeps net GP45 for the battery-gauge divider.
  3. LCSC part numbers on the top-side headers JLCPCB will fit (CN1, CN2, CN4, CN5, CN6);
     U1, U2, CN3 (bottom, hand-soldered) carry none, so they stay out of the assembly BOM.
  4. The stray copper rectangle near CN4 ("RGB OUT" box) goes to the top silkscreen.
New parts (R1, R2, R5, C1, D1, J10-J12, F1) are placed in EasyEDA from the LCSC library.
"""
import json, sys

SRC, DST = sys.argv[1], sys.argv[2]
U = 0.254
d = json.load(open(SRC, encoding="utf-8"))
shapes = d["shape"]

def units_from_bracket(bx, by):
    xe = 1037.46 + (-7.625 - bx)
    ye = 787.02 + (by - 43.89)
    return round(xe / U, 2), round(ye / U, 2)

# ---------- 1. outline ----------
oi = [i for i, s in enumerate(shapes) if s.split("~")[0] == "TRACK" and s.split("~")[2] == "10"]
assert len(oi) == 1
f = shapes[oi[0]].split("~")
old = [float(v) for v in f[4].split()]
assert old[:2] == [4047.64, 3017.72], old[:4]
_, y_strip = units_from_bracket(0, 6.0)          # strip edge, bracket Y 6.0
x_notch = 4229.92                                  # V2's barrel-jack notch line (bracket X -44.6)
new = [
    (4047.64, y_strip), (x_notch, y_strip), (x_notch, 3017.72),
    (4309.84, 3017.72), (4309.84, 3121.65), (4229.92, 3121.65), (4230, 3153), (4047.5, 3153),
    (4047.64, 3095.28), (4019.69, 3095.28), (4020, 3025.5), (4047.5, 3025.5), (4047.64, y_strip),
]
f[4] = " ".join("%g %g" % p for p in new)
shapes[oi[0]] = "~".join(f)

# ---------- 2. CN6 -> 1x3 ----------
def lib_des(s):
    return [x.split("~")[10] for x in s.split("#@$") if x.startswith("TEXT~P")][0]
libs = {lib_des(s): i for i, s in enumerate(shapes) if s.startswith("LIB~")}
assert set(libs) == {"XRP", "CN1", "CN2", "CN3", "U2", "CN5", "CN6", "CN4"}, libs

subs = shapes[libs["CN6"]].split("#@$")
out = []
for x in subs:
    g = x.split("~")
    if g[0] == "PAD" and g[8] == "4":
        assert g[7] == "GP45"; continue                       # drop pad 4
    if g[0] == "TRACK" and g[2] == "3" and g[4].startswith("4134.2559 3135 4174.2559"):
        g[4] = g[4].replace("4174.2559", "4164.2559")         # shrink the silk box to 3 pins
    if g[0] == "TEXT" and g[1] == "N":
        g[10] = "PINHEADER1X3"
    out.append("~".join(g))
out[0] = out[0].replace("package`PINHEADER1X4`", "package`PINHEADER1X3`").replace(
    "spiceSymbolName`pinheader1X4`3DModel`HEADER1X4`", "spiceSymbolName`pinheader1X3`3DModel`HEADER1X3`")
shapes[libs["CN6"]] = "#@$".join(out)

drop = []
for i, s in enumerate(shapes):
    g = s.split("~")
    if g[0] == "TRACK" and g[3] == "GP45":
        drop.append(i)
    if g[0] == "TEXT" and g[10] == "IO45":
        drop.append(i)
assert len(drop) == 2, drop

# ---------- 3. LCSC numbers ----------
LCSC = {"CN1": "C2691448", "CN2": "C2691448", "CN4": "C49257", "CN6": "C49257", "CN5": "C37208"}
for des, part in LCSC.items():
    s = shapes[libs[des]]
    head, rest = s.split("#@$", 1)
    hf = head.split("~")
    attrs = hf[3]
    if "Supplier Part``" in attrs:
        attrs = attrs.replace("Supplier Part``Supplier``", "Supplier Part`%s`Supplier`LCSC`" % part)
    else:
        attrs = attrs.replace("Manufacturer Part``", "Manufacturer Part``Supplier`LCSC`Supplier Part`%s`" % part)
    assert part in attrs, des
    hf[3] = attrs
    shapes[libs[des]] = "~".join(hf) + "#@$" + rest
# U1: drop the old placeholder number (hand-soldered, not in the assembly order)
s = shapes[libs["XRP"]]
assert "Supplier Part`C9900011065`" in s
shapes[libs["XRP"]] = s.replace("Supplier Part`C9900011065`", "Supplier Part``").replace(
    "JLCPCB Part Class`Extended Part`", "JLCPCB Part Class``")

# ---------- 4. stray copper rectangle -> top silk ----------
ri = [i for i, s in enumerate(shapes) if s.startswith("RECT~")]
assert len(ri) == 1
g = shapes[ri[0]].split("~")
if g[5] == "1":
    g[5] = "3"
shapes[ri[0]] = "~".join(g)

d["shape"] = [s for i, s in enumerate(shapes) if i not in drop]
json.dump(d, open(DST, "w", encoding="utf-8"), ensure_ascii=False)
print("strip edge at units y", y_strip, "; shapes", len(shapes), "->", len(d["shape"]))
