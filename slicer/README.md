# Native Photon Zero slicer (stdlib Python)

Specs: 480×854 px (portrait display, 55.44 × 98.637 mm, 115.5 µm XY),
build volume 55.44 × 98.637 × 150 mm. Format: `.pw0` (Anycubic v1 binary).

```bash
python3 slicer/native_slice.py model.stl out.pw0
python3 slicer/native_slice.py --help
# Options: --layer-h MM (0.01-0.2, default 0.05)  --exposure S (default 8)
#          --bottom-exposure S (default 60)  --bottom-layers N (default 3)
```

- `pw0.py` — .pw0 encode/decode (nibble-RLE4), verified field-by-field
  against Photon Workshop output (see repo README comparison table).
- `native_slice.py` — STL (binary/ASCII) → scanline layers → .pw0.
  Model centred on plate, base re-based to Z=0. No supports/AA/hollow —
  use Photon Workshop under Wine for supported/hollow prints.
- Volume/weight/price/print-time use Workshop's own formulas so the
  printer display matches (tetrahedral volume; price = vol × $100/250 ml;
  print time = Σ exp+off+wait+2·liftH/liftS).
