"""Configure a Gmail sender in an existing private VM .env. Run from a terminal."""
from getpass import getpass
from pathlib import Path
import os
import re
import sys
import tempfile


def update(path, sender, password):
    if not re.fullmatch(r"[A-Za-z0-9_+%-]+(?:\.[A-Za-z0-9_+%-]+)*@gmail\.com",sender):
        raise SystemExit("Enter a Gmail sender address. For another provider see DEPLOY.md.")
    if not re.fullmatch("[A-Za-z0-9]{16}",password):
        raise SystemExit("Expected a 16-character Google app password.")
    if path.is_symlink() or not path.is_file():
        raise SystemExit("Run setup.sh first. The private .env file must be a regular file.")
    settings={"COMPOSE_FILE":"compose.yaml:compose.mail.yaml","CERT_SMTP_HOST":"smtp.gmail.com",
              "CERT_SMTP_PORT":"465","CERT_SMTP_USER":sender,"CERT_SMTP_PASSWORD":password}
    lines=path.read_text(encoding="utf-8").splitlines()
    keep=[]
    for line in lines:
        key,_,value=line.partition("=")
        key=key.strip().removeprefix("export ").strip()
        if key=="COMPOSE_FILE" and value.strip() not in ("compose.yaml",settings[key]):
            raise SystemExit("Custom Compose files detected. Add compose.mail.yaml manually as in DEPLOY.md.")
        if key not in settings:
            keep.append(line)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",prefix=".env.",dir=path.parent,delete=False) as f:
            tmp=Path(f.name)
            f.write("\n".join(keep+[f"{k}={v}" for k,v in settings.items()])+"\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


if __name__=="__main__":
    if not sys.stdin.isatty():
        raise SystemExit("Use a private interactive terminal on your VM.")
    print("This enables outbound network access for the app and sets the project Gmail sender.")
    sender=input("Project Gmail address: ").strip().lower()
    password=getpass("Google app password (hidden): ").replace(" ","")
    update(Path(__file__).resolve().parents[1]/".env",sender,password)
    print("Saved locally. Run bash ops/upgrade.sh for an existing deployment.")
