#!/usr/bin/env python3
"""Photon Zero (.pw0) writer/reader — version 1, nibble RLE4.

Layout (UVtools AnycubicFile.cs, VERSION_1):
  FileMark   48 bytes: "ANYCUBIC"+pad(12) | Version u32 | NumberOfTables u32 |
             HeaderAddress u32 | SoftwareAddress u32 | PreviewAddress u32 |
             LayerImageColorTableAddress u32 | LayerDefinitionAddress u32 |
             ExtraAddress u32 | LayerImageAddress u32     (v1: no MachineAddress)
  HEADER     16 + 80 bytes: "HEADER"+pad(12) | TableLength u32 (=80) then fields
  PREVIEW    "PREVIEW"+pad | length(incl 16) | ResX u32 | "*" marked(4) (Workshop writes "*") | ResY u32 | RGB565 data
  LAYERDEF   "LAYERDEF"+pad | length | LayerCount u32 | LayerDef[ ] 32 bytes each
  layer data at LayerImageAddress: RLE4-nibble encoded 480x854 images (row-major)
LayerDef: DataAddress u32, DataLength u32, LiftHeight f32, LiftSpeed f32,
          ExposureTime f32, LayerHeight f32, NonZeroPixelCount u32, Padding u32
"""
import struct

MARK_SIZE = 12
RES_X, RES_Y = 480, 854          # Photon Zero display (portrait)
DISPLAY_W_MM, DISPLAY_H_MM = 55.44, 98.637
PIXEL_MM = DISPLAY_W_MM / RES_X  # 0.1155


def _mark(s: str) -> bytes:
    b = s.encode("ascii")[:MARK_SIZE]
    return b + b"\x00" * (MARK_SIZE - len(b))


def encode_pw0(pixels: bytes) -> bytes:
    """pixels: row-major bytes, any value 0-255 (only high nibble kept)."""
    out = bytearray()
    i, n = 0, len(pixels)
    while i < n:
        code = pixels[i] >> 4
        j = i + 1
        while j < n and (pixels[j] >> 4) == code:
            j += 1
        run = j - i
        if code in (0x0, 0xF):
            while run > 0:
                done = min(run, 0xFFF)
                more = done | (code << 12)
                out.append((more >> 8) & 0xFF)
                out.append(more & 0xFF)
                run -= done
        else:
            while run > 0:
                done = min(run, 0xF)
                out.append(done | (code << 4))
                run -= done
        i = j
    return bytes(out)


def decode_pw0(data: bytes, npixels: int) -> bytes:
    out = bytearray()
    i = 0
    while i < len(data) and len(out) < npixels:
        b = data[i]
        code, repeat = b >> 4, b & 0xF
        if code in (0x0, 0xF):
            i += 1
            if i >= len(data):
                repeat = npixels - len(out)
            else:
                repeat = (repeat << 8) | data[i]
            color = 0x00 if code == 0 else 0xFF
        else:
            color = (code << 4) | code
            if repeat == 0:  # truncated tail byte: fill rest (UVtools behaviour)
                repeat = npixels - len(out)
        out.extend(bytes([color]) * min(repeat, npixels - len(out)))
        i += 1
    if len(out) < npixels:  # short stream: pad black (UVtools throws; we pad+warn)
        print(f"warning: decoded {len(out)}/{npixels} px, padding black", file=__import__("sys").stderr)
        out.extend(b"\x00" * (npixels - len(out)))
    return bytes(out)


def rgb565(r: int, g: int, b: int) -> int:
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def write_pw0(path, layers, *, layer_height=0.05, exposure=8.0, bottom_exposure=60.0,
              bottom_layers=3, lift_height=6.0, lift_speed=3.0, retract_speed=3.0,
              wait_before_cure=1.0, volume_ml=0.0, weight_g=None, price=0.0, print_time_s=0, preview=None,
              pixel_size_um=115.5):
    """layers: list[bytes] each RES_X*RES_Y bytes. preview: (w,h,list[(r,g,b)]) or None."""
    n = len(layers)
    encoded = [encode_pw0(l) for l in layers]
    nonzero = [sum(1 for v in l if v) for l in layers]

    headersize = 48  # v1 FileMark
    header_len = 16 + 80
    if preview is None:
        preview = (224, 168, [(0, 0, 0)] * (224 * 168))
    pw, ph, prev_px = preview
    prev_data = b"".join(struct.pack("<H", rgb565(*p)) for p in prev_px)
    preview_len = 16 + 4 + 4 + 4 + len(prev_data)  # section16 + resx + mark + resy + data

    header_addr = headersize
    preview_addr = header_addr + header_len
    layerdef_addr = preview_addr + preview_len
    layerdef_len = 16 + 4 + 32 * n  # section + count + defs ; TableLength field = 4 + 32n below
    layerimage_addr = layerdef_addr + layerdef_len

    # layer data addresses
    addrs, pos = [], layerimage_addr
    for e in encoded:
        addrs.append(pos)
        pos += len(e)

    buf = bytearray()
    # FileMark (48)
    buf += _mark("ANYCUBIC")
    buf += struct.pack("<8I", 1, 4, header_addr, 0, preview_addr, 0, layerdef_addr, 0)
    # NOTE: v1 has fields: Version, NumTables, HeaderAddr, SoftwareAddr,
    # PreviewAddr, LayerImageColorAddr, LayerDefAddr, ExtraAddr, LayerImageAddr
    # -> that is 9 u32 after mark = 36 + 12 = 48. We packed 8; fix by inserting.
    # Rebuild cleanly:
    buf = bytearray()
    buf += _mark("ANYCUBIC")
    buf += struct.pack("<9I", 1, 4, header_addr, 0, preview_addr, 0, layerdef_addr, 0, layerimage_addr)
    assert len(buf) == 48

    # HEADER
    buf += _mark("HEADER") + struct.pack("<I", 80)
    buf += struct.pack("<f", pixel_size_um)
    buf += struct.pack("<f", layer_height)
    buf += struct.pack("<f", exposure)
    buf += struct.pack("<f", wait_before_cure)
    buf += struct.pack("<f", bottom_exposure)
    buf += struct.pack("<f", float(bottom_layers))
    buf += struct.pack("<f", lift_height)
    buf += struct.pack("<f", lift_speed)
    buf += struct.pack("<f", retract_speed)
    buf += struct.pack("<f", volume_ml)
    buf += struct.pack("<I", 1)              # AntiAliasing
    buf += struct.pack("<II", RES_X, RES_Y)  # ResolutionX/Y
    buf += struct.pack("<f", volume_ml if weight_g is None else weight_g)  # WeightG (density 1.0 if unset)
    buf += struct.pack("<f", price)            # Price
    buf += b"$\x00\x00\x00"                  # PriceCurrencySymbol[4]
    buf += struct.pack("<I", 0)              # PerLayerSettings bool as u32
    buf += struct.pack("<I", int(print_time_s))
    buf += struct.pack("<II", 0, 0)          # TransitionLayerCount/Type
    assert len(buf) == header_addr + header_len, len(buf)

    # PREVIEW
    buf += _mark("PREVIEW") + struct.pack("<I", preview_len)
    buf += struct.pack("<I", pw) + b"*\x00\x00\x00" + struct.pack("<I", ph) + prev_data
    assert len(buf) == layerdef_addr, len(buf)

    # LAYERDEF
    buf += _mark("LAYERDEF") + struct.pack("<I", 4 + 32 * n) + struct.pack("<I", n)
    for i in range(n):
        ex = bottom_exposure if i < bottom_layers else exposure
        buf += struct.pack("<IIffffII", addrs[i], len(encoded[i]), lift_height,
                           lift_speed, ex, layer_height, nonzero[i], 0)
    assert len(buf) == layerimage_addr, len(buf)

    for e in encoded:
        buf += e

    with open(path, "wb") as f:
        f.write(buf)
    return {"layers": n, "size": len(buf), "layerimage_addr": layerimage_addr}


def read_pw0(path):
    d = open(path, "rb").read()
    mark = d[:12].rstrip(b"\x00").decode()
    (ver, ntables, haddr, swa, paddr, lcaddr, ldaddr, exaddr, liaddr) = struct.unpack("<9I", d[12:48])
    hmark = d[haddr:haddr+12].rstrip(b"\x00").decode()
    hlen, = struct.unpack("<I", d[haddr+12:haddr+16])
    vals = struct.unpack("<9fII2f", d[haddr+16:haddr+16+52])
    ldmark = d[ldaddr:ldaddr+12].rstrip(b"\x00").decode()
    ldlen, count = struct.unpack("<II", d[ldaddr+12:ldaddr+20])
    layers = []
    for i in range(count):
        off = ldaddr + 20 + 32 * i
        da, dl, lh, ls, ex, layh, nz, pad = struct.unpack("<IIffffII", d[off:off+32])
        img = decode_pw0(d[da:da+dl], RES_X * RES_Y)
        layers.append({"addr": da, "len": dl, "exposure": ex, "layer_height": layh,
                       "nonzero": nz, "image": img})
    return {"mark": mark, "version": ver, "tables": ntables, "header": haddr,
            "preview": paddr, "layerdef": ldaddr, "layerimage": liaddr,
            "header_mark": hmark, "header_len": hlen, "header_vals": vals,
            "layerdef_mark": ldmark, "layerdef_len": ldlen, "layers": layers}
