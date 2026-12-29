#!/usr/bin/env bash
set -euo pipefail
target=${1:?Provide the SSH destination user@cloud-host}
curl -fsS http://127.0.0.1:8090/health >/dev/null
exec ssh -T -o ExitOnForwardFailure=yes -o ServerAliveInterval=25 -o ServerAliveCountMax=3 \
  -R /srv/zomi-lab-link/speech.sock:127.0.0.1:8090 -- "$target" 'set -eu
  sock=/srv/zomi-lab-link/speech.sock
  test -S "$sock"
  setfacl -m u:10001:rw "$sock"
  echo "Speech Lab connected. Keep this SSH connection open."
  trap "rm -f /srv/zomi-lab-link/speech.sock" EXIT
  trap "exit 0" HUP TERM INT
  cat >/dev/null'
