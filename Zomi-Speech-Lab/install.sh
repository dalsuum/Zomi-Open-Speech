#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
docker compose version
if [[ ! -e .env ]]; then
  printf 'LAB_KEY=%s\n' "$(openssl rand -hex 32)" > .env
fi
chmod 600 .env
docker compose up -d --build --wait
echo 'Open http://127.0.0.1:8090 through your SSH tunnel. Read LAB_KEY locally from .env.'
