"""Validate a local, unpacked Tedim Voice Studio release. No network access."""
import argparse
import csv
import hashlib
import re
import unicodedata
import wave
from pathlib import Path


def normalize(text):
    """Starter STT convention. Check with native speakers before a real run."""
    text = unicodedata.normalize("NFC", text.lower())
    return " ".join(re.sub(r'[.,;:!?“”"]', " ", text).split())


def load(root, task="stt"):
    root = Path(root)
    split = {"train": [], "validation": [], "test": []}
    seen, speakers, prompts = set(), {}, {}
    target = 16000 if task == "stt" else 22050
    for fold in split:
        path = root / fold / "metadata.csv"
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                name = row["file_name"]
                if not re.fullmatch(r"[a-zA-Z0-9_-]+\.wav", name):
                    raise ValueError("Expected one local WAV filename")
                clip = path.parent / name
                if clip.is_symlink() or not clip.resolve().is_relative_to(root.resolve()):
                    raise ValueError("Files must stay in the release directory")
                speaker = row["speaker_id"].strip().lower()
                txt = unicodedata.normalize("NFC", " ".join(row["text"].split()))
                if not speaker or row["language"] != "ctd" or "|" in txt or not any(c.isalpha() for c in txt):
                    raise ValueError(f"Bad data for {name}")
                prev = speakers.setdefault(speaker, fold)
                if task == "stt" and prev != fold:
                    raise ValueError(f"Speaker {speaker} is in multiple STT splits")
                key = "".join(c for c in txt.casefold() if c.isalnum())
                if task == "tts" and prompts.setdefault(key, fold) != fold:
                    raise ValueError(f"Repeated TTS script crosses splits at {name}")
                with wave.open(str(clip), "rb") as w:
                    n = w.getnframes()
                    if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, target):
                        raise ValueError(f"Wrong sample format for {name}")
                    if not .39 <= n / target <= 14.01:
                        raise ValueError(f"Unexpected duration for {name}")
                    pcm = w.readframes(n)
                if len(pcm) != n * 2:
                    raise ValueError(f"Incomplete audio for {name}")
                digest = hashlib.sha256(pcm).hexdigest()
                if digest in seen:
                    raise ValueError(f"Duplicate audio at {name}")
                seen.add(digest)
                split[fold].append((clip, normalize(txt) if task == "stt" else txt, speaker, n))
    if not seen:
        raise ValueError("No clips. Point to an extracted export with <split>/metadata.csv.")
    if task == "tts" and len(speakers) != 1:
        raise ValueError("Prepare a separate export for each TTS voice")
    return split


def piper(data, out):
    if not data["train"]:
        raise ValueError("No TTS train split yet. Collect more distinct recordings.")
    with Path(out).open("x", encoding="utf-8", newline="\n") as f:
        for file, txt, *_ in data["train"]:
            f.write(f"{file.name}|{txt}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["stt", "tts"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--piper-csv", type=Path, help="New path outside the dataset for the training manifest")
    args = parser.parse_args()
    rows = load(args.root, args.task)
    for part, items in rows.items():
        seconds = sum(r[-1] for r in items) / (16000 if args.task == "stt" else 22050)
        print(f"{part:12}  clips={len(items)}  speakers={len(set(r[2] for r in items))}  minutes={seconds/60:.2f}")
    if args.piper_csv:
        if args.task != "tts" or args.piper_csv.resolve().is_relative_to(args.root.resolve()):
            raise SystemExit("Use --piper-csv only for TTS, outside the release folder")
        piper(rows, args.piper_csv)
        print("Wrote a training-only Piper manifest to", args.piper_csv)
