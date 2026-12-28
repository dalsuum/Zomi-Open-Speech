"""Operator-only ingestion. Run on a trusted workstation with a forwarded lab port."""
import argparse
import csv
import getpass
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlsplit

import httpx


def download(url, folder):
    u = urlsplit(url)
    if (u.scheme != "https" or u.username or u.password or u.port or
            not any(u.hostname == h or (u.hostname or "").endswith("."+h)
                    for h in ("youtube.com", "youtu.be", "facebook.com", "fb.watch", "tiktok.com"))):
        raise ValueError("Expected a public HTTPS YouTube, Facebook or TikTok video URL.")
    subprocess.run(["yt-dlp", "--ignore-config", "--no-playlist", "--playlist-items", "1",
                    "--max-filesize", "4G", "--no-progress", "--no-simulate",
                    "-f", "bestaudio/best", "-o", str(folder/"media.%(ext)s"), "--", url],
                   check=True, timeout=7200)
    files = list(folder.glob("media.*"))
    if len(files) != 1:
        raise ValueError("No single media file found.")
    return files[0]


def send(row, key):
    if row["stt_permission"] != "yes" or not row["rights"].strip():
        raise ValueError("Explicit STT permission and a rights record are required.")
    with tempfile.TemporaryDirectory() as tmp:
        src=row["source"]
        path=download(src, Path(tmp)) if "://" in src else Path(src)
        fields=dict(title=row["title"], origin=src if "://" in src else path.name,
                    speaker=row["speaker"],rights=row["rights"],allowed="true",
                    tts=str(row["synthetic_consent"]=="yes").lower())
        with path.open("rb") as f:
            files={"media":(path.name,f)}
            if row.get("subtitles"):
                sub=Path(row["subtitles"])
                if sub.stat().st_size > 2000000:
                    raise ValueError("Subtitles exceed 2 MB.")
                files["subtitles"]=(sub.name,sub.read_bytes())
            r=httpx.post("http://127.0.0.1:8090/api/sources",headers={"Authorization":"Bearer "+key},
                         data=fields,files=files,timeout=7200,trust_env=False)
            r.raise_for_status()
            return r.json()["id"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args=parser.parse_args()
    key=os.getenv("LAB_KEY") or getpass.getpass("Lab access key: ")
    failures=0
    with args.manifest.open(encoding="utf-8-sig",newline="") as stream:
        for n,row in enumerate(csv.DictReader(stream),2):
            try:
                print(n,"queued",send(row,key))
            except Exception as exc:
                failures+=1
                print(n,"failed",exc)
    raise SystemExit(bool(failures))
