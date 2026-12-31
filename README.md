# Zomi Open Speech

**Ask Zomi** retrieves administrator-approved answers in Tedim, Burmese and English. Exact matches work offline. Ollama can select a similar reviewed question. With visitor consent, OpenRouter can generate an unreviewed answer when local lookup fails. [Review sources and configure the assistant](DEPLOY.md#public-culture-guide).

**[Voice Studio](https://voice.suum.info/#voice-studio)** runs in the same page as the volunteer dashboard. Choose Text to Speech for Tedim and Burmese playback, Speech to Text for editable Tedim transcripts, or Recordings for published samples. Studio audio is processed by the speech worker and is separate from volunteer submissions. See [deployment and resource requirements](DEPLOY.md#voice-studio).

**A community voice collection for Tedim Chin (Tiddim, Zomi · `ctd`).** Create a volunteer account on your phone or computer. Sign in to record, listen before sending and track your contributions across devices. No installation or email address is needed.

တီတိန် ဇိုမီးစကားသံ မှတ်တမ်းတင်ဖို့ စေတနာ့ဝန်ထမ်းအဖြစ် ပါဝင်နိုင်ပါတယ်။ နာမည်နဲ့ အကောင့်ဖွင့်ပြီး ဝင်ပါ။ ဖုန်းပေါ်ကနေ အသံသွင်းပြီး ကိုယ့်မှတ်တမ်းကို ပြန်ကြည့်နိုင်ပါတယ်။

**[မြန်မာလမ်းညွှန်](GUIDE-MM.md)** · [Volunteer and editor guide](CONTRIBUTING.md) · [Data and consent](DATA.md) · [VM deployment](DEPLOY.md) · [Word plan](prompts.csv)

![Illustrated mountain village at sunset](site/hills.svg)

## Join in

- **Speakers** use a name, unique username and password. Save the recovery code at registration. Sign in on any device with the same account. One speaker per account. For recordings made before accounts, select **Recorded here before accounts?** during registration.
- **Dashboard** shows your next sentence, a choice of daily goal, seven days of activity, total retained audio and recent decisions. Select a count to see matching recordings. In **My voice** you can listen, retake or withdraw.
- **[My certificate](CONTRIBUTING.md#your-certificate)** tracks your own recordings. Submit every active sentence to earn a private PDF. Download it from **My account** or verify an email address for automatic delivery when the [host enables email](DEPLOY.md#certificate-email).
- **Tedim speakers and teachers** can check [the starter sentences](prompts.csv) or propose independent, openly licensed additions. Correct the sentence before gathering more voices for it.
- **Reviewers** listen, check the exact text and accept or request a new take. Project-specific TTS training requires a separate opt-in and clean audio.
- **[Team access](DEPLOY.md#manage-access)** lets you create the first owner in the dashboard using the current admin key and a one-time VM code. The owner can select **+ Add Team Member** to invite a **Reviewer** (default), **Word Editor** or **Admin**. The owner can also revoke access and filter the activity log by person or type of work.
- **[Log Management](DEPLOY.md#manage-activity-logs)** lets the owner preview older team events, export a private CSV and clean up by date or age. Automatic cleanup keeps six calendar months by default. Choose a custom number of days or months, or turn it off. Cleanup history stays available.
- **Hosts** run the recorder on a single HTTPS domain. Share the root URL with volunteers, never a staff key. This repository contains source code and draft prompts. Existing operators should follow the [account upgrade steps](DEPLOY.md#upgrade-an-existing-collection).

The initial plan has **80 draft sentences in 8 themes**. Each sentence has a focus word. The starting goal of 5 different profiles per sentence is 400 accepted readings. The queue prioritizes sentences with fewer contributions relative to their goal. Pending clips reserve room. Only human approvals advance the goal.

To grow an existing collection, keep the original prompts active and add reviewed sentences in **Word plan**. A focus word can occur in several different sentences. Each sentence has its own progress. Import up to 400 rows per CSV, with up to 10,000 active sentences in total. Lists show 50 rows per page and search covers all pages. Upgrading preserves your collection. It does not import additional prompts.

## Prepare datasets on the same VM

Open **Team → Speech Lab ↗** as Owner or Admin to import authorized media, review transcripts and export datasets. The [Lab](Zomi-Speech-Lab/README.md) runs in the main Compose project with private storage separate from volunteer recordings.

## Run a local demo

Install Python 3.12 and FFmpeg on the host. On Ubuntu or Debian install `fonts-noto-core` for certificates with Myanmar names. The [Docker image](DEPLOY.md) includes these fonts and checks the PDF renderer at build time.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash start-local.sh
```

Visit [the recorder](http://127.0.0.1:8000/) on the same machine. [The team portal](http://127.0.0.1:8000/team) accepts the temporary key printed in the terminal until you configure the owner. A phone connecting to a remote server needs HTTPS. No paid AI API, GPU, remotely hosted fonts or third-party analytics are needed.

## Develop

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
node --test tests/*.test.cjs
```

`site/` contains the English and Burmese browser interface and microphone capture code. `server.py` handles the API, consent, review and export. `staff.py` handles team access, invitations and activity. `retention.py` manages the activity schedule, cleanup previews and private log exports. `accounts.py` handles volunteer identities, password hashing and sessions. The administrator roster links private names to speaker IDs. Reviewers and dataset exports use only the IDs. `prompts.py` validates the CSV vocabulary plan. `audio_io.py` checks short WAVs and prepares clean exports. Tests use silent fixtures and mocked successful signal checks. Always test with real native speakers on target devices before a public drive.

## Sharing

The original software and documentation use the [MIT License](LICENSE). The starter prompt table is offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credited to Zomi Open Speech contributors. A volunteer's recording has separate consent and attribution conditions. Keep recordings, keys, recovery codes, backups and exports out of Git. No recordings or model weights are bundled.
