# Zomi Speech Lab

Open **Speech Lab ↗** from [Team](https://voice.suum.info/team) as Owner or Admin. The main [GCP deployment](../DEPLOY.md#team-speech-lab) includes this service. Use **Import media** in your browser. This guide covers the Team workflow.

## First recording

1. Choose **Import media**. Supply an authorized MP4, MKV, MOV, WebM, MP3, WAV, M4A, FLAC or OGG. Maximum 4 GiB and four hours per source. Keep a separate copy of the original.
2. Record the source reference and permission evidence. Use a consistent pseudonymous speaker ID across recordings. Only enable synthetic voice consent when specifically granted by the main speaker. Confirm rights for every speaker before inclusion.
3. Attach optional UTF-8 SRT/VTT with non-overlapping cues of 0.3–30 seconds. Without timing, a simple energy threshold detects pauses and cuts continuous speech at 12 seconds. TXT lines become sequential drafts. Noise, music and long pauses can cause mismatches. Correct boundaries by revising the subtitles and reimporting. Removing a source also removes its reviews.
4. **Review** each clip, check speaker ID and exact transcript, and reject music, overlapping speech or bad cuts. STT + TTS requires clean, consistent delivery and explicit consent for the registered speaker. Review decisions can be revised under All clips. The UI asks you to listen before approval. The API trusts the operator.
5. **Export dataset** produces private ZIPs containing mono PCM16 WAV and metadata.csv. STT uses 16 kHz and groups by speaker. TTS uses 22.05 kHz and groups by normalized text for one opted-in speaker. The deterministic 80/10/10 hash can leave splits empty, especially with few speakers. Inspect splits, source overlap and consent before training. Preserve a separate evaluation set. Treat CSV as data, disabling spreadsheet formula interpretation. **Training permission does not imply permission to redistribute.**

## Storage and backups

The dedicated lab_data volume contains SQLite, private notes and 24 kHz mono masters (~173 MB/hour). Keep space for queued inputs, temporary uploads and exports. Before taking an encrypted backup, finish pending work and run `sudo docker compose stop lab` from the repository root. Back up the entire Lab volume, then run `sudo docker compose start lab`. Never use `down -v` on a live collection.

The standalone developer tools target an isolated local instance. They are outside the production Team workflow.

## Development tests

With Python 3.12 and FFmpeg installed, run in a virtual environment.

```bash
pip install -r requirements.txt "httpx>=0.28,<1"
python -m unittest discover -s tests -v
```

Tests generate temporary synthetic MP4s. They exercise the API and WAV outputs without contacting any social platform.
