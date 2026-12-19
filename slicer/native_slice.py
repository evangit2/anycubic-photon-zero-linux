#!/usr/bin/env python3
"""Native Photon Zero (.pw0) slicer: STL -> layers -> nibble-RLE .pw0.

Pure stdlib. Triangle-plane scanline rasterization (even-odd fill per row).
Orientation: STL X -> display columns (480 px, 55.44 mm), STL Y -> rows (854 px,
98.637 mm), STL Z -> layers. Model is centered on the plate, base on Z=0.
No supports/raft (use supports STLs or Workshop for supported prints).
"""
import math
import struct
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pw0 import write_pw0, RES_X, RES_Y, PIXEL_MM, DISPLAY_W_MM, DISPLAY_H_MM


def load_stl(path):
    d = open(path, "rb").read()
    tris = []
    if d[:5] == b"solid" and b"facet" in d[:5000]:
        verts = []
        for line in d.decode("utf-8", errors="ignore").splitlines():
            s = line.strip().split()
            if len(s) == 4 and s[0] == "vertex":
                verts.append(tuple(float(x) for x in s[1:4]))
                if len(verts) == 3:
                    tris.append(tuple(verts))
                    verts = []
        return tris
    if len(d) < 84:
        raise SystemExit(f"file too small to be an STL ({len(d)} bytes): {path}")
    n = struct.unpack("<I", d[80:84])[0]
    if 84 + n * 50 != len(d):
        raise SystemExit(
            f"header says {n} triangles ({84 + n * 50} bytes) but file is "
            f"{len(d)} bytes — not a binary STL? (got {path[:60]}...)")
    for i in range(n):
        v = struct.unpack("<12fH", d[84 + i * 50:84 + i * 50 + 50])
        tris.append(((v[3], v[4], v[5]), (v[6], v[7], v[8]), (v[9], v[10], v[11])))
    return tris


def slice_layers(tris, layer_h, nlayers, ox, oy, z_base=0.0):
    """ox,oy: model mm coords at pixel (0,0) corner. Returns list[bytes]."""
    W, H = RES_X, RES_Y
    layers = []
    for li in range(nlayers):
        z = z_base + li * layer_h + layer_h * 0.5
        img = bytearray(W * H)
        segs = []
        for a, b, c in tris:
            inter = []
            for p, q in ((a, b), (b, c), (c, a)):
                if (p[2] - z) * (q[2] - z) < 0:
                    t = (z - p[2]) / (q[2] - p[2])
                    inter.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
            if len(inter) == 2 and inter[0] != inter[1]:
                segs.append(inter)
        rows = {}
        for (x1, y1), (x2, y2) in segs:
            if y1 == y2:
                continue
            r1 = int(math.floor((y1 - oy) / PIXEL_MM))
            r2 = int(math.floor((y2 - oy) / PIXEL_MM))
            lo, hi = min(r1, r2), max(r1, r2)
            for r in range(max(0, lo), min(H, hi + 1)):
                yc = oy + (r + 0.5) * PIXEL_MM
                t = (yc - y1) / (y2 - y1)
                if 0 <= t <= 1:
                    rows.setdefault(r, []).append(x1 + t * (x2 - x1))
        for r, xs in rows.items():
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                c1 = max(0, min(W - 1, int(round((xs[k] - ox) / PIXEL_MM))))
                c2 = max(0, min(W - 1, int(round((xs[k + 1] - ox) / PIXEL_MM))))
                base = r * W
                for cc in range(c1, c2 + 1):
                    img[base + cc] = 255
        layers.append(bytes(img))
    return layers


def slice_stl(in_path, out_path, layer_h=0.05, exposure=8.0, bottom_exposure=60.0,
              bottom_layers=3, lift_height=6.0, lift_speed=3.0, retract_speed=3.0):
    if not os.path.isfile(in_path):
        raise SystemExit(f"file not found: {in_path}")
    tris = load_stl(in_path)
    if not tris:
        raise SystemExit(f"no triangles in {in_path} (not a binary/ascii STL?)")
    xs = [v[0] for t in tris for v in t]
    ys = [v[1] for t in tris for v in t]
    zs = [v[2] for t in tris for v in t]
    sx, sy, sz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    if sx > DISPLAY_W_MM + 0.01 or sy > DISPLAY_H_MM + 0.01 or sz > 150.0:
        raise SystemExit(
            f"model {sx:.1f} x {sy:.1f} x {sz:.1f} mm exceeds Photon Zero "
            f"build volume 55.44 x 98.637 x 150 mm (rotate the STL first)")
    if not (0.01 <= layer_h <= 0.2):
        raise SystemExit(f"--layer-h must be in [0.01, 0.2] mm, got {layer_h}")
    if exposure <= 0 or bottom_exposure <= 0:
        raise SystemExit("exposures must be > 0")
    if bottom_layers < 0:
        raise SystemExit("--bottom-layers must be >= 0")
    n = max(1, int(math.ceil(sz / layer_h - 1e-9)))
    ox = min(xs) - (DISPLAY_W_MM - sx) / 2
    oy = min(ys) - (DISPLAY_H_MM - sy) / 2
    layers = slice_layers(tris, layer_h, n, ox, oy, z_base=min(zs))
    # drop leading/trailing empty layers (floating model base)
    while layers and not any(layers[0]):
        layers.pop(0)
    while layers and not any(layers[-1]):
        layers.pop()
    # Volume/weight/price/print-time using Workshop's own formulas (verified
    # against Bore_workshop.pw0: Vol=Weight=tetra_ml, Price=Vol*price_per_ml,
    # PrintTime=sum(exp+off+wait+2*liftH/liftS) with off=wait=1s defaults).
    vol_ml = 0.0
    for a, b, c in tris:
        vol_ml += (a[0] * (b[1]*c[2] - b[2]*c[1]) - a[1] * (b[0]*c[2] - b[2]*c[0])
                   + a[2] * (b[0]*c[1] - b[1]*c[0])) / 6.0
    vol_ml = abs(vol_ml) / 1000.0
    off_s, wait_s = 1.0, 1.0
    cycle = 2.0 * lift_height / lift_speed if lift_speed else 0.0
    print_time = sum((bottom_exposure if i < bottom_layers else exposure)
                     + off_s + wait_s + cycle for i in range(len(layers)))
    # 224x168 RGB565 preview from a mid layer (nearest-neighbour), like Workshop's
    mid = layers[len(layers) // 2] if layers else bytes(RES_X * RES_Y)
    prev_px = []
    for yy in range(168):
        sy = min(RES_Y - 1, int((yy + 0.5) * RES_Y / 168))
        for xx in range(224):
            sx = min(RES_X - 1, int((xx + 0.5) * RES_X / 224))
            v = mid[sy * RES_X + sx]
            prev_px.append((v, v, v))
    info = write_pw0(out_path, layers, layer_height=layer_h, exposure=exposure,
                     bottom_exposure=bottom_exposure, bottom_layers=bottom_layers,
                     lift_height=lift_height, lift_speed=lift_speed,
                     retract_speed=retract_speed, volume_ml=vol_ml,
                     price=vol_ml * (100.0 / 250.0), print_time_s=int(print_time),
                     preview=(224, 168, prev_px))
    nz = [sum(1 for v in l if v) for l in layers]
    print(f"{in_path} -> {out_path}: {info['layers']} layers, "
          f"{info['size']} bytes, ink/layer first={nz[0] if nz else 0} "
          f"mid={nz[len(nz)//2] if nz else 0} last={nz[-1] if nz else 0}")
    return info


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: native_slice.py INPUT.stl [OUTPUT.pw0] [--layer-h 0.05] ...")
        raise SystemExit(2)
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        print("\nOptions: --layer-h MM (0.01-0.2, default 0.05)  --exposure S (default 8)")
        print("         --bottom-exposure S (default 60)  --bottom-layers N (default 3)")
        raise SystemExit(0)
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else \
        os.path.splitext(src)[0] + ".pw0"
    kw = {}
    # simple --key val parsing
    for i, a in enumerate(sys.argv):
        if a == "--layer-h":
            kw["layer_h"] = float(sys.argv[i + 1]) if i + 1 < len(sys.argv) else (_ for _ in ()).throw(SystemExit("--layer-h needs a value"))
        elif a == "--exposure":
            kw["exposure"] = float(sys.argv[i + 1]) if i + 1 < len(sys.argv) else (_ for _ in ()).throw(SystemExit("--exposure needs a value"))
        elif a == "--bottom-exposure":
            kw["bottom_exposure"] = float(sys.argv[i + 1]) if i + 1 < len(sys.argv) else (_ for _ in ()).throw(SystemExit("--bottom-exposure needs a value"))
        elif a == "--bottom-layers":
            kw["bottom_layers"] = int(sys.argv[i + 1]) if i + 1 < len(sys.argv) else (_ for _ in ()).throw(SystemExit("--bottom-layers needs a value"))
    slice_stl(src, dst, **kw)
