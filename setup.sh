#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [ "$#" != 2 ]; then
  echo 'Usage: bash setup.sh voice.example.org public-contact@example.org' >&2
  exit 2
fi
python3 - "$1" "$2" <<'PY'
import re
import secrets
import sys
from pathlib import Path

domain,email=sys.argv[1].lower(),sys.argv[2]
if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}",domain):
    raise SystemExit("Use a public DNS name, without scheme, port or path.")
if not re.fullmatch(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",email):
    raise SystemExit("Enter a public project contact email.")
if domain.endswith((".example.org",".example.com",".example.net")):
    raise SystemExit("Replace the example domain with your own domain.")
try:
    with Path(".env").open("x",encoding="utf-8") as f:
        f.write(f"DOMAIN={domain}\nCONTACT_EMAIL={email}\n")
        for role in ("ADMIN_KEY","REVIEW_KEY","TEAM_LAB_KEY","GUIDE_ADMIN_TOKEN"):
            f.write(f"{role}={secrets.token_urlsafe(36)}\n")
        f.write("MAX_AUDIO_MB=4096\n")
except FileExistsError:
    raise SystemExit("A .env already exists. Kept it unchanged. Run bash ops/upgrade.sh to update.")
print("Created private .env. Keep the two role keys separate. Review them locally only.")
PY
