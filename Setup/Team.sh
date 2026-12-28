#!/usr/bin/env bash
# Read the published handoff even when a build or uncommitted edit prevents pulling.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export GIT_OPTIONAL_LOCKS=0 GIT_TERMINAL_PROMPT=0 GIT_PAGER=cat
unset GH_DEBUG GIT_TRACE GIT_CURL_VERBOSE GIT_TRACE_CURL
cd "$(dirname "$0")/.."
fail() { printf 'WLG: %s\n' "$*" >&2; exit 1; }
[ -z "${GIT_DIR:-}${GIT_WORK_TREE:-}${GIT_INDEX_FILE:-}${GIT_COMMON_DIR:-}" ] || fail 'Open a clean terminal.'
[ -z "$(git rev-parse --show-prefix)" ] && [ -f .githooks/require-private ] || fail 'Run inside WLG-Forest.'
case "${1:-}" in
  --offline) echo 'OFFLINE — локальная копия origin/main. Свежесть не подтверждена.' ;;
  '')
    export GH_HOST=github.com GIT_ALLOW_PROTOCOL=https
    sh .githooks/require-private || fail 'Не удалось проверить закрытый репозиторий. Для локальной сводки есть --offline.'
    git fetch --no-tags --no-prune --no-recurse-submodules --no-write-fetch-head \
      origin refs/heads/main:refs/remotes/origin/main || fail 'Ошибка получения main. Для локальной сводки есть --offline.'
    ;;
  *) fail 'Usage: bash Setup/Team.sh [--offline]' ;;
esac
tip=$(git rev-parse --verify 'refs/remotes/origin/main^{commit}') || fail 'Нет origin/main.'
head=$(git rev-parse --verify HEAD)
branch=$(git branch --show-current)
printf '\nWLG   %s %.10s   |   origin/main %.10s\n' "${branch:-DETACHED}" "$head" "$tip"
read -r ahead behind < <(git rev-list --left-right --count "$head...$tip")
printf 'Только локально %d   |   Только на GitHub %d\n' "$ahead" "$behind"
if [ "$ahead" -gt 0 ] && [ "$behind" -gt 0 ]; then
  echo 'Ветки разошлись. Сначала сравни обе стороны.'
fi
if [ "$branch" != main ]; then echo 'Рабочая ветка отличается от main.'; fi
git -c core.quotePath=false status --short --untracked-files=normal
printf '\nПоследние коммиты в main\n'
git log -8 --format='%h  %s' "$tip"
if [ "$behind" -gt 0 ]; then
  printf '\nВходящие файлы от общей базы\n'
  git -c core.quotePath=false diff --no-ext-diff --stat=100,72,18 "$head...$tip"
fi
for role in Mac Win; do
  card="Team/$role.md"
  printf '\n%s   ' "$card"
  if git cat-file -e "$tip:$card" 2>/dev/null; then
    git log -1 --format='%h  %s' "$tip" -- "$card"
    git cat-file blob "$tip:$card"
  else
    printf 'В этой версии записи ещё нет.\n'
  fi
done
printf '\nСводка завершена. Рабочие файлы не обновлялись.\n'
