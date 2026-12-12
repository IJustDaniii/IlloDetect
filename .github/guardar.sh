#!/usr/bin/env bash
# Uso: guardar.sh <fichero> <mensaje>. Commit y push solo si el fichero cambia.
set -euo pipefail
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- "$1" 2>/dev/null || exit 0
git diff --cached --quiet && exit 0
git commit -m "$2"
for i in 1 2 3 4 5; do
  git pull --rebase && git push && exit 0
  sleep $((i * 5))
done
exit 1
