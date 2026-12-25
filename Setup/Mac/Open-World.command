#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../Unreal"
engine="${WLG_UE:-/Users/Shared/Epic Games/UE_5.9}/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
[ -x "$engine" ] || { echo "Install Unreal Engine 5.9 or set WLG_UE."; exit 1; }
map="Content/WLG_Dusk/Maps/L_BlueHour.umap"
if [ ! -s "$map" ]; then
  echo "Missing L_BlueHour. Run Setup/Mac/Connect.command and verify Git LFS."
  exit 1
fi
exec "$engine" "$PWD/WLGForest.uproject" /Game/WLG_Dusk/Maps/L_BlueHour -NoSplash
