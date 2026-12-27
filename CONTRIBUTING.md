# How to help

## Read a sentence

1. Open the project's deployed address. Select English or မြန်မာ. Choose **Create a volunteer account**. Enter your name, an available username and a password of at least 15 characters. Save your username and recovery code privately, then sign in. People sharing a device should sign out between speakers.
2. In **Record**, the underlined word is the collection target. Read the **whole sentence** once, without adding your name or emphasizing the target. In **Word list** you can select a topic or search for a word.
3. Find a quiet place. Hold the microphone about a handspan away. Tap the microphone, allow access, wait for the recording indicator, speak and tap stop. The maximum is 14 seconds.
4. Listen through the clip. Retake if you miss a word, hear background music or catch another person speaking. Before submitting, read [how your recording may be used](DATA.md). You can practice locally without sharing.
5. Check **My voice** for review status, retake requests or removal. Select your initials at the top to change your name, daily goal or password, or sign out. Use **Forgot password?** with your username and recovery code. A reset consumes that code, generates a replacement and signs out all sessions. There is no email reset.

**Earlier recordings.** When you register, expand **Recorded here before accounts?** and select the earlier profile on this browser only if it belongs to you. If you switched devices, use your old 43-character code instead. This is a one-time link and preserves your speaker ID. A new account without this selection starts empty. For help contact the project privately. Never send credentials or recovery codes.

**Progress.** The dashboard groups your current recordings by the local date on your device. A submission can be approved, waiting for review or awaiting a retake. The daily goal, activity graph and total audio count retained clips only. Withdrawn or rejected audio does not contribute. A replacement updates the same prompt. The daily goal never limits contributions.

## Your certificate

Open your initials → **My account → My certificate** to check progress. Check the spelling of your profile name before your final recording. Submit a reading for every active sentence. Your own waiting and approved clips count once per sentence. Retake requests, withdrawals and paused sentences do not count. If another speaker filled the last place for a sentence you still need, ask the admin to raise its **Speaker goal**.

After the final submission, choose **Download PDF**. You can also return to **My voice → View certificate**. Your certificate keeps its original sentence count, issue date and unique ID even if you change your name, remove clips or the word plan grows. Reviewers still check each clip separately for release.

To correct the name, choose **Edit volunteer name → Save changes** on the certificate or edit **Volunteer name** in **My account**. Enter the name you want printed. Keep email addresses in the separate delivery field. If an email address was saved as your name, the app holds downloads and queued delivery until you correct it. Your recordings and certificate remain in place. Download a fresh PDF after saving. For a previously emailed certificate, choose **Email the PDF again** for an updated attachment. A name correction alone does not send a second copy.

For an emailed copy, enter your own Gmail or other email address in **My certificate** if delivery is enabled. Select **Send verification code** and enter the six digits from your inbox within 10 minutes. Once verified, the app sends the PDF when you finish, or immediately if you already finished. **Check delivery** shows the latest status. Check spam before requesting another copy. **Remove email** clears the address from your account. You never need to give the site your mailbox password.

## Join the team

Ask the project owner for a personal invitation. Open `/team`, select **Activate account** and enter your team username and one-time code within 24 hours. Set your own password of at least 15 characters, then sign in. Never post a code or password to an issue. The owner can [assign a role and review activity](DEPLOY.md#manage-access). Use your own account for each decision.

## Check the language

The first 80 examples are draft material. A native Tedim speaker should review the complete list before a public recruitment drive. Do not assume every speaker who identifies as Zomi uses the same variety. This collection is specifically for Tedim/Tiddim Chin.

For an existing issue, use **Report** in the recorder, or open a GitHub issue with the word, sentence and a proposed correction. Do not post an audio clip or speaker information in an issue.

## Add a word

1. Sign in at `/team` as an owner, admin or word editor and choose **Word plan → Add word**.
2. Enter a **Focus word** and a short, natural Tedim **Sentence** that includes it as a whole word. Volunteers read the entire sentence.
3. Choose a **Topic** and a **Speaker goal** (1–500, default 5). Confirm you can share the sentence for training and public release under CC BY 4.0, then select **Add word**.

The new draft is available for recording right away. The first approved clip verifies the sentence. **Add another word** keeps the topic and goal and clears the text and permission checkbox. To correct an existing active word, use **Edit**.

## Add multiple words

Choose **Word plan → Add original prompts (bulk CSV)** to paste or upload a UTF-8 table. Use this exact header. The first row below illustrates the format. It is already in the starter list.

```csv
topic,word,text,goal
greetings,dam,Na dam hiam?,5
```

- Topics are `greetings`, `home`, `food`, `time`, `travel`, `nature`, `learning`, `numbers` and `other`.
- Choose one focus word per sentence. It must appear as a complete word. You can reuse it in another sentence. Active sentences must be distinct, even after ignoring capitalization, extra spaces and sentence punctuation. Use a short natural sentence, at most 18 words and 125 characters. Spell out numbers. Avoid personal details, songs, copied books and unlicensed translations.
- Each sentence has its own goal from 1 to 500 profiles. Choose useful everyday words, questions, various syllable endings, vowel patterns, natural contrasts and speaker-selected spelling. Record spelling conventions and where the prompts originated. Avoid claiming phonetic coverage from a word count alone.
- Only submit original text you can distribute under CC BY 4.0. Quote CSV fields that contain commas. Import up to 400 rows per batch and keep at most 10,000 active sentences. Check each batch with a native speaker first. Drafts become available for recording immediately. Keep previously recorded prompts active to retain their eligible clips in exports.
- Editing `prompts.csv` changes the first seed for **new databases**. On an existing installation, use the single or bulk controls in **Word plan**. A batch is accepted as a whole or rejected. The coverage CSV includes extra reporting columns and is not an import file.

## Correct a word or sentence

Sign in at `/team` as an owner, admin or word editor. In **Word plan**, find the current prompt and choose **Edit**. Change **Focus word**, **Sentence** or both, then choose **Save changes**. The focus word must appear as a whole word in the sentence. Check that the phrase sounds natural to a Tedim speaker.

- Changing only the focus word keeps the sentence, recordings and approvals together.
- Changing the sentence creates a new draft with the same topic, goal and active or paused state. It starts at zero recordings. When there are approved or pending clips, check the counts and confirm before saving. The first approved reading verifies the new sentence.
- Only one version of a revised prompt may be active at a time. Find the original under **Paused**. Its recordings retain the original text and stay out of future exports while paused. If a recording arrives or someone updates the row while you edit, close the editor, refresh and check the latest counts before trying again.

## Review clips

Sign in at `/team` as a reviewer, admin or owner. Play the recording to the end. Check the exact spelling, natural phrasing, matching speech, a single adult voice, permission, absence of music and privacy. The first approval also verifies the sentence. If in doubt, do not approve.

- **Approve STT** for clear, accurate speech.
- **STT + TTS** only with specific project consent, low noise, no strong echo, a consistent voice, clean starts and complete endings. The automatic format and level gate cannot verify the speaker or text.
- **Request retake** for an incorrect reading, an interrupted word or background noise. This removes the stored audio and shows a reason to its contributor.
- If the wording itself is wrong, ask an admin to correct it in **Word plan → Edit**. Use **Pause** while the team decides on the wording. A retake request deletes the audio, so reserve it for a problem with the recording.
- Never use the staff portal to share raw files. A maintainer should review the final release separately.

## Code contributions

Keep the public volunteer flow simple and mobile-friendly. Include tests for consent, privacy, prompt matching and export changes. Use a test database. Never commit local keys, contributor codes or recordings.
