#!/bin/bash
# Anycubic Photon Workshop (Photon Zero) launcher for Linux / Omarchy-Hyprland.
# Usage:
#   launch-workshop.sh                open empty editor (Photon Zero plate)
#   launch-workshop.sh model.stl      open editor with STL loaded
#   launch-workshop.sh file.pw0       open Sliced File View
# Files are copied into the Wine prefix C:\test\ first (Workshop only sees C:).
set -euo pipefail
BASE="${PHOTON_ZERO_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
PFX="$HOME/.var/app/org.winehq.Wine/data/wineprefixes/photonzero"
TEST="$PFX/drive_c/test"
mkdir -p "$TEST"
args=()
for f in "$@"; do
  case "$f" in
    -*) args+=("$f") ;;
    *)
      b="$(basename "$f")"
      cp -f "$f" "$TEST/$b"
      args+=("C:\\test\\$b")
      ;;
  esac
done
exec "$BASE/wine-run.sh" wine 'C:\Program Files\AnycubicPhotonWorkshop\Photon_Workshop_V2.1.21.exe' "${args[@]+"${args[@]}"}"
