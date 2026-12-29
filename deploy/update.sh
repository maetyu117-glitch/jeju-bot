#!/bin/bash
# 고친 코드를 올리고 새 실행을 부름. 새 실행이 준비되면 돌던 봇이 게임이 쉬는 틈에 자리를 넘김 (몇 초 멈춤).
set -e
cd "$(dirname "$0")/.."
R=$(git remote get-url origin | sed -E 's#.*github.com[:/]##; s#\.git$##')
export GH_TOKEN=$(gh auth token -u "${R%%/*}")
git push -q origin main
sleep 3
gh workflow run bot.yml -R "$R"
