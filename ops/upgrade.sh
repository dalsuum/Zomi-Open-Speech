#!/usr/bin/env bash
# Run as the same Linux user who originally ran setup.sh, from the updated checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
if [[ ! -r .env ]]; then
    echo "No readable .env here. For a first deployment, see DEPLOY.md." >&2
    exit 1
fi
engine=(docker)
if ! docker info >/dev/null 2>&1; then
    engine=(sudo docker)
fi
compose() { "${engine[@]}" compose "$@"; }
# Add the private service credential once. Preserve all existing settings.
python3 - <<'PY'
import secrets
from pathlib import Path
env = Path(".env")
with env.open("a+") as f:
    f.seek(0)
    lines = f.readlines()
    for name in ("TEAM_LAB_KEY","GUIDE_ADMIN_TOKEN"):
        if not any(line.strip().startswith(name+"=") for line in lines):
            f.write("\n"+name+"="+secrets.token_urlsafe(36)+"\n")
PY
compose config --quiet
domain="$(sed -n 's/^DOMAIN=//p' .env)"
if [[ ! "$domain" =~ ^[a-zA-Z0-9.-]+$ ]]; then
    echo "Check DOMAIN in .env." >&2
    exit 1
fi
mkdir -p guide-cache
chmod 755 guide-cache
python3 wiki_refs.py || echo "Wikipedia refresh unavailable. Keeping existing references." >&2
# Build first while the old application is still running.
compose build app speech lab guide-relay
compose pull --policy missing ollama
if ! compose run --rm --no-deps guide-download; then
    echo "Model download failed. The culture guide will use keyword matching. Retry with docker compose run --rm guide-download." >&2
fi
directory="$HOME/zomi-private-backups"
mkdir -p "$directory"
partial="$(mktemp "$directory/speech-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")"
backup="$partial.sqlite3"
trap 'rm -f -- "$partial"' EXIT
compose exec -T app python ops/backup.py > "$partial"
test -s "$partial"
python3 - "$partial" <<'PY'
import sqlite3
import sys
from pathlib import Path
with sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True) as c:
    if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise SystemExit("Backup check failed. Existing containers have not been replaced.")
    for table in ("speakers", "prompts", "audio", "clips"):
        c.execute("SELECT 1 FROM " + table + " LIMIT 1")
    if c.execute("PRAGMA foreign_key_check").fetchone():
        raise SystemExit("Check the backup database references before upgrading.")
PY
mv "$partial" "$backup"
echo "Verified private backup at $backup"
compose up -d --no-build --wait --wait-timeout 150
compose ps
curl --fail --silent --show-error --retry 5 --retry-delay 3 --retry-all-errors --max-time 12 "https://$domain/healthz"
echo
status="$(curl -sS --max-time 12 -o /dev/null -w '%{http_code}' "https://$domain/api/state")"
if [[ "$status" != 401 ]]; then
    echo "Expected 401 for signed-out access, received $status. Check the running app." >&2
    exit 1
fi
echo "Volunteer sign-in is required for contributions at https://$domain/"
curl --fail --silent --show-error --max-time 15 \
    -H "Origin: https://$domain" -H "X-Zomi: 1" -H "Content-Type: application/json" \
    --data '{"text":"Na dam maw?"}' "https://$domain/api/studio/preview" \
    | python3 -c 'import json,sys; assert json.load(sys.stdin)[0][:2] == ["ctd","na dam maw"]'
echo "Voice Studio connected at https://$domain/#voice-studio"
# Display a setup code only during an interactive upgrade, never in a pipeline.
if [[ -t 0 && -t 1 ]]; then
    compose exec app python -m staff setup-code
fi
