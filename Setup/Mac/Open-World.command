#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../Unreal"
export WLG_UE="${WLG_UE:-/Users/Shared/Epic Games/UE_5.9}"
engine="$WLG_UE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
[ -x "$engine" ] || { echo "Install Unreal Engine 5.9 or set WLG_UE."; exit 1; }
py="$WLG_UE/Engine/Binaries/ThirdParty/Python3/3.13/Mac/bin/python3"
if [ ! -x "$py" ]; then py=python3; fi
map=$("$py" -I -B ../Setup/Playtest/preview.py --print-map)
exec "$engine" "$PWD/WLGForest.uproject" "$map" -NoSplash
