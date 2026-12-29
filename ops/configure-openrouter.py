"""Run from the GCP checkout as the deployment user."""
from getpass import getpass
from pathlib import Path
import os
import re
import tempfile

path = Path(__file__).resolve().parents[1] / ".env"
if path.is_symlink() or not path.is_file():
    raise SystemExit("Expected the existing deployment .env file.")
original = path.read_text()
key = getpass("OpenRouter API key (hidden, Enter to cancel): ").strip()
if not key:
    raise SystemExit("No changes.")
if not re.fullmatch(r"sk-or-[A-Za-z0-9_-]{20,}", key):
    raise SystemExit("Invalid OpenRouter key format. No changes.")
lines = [line for line in original.splitlines() if not re.match(r"^\s*(?:export\s+)?OPENROUTER_API_KEY\s*=", line)]
with tempfile.NamedTemporaryFile("w",dir=path.parent,prefix=".env.",delete=False) as f:
    f.write("\n".join(lines)+"\nOPENROUTER_API_KEY="+key+"\n")
os.replace(f.name,path)
print("Saved privately. Run bash ops/upgrade.sh to apply.")
