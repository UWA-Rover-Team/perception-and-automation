#!/usr/bin/env bash
# Creates symlinks for `rover_utils_interfaces` into the two local workspaces' src/ directories
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SOURCE_DIR="$ROOT_DIR/source/rover_utils_interfaces"

WSS=(
  "$ROOT_DIR/source/base_station_ws/src/rover_utils_interfaces"
  "$ROOT_DIR/source/rover_ws/src/rover_utils_interfaces"
)

for LINK in "${WSS[@]}"; do
  DEST_DIR="$(dirname "$LINK")"
  mkdir -p "$DEST_DIR"
  if [ -L "$LINK" ] || [ -e "$LINK" ]; then
    echo "Skipping existing: $LINK"
  else
    ln -s "$SOURCE_DIR" "$LINK"
    echo "Linked $SOURCE_DIR -> $LINK"
  fi
done

echo "Done. Run 'colcon build' in each workspace after linking."
