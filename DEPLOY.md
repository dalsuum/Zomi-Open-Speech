# Deploy on one cloud VM

This is an independently hosted speech collection service. A small pilot can start on a Linux VM with 2 CPU cores, 2–4 GB RAM and 25 GB or more of persistent disk. Those are planning estimates, not tested capacity. No GPU or external AI service is required. Do not place this application on a static-only host.

## Prepare

1. Install Git, Python 3 and [Docker Engine with Compose v2](https://docs.docker.com/engine/install/ubuntu/) on a VM you control. Verify `docker compose version` works. Use a trusted administration account.
2. Point a real subdomain such as `voice.example.org` to the VM with a DNS A record. Add AAAA only if IPv6 actually reaches this VM. Allow inbound TCP 80 and 443. Restrict SSH to administrators. Start with a dedicated VM where no other web server owns those ports. Do not expose port 8000.
3. Replace both example values below with your real hostname and public project contact address. The email appears in the consent notice and export card. The setup script rejects example domains and leaves an existing `.env` untouched.

```bash
git clone https://github.com/dalsuum/Zomi-Open-Speech.git
cd Zomi-Open-Speech
bash setup.sh voice.example.org team@example.org
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

For a downloaded archive, unzip first and run the last four commands from the folder containing `compose.yaml`. Allow time for [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https). Browser recording requires a [secure context](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) such as HTTPS. Direct IP connections over HTTP from a phone will not work.

```bash
curl --fail https://voice.example.org/healthz
docker compose logs --tail 50 app proxy
```

Expected health reply is `{"status":"ok"}`. If the proxy is waiting on the app, check the domain and contact in `.env`. If a certificate is missing, verify DNS and firewall rules. Keep `PUBLIC_ORIGIN` equal to the actual browser origin with no path. If running behind an existing reverse proxy, arrange its TLS and headers separately.

## Manage access

- Open `https://voice.example.org/` to contribute. The site requires no sign-up. Share this root address after completing the pilot checks.
- Open `https://voice.example.org/team` on a trusted device. Read `.env` privately on the VM. `ADMIN_KEY` grants prompt editing, human review and release generation. `REVIEW_KEY` grants listening and review with viewing access to the plan. Give only the reviewer key to trusted reviewers via a secure channel. Do not post keys, logs containing keys or screenshots of settings in GitHub.
- Both keys are generated randomly by `setup.sh`. They represent shared roles, not audited individual staff accounts. Sessions expire after eight hours or an app restart. Sign out on shared computers. Use separate staff accounts and a managed identity provider before expanding beyond a small trusted team. Reviewers are trusted with all submitted audio.
- To rotate a key, generate a new high-entropy value privately, update `.env` and run `docker compose up -d --force-recreate app`. Restart the proxy after replacing the app if necessary. Do not print configuration containing secrets to a public log.

## Launch checklist

- Review all 80 draft sentences with Tedim speakers. Edit `prompts.csv` before the first database is created or use the staff word plan for subsequent corrections. A prompt correction must preserve the original text for existing submissions.
- Set your retention, backup expiration, volunteer support and incident response practices. Review [the consent policy](DATA.md) with your community.
- Run a pilot from an actual phone on cellular data and desktop over HTTPS. Test microphone permission and denial, playback, retake, recovery, submit, duplicate, approve, withdraw, and fresh export. Make sure a non-TTS volunteer cannot appear in a TTS export. Never upload real volunteer data to a test environment.
- Check the open volunteer link in a private browser. Check anonymous access to `/api/team/overview` returns HTTP 401. Monitor disk space, processing time and unwanted traffic before broad recruitment.

## Data and backups

The named volume `speech` holds SQLite plus the submitted audio as private BLOBs. No data directory is served over HTTP. Enable encrypted cloud storage and restrict VM, volume and backup access. Distribution of the application ZIP does not transfer the live database.

The default audio quota is 4,096 MiB. A 5-second mono PCM16 clip at 48 kHz is about 480 kB before overhead. Track free space for the database, WAL, backup snapshots and temporary ZIPs separately. Change `MAX_AUDIO_MB` in `.env` and re-create the app when needed. Quotas and single-process rate limiting are basic pilot safeguards. They do not stop determined automated submissions.

For a consistent SQLite backup, use a private location outside the checkout. Ensure there is room on the VM for a temporary snapshot. Copy the resulting file to encrypted storage and enforce an expiration schedule.

```bash
set -eu
umask 077
mkdir -p "$HOME/zomi-private-backups"
backup="$HOME/zomi-private-backups/speech-$(date -u +%Y%m%dT%H%M%SZ).sqlite3"
docker compose exec -T app python ops/backup.py > "$backup.partial"
test -s "$backup.partial"
mv "$backup.partial" "$backup"
```

Rehearse restores on an isolated VM with no public traffic. Stop the application before replacing the database. Retain the previous database and its WAL sidecars as a set, then install a validated standalone snapshot into a fresh volume with owner UID/GID 10001 and filename `community.sqlite3`. Check integrity, staff access, clips and recent withdrawals before putting it back into service. A restore can otherwise bring deleted clips back. Never run `docker compose down -v` on a live collection unless deliberately retiring all data.

For an upgrade, take a backup, read release notes, run `git pull --ff-only` and `docker compose up -d --build`, then repeat the health and consent checks. Restarting the app ends active staff sessions.

## Limits

The provided Compose stack is for a single VM. The app runs one worker on a private Docker network and trusts only traffic arriving there from the bundled proxy. Do not attach arbitrary containers to that network or publish the app port. Exporting uses CPU, temporary disk and a read snapshot. For sustained high concurrency or many gigabytes, migrate to a job queue, private object storage, a managed database and per-user staff access. Plan a separate, reviewed publication workflow for any external dataset hub.
