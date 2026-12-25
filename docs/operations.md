# Deployment and recovery

## Environment

The public deployment tracks `main` and runs `app.py`. The local demo has no database dependency. For a new environment, create a separate Google web OAuth client and dedicated Supabase project. Use [schema.sql](schema.sql) only for an empty project. Existing installations use the original `devices` table without a migration.

Configure the values from [the example](../.streamlit/secrets.example.toml) in Streamlit Secrets. Keep the Supabase credential on the server. A new project should deny direct access to anonymous and authenticated clients. Google sign-in identifies the user to Streamlit. It does not create a Supabase user token.

| Setting | Placement |
| --- | --- |
| `OPENROUTER_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY` | Root of the TOML file |
| `cookie_secret`, `redirect_uri` | `[auth]` |
| `client_id`, `client_secret`, `server_metadata_url` | `[auth.google]` |
| `WORKSPACE_SECRET` | Optional root key. Use a separate, randomly generated secret before first use in a new deployment. |

Register the exact callback in the Google client that matches the deployed client ID. Local development uses `http://localhost:8501/oauth2callback`. Production uses `https://studyverse.streamlit.app/oauth2callback`. See [Streamlit login](https://docs.streamlit.io/develop/api-reference/user/st.login).

## Storage and recovery

A new record uses an `sv2:` prefix and a digest of the normalized login email. The username column holds a revision token. The history array holds one authenticated Fernet ciphertext. Keys are derived per account via HKDF. The server can decrypt these records. Protect the server secrets and database access separately.

**Keep the encryption secret stable.** Without an explicit workspace secret, the existing cookie secret provides key material. Before rotating that cookie secret, preserve its original value in the root `WORKSPACE_SECRET` setting. Changing or losing the workspace secret makes existing snapshots unreadable. Back up the key separately from the database. Test recovery in an isolated environment.

The legacy account row remains intact for rollback. Old history, favorites and visit streaks are imported on first use. Clearing the current workspace history does not erase legacy rows or previous exports. To fulfill account deletion requests, the operator must address both records and any applicable backups. The app no longer sends analytics to a Google Form.

A failed read cannot trigger a write to an empty workspace. During outages users can choose a temporary session. A save with an outdated revision pauses sync and offers a JSON download. Save that copy before refreshing. Workspace downloads contain private plaintext. Never post them in issues.

When a save fails, download the workspace and copy unfinished drafts before leaving the page. Retry a transient failure. If another session saved first, use **Compare cloud copy**. The comparison reads the account again without writing or merging. It lists lesson titles on each side and flags differences elsewhere in the workspace. If the record is missing or unreadable, keep the tab open. After saving any local changes separately, confirm and choose **Load cloud copy**. The app checks both copies again before replacing the tab. If either changed, compare again.

After sync resumes, use **Library → Study packs → Import lessons** to preview a trusted version 1 workspace download up to 8 MB. Select missing lessons and confirm the import. Existing lesson IDs are skipped, so reconcile edits to existing lessons manually. Tests, settings, activity and exam dates remain unchanged. Recovery uses the current schema and requires no migration. If a save is unconfirmed, refresh and check the library before retrying. Choose fewer lessons if the encrypted workspace exceeds 4 MB.

## Verify a deployment

Keep the release number in the README and the About menu. Edit dependency files only when package requirements change. [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) watches these files and can reinstall packages after a change.

Check the main commit and GitHub Actions, then verify the About menu and a new feature in a fresh public session. If the previous version persists, confirm the source link points to the intended branch and entry point. Use the owner dashboard to inspect deployment logs before considering a reboot. Save any work in progress first. Never paste private logs or secrets into an issue.

## Release checklist

1. Run lint, formatting checks and tests from a clean checkout. Public-repository CI repeats the checks. Private-repository runs are disabled to avoid introducing hosted runner charges.
2. Check **About** for release 3.8.0 and run these demo checks. Use a fresh session for each walkthrough.

   - Try the [instant lesson](../README.md#create-your-own-lesson) on total internal reflection. Reopen it and check that the library contains one copy. Use the automated timeout tests to verify cancellation on both attempts without spending model requests.
   - Follow [Start here](../README.md#start-here) through the first quiz answer and Review. Reopen the walkthrough and verify the example appears only once. Run the generation tests with simulated empty and truncated replies.
   - At 390 px, use all four shortcuts. At desktop width, confirm that only sidebar navigation remains. Check keyboard focus, larger text, simplified backgrounds, high contrast and reduced motion.
   - Follow the [draft walkthrough](../README.md#what-changed-in-36-and-37). Verify that unsaved text survives navigation, discard restores the saved version and a changed note requires explicit replacement.
   - Start and pause the focus timer. Change the duration and check reset. Test dictation fallback with microphone permission denied.
   - [Daily Orbit](../README.md#try-daily-orbit) should keep its score after a remix. Check the scorecard for private text. [Orbit Match](../README.md#play-orbit-match) should send only missed prompts to practice.
   - [Earn a badge](../README.md#earn-your-first-badge), pin First light and verify that revisiting Rewards leaves XP at 10.
   - In a [timed exam](../README.md#try-a-timed-mock-exam), save one answer and let the timer expire. Only saved answers count toward the goal. Blanks score zero. Check Daily Mix pause, resume and submit.
   - Check [source citations](../README.md#study-several-documents), an unrelated query and saving to the library. Check matching codes and separate answers in [PDF and HTML](../README.md#print-a-practice-exam).
   - Check a confident miss in a [guided session](../README.md#try-a-guided-session), retry and check the [confidence report](../README.md#try-the-confidence-report). Verify that flipping a [deck](../README.md#build-a-deck-in-a-minute) leaves the goal unchanged before submitting marked cards.
   - Repeat a [pack import](../README.md#try-a-study-pack) and check duplicate handling. Confirm that [notebook corrections](../README.md#try-the-notebook-in-a-minute) survive recovery. In Planner, change the daily limit and rest day, check seven totals, start a scheduled test and download the calendar.

3. In a fresh browser, verify that Google sign-in points to the production callback. Test a complete sign-in with a dedicated test account and confirm that a saved note reopens after a new session.
4. For a live check, use a test account and create lessons on unfamiliar topics in Learn, Revision and Exam. Verify the saved content and quiz counts (3, 4 and 10). This uses free quota. Check the streaming preview, then return to Desk and inspect Generation details. Enter the same topic and reopen the saved lesson without another attempt. Test the optional teaching instruction in Discuss after a missed question. The route history resets with the session. A listed free model can still have unavailable providers.
5. If free models are unavailable, use a starter lesson or local practice. Check the provider status and key permissions before retrying. Keep price ceilings in place.
6. If a release must be rolled back, revert its commit on main and redeploy. Version 2.7 reads the same workspace schema as 2.9. For older versions, check compatibility with encrypted rows, inference pricing and logging before rolling back.

The optional planner settings store a daily limit and weekly rest days alongside existing workspace data. Schedules are recalculated on demand. An encrypted workspace can hold one unfinished test with saved responses, the last completed correction sheet and up to 12 score summaries. No schema migration is required. Deleting a lesson removes its unfinished questions and clears a last correction sheet that includes it. Aggregate scores remain. The downloadable correction sheet contains plain text answers. Keep it private.

## Timed exams

No new service, secret or database migration is required. The optional timer on a saved practice draft stores a server deadline and time limit in seconds. The browser displays the countdown and requests a check at zero. The app also checks expiry on entry to Practice and before accepting answers. Disconnected sessions have no background worker. A return after expiry locks saved answers, with written marking still available. Keep host clocks synchronized. An older deployment will ignore the deadline, so let active timed exams finish before rolling back.

## Adaptive daily sessions

Version 3.0 uses the existing encrypted practice draft. No migration, model key, scheduled job or new secret is required. The optional `guide` stores the recall step and warm-up references. The draft includes the previous grade for each checkpoint item. A new session never overwrites a draft. If the lead lesson is removed, any remaining checkpoint answers move to a regular answer sheet. A rollback to 2.9 can resume the checkpoint as ordinary practice but skips the guided introduction.

To check persistence with a test account, start a session with a warm-up, pause at recall and sign in again in a fresh browser session. Verify the same recall prompt and unchanged activity totals. Submit the checkpoint and confirm one grade per question. Set today as a planner rest day and verify that the Desk stops suggesting a guided session. Manual practice remains available.

## Printable exams and recovery drills

The 2.8 and 2.9 features require no database migration or new secrets. Install the pinned ReportLab dependency with the other requirements. The app generates files in memory. A paper is limited to 20 questions. HTML remains available when a PDF font would drop text or the set exceeds the PDF length budget. Test a multilingual paper with the target browser and installed fonts.

Use a disposable account for recovery testing. Open two tabs on one lesson. Save a note in the first and favorite the lesson in the second. The second tab should pause sync. Back it up and compare. Save another edit in the first tab, then try to switch in the second. Check that it requires another comparison. Confirm the latest copy and reopen the note in a new session. Automated tests use a simulated account and an in-memory HTTP transport. They do not exercise the live Google callback or deployed database permissions.

## Deck builder

Version 2.7 stores a deck as a regular lesson with a quiz. There is no database migration or model dependency. The server parses pasted text. A confirmed save includes both sides and all generated choices. Those fields also appear in shared study packs. Keep personal or sensitive details out of shared decks.

Drafts and ungraded marks are session-only. Graded tests use the existing saved-test slot. If a save is unconfirmed, keep a copy of the source pairs before refreshing and check the library before retrying. Earlier app versions can read saved decks as lessons.

## Confidence ratings

Version 2.6 stores an optional `confidence` map on each lesson, keyed by the same question indices as `results`. Test drafts and the last correction sheet keep their own per-answer ratings. A completed test updates the lesson only after all grades are available. A new unrated grade clears that question's previous rating. Older records work without migration or invented ratings.

Personal workspace downloads include these ratings. The downloadable correction sheet includes ratings next to answers. Shareable study packs omit them. If rolling back to 2.5, keep backups created by 2.6 until the newer importer is available again. The 2.5 file validator rejects unknown lesson fields.

## Mistake notebook

Version 2.4 adds an optional `mistakes` map inside each lesson. No schema change or bulk backfill is necessary. Only a previous incorrect or partial grade can seed a legacy entry. Previously corrected attempts have no stored history to import. The notebook derives recovery status from the current grade. A new miss reopens the question without erasing the personal correction. The notebook export includes all matching records, even those outside the visible page.

## Data sent to providers

Sign-in uses Google. Supabase receives the encrypted workspace and record metadata. A model action sends the relevant prompt and optional media to OpenRouter and its selected model provider. Follow-up prompts include lesson context, relevant saved excerpts and up to four prior exchanges. When adaptive tutoring is enabled, the app adds a teaching instruction chosen locally from quiz performance. Notes are not included unless the user explicitly pastes them. Local practice runs on the Streamlit server. File bytes are not saved in the database, but excerpts and generated content can be saved with the lesson.

For memory control the app limits individual inputs to 8 MB, PDFs to 40 pages, extracted text to 12,000 characters per PDF page, text files to 120,000 characters, and images to 16 megapixels. Retrieval selects up to 14,000 characters per lesson. Scans need image input. Do not upload confidential or regulated data.
