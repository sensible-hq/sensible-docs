#!/usr/bin/env bash
# Check the gcloud login the Gemini review uses, and renew it without a terminal prompt.
#
#   scripts/gemini_review/login.sh check            exit 0 if a token can be fetched now, 1 if the login has expired
#   scripts/gemini_review/login.sh start            start a login in the background and print the URL to open
#   scripts/gemini_review/login.sh finish <code>    pass the code the browser shows to that login, then check again
#   scripts/gemini_review/login.sh cancel           stop a started login
#
# `start` runs `gcloud auth application-default login --no-launch-browser` in the background, reading from a
# named pipe, so Claude can hand Frances the URL and later pass on the code she pastes back. Tokens are never
# printed. State lives in $GEMINI_LOGIN_DIR (default: a folder under the system temp directory).
set -euo pipefail

dir="${GEMINI_LOGIN_DIR:-${TMPDIR:-/tmp}/gemini-login-$(id -u)}"
fifo="$dir/code.fifo" log="$dir/login.log" pids="$dir/pids"

token_ok() { gcloud auth application-default print-access-token >/dev/null 2>&1; }

stop_running() {
  if [ -f "$pids" ]; then
    while read -r pid; do kill "$pid" 2>/dev/null || true; done <"$pids"
    rm -f "$pids"
  fi
  rm -f "$fifo"
}

case "${1:-}" in
  check)
    if token_ok; then echo "login: ok"; else echo "login: expired"; exit 1; fi
    ;;
  start)
    stop_running
    mkdir -p "$dir" && chmod 700 "$dir"
    mkfifo "$fifo"
    : >"$log"
    # A writer that holds the pipe open, so gcloud waits for the code instead of reading end-of-file.
    nohup sleep 900 >"$fifo" 2>/dev/null &
    echo $! >"$pids"
    nohup gcloud auth application-default login --no-launch-browser <"$fifo" >"$log" 2>&1 &
    echo $! >>"$pids"
    for _ in $(seq 1 30); do
      url="$(grep -Eo 'https://accounts\.google\.com/[^[:space:]]+' "$log" | head -1 || true)"
      [ -n "$url" ] && break
      sleep 1
    done
    if [ -z "${url:-}" ]; then
      echo "login.sh: gcloud printed no login URL; see $log" >&2
      stop_running
      exit 1
    fi
    echo "Open this URL, sign in as frances@sensible.so, and paste back the code it shows:"
    echo "$url"
    ;;
  finish)
    code="${2:-}"
    [ -n "$code" ] || { echo "login.sh: finish needs the code" >&2; exit 2; }
    [ -p "$fifo" ] || { echo "login.sh: no login is waiting; run start first" >&2; exit 2; }
    printf '%s\n' "$code" >"$fifo"
    for _ in $(seq 1 30); do
      grep -q -i -E 'credentials saved|error|invalid' "$log" && break
      sleep 1
    done
    stop_running
    if grep -q '^ERROR' "$log"; then
      echo "login.sh: gcloud rejected the code: $(grep '^ERROR' "$log" | tail -1)" >&2
      exit 1
    fi
    if token_ok; then echo "login: ok"; else echo "login.sh: the login didn't complete; see $log" >&2; exit 1; fi
    ;;
  cancel)
    stop_running
    echo "login: cancelled"
    ;;
  *)
    echo "usage: login.sh check | start | finish <code> | cancel" >&2
    exit 2
    ;;
esac
