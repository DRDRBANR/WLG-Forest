#!/usr/bin/env bash
# Called from the project directory on macOS, or from the installer on Windows.
set -euo pipefail
umask 077
unset GH_DEBUG GIT_TRACE GIT_CURL_VERBOSE GIT_TRACE_CURL
export GH_HOST=github.com GIT_ALLOW_PROTOCOL=https GIT_LFS_SKIP_SMUDGE=0
repo=DRDRBANR/WLG-Forest
url="https://github.com/$repo.git"
fail(){ echo "WLG: $*" >&2; exit 1; }
[ -z "${GIT_DIR:-}${GIT_WORK_TREE:-}${GIT_INDEX_FILE:-}${GIT_COMMON_DIR:-}" ] || fail "Open a clean terminal first."
git lfs version
fresh=no
staging=
mode=${1:-}
case "$mode" in
  mac)
    [ -d .git ] && [ -f Unreal/WLGForest.uproject ] || fail "Missing Mac checkout."
    guard="$PWD/.githooks/require-private"
    login_cfg="$PWD/.git/gh-auth.gitconfig";;
  windows)
    base="$(cd "$(dirname "$0")" && pwd)"
    guard="$base/../.githooks/require-private"
    target="$(cygpath -u "$USERPROFILE")/GamesDev/WLG-Forest"
    login_cfg="$(cygpath -u "$LOCALAPPDATA")/WLG-Forest/login.gitconfig"
    mkdir -p "$(dirname "$login_cfg")"
    login_cfg="$(cygpath -m "$login_cfg")";;
  *) fail "Use Setup/Mac/Connect.command or Setup/Windows/Connect.cmd.";;
esac
[ -f "$guard" ] || fail "Missing verification script. Extract the entire ZIP first."
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  echo 'Sign in as DRDRBANR. Review the GitHub request in your browser.'
  GIT_CONFIG_GLOBAL="$login_cfg" gh auth login --hostname github.com --web --git-protocol https
fi
[ "$(gh api --hostname github.com user --jq '.id')" = 63965977 ] || fail "Sign in as DRDRBANR."
if [ "$mode" = mac ]; then
  if ! gh repo view "github.com/$repo" --json id --jq '.id' >/dev/null; then
    gh repo create "$repo" --private
  fi
else
  sh "$guard" --check-github
  if [ ! -e "$target" ] && [ ! -L "$target" ]; then
    mkdir -p "$(dirname "$target")"
    [ "$(git ls-remote --get-url "$url")" = "$url" ] || fail "Unexpected URL rewrite."
    staging=$(mktemp -d "$(dirname "$target")/.WLG-setup-XXXXXX")
    git clone --single-branch --branch main --no-tags --no-checkout \
      -c http.followRedirects=false -c core.autocrlf=false \
      -c credential.https://github.com.helper= \
      -c 'credential.https://github.com.helper=!gh auth git-credential' \
      -- "$url" "$staging"
    fresh=yes
  fi
  checkout_dir=${staging:-$target}
  [ -d "$checkout_dir/.git" ] && [ ! -L "$checkout_dir" ] && [ ! -L "$checkout_dir/.git" ] || fail "Check the existing destination folder."
  cd "$checkout_dir"
fi
[ "$(git rev-parse --show-prefix)" = '' ] && [ -d .git ] || fail "Missing checkout."
[ "$(git branch --show-current)" = main ] || fail "Switch to main first."
sh "$guard"
git config --local pull.ff only
git config --local push.default simple
git config --local core.autocrlf false
git config --local http.followRedirects false
git config --local user.name DRDRBANR
git config --local user.email 63965977+DRDRBANR@users.noreply.github.com
git config --local --replace-all credential.https://github.com.helper ''
git config --local --add credential.https://github.com.helper '!gh auth git-credential'
git config --local filter.lfs.required true
git config --local filter.lfs.process 'git-lfs filter-process'
git config --local filter.lfs.smudge 'git-lfs smudge -- %f'
git config --local filter.lfs.clean 'git-lfs clean -- %f'
git config --local core.hooksPath .githooks
if [ "${fresh:-}" = yes ]; then
  git cat-file -e HEAD:.githooks/pre-push
  if git cat-file -e HEAD:.lfsconfig 2>/dev/null; then fail "Unexpected LFS config."; fi
  git checkout main
fi
[ -x .githooks/pre-push ] && [ -f .githooks/require-private ] || fail "Missing project hooks."
pending=$(git status --porcelain --untracked-files=all)
if [ -n "$pending" ]; then
  echo "$pending"
  fail "Save and commit the pending changes first. No upload made."
fi
refs=$(git ls-remote --refs origin)
if [ -z "$refs" ]; then
  [ "$mode" = mac ] || fail "Run the connection on Mac first."
  git push --set-upstream origin main
else
  git fetch --no-tags --no-recurse-submodules origin refs/heads/main:refs/remotes/origin/main
  if git merge-base --is-ancestor HEAD origin/main; then
    git merge --ff-only origin/main
  elif git merge-base --is-ancestor origin/main HEAD; then
    git push --set-upstream origin main
  else
    fail "Histories differ. No force push. Keep both versions for review."
  fi
  git branch --set-upstream-to=origin/main main
fi
sh .githooks/require-private
git lfs pull origin
git lfs fsck
remote=$(git ls-remote --exit-code origin refs/heads/main | cut -f1)
[ "$(git rev-parse HEAD)" = "$remote" ] || fail "Heads differ. Check the history."
if [ "$fresh" = yes ]; then
  cd "$(dirname "$target")"
  [ ! -e "$target" ] && [ ! -L "$target" ] || fail "Target appeared during setup. Keeping both copies."
  mv -T -n -- "$staging" "$target"
  [ ! -e "$staging" ] || fail "Could not move the checkout. Close the other window and retry."
  cd "$target"
fi
echo "WLG: connected to the private repository $repo. main = $remote"
echo "Project: $PWD/Unreal/WLGForest.uproject"
