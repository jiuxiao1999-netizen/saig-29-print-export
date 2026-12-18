#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
url=http://127.0.0.1:8729
node_bin=$(command -v node || printf '%s' "$HOME/.local/opt/hackathon-tools/bin/node")
pid=
healthy() {
  curl --noproxy '*' --max-time 2 --silent --fail "$url/api/health" | grep -q 'saig29'
}
stop_local() {
  if [ -n "$pid" ]; then
    kill "$pid" 2>/dev/null || :
    wait "$pid" 2>/dev/null || :
  fi
}
trap stop_local EXIT
trap 'exit 130' INT TERM
start_service() {
  if healthy; then return 0; fi
  ./scripts/run.sh &
  pid=$!
  attempts=0
  until healthy; do
    kill -0 "$pid" 2>/dev/null || return 1
    attempts=$((attempts+1))
    [ "$attempts" -lt 60 ] || return 1
    sleep 1
  done
}
printf '%s\n' '仅用于可清空的样例环境。冒烟会清空全部旧作业及上传文件。'
result=0
start_service && "$node_bin" scripts/smoke_e2e.mjs || result=$?
if [ "$result" -ne 0 ]; then
  printf '实时验收失败，退出码 %s\n' "$result" >&2
  if [ "${DEMO_FALLBACK:-1}" = 1 ]; then
    printf '%s\n' '离线降级演示可查看 deliverables/sample_pdfs/、deliverables/screenshots/ 和 deliverables/ONE_PAGE_GUIDE.md。'
    cat deliverables/DEMO_SCRIPT_5MIN.md
  fi
  exit "$result"
fi
printf '\n工作台 %s/#/workbench\n规则 %s/#/settings\n隐私 %s/#/privacy\n' "$url" "$url" "$url"
printf '%s\n' './scripts/run.sh' 'node scripts/smoke_e2e.mjs' 'node scripts/make_one_pager.mjs' './scripts/pack_public.sh'
cat deliverables/DEMO_SCRIPT_5MIN.md
if [ -n "$pid" ]; then
  printf '\n服务由本次演示启动，按 Ctrl+C 结束。\n'
  wait "$pid"
  pid=
fi
