#!/bin/bash
# Advance an existing, clean Mac checkout to this local, related revision.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
source_dir="$(cd "$(dirname "$0")/../.." && pwd -P)"
target_dir="$HOME/Desktop/Project/WLG_Forest"
remote=https://github.com/DRDRBANR/WLG-Forest.git
fail_update() { echo "WLG: $*" >&2; exit 1; }
[ -d "$target_dir/.git" ] && [ -d "$source_dir/.git" ] || fail_update "Expected the original project and the local update."
cd "$target_dir"
[ "$(git branch --show-current)" = main ] || fail_update "Switch the desktop checkout to main first."
[ "$(git remote get-url origin)" = "$remote" ] && [ "$(git remote get-url --push origin)" = "$remote" ] || fail_update 'Unexpected remote.'
[ "$(git -C "$source_dir" remote get-url origin)" = "$remote" ] || fail_update 'Unexpected update source.'
[ -z "$(git status --porcelain --untracked-files=all)" ] || fail_update "Save and commit the desktop edits before applying the update."
[ -z "$(git -C "$source_dir" status --porcelain --untracked-files=all)" ] || fail_update "Local update is incomplete."
revision="$(git -C "$source_dir" rev-parse --verify refs/heads/main)"
[ -f "$source_dir/Unreal/Content/WLG_Dusk/Maps/L_BlueHour.umap" ] || fail_update 'Missing dusk map.'
git -C "$source_dir" lfs fsck
if [ "$(git rev-parse HEAD)" != "$revision" ]; then
  [ "$(git rev-parse HEAD)" = '9940acebfb3d81585b9d7108edab1ae2f8d482d2' ] || fail_update 'Different starting version. No changes made.'
  git -C "$source_dir" merge-base --is-ancestor 9940acebfb3d81585b9d7108edab1ae2f8d482d2 "$revision"
  git fetch --no-tags --no-recurse-submodules --no-write-fetch-head "$source_dir" "$revision"
  git merge-base --is-ancestor HEAD "$revision" || fail_update 'Divergent history. No merge performed.'
  git -c "remote.localdusk.url=file://$source_dir" lfs fetch localdusk "$revision"
  git lfs fsck "$revision"
  git merge --ff-only "$revision"
fi
git lfs fsck
echo "WLG: Desktop copy ready ($revision)"
exec /bin/bash Setup/Mac/Connect.command
