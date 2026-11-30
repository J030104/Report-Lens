#!/bin/sh
# Keep the entire extracted folder together. Close the terminal to stop viewing.
reportlens_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ "$#" -gt 0 ]; then
  exec "$reportlens_dir/reportlens" gui "$1" --output "$HOME/Library/Application Support/ReportLens/viewer"
fi
exec "$reportlens_dir/reportlens"
