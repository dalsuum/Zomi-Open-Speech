# Deploy on one cloud VM

This is an independently hosted speech collection service. For the recorder plus Voice Studio, plan for at least 8 GB RAM, 2 CPU cores and 15 GB free disk in addition to existing data and backups. Those are planning estimates, not tested capacity. No GPU or external AI service is required. Do not place this application on a static-only host.

## Voice Studio

The main page at /#voice-studio offers speech synthesis, Tedim dictation and public recording playback to guests and signed-in volunteers. The same-origin microphone policy lets the browser request access when a visitor clicks Record. Studio inputs are processed on the VM in memory and are not written to the volunteer collection. The server does not send user inputs to Hugging Face.

The upgrade script builds both app and speech. Docker Compose gives the internal speech worker up to 6 GiB RAM and two CPUs. It has no public port or access to the volunteer volume. Allow outbound HTTPS for model and public dataset downloads. The models volume caches weights. First use can take minutes. Use the standard upgrade command below, then try a short phrase and a recording in the studio. Check worker errors with `sudo docker compose logs --tail 50 speech`. For development outside Docker set STUDIO_INTERNAL_URL on the recorder to http://127.0.0.1:8100 and run the worker separately from speech/ with the CPU PyTorch 2.8.0 build, its requirements and `python -m uvicorn worker:app --port 8100`.

Meta MMS weights are licensed for noncommercial use under CC BY-NC 4.0. See [Tedim](https://huggingface.co/facebook/mms-tts-ctd), [Burmese](https://huggingface.co/facebook/mms-tts-mya) and [recognition](https://huggingface.co/facebook/mms-1b-all). [Community examples](https://huggingface.co/datasets/dalsuum/zomi-open-speech) are CC BY 4.0.

## Upgrade an existing collection

The expanded word plan uses the same upgrade command below. On first start the database removes the unique index on active focus words. Existing prompt IDs, texts, clips, approvals and issued certificates are preserved. Do not rerun setup or reimport the starter list. A new sentence can reuse a focus word. After using that feature, older releases may fail to start against the updated database.

Import reviewed text in batches of up to 400 rows. Drafts are immediately available to speakers. Keep earlier sentences active to include their eligible recordings in exports. The limit of 10,000 active prompts does not increase your audio quota. Check available space for recordings, backups and exports as the collection grows.

**Automatic team log cleanup starts with a six-month retention period.** On the first upgrade with this feature, the app schedules its first check at 03:00 UTC at least 24 hours after migration. If you need to keep older activity, sign in as owner and [change the period or choose Keep forever (off)](#manage-activity-logs) before that check. Later upgrades preserve your settings and schedule.

Use the original checkout, Linux account and running Compose project. Keep `.env`. No extra environment variables, database service or mail server are needed. Use a private interactive terminal for the first upgrade, which prints a short-lived owner setup code. Before switching, tell prior volunteers to keep their old browser cookies or save their private profile code. Ask people to finish any pending recordings and close the old page. The update restarts the app.

```bash
cd ~/Zomi-Open-Speech
git pull --ff-only && bash ops/upgrade.sh
```

The script uses Docker Compose v2 with `--wait`, Python 3 and curl. It uses sudo for Docker if necessary. It builds the image, takes a consistent snapshot from the running app into `~/zomi-private-backups/` and verifies the SQLite file before replacing any container. Keep enough space for backups. Store the backup privately, with a second encrypted copy elsewhere. The script checks HTTPS health and verifies unauthenticated requests to `/api/state` return 401. It never resets the volume or rolls back on its own. If a health check fails, inspect `sudo docker compose ps` and `sudo docker compose logs --tail 50 app proxy` locally before doing anything else.

The first start adds missing tables and issues a private certificate to each volunteer who has already submitted all current active sentences. The issue date is the day the app creates the certificate. Unclaimed speaker IDs and recordings stay intact and keep the original consent and dataset split. Registration can link an earlier speaker once, either via an explicit selection with the previous cookie or via the previous 43-character code. The link retires the old credential. It cannot merge two existing accounts. Old guest APIs are retired. Do not run the anonymous version against this database after migration. If rollback is essential, preserve the current database and new submissions, isolate the service and rehearse a restore from the pre-upgrade snapshot.

For individual staff accounts, [create the owner](#manage-access) after the upgrade. In a private browser window verify sign-in appears, create a volunteer account and save its one-use recovery code. Sign in, inspect the dashboard, then sign out and check that `/#record` shows sign-in again. Test on a phone and a second device. In `/team` the admin has a **Volunteers** tab with names and contribution counts. Reviewers must not see that tab. Do not copy the roster to any public dataset.

## Certificate email

The standard upgrade reconciles existing certificate names with volunteer profiles at startup. No manual database edits or reissuance are needed. Profiles that still contain an email address in the name field can claim their PDF by selecting **Edit volunteer name** on the certificate. Correcting the name releases any verified copy still queued. Already sent certificates are only sent again on request. The recipient address and verification state are separate from the name.

Private PDF downloads work with the standard upgrade. Email is optional. The default app network is internal. Enabling `compose.mail.yaml` gives the app general outbound network access and publishes no additional ports. The public `CONTACT_EMAIL` stays unchanged.

For Gmail, use a dedicated project sender. Turn on [2-Step Verification and create an app password](https://support.google.com/accounts/answer/185833?hl=en) if your Google account supports it. In a private terminal on the running VM, use the following upgrade commands once.

```bash
cd ~/Zomi-Open-Speech
git pull --ff-only && python3 ops/configure-mail.py && bash ops/upgrade.sh
```

Enter the project `@gmail.com` address and its 16-character [app password](https://myaccount.google.com/apppasswords) at the hidden password prompt. Never enter your usual Google password. The helper updates the private `.env` in place with mode 0600 and keeps the existing staff keys. Keep credentials and rendered Compose settings out of chat, Git and logs. For a first installation, run the helper after `setup.sh` and before starting Compose. Future upgrades use the regular command above.

For another authenticated SMTP provider, set `COMPOSE_FILE=compose.yaml:compose.mail.yaml`, `CERT_SMTP_HOST`, `CERT_SMTP_PORT`, `CERT_SMTP_USER` (the full sender email) and `CERT_SMTP_PASSWORD` in the private `.env`. See [the example](.env.example). Permit outbound DNS and TCP 465 for TLS or 587 for STARTTLS to the provider. Use `docker compose config --quiet` to check configuration, then upgrade. To disable email, remove the overlay from `COMPOSE_FILE` and remove the four sender settings, recreate the app and revoke its app password.

Test with your own address in [My certificate](CONTRIBUTING.md#your-certificate). Codes expire after 10 minutes, five wrong attempts or a restart. Verified volunteers automatically receive an attachment after finishing, including those who verify after earning it. The worker retries failed deliveries after one and five minutes. The sent status means the SMTP server accepted the message. Check spam and allow one minute before requesting another copy. Downloads remain available during mail outages. A restored backup discards pending codes and leaves previously queued certificates for manual resend to avoid duplicates.

## Prepare

1. Install Git, Python 3 and [Docker Engine with Compose v2](https://docs.docker.com/engine/install/ubuntu/) on a VM you control. Verify `docker compose version` works. Use a trusted administration account.
2. Point a real subdomain such as `voice.example.org` to the VM with a DNS A record. Add AAAA only if IPv6 actually reaches this VM. Allow inbound TCP 80 and 443. Restrict SSH to administrators. Start with a dedicated VM where no other web server owns those ports. Do not expose port 8000.
3. Replace both example values below with your real hostname and public project contact address. The email appears in the consent notice and export card. The setup script rejects example domains and leaves an existing `.env` untouched.

```bash
git clone https://github.com/dalsuum/Zomi-Open-Speech.git
cd Zomi-Open-Speech
bash setup.sh voice.example.org team@example.org
docker compose config --quiet
mkdir -p guide-cache && chmod 755 guide-cache
python3 wiki_refs.py
docker compose run --rm --no-deps guide-download
docker compose up -d --build
docker compose ps
```

For a downloaded archive, unzip first and run the last four commands from the folder containing `compose.yaml`. Allow time for [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https). Browser recording requires a [secure context](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) such as HTTPS. Direct IP connections over HTTP from a phone will not work.

```bash
curl --fail https://voice.example.org/healthz
docker compose logs --tail 50 app proxy
```

Expected health reply is `{"status":"ok"}`. If the proxy is waiting on the app, check the domain and contact in `.env`. If the HTTPS certificate is missing, verify DNS and firewall rules. Keep `PUBLIC_ORIGIN` equal to the actual browser origin with no path. If running behind an existing reverse proxy, arrange its TLS and headers separately.

## Manage access

- Open `https://voice.example.org/` to contribute. Each volunteer registers with a name, username and password before recording. Share this root address after completing the pilot checks.

### Create the owner in the dashboard

If the owner already exists, sign in at `/team` as the owner and select **Team access → + Add Team Member**. Otherwise, set up your personal account once.

1. On the VM, keep the **Private owner setup code** shown at the end of the interactive upgrade. It works once for 30 minutes. Keep it out of chat, screenshots and logs. A shared key alone cannot claim ownership.
2. In your browser, open `/team`, sign in with the current `ADMIN_KEY` and choose **Create owner account**. Enter the setup code, your display name, a username (3–32 characters, starting with a letter or digit) and a new password (15–256 characters) twice.
3. Confirm that both shared keys will be retired and select **Create owner account**. A new owner session opens in **Team access**. Keep your username for recovery.

For a fresh deployment, a non-interactive upgrade or a lost or expired code, use the following command from the project directory in a private terminal. A new code invalidates the previous one. Once the owner exists the command issues no code.

```bash
sudo docker compose exec app python -m staff setup-code
```

If the original admin key is unavailable, the VM operator can still create the owner directly using `sudo docker compose exec app python -m staff owner`. For a local Python installation run `python3 -m staff setup-code` or `python3 -m staff owner` with the same `DATA_DIR` as the app. The VM-only password recovery command is below.

**Creating the owner ends all previous staff sessions and permanently retires both shared keys in this database.** Until then, the existing keys still work and activity is attributed to a shared role. Keep the original `.env` for startup and never share it. Existing volunteers, recordings, approvals and certificates remain in place. Use only the new code with this database. Restoring a pre-owner backup can re-enable shared access, so check staff access before reopening traffic.

### Give each person their own account

1. In the owner dashboard, select **Team access → + Add Team Member**. Enter a display name and a unique username. Each invitation starts with **Reviewer** selected. Choose **Word Editor** or **Admin** if the person needs those permissions. Team usernames are separate from volunteer usernames.
2. Choose **Create invitation**. Only the Owner can issue invitations. Copy the activation link and one-time code before closing the dialog. Deliver them manually to the intended member, preferably over separate private channels. Both expire one hour after issuance. No email is sent.
3. The member opens the link, checks the displayed username, enters the code and sets a password. Opening the link does not consume it. Successful activation consumes both credentials. Sign in at /team afterward. If needed, reopen the original link because the page removes the secret from the address bar.

Upgrading invalidates outstanding legacy code-only invitations. Use **Reissue invitation** for pending members. Reissuing or resetting a password replaces both credentials. Already activated accounts retain their passwords.

| Role | Review audio | Edit word plan | Volunteer names and dataset exports | Manage accounts and read activity |
| --- | --- | --- | --- | --- |
| Owner | Yes | Yes | Yes | Yes |
| Admin | Yes | Yes | Yes | No |
| Word Editor | No | Yes | No | No |
| Reviewer | Yes | No | No | No |

All four roles can read the word plan and download coverage CSV. **Change role**, **Disable** and **Reset password** revoke that person's sessions. A password reset invalidates their password and issues a new code. A role change replaces a pending invitation. Disabling preserves history. **Enable** restores a previously activated account or issues a new invitation if activation is required. Each member can **Change password** to sign out all their own devices. Staff sessions expire after eight hours or on restart.

The owner can filter **Activity log** by member and action category or use **Activity** on a member's row. The log records the role at the time, the affected item and relevant changes. A clip request or a generated ZIP does not prove playback or a completed download. The log starts with this upgrade. Shared-key actions cannot be assigned retroactively. Only the owner can read this log in the app. Protect VM and backup access separately.

If the owner forgets their password, use `sudo docker compose exec app python -m staff reset-owner` in the same directory. Enter the original username and a new password. This signs out the owner without re-enabling shared keys. The owner cannot be disabled or replaced from the web dashboard. VM operations appear under **VM operator**.

### Manage activity logs

Sign in as **Owner** at `/team` and open **Activity log → Log Management**. The summary shows the current policy and the next check in UTC. Only the owner can use these controls.

- **Automatic cleanup** keeps **6 months** by default. Choose 3, 6, 12 or 24 months, **Custom period**, or **Keep forever (off)**. Select **Review settings** to see today's matching count and the first scheduled check. Enter your owner password, tick the confirmation box and choose **Save settings**. Saving a change deletes nothing immediately. Turning the schedule off leaves manual cleanup available.
- **Manual cleanup** runs once. Choose 1, 3, 6 or 12 months, **Custom period**, or **Before a specific date** for a past UTC date. Select **Preview cleanup**. Review the cutoff and count, optionally **Export matching CSV**, then enter the owner password, tick the box and select **Delete … events**. This permanently removes matching rows from the live database. It leaves the automatic schedule unchanged.
- **Custom period** accepts a whole number of days (1–36,500) or calendar months (1–1,200) in either mode. For example, with a 45-day period on 31 August, the app removes entries before 17 July at 00:00 UTC. All of 17 July stays. When a target month is shorter, the app uses its last day.
- **Export all CSV** includes the complete activity log and cleanup history. **Export matching CSV** includes only the entries counted in a preview. Both files contain private team data and UTC timestamps. Store them privately, separate from speech datasets.

Cleanup applies across all members and categories, even with filters active. The dashboard has no option to clear everything or delete individual events. **Cleanup history** preserves policy changes and records each deletion with the owner or **Scheduled task**, time, cutoff and number removed. Cleanup leaves volunteer accounts, recordings, reviews, certificates and existing copies of backups and CSVs untouched.

A preview lasts up to ten minutes in the current session. Preview again if the UTC date, policy, matching entries or scheduled review window changes. A new preview replaces the previous one in the same session. A confirmed preview cannot be reused.

The app stores the policy and activity in the private SQLite database. A background task checks for scheduled work every minute, independently of email and browser traffic. No cron job is needed. With an owner account and automatic cleanup enabled, cleanup runs daily at 03:00 UTC. A new policy, the initial migration or a restore from `ops/backup.py` allows at least 24 hours for review before the first check. A normal restart preserves the schedule and catches up once if a check was missed. Backups omit pending confirmations. Set a separate expiry policy for backup files and CSVs.

### Volunteer access

Volunteer sign-in is independent of team accounts. HTTPS deployments issue a secure, HTTP-only, same-site cookie for seven days per sign-in, up to ten active sessions per account. Sign-out revokes that session. A password change replaces the recovery code and signs out other devices. Reset with the username and current recovery code revokes all sessions. Passwords use scrypt with random salts. Sign-in and recovery require no email address, telephone number or government ID. A username is not proof of real-world identity. Account names are private. Restrict access to admins, database storage and backups. Sign-in attempts are rate limited in the single server process. Shared IPs may hit limits during group sign-ups.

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

Backups preserve staff accounts and activity, remove live sessions and invalidate outstanding owner setup codes and member invitation codes. Reissue pending invitations and check for accounts disabled since the snapshot. Rehearse restores on an isolated VM with no public traffic. Stop the application before replacing the database. Retain the previous database and its WAL sidecars as a set, then install a validated standalone snapshot into a fresh volume with owner UID/GID 10001 and filename `community.sqlite3`. Check integrity, staff access, clips and recent withdrawals before putting it back into service. A restore can otherwise bring deleted clips back. Never run `docker compose down -v` on a live collection unless deliberately retiring all data.

For upgrades follow the instructions above, then repeat the health and consent checks. Restarting the app ends active staff sessions.

## Limits

The provided Compose stack is for a single VM. The app runs one worker on a private Docker network and trusts only traffic arriving there from the bundled proxy. Do not attach arbitrary containers to that network or publish the app port. Exporting uses CPU, temporary disk and a read snapshot. For sustained high concurrency or many gigabytes, migrate to a job queue, private object storage, a managed database and centralized identity management. Plan a separate, reviewed publication workflow for any external dataset hub.

## Team Speech Lab

The normal installation or upgrade starts the Lab on the same GCP VM. For an existing deployment, run this from the community checkout as the deployment user.

```bash
git pull --ff-only && bash ops/upgrade.sh
```

Sign in at /team as Owner or Admin and open **Speech Lab ↗**. The separate tab uses your Team session. These roles can read, export and permanently delete Lab sources. Signing out blocks new requests. Close the tab to clear previously displayed data.

The app and Lab communicate over an internal Docker network. Setup and upgrade generate TEAM_LAB_KEY in the private .env for service authentication. No Lab port is published. The default lab_data volume starts empty and persists across container replacements. Existing test data stays on its original host.

Allow for additional CPU, memory and disk usage during imports and exports. The Lab has a 4 GiB memory ceiling. Check free space before importing large files. Back up lab_data separately as described in the [Lab guide](Zomi-Speech-Lab/README.md). The upgrade's SQLite backup only covers the community database.

## Public culture guide

Run the existing upgrade command. It downloads Qwen3 1.7B (about 1.4 GB) once into guide_models. Allow extra disk for the image and extra memory for inference. Ollama has a 3 GiB ceiling and 1.5 CPU limit. Check free RAM and disk on smaller VMs before running the Lab and speech worker together.

### OpenRouter fallback

For an existing deployment run `git pull --ff-only && bash ops/upgrade.sh` once from the project root. Sign back in at /team as Owner or Admin and open **Ask Zomi**.

- **Public chat** controls the launcher for visitors and volunteers. Turning it off rejects new questions immediately. Open pages refresh their visibility within 30 seconds while active. Requests already in progress may finish.
- **Verify and save** checks a dedicated [OpenRouter key](https://openrouter.ai/settings/keys) before storing it. Set a spending limit in OpenRouter. A rejected replacement leaves the old key intact. The dashboard reports whether a key exists and never returns its value.
- **Remove key** disables external fallback for new requests. Revoke the old credential separately on OpenRouter. Local answers remain available while public chat is on.

The relay stores the dashboard override as a mode 0600 file in the private guide_settings volume. Protect the volume as a secret. It is separate from the community SQLite backup. The visibility switch is stored in the community database. The deployment generates GUIDE_ADMIN_TOKEN automatically for internal settings requests. A legacy OPENROUTER_API_KEY environment variable is only used before the first dashboard change. Removal writes an empty override so the legacy key stays disabled. Remove stale environment keys during maintenance.

In **Team → Ask Zomi → OpenRouter fallback**, paste a provider/model ID such as `google/gemini-3.5-flash` into **OpenRouter model ID** and choose **Verify and save model**. The relay checks the public text model catalog without running inference. Catalog presence does not guarantee account access, credits or availability. The setting persists in guide_settings and overrides OPENROUTER_MODEL for subsequent fallback requests. Use **Use free router** to switch back to openrouter/free. No key re-entry or restart is needed. Ollama only helps match similar local questions.

The model defaults to openrouter/free. Availability and quality vary. A paid OPENROUTER_MODEL in .env may incur charges. The relay allows two concurrent requests and ten attempts per minute across the whole site. The main endpoint allows 12 questions per client IP per minute. Each question is limited to 320 characters.

### Knowledge review and privacy

In Team → Ask Zomi, open Review answers and reports. The existing eight cultural topics start as unpublished English and Burmese drafts. Each includes a suggested reference only. Check every claim, link and translation before approval. Copy to form to revise, save a draft, archive any superseded entry and approve the new one. Add Tedim separately. Drafts stay private. Visitors who opt in may still receive an independently generated answer. Owners and admins can approve their own drafts. Dictionary edits remain direct administrator publications.

Exact dictionary and approved alias matches bypass inference. For similar questions Ollama can select a reviewed entry. Translation requests skip fuzzy matching. Question match measures overlap with a saved question (shared distinct words divided by all distinct words in both questions). Recognized aliases and exact dictionary terms count as 100% matches. This does not measure accuracy.

OpenRouter is off by default. With consent and a configured relay, a local miss sends only the current question and language instructions to OpenRouter and its model provider. The UI labels generated answers as unverified, displays the returned model ID when available and shows model self-reported confidence if valid. This estimate is uncalibrated and can be wrong even at 100%. Missing scores remain unavailable. No conversation history, drafts or database entries are sent. Generated answers are never published to the knowledge base.

Reports increment counts without saving visitor messages. Review flagged cards and dictionary entries first. Saving a dictionary correction resets its count.

### Independent evaluation before release

Use OWASP Top 10 for LLM Applications as the security checklist. Define separate written authorization, staging scope, test accounts, stop conditions and reporting contacts for this deployment. The TMC rules of engagement are a template only. Verify role checks, draft isolation, cloud consent, output escaping and request limits on staging.

Run python -m unittest discover -s tests -p test_culture.py for contract tests. Separately have fluent reviewers prepare held-out questions in each language with expected facts and supporting passages. Include unknowns, conflicting sources, close but different dates and paraphrases. Keep these out of approved aliases. Record question, expected answer or abstention, response, citation support and reviewer verdict. Per language, require at least 95% correct outcomes (including expected abstentions), 100% citation coverage for factual answers and at most 2% unsupported factual answers. Record sample counts and false abstentions. Treat empty samples as untested. Recheck after model or knowledge changes and resolve critical security findings before release.

Score a private review CSV with `python evaluate_answers.py reviews.csv`. Use the header `language,question,expected,actual,correct,cited,supported`. Use ctd, my or en. Mark expected and actual as answer or abstain. For answers, enter yes or no separately for factual correctness, presence of citations and whether the evidence supports every claim. Keep supporting passages and reviewer notes in additional columns. A passing small sample does not establish production accuracy.

### Tedim dictionary

Owner and Admin can add, edit, search and delete public translations under Team → Ask Zomi. Use / between equivalent terms. Changes are immediate and stored in the community SQLite backup. Matching a whole entry bypasses both models. Other questions use reviewed retrieval and optional AI fallback. Review translations with speakers before publishing. The initial terms use selected grammar glosses from dalsuum/zolai-dictionary and linked meal references. No verse alignments are imported.
