#!/bin/bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/../.."
[ -d .git ] && [ -f Setup/Sync.sh ] || { echo "Open this file in the WLG Git checkout."; exit 1; }
command -v gh >/dev/null || brew install gh
command -v git-lfs >/dev/null || brew install git-lfs
exec /bin/bash Setup/Sync.sh mac
