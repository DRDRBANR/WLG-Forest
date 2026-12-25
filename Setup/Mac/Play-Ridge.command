#!/bin/bash
set -euo pipefail
unset WLG_ORIGINAL
export WLG_MAP=Ridge
exec "$(dirname "$0")/Play.command"
