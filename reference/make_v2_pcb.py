"""Build the V2 PCB (EasyEDA Standard JSON) from the V1 export.
Units in the file: 1 unit = 10 mil = 0.254 mm, Y grows downward."""
import json, re, sys, uuid, copy

SRC, DST = sys.argv[1], sys.argv[2]
U = 0.254
d = json.load(open(SRC, encoding="utf-8"))
shapes = d["shape"]

def mm(v): return v / U        # mm -> units

# ---------- locate parts ----------
def lib_kind(s):
    if "HDR-TH_40P" in s: return "U1"
    if "PINHEADER1X5" in s: return "CN3"
    if "HEADER1X4" in s:
        return "CN1" if "Right Motor" in s else "CN2"
    return None

libs = {lib_kind(s): i for i, s in enumerate(shapes) if s.startswith("LIB~") and lib_kind(s)}
assert set(libs) == {"U1", "CN1", "CN2", "CN3"}, libs

def pad_fields(sub): return sub.split("~")

# U1 pad 2 (GP16) is the reference point for the new parts
u1 = shapes[libs["U1"]].split("#@$")
ref = None
for sub in u1:
    f = sub.split("~")
    if f[0] == "PAD" and f[8] == "2":
        ref = (float(f[2]), float(f[3]))
assert ref, "U1 pad 2 not found"
print("U1 pad 2 at units", ref, "= mm", (round(ref[0]*U, 3), round(ref[1]*U, 3)))

# ---------- 1. rewire nets on existing parts ----------
def set_pad_nets(lib_str, mapping):
    parts = lib_str.split("#@$")
    for k, sub in enumerate(parts):
        f = sub.split("~")
        if f[0] == "PAD" and f[8] in mapping:
            f[7] = mapping[f[8]]
            parts[k] = "~".join(f)
    return "#@$".join(parts)

shapes[libs["CN1"]] = set_pad_nets(shapes[libs["CN1"]], {"2": "GP15", "4": "GP14"})
shapes[libs["CN2"]] = set_pad_nets(shapes[libs["CN2"]], {"2": "GP13", "4": "GP12"})
shapes[libs["U1"]] = set_pad_nets(shapes[libs["U1"]], {"12": "U1_12", "14": "U1_14", "17": "U1_17", "18": "U1_18"})

# ---------- 2. delete old copper for GP16-23 and the CN3 GND runs ----------
cn3_pads = [(float(f[2]), float(f[3])) for f in (s.split("~") for s in shapes[libs["CN3"]].split("#@$")) if f[0] == "PAD"]
def touches_cn3(points):
    xy = [(points[i], points[i+1]) for i in range(0, len(points), 2)]
    return any(abs(x - px) < 1 and abs(y - py) < 1 for x, y in xy for px, py in cn3_pads)

kept, removed = [], []
for i, s in enumerate(shapes):
    f = s.split("~")
    if f[0] == "TRACK" and f[2] in ("1", "2"):
        net = f[3]
        pts = [float(v) for v in f[4].split()]
        if net in ("GP16", "GP17", "GP18", "GP19", "GP20", "GP21", "GP22", "GP23") or (net == "GND" and touches_cn3(pts)):
            removed.append(f"{net} layer {f[2]}")
            continue
    kept.append(s)
print("Removed tracks:", removed)
shapes[:] = kept
libs = {lib_kind(s): i for i, s in enumerate(shapes) if s.startswith("LIB~") and lib_kind(s)}

# ---------- helpers to copy and move a footprint ----------
def transform_pairs(text, fn):
    nums = text.split()
    out = []
    i = 0
    while i < len(nums):
        if nums[i] in ("M", "L", "A", "Z", "C", "Q"):
            out.append(nums[i]); i += 1; continue
        try:
            x, y = float(nums[i]), float(nums[i + 1])
        except (ValueError, IndexError):
            out.append(nums[i]); i += 1; continue
        nx, ny = fn(x, y)
        out += [f"{nx:.4f}", f"{ny:.4f}"]
        i += 2
    return " ".join(out)

def clone_lib(lib_str, fn, drot, tag, netmap=None, keep_name=True, prefix=None):
    parts = lib_str.split("#@$")
    head = parts[0].split("~")
    hx, hy = fn(float(head[1]), float(head[2]))
    head[1], head[2] = f"{hx:.4f}", f"{hy:.4f}"
    head[4] = str((int(float(head[4] or 0)) + drot) % 360)
    head[6] = head[6] + tag
    head[8] = uuid.uuid4().hex
    out = ["~".join(head)]
    for sub in parts[1:]:
        f = sub.split("~")
        k = f[0]
        if k == "PAD":
            x, y = fn(float(f[2]), float(f[3]))
            f[2], f[3] = f"{x:.4f}", f"{y:.4f}"
            f[10] = transform_pairs(f[10], fn)
            f[11] = str((int(float(f[11] or 0)) + drot) % 360)
            f[12] = f[12] + tag
            if netmap: f[7] = netmap[f[8]]
            if len(f) >= 20 and "," in f[-1]:
                cx, cy = (float(v) for v in f[-1].split(","))
                nx, ny = fn(cx, cy); f[-1] = f"{nx:.4f},{ny:.4f}"
        elif k == "TRACK":
            f[4] = transform_pairs(f[4], fn)
            f[5] = f[5] + tag
        elif k == "TEXT":
            if f[1] == "N" and not keep_name:
                continue
            x, y = fn(float(f[2]), float(f[3]))
            f[2], f[3] = f"{x:.4f}", f"{y:.4f}"
            f[5] = str((int(float(f[5] or 0)) + drot) % 360)
            if f[1] == "P" and prefix:
                f[10] = prefix
                f[11] = ""            # let EasyEDA redraw the label from its text
            else:
                f[11] = transform_pairs(f[11], fn)
            f[13] = f[13] + tag if len(f) > 13 else f[13]
        elif k == "SVGNODE":
            continue                  # 3D outline: dropped for the copies (EasyEDA still shows the part)
        out.append("~".join(f))
    return "#@$".join(out)

cn3 = shapes[libs["CN3"]]
pads = sorted((float(f[3]), float(f[2])) for f in (s.split("~") for s in cn3.split("#@$")) if f[0] == "PAD")
cn3_p1 = (pads[0][1], pads[0][0])          # CN3 pad 1 = smallest y (it is the GND pad in V1)

# ---------- 3. MDD10A socket = CN3 moved (same orientation), nets by position ----------
sock_p1 = (ref[0] + mm(-13.91), ref[1] + mm(-13.97))
dx, dy = sock_p1[0] - cn3_p1[0], sock_p1[1] - cn3_p1[1]
sock = clone_lib(cn3, lambda x, y: (x + dx, y + dy), 0, "s2",
                 netmap={"1": "GP17", "2": "GP16", "3": "GP19", "4": "GP18", "5": "GND"}, prefix="CN3")
# Pad numbers in V1's CN3 run 1 (smallest y) .. 5; after the move pad 1 sits over DIR1. Check that below.

# ---------- 4. J5 = CN3 turned 90 degrees, pad 1 over XRP J5 pad 20 (GP15) ----------
j5_p1 = (ref[0], ref[1] + mm(-17.78))
def rot(x, y):
    # rotate about CN3 pad 1 so +y becomes +x, then move pad 1 to j5_p1
    rx, ry = cn3_p1[0] + (y - cn3_p1[1]), cn3_p1[1] - (x - cn3_p1[0])
    return rx + (j5_p1[0] - cn3_p1[0]), ry + (j5_p1[1] - cn3_p1[1])
j5 = clone_lib(cn3, rot, 90, "j5",
               netmap={"1": "GP15", "2": "GP14", "3": "GND", "4": "GP13", "5": "GP12"},
               keep_name=False, prefix="U2")   # plugs into the XRP like U1 (named U2, not "J5")

shapes[libs["CN3"]] = sock          # replace old CN3 with the socket
shapes.append(j5)

# ---------- 4b. extra connectors: LED (CN4), AUX (CN5), ANALOG (CN6) ----------
# U1 column k (1..20) = XRP pad 21-k; even U1 pads = XRP inner row (J6), odd = outer row (J7).
shapes[libs["U1"]] = set_pad_nets(shapes[libs["U1"]], {
    "12": "GP20", "14": "GP21", "18": "GP22", "17": "GP23",   # XRP J6 pad 15/14/12, J7 pad 12
    "22": "GP44", "24": "GP45",                                # XRP J6 pad 10/9 (line follower, analog-capable)
    "32": "3V3",                                               # XRP J6 pad 5
    "27": "NEOPIXEL_OUT",                                      # XRP J7 pad 7 (data out of the XRP's RGB LED)
    "16": "GND", "25": "GND", "26": "GND",                     # XRP J6 pad 13, J7 pad 8, J6 pad 8
})

j5_parts = j5.split("#@$")
j5_pad = next(p for p in j5_parts if p.startswith("PAD~"))     # a pad already turned for a horizontal row
j5_head = j5_parts[0]

def make_header(n, x0_mm, y_mm, nets, prefix, tag):
    """A 1xN 2.54 mm header, pin 1 at (x0, y) in mm, pins along +x, silkscreen box, designator."""
    x0, y0 = mm(x0_mm), mm(y_mm)
    pitch = 10.0                                   # 2.54 mm in units
    head = j5_head.split("~")
    head[1], head[2] = f"{x0 + pitch * (n - 1) / 2:.4f}", f"{y0:.4f}"
    head[3] = head[3].replace("PINHEADER1X5", f"PINHEADER1X{n}").replace("pinheader1X5", f"pinheader1X{n}").replace("HEADER1X5", f"HEADER1X{n}")
    head[4] = "0"
    head[6] = f"gge{tag}lib"
    head[8] = uuid.uuid4().hex
    out = ["~".join(head)]
    tf = j5_pad.split("~")
    px0, py0 = float(tf[2]), float(tf[3])
    for k in range(n):
        f = list(tf)
        dx, dy = x0 + pitch * k - px0, y0 - py0
        f[2], f[3] = f"{px0 + dx:.4f}", f"{py0 + dy:.4f}"
        f[10] = transform_pairs(tf[10], lambda x, y: (x + dx, y + dy))
        f[7], f[8], f[12] = nets[k], str(k + 1), f"gge{tag}p{k + 1}"
        cx, cy = (float(v) for v in tf[-1].split(","))
        f[-1] = f"{cx + dx:.4f},{cy + dy:.4f}"
        out.append("~".join(f))
    # silkscreen box (layer 3) and a pin-1 tick
    l, r = x0 - 5, x0 + pitch * (n - 1) + 5
    t, b = y0 - 5, y0 + 5
    out.append(f"TRACK~1~3~~{l} {t} {r} {t} {r} {b} {l} {b} {l} {t}~gge{tag}s1~0")
    out.append(f"TRACK~1~3~~{l} {b + 2} {l + pitch} {b + 2}~gge{tag}s2~0")
    # designator above the box; empty glyph path so EasyEDA draws it from the text
    out.append(f"TEXT~P~{l:.4f}~{t - 3:.4f}~0.6~0~0~3~~4.5~{prefix}~~~gge{tag}t1~~0~")   # same 17 fields as V1's labels
    return "#@$".join(out)

ROW_Y = 801.0                                          # in V1's spare strip beyond U1 (mm, EasyEDA)
shapes.append(make_header(6, 1034.00, ROW_Y, ["GND", "3V3", "GP20", "GP21", "GP22", "GP23"], "CN5", "aux"))
shapes.append(make_header(4, 1051.00, ROW_Y, ["GND", "3V3", "GP44", "GP45"], "CN6", "ana"))
shapes.append(make_header(3, 1063.00, ROW_Y, ["GND", "5V", "NEOPIXEL_OUT"], "CN4", "led"))

# ---------- 5. board outline (layer 10) ----------
OUT_MM = [(1028.1, 766.5), (1094.7, 766.5), (1094.7, 792.9), (1074.4, 792.9), (1074.5, 805.4),
          (1028.1, 805.3), (1028.1, 786.2), (1021.0, 786.2), (1021.0, 770.4), (1028.1, 770.4), (1028.1, 766.5)]
for i, s in enumerate(shapes):
    f = s.split("~")
    if f[0] == "TRACK" and f[2] == "10":
        f[4] = " ".join(f"{x/U:.4f} {y/U:.4f}" for x, y in OUT_MM)
        shapes[i] = "~".join(f)

json.dump(d, open(DST, "w", encoding="utf-8"), ensure_ascii=False)
print("wrote", DST)
