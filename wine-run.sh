#!/bin/bash
# Usage: wine-run.sh <cmd...>  -- runs cmd inside flatpak Wine sandbox, dedicated prefix
exec flatpak run --command=bash org.winehq.Wine//wow64-25.08 -c 'export WINEPREFIX=/var/data/wineprefixes/photonzero; export WINEDLLOVERRIDES="${WINEDLLOVERRIDES:-mscoree,mshtml=}"; export WINEDEBUG="${WINEDEBUG:--all}"; exec "$@"' -- "$@"
