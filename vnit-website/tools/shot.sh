#!/bin/bash
# Screenshot a page with headless Edge: tools/shot.sh <url or page in dist> <png under checks/> <width> <height> [shot.py options]
# A page name (no http) is opened from dist/ as a file; tools/shot.py does the work.
cd "$(dirname "$0")/.." || exit 1
URL="$1"
case "$URL" in
  http*) ;;
  *) URL="file:///$(cygpath -m "$PWD/dist/$URL")" ;;
esac
OUT="checks/$2"
shift 2
~/anaconda3/python.exe tools/shot.py "$URL" "$OUT" "$@"
