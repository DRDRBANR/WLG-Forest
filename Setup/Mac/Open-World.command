#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../Unreal"
engine="${WLG_UE:-/Users/Shared/Epic Games/UE_5.9}/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
[ -x "$engine" ] || { echo "Install Unreal Engine 5.9 or set WLG_UE."; exit 1; }
map="Content/WLG_Prototype/Maps/L_WinterForest.umap"
if [ -s "$map" ]; then
  exec "$engine" "$PWD/WLGForest.uproject" /Game/WLG_Prototype/Maps/L_WinterForest -NoSplash
else
  mkdir -p Saved
  touch Saved/AssembleForest.once
  exec "$engine" "$PWD/WLGForest.uproject" -NoSplash
fi
