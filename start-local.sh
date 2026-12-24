#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export ADMIN_KEY="$(python3 -c 'import secrets;print(secrets.token_urlsafe(36))')"
export PUBLIC_ORIGIN=http://127.0.0.1:8000
export DATA_DIR="$PWD/data"
printf 'Local demo only. Open http://127.0.0.1:8000 and http://127.0.0.1:8000/team\nTemporary admin key: %s\n' "$ADMIN_KEY"
exec python3 -m uvicorn server:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
