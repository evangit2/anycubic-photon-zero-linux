# Anycubic Photon Zero — slicer on Linux

**Slice for the Anycubic Photon Zero (480×854, 115.5 µm, `.pw0`) entirely on Linux** —
two ways:

- **Native slicer** (`slicer/`, stdlib Python): `STL → .pw0` headless, no GUI.
- **Anycubic Photon Workshop V2.1.21 under Wine** (full feature set: supports,
  hollow, AA, preview), fixed to open on the **Photon Zero** plate and behave
  like a normal window.

![Photon Zero plate in Workshop under Wine](screenshots/01-photon-zero-default.png)

| | Native slicer | Workshop (Wine) |
|---|---|---|
| Output | `*.pw0` v1, nibble-RLE | `*.pw0` v1, nibble-RLE (+AA greys) |
| Supports / hollow / AA | ✗ | ✓ |
| Headless / scriptable | ✓ | ✗ (GUI) |
| Layer agreement (same STL) | 99.90–99.92% nibble-identical to Workshop (see [Comparison](#comparison-workshop-vs-native-same-stl)) | — |
| Verified in Workshop viewer | ✓ (`Sliced File View:Bore_native.pw0`) | ✓ |

> **Status:** both paths verified end-to-end on Linux (Omarchy/Arch +
> Hyprland + Flatpak Wine 11.0). Test-printed: **not yet** (no printer/USB
> access during development) — print the small Bore coupon first, then
> calibrate exposure for your resin. Details in [Printing](#printing).

---

## Quick start

### Requirements

- Linux (tested: Omarchy/Arch, Hyprland/Wayland; X11 should also work)
- `python3` (stdlib only for the native slicer), `curl`, `flatpak`
- ~500 MB disk (Wine runtime + Workshop). Internet for first download.

### 1. Clone + set up Workshop (one command)

```bash
git clone https://github.com/evangit2/anycubic-photon-zero-linux.git
cd anycubic-photon-zero-linux
./setup.sh
```

`setup.sh` installs flatpak Wine (`org.winehq.Wine//wow64-25.08`, user scope),
downloads the **official** Photon Workshop V2.1.21 installer from Anycubic's
GitHub release, extracts it with 7-Zip (no GUI wizard), installs into a
dedicated Wine prefix, seeds the Photon Zero machine defaults, adds the
Hyprland floating-window rule, and installs the launcher + STL association.
Re-running is safe.

### 2. Slice

**Native (fastest):**

```bash
python3 slicer/native_slice.py model.stl out.pw0
python3 slicer/native_slice.py --help
# Options: --layer-h MM (0.01-0.2, default 0.05)  --exposure S (default 8)
#          --bottom-exposure S (default 60)  --bottom-layers N (default 3)
```

**Workshop GUI:**

```bash
./launch-workshop.sh                  # editor (Photon Zero plate)
./launch-workshop.sh model.stl        # editor with model loaded
./launch-workshop.sh file.pw0         # Sliced File View (inspect layers)
# …or launch "Anycubic Photon Workshop (Photon Zero)" from your app menu.
```

In Workshop: set Slice Settings (Basic defaults: 0.050 mm, 8 s normal,
1 s off, 60 s × 3 bottom, lift 6 mm @ 3 mm/s), then **Alt+S** → save dialog
(`*.pw0`) → **Save** → **OK**. Files land in the Wine prefix `C:\test\`
(the launcher copies inputs there; Workshop only sees `C:`).

### Opening / saving files in the GUI (menus & dialogs)

The menus work with a real mouse/trackpad, but two things trip people up —
both verified by automated reproduction:

1. **Click the `File` *word* in the menu bar** (top-left, just under the
   title). Clicking the folder icon in the toolbar row below it does
   nothing useful, and a fast stray click just toggles the menu shut.
   Hovering `File` without clicking also does nothing — you must click.
2. **In the dropdown, click the `Open…` row** (first row, `Ctrl+O`).
   `Open Scene File` / `Save Scene File` / `Save As…` are greyed out for a
   plain STL model — that's normal. If a click seems to "miss", use the
   keyboard instead, with the Workshop window focused (click its title bar
   first): **`Ctrl+O` opens the Open dialog.** Likewise **`Alt+S` slices**
   (save dialog), **`Ctrl+I`** = Import, **`Ctrl+E`** = Export.
   In the Open/Save dialog: double-click a file (or select + **Open**),
   or type the filename (e.g. `C:\test\model.stl`) and press **Return**.
   `Esc` cancels. Files live under `C:\test\` unless you browse via `Z:`.

> Tip: you rarely need the dialogs at all — launch with the file
> (`./launch-workshop.sh model.stl`) to open it directly, and use the
> native slicer (`slicer/native_slice.py`) for headless STL→`.pw0`.

### 3. Print

Copy the `.pw0` to the **root** of a USB stick (no folders, no special
characters), insert in the Photon Zero, select and print. Start with the
Bore pulley / IR coupon (`test/`), calibrate exposure per resin, then run
long parts.

---

## The native slicer in detail

```
slicer/pw0.py            .pw0 encode/decode (nibble-RLE4), UVtools-verified layout
slicer/native_slice.py   STL (binary/ASCII) → scanline layers → .pw0
```

- Geometry: STL X → 480 cols (55.44 mm), Y → 854 rows (98.637 mm), Z → layers.
  Model centred on plate; floating bases re-based to Z=0; leading/trailing
  empty layers dropped. Oversize models error out (build volume
  55.44 × 98.637 × 150 mm — rotate in CAD/Workshop first).
- Rasterisation: triangle–plane intersection segments, even-odd fill per row.
- Header values match Workshop formulas: tetrahedral volume → Volume/Weight,
  price = vol × $100/250 ml, print time = Σ(exp + 1 s off + 1 s wait +
  2·liftH/liftS). 224×168 RGB565 preview rendered from a mid layer.
- No supports/raft/AA/hollow (binary ink only). Overhang/hollow parts:
  use Workshop, or add supports in CAD.

Verified outputs (`test/`):

| File | Layers | Size | md5 |
|---|---|---|---|
| `Bore_5.1_native.pw0` | 116 | 170,064 B | `232ecdd5ab3c4acc52a0cf4ce052873d` |
| `IR_fit_native.pw0` | 560 | 547,370 B | `f91f249f021d23f900df0eb74376ce90` |
| `Bore_workshop.pw0` (Workshop's own) | 116 | 194,823 B | `198a7d87284e5746ddcf6a6c98444aaf` |

---

## Comparison (Workshop vs native, same STL)

Same Bore STL, same Basic settings. Full byte-level audit:

| Field | Workshop | Native |
|---|---|---|
| Size | 194,823 B | 170,064 B |
| FILEMARK ver/tables · header@ · preview@ · layerdef@ · layerimage@ | 1/4 · 48 · 144 · 75,436 · 79,168 | **identical** |
| HEADER pixel/layer/exp/wait/bottom/lift/retract/AA/res/currency | 115.5 / 0.05 / 8 / 1 / 60×3 / 6 @ 3 / 1 / 480×854 / `$` | **identical** |
| Volume / Weight / Price | 0.63637 ml/g · $0.25455 | 0.62680 ml/g · $0.25072 (Δ1.5%) |
| PrintTime | 1780 s | **1780 s** |
| Preview len / res / mark | 75,276 / 224×168 / `*` | 75,292 / 224×168 / `*` (data 75,264 B both) |
| Layers | 116 | 116 |
| Per-layer lift (L3+) | ~2.54 mm @ ~9.8 mm/s, ramping compensation (header 6 mm is *not* what prints) | 6.0 mm @ 3.0 mm/s |
| NonZeroPixelCount | 0 (unused) | real counts |
| Layer pixels | — | **99.90–99.92%** nibble-identical (Δ = AA grey edge pixels + 1-px raster) |

![Native .pw0 opened in Workshop's Sliced File View](screenshots/02-native-in-workshop-viewer.png)
![Workshop-sliced .pw0 in Sliced File View](screenshots/03-workshop-sliced-view.png)

---

## Workshop under Wine — how it works (and the gotchas)

- Runtime: Flatpak Wine via `wine-run.sh` (dedicated prefix
  `~/.var/app/org.winehq.Wine/data/wineprefixes/photonzero`, `WINEDLLOVERRIDES=mscoree,mshtml=`).
  `flatpak override --filesystem=home --filesystem=/run/media` is required or
  Workshop can't see your files / USB stick. USB appears as **`(E:)`** in the
  save dialog (mountpoint `/run/media/<user>/<LABEL>`); saving via the tree
  works once `/run/media` is granted — without it Workshop crashes on save
  to `E:`. (Trade-off: Workshop's native Qt/Wine dialogs can't be replaced
  with the Linux file manager; if they annoy you, slice headless with
  `slicer/native_slice.py` and copy the `.pw0` to the stick in Folio.)
- **Machine-type fix:** Workshop persisted Photon S because `machineDir` in
  `anycubic.wks` used backslashes (ignored) and Photon S enumerated first.
  Fix: forward-slash `C:/…/machine_type/Photon Zero` + complete per-machine
  files (`machine.mach`, `autoconfig.para`, `supports.para`, `Basic.res`).
  `setup.sh` does this; verify the plate reads 480×854 / 115.500 µm.
  (Manual fallback: **Configure → Machine Type → Photon Zero** in the GUI —
  note synthesised `send_shortcut` keys don't stick in this Qt/XWayland app;
  use the mouse, or `tools-uinject.py` for automation.)
- **Window:** frameless Qt5/CSD with its own menu bar. `setup.sh` adds a
  Hyprland rule (`float`, 1440×900 at 400,250 on DP-2 — edit to taste).
  Move = SUPER+left-drag (verified). SUPER+right-drag resize is a no-op in
  this build (use SUPER+F maximise toggle or edit the rule's `size`).
- **Slice shortcut is `Alt+S`**, not the cyan stacked-layers button (that's
  the slice-settings tab). `Ctrl+Shift+A` does nothing.
- Installer note: the bare NSIS wizard under Wine is flaky (language dialog);
  extracting with 7-Zip and running the payload directly is reliable and is
  what `setup.sh` does. The `.exe` is Anycubic proprietary software —
  downloaded from their official release, never redistributed here (see
  `LICENSE`).

## Repo layout

```
setup.sh                  one-shot Workshop setup (Wine + Zero defaults + launcher)
launch-workshop.sh        GUI launcher (copies inputs to C:\test\)
wine-run.sh               flatpak-Wine prefix wrapper
photon-workshop.desktop   app-menu entry (installed by setup.sh)
slicer/                   native STL→.pw0 slicer (pw0.py + native_slice.py)
test/                     verified .pw0 fixtures (native + Workshop)
screenshots/              Photon Zero plate / Sliced File View captures
tools-uinject.py          /dev/uinput GUI automation (menus, Alt+S slice, drags)
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| Opens on Photon S plate | Re-run `./setup.sh` (checks `anycubic.wks`); or Configure → Machine Type → Photon Zero |
| Model won't open / empty disk list | File outside prefix: use `./launch-workshop.sh file.stl` (copies to `C:\test\`) |
| Window tiny / unmovable | Hyprland rule not loaded: `hyprctl reload`, check `~/.config/hypr/hyprland.lua`; move with SUPER+left-drag |
| Slice button/did nothing | Use **Alt+S**, then Save → OK; cyan button only switches tabs |
| File → Open seems dead | Click the `File` **word** (not the folder icon), then the `Open…` row; or focus Workshop and press **Ctrl+O**. Greyed Scene entries are normal for STLs |
| Native slicer rejects STL | Oversize (>55.44×98.637×150): rotate/split in CAD or Workshop; check `--layer-h` in [0.01, 0.2] |
| Printer ignores USB file | Root of stick only, no folders/special chars; ≤32 GB stick recommended |
| Workshop crashes saving to USB (E:) | Grant `/run/media`: `flatpak override --user --filesystem=/run/media org.winehq.Wine`, keep only `e: -> /run/media/<user>/<LABEL>` in `dosdevices/` (delete `d::`/`f::` device links), then relaunch. Or save to `C:\test\` and copy to the stick in Folio |

## Printing

1. Slice (native or Workshop) → `.pw0`.
2. USB stick root → Photon Zero → select file → print.
3. First print: Bore pulley or IR coupon. Calibrate exposure per resin
   before long Shell/Tray parts. If the printer ever rejects a native
   file, `test/Bore_workshop.pw0` is the known-good A/B reference.

## Credits & licence

- Author setup + native slicer: MIT (see `LICENSE`).
- Format cross-checked against open-source **UVtools**
  (`AnycubicFile.cs`, AGPL) documentation/behaviour; no UVtools code vendored.
- Photon Workshop © Anycubic (proprietary; fetched at setup from
  `github.com/ANYCUBIC-3D/PhotonWorkshop` v2.1.21).
- 7-Zip © Igor Pavlov (LGPL/BSD; fetched at setup).
