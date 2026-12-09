#!/usr/bin/env bash
# Regenerate every derived output (fab files, BOM, schematic PDF, renders)
# from the KiCad source, and run ERC + DRC.
#
# Usage:  ./scripts/export.sh            # everything
#         ./scripts/export.sh --no-render  # skip the slow 3D renders
#
# Requires KiCad 10+ (kicad-cli). On macOS the app bundle copy is found
# automatically; elsewhere kicad-cli must be on PATH or set via KICAD_CLI.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="solar-mppt-charge-controller"
SRC="$ROOT/hardware/kicad/$NAME"
SCH="$SRC/$NAME.kicad_sch"
PCB="$SRC/$NAME.kicad_pcb"
FAB="$ROOT/hardware/fabrication"
DOCS="$ROOT/docs"
IMG="$ROOT/images"

RENDER=1
[[ "${1:-}" == "--no-render" ]] && RENDER=0

if [[ -n "${KICAD_CLI:-}" ]]; then
  K="$KICAD_CLI"
elif command -v kicad-cli >/dev/null 2>&1; then
  K="kicad-cli"
elif [[ -x /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli ]]; then
  K="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
else
  echo "error: kicad-cli not found (install KiCad 10+ or set KICAD_CLI)" >&2
  exit 1
fi

step() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
run()  { "$K" "$@" 2>&1 | grep -vE '^(Fontconfig|Rendering|Loading|Reload)' || true; }

mkdir -p "$FAB/gerbers" "$DOCS" "$IMG"

step "Electrical rules check (ERC)"
run sch erc --severity-error -o "$FAB/erc.rpt" "$SCH"

step "Design rules check (DRC)"
run pcb drc --schematic-parity -o "$FAB/drc.rpt" "$PCB"

step "Gerbers + drill files"
rm -f "$FAB/gerbers/"*
run pcb export gerbers --board-plot-params -o "$FAB/gerbers/" "$PCB"
run pcb export drill --format excellon --excellon-separate-th \
  --generate-map --map-format pdf -o "$FAB/gerbers/" "$PCB"
(cd "$FAB/gerbers" && rm -f "../$NAME-gerbers.zip" && zip -q "../$NAME-gerbers.zip" ./*)

step "Bill of materials + pick-and-place"
run sch export bom \
  --fields 'Reference,Value,Footprint,${QUANTITY},MPN,LCSC,Datasheet' \
  --labels 'Reference,Value,Footprint,Qty,MPN,LCSC,Datasheet' \
  --group-by 'Value,Footprint,MPN' --exclude-dnp \
  -o "$FAB/bom.csv" "$SCH"
run pcb export pos --format csv --units mm --side both --exclude-dnp \
  -o "$FAB/positions.csv" "$PCB"

step "JLCPCB assembly BOM + CPL"
run sch export bom \
  --fields 'Value,Reference,Footprint,LCSC' \
  --labels 'Comment,Designator,Footprint,LCSC Part #' \
  --group-by 'Value,Footprint,LCSC' --exclude-dnp \
  -o "$FAB/jlcpcb-bom.csv" "$SCH"
python3 - "$FAB/positions.csv" "$FAB/jlcpcb-cpl.csv" <<'PY'
import csv, sys
src, dst = sys.argv[1], sys.argv[2]
with open(src) as f, open(dst, "w", newline="") as g:
    w = csv.writer(g)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in csv.DictReader(f):
        if r["Ref"].startswith("H"):
            continue
        w.writerow([r["Ref"], r["PosX"] + "mm", r["PosY"] + "mm",
                    "Top" if r["Side"] == "top" else "Bottom", r["Rot"]])
PY

step "Schematic PDF + SVG"
run sch export pdf -o "$DOCS/schematic.pdf" "$SCH"
run sch export svg -o "$IMG/" "$SCH"
mv -f "$IMG/$NAME.svg" "$IMG/schematic.svg"

if [[ $RENDER == 1 ]]; then
  step "3D renders"
  run pcb render --side top    --quality high --background opaque --width 1600 --height 1100 --zoom 0.95 -o "$IMG/pcb-3d-top.png" "$PCB"
  run pcb render --side bottom --quality high --background opaque --width 1600 --height 1100 --zoom 0.95 -o "$IMG/pcb-3d-bottom.png" "$PCB"
  run pcb render --side top --rotate '-35,0,25' --perspective --quality high --background opaque \
    --width 1600 --height 1100 -o "$IMG/pcb-3d-angle.png" "$PCB"
fi

step "Board 3D model for the enclosure render"
run pcb export glb --subst-models --include-tracks --include-pads --include-zones \
  --include-silkscreen --include-soldermask -o "$ROOT/enclosure/render/board.glb" "$PCB"

step "Done"
echo "Outputs: hardware/fabrication/, docs/schematic.pdf, images/"
