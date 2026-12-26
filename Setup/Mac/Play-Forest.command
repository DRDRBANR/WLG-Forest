#!/bin/bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/../.."
export WLG_UE="${WLG_UE:-/Users/Shared/Epic Games/UE_5.9}"
py="$WLG_UE/Engine/Binaries/ThirdParty/Python3/3.13/Mac/bin/python3"
if [ ! -x "$py" ]; then py=python3; fi
unset WLG_ORIGINAL
map=$("$py" -I -B Setup/Playtest/preview.py --print-map)
"$py" -I -B Setup/RTX/ue_clas.py --forest "$WLG_UE"
exec "$WLG_UE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$PWD/Local/PreviewForest/WLGForest.uproject" "$map?game=/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode.BP_FirstPersonGameMode_C" -game -windowed -ResX=1440 -ResY=900
