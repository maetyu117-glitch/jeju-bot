#!/bin/bash
# 고친 코드를 올리고 봇을 새 코드로 다시 켬 (1~2분 멈춤). --later 면 다음 이어 달리기 때 적용.
set -e
cd "$(dirname "$0")/.."
R=$(git remote get-url origin | sed -E 's#.*github.com[:/]##; s#\.git$##')
export GH_TOKEN=$(gh auth token -u "${R%%/*}")
git push -q origin main
NOW=$(gh run list -R "$R" -w bot.yml -s in_progress --json databaseId --jq '.[].databaseId')
gh workflow run bot.yml -R "$R" >/dev/null   # 기다리던 예전 코드 실행을 새 코드로 바꿈
[ "$1" = --later ] && { echo "다음 이어 달리기 때 적용"; exit 0; }
sleep 5
for i in $NOW; do gh run cancel "$i" -R "$R"; done
