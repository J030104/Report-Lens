#!/bin/sh
reportlens_dir=$(CDPATH= cd -- "${0%/*}" && pwd)
for reportlens_python in python3 python; do
  if command -v "$reportlens_python" >/dev/null 2>&1 && "$reportlens_python" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2>/dev/null; then
    "$reportlens_python" "$reportlens_dir/packaging/source_bootstrap.py" "$@"
    reportlens_status=$?
    if [ "$reportlens_status" -ne 0 ]; then
      printf '\nPress Return to close this window.'
      read -r reportlens_reply
    fi
    exit "$reportlens_status"
  fi
done
printf 'ReportLens needs Python 3.11 or newer. Install it from https://www.python.org/downloads/ and open this launcher again.\nPress Return to close this window.'
read -r reportlens_reply
exit 1
