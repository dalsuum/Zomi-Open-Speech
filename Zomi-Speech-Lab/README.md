# Zomi Speech Lab

Private, media-first Tedim Zomi (ctd) dataset preparation for a small review team. This first CPU pilot runs on an Ubuntu VM. It runs independently of the [community website](../README.md). It never contacts the volunteer server or publishes data.

## Install on Proxmox

Use a separate Ubuntu 24.04 guest with Docker Engine, Compose v2, Git and OpenSSL installed. Start with 4 vCPU, 8 GB RAM and enough private storage. GPU passthrough is optional. Run inside the guest.

```bash
git clone https://github.com/dalsuum/Zomi-Open-Speech.git
cd Zomi-Open-Speech/Zomi-Speech-Lab
bash install.sh
docker compose ps
curl -fsS http://127.0.0.1:8090/health
grep '^LAB_KEY=' .env
```

Keep the generated key private. From your workstation, replace the example SSH destination with your VM login and address.

```bash
ssh -N -L 8090:127.0.0.1:8090 user@VM_IP
```

Visit http://127.0.0.1:8090 on the workstation. Paste only the key value. Keep the tunnel open. The UI holds the key in memory. Reload to lock. Keep port 8090 private. Everyone with the shared key can read, export and permanently remove sources. Use only with trusted operators. Rotate LAB_KEY in .env and run docker compose up -d --force-recreate to revoke access.

## Moving an existing standalone installation

On the same Docker host, back up the existing Lab volume and private configuration first. Run `docker compose ls` and check the old project name. The default folder name keeps the project `zomi-speech-lab` and volume `zomi-speech-lab_speech`. Preserve any custom project name or LAB_VOLUME path. Resolve relative storage paths to the original absolute location.

Stop the old Lab with `docker compose stop` in its original directory. Copy its private .env into the new Zomi-Speech-Lab directory with permissions 600. Keep it separate from the website .env. Run `bash install.sh` there and verify your sources before retiring the old checkout. Never remove the volume during migration.

## First recording

1. Choose **Import media**. Supply an authorized MP4, MKV, MOV, WebM, MP3, WAV, M4A, FLAC or OGG. Maximum 4 GiB and four hours per source. Keep a separate copy of the original.
2. Record the source reference and permission evidence. Use a consistent pseudonymous speaker ID across recordings. Only enable synthetic voice consent when specifically granted by the main speaker. Confirm rights for every speaker before inclusion.
3. Attach optional UTF-8 SRT/VTT with non-overlapping cues of 0.3–30 seconds. Without timing, a simple energy threshold detects pauses and cuts continuous speech at 12 seconds. TXT lines become sequential drafts. Noise, music and long pauses can cause mismatches. Correct boundaries by revising the subtitles and reimporting. Removing a source also removes its reviews.
4. **Review** each clip, check speaker ID and exact transcript, and reject music, overlapping speech or bad cuts. STT + TTS requires clean, consistent delivery and explicit consent for the registered speaker. Review decisions can be revised under All clips. The UI asks you to listen before approval. The API trusts the operator.
5. **Export dataset** produces private ZIPs containing mono PCM16 WAV and metadata.csv. STT uses 16 kHz and groups by speaker. TTS uses 22.05 kHz and groups by normalized text for one opted-in speaker. The deterministic 80/10/10 hash can leave splits empty, especially with few speakers. Inspect splits, source overlap and consent before training. Preserve a separate evaluation set. Treat CSV as data, disabling spreadsheet formula interpretation. **Training permission does not imply permission to redistribute.**

## Batch import from local files and social video

Run on the trusted workstation with a running tunnel or on the VM. Use Python 3.12, FFmpeg and an up-to-date yt-dlp installation. Some sites also need a supported JavaScript runtime. Use only individual, authorized speech videos where downloads are permitted. No login, cookies or access-control workarounds. Platform availability varies. If a URL fails, use an authorized local copy.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-import.txt
python import_media.py /private/batch.csv
```

Use your own trusted CSV, never someone else's manifest. Relative paths resolve from the working directory. The optional subtitles field takes a local path. Use exact lowercase yes for affirmative choices.

```csv
source,title,speaker,rights,stt_permission,synthetic_consent,subtitles
/private/talk.mp4,Sunday talk,spk01,permission-01,yes,no,/private/talk.srt
https://www.youtube.com/watch?v=VIDEO_ID,Interview,spk02,permission-02,yes,no,
```

The CLI downloads one item at a time from YouTube, Facebook or TikTok to temporary storage. It submits through the same authenticated upload API. Queued means processing has started or is pending. Check the dashboard for results. The web form's source reference alone never fetches a URL.

## Optional local drafts (experimental)

Use a separate Python environment with faster-whisper and, optionally, pyannote.audio 4.x and its prerequisites. Supply your own compatible local models and accept their terms. Run on trusted local files only.

```bash
python draft.py /private/talk.mp4 /private/talk.srt --model /models/whisper-ct2
# Optional additional flags
# --device cuda --diarization /models/pyannote-community-1
```

The script uses Silero VAD through faster-whisper. Diarization suggests speaker labels within a recording, not identities or isolated tracks. Resolve CHECK markers, fix timestamps and compare every draft with the original. Tedim recognition quality is unmeasured. Manual transcription is the default. No ML packages are needed in the web container.

## Operations and limits

- SQLite, one local worker and a plain JavaScript frontend. Keep one Uvicorn process. Processing jobs resume on restart. Exact file duplicates are blocked. Re-encoded duplicates need manual checks.
- The default Docker volume contains the database, private notes and 24 kHz mono masters (~173 MB/hour). To use a mounted data disk, **before first install** create a private directory owned by UID 10001 and set LAB_VOLUME to its absolute path in the environment when running install.sh. Persist LAB_VOLUME in .env for subsequent commands. Ensure the disk is mounted. Changing storage does not migrate existing data.
- Leave space for queued inputs, temporary uploads and ZIPs. Export is synchronous and the browser buffers the ZIP. Start with small batches. Stop with docker compose stop before making an encrypted backup of the entire data volume and .env. Restart with docker compose start. Never use down -v unless deliberately destroying data. Delete stale exports and backups according to your consent records.
- This is a dataset pilot. Separate reviewer accounts, cloud synchronization, automatic training, RunPod jobs and Hugging Face publishing are future work. The source repository is public. Keep private files outside it.

## Development tests

With Python 3.12 and FFmpeg installed, run in a virtual environment.

```bash
pip install -r requirements.txt "httpx>=0.28,<1"
python -m unittest discover -s tests -v
```

Tests generate temporary synthetic MP4s. They exercise the API and WAV outputs without contacting any social platform.
