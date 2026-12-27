#!/usr/bin/env bash
# Checks a Reticulum install without touching any existing one.
# Starts two temporary instances on this computer (loopback only), sends a file
# between them, compares it, and removes everything it created.
# Usage: scripts/selftest.sh [folder containing rnsd, default .venv/bin]
set -u
BIN=$(cd "${1:-.venv/bin}" && pwd) || exit 2
[ -x "$BIN/rnsd" ] || { echo "no rnsd in $BIN"; exit 2; }
export PYTHONUNBUFFERED=1
D=$(mktemp -d); PIDS=()
cleanup(){ kill "${PIDS[@]}" 2>/dev/null; wait 2>/dev/null; rm -rf "$D"; }
trap cleanup EXIT
PORT=$("$BIN/python" -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
mkdir -p "$D/a" "$D/b" "$D/in"
base(){ printf '[reticulum]\nenable_transport = No\nshare_instance = Yes\ninstance_name = selftest-%s-%s\n[logging]\nloglevel = 2\n[interfaces]\n[[Link]]\nenabled = Yes\n' "$$" "$1"; }
{ base a; printf 'type = TCPServerInterface\nlisten_ip = 127.0.0.1\nlisten_port = %s\n' "$PORT"; } > "$D/a/config"
{ base b; printf 'type = TCPClientInterface\ntarget_host = 127.0.0.1\ntarget_port = %s\n' "$PORT"; } > "$D/b/config"
"$BIN/rnsd" --config "$D/a" >"$D/a.log" 2>&1 & PIDS+=($!); sleep 2
"$BIN/rnsd" --config "$D/b" >"$D/b.log" 2>&1 & PIDS+=($!); sleep 3
FROM=$("$BIN/rncp" --config "$D/a" -p | sed -n 's/^Identity.*<\(.*\)>/\1/p')
TO=$("$BIN/rncp" --config "$D/b" -p | sed -n 's/^Listening on.*<\(.*\)>/\1/p')
"$BIN/rncp" --config "$D/b" -l -v -b 0 -a "$FROM" -s "$D/in" >"$D/in.log" 2>&1 & PIDS+=($!); sleep 3
echo "hello from the self-test" > "$D/hello.txt"
# From 1.6.1, a new address must first compute a stamp, which can take a minute or more.
END=$((SECONDS + 120))
until "$BIN/rncp" --config "$D/a" -S -w 12 "$D/hello.txt" "$TO" >"$D/out.log" 2>&1; do
  [ $SECONDS -lt $END ] || break
  sleep 1
done
sleep 1
if cmp -s "$D/hello.txt" "$D/in/hello.txt"; then echo "PASS: $("$BIN/rnsd" --version) sent and received a file"
else echo "FAIL: $("$BIN/rnsd" --version)"; tail -n 5 "$D/out.log" "$D/in.log"; exit 1; fi
