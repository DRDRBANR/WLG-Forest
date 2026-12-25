#!/bin/bash
# Rebuild the selected source layout, keeping the Unreal level untouched.
set -euo pipefail
cd "$(dirname "$0")/../.."
level=${1:-BlueHour}
if [[ $# -gt 1 || ! "$level" =~ ^[A-Za-z][A-Za-z0-9_]{0,23}$ ]]; then
    echo "Usage: Generate.command [map name without .json], for example Ridge" >&2
    exit 2
fi
recipe="Data/Maps/$level.json"
if [[ ! -f "$recipe" ]]; then
    echo "Map recipe not found: $recipe" >&2
    exit 2
fi
shopt -s nullglob
for py in /Applications/Blender*.app/Contents/Resources/*/python/bin/python3* \
          "$HOME"/Applications/Blender*.app/Contents/Resources/*/python/bin/python3* \
          python3; do
    if "$py" -B -c 'import numpy, sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
        echo "Generating $level with $py"
        exec "$py" -B -X utf8 Tools/boreal.py "$recipe"
    fi
done
echo "No local Python with NumPy found. Install Blender or supply Python 3.10+ with NumPy on PATH." >&2
exit 1
