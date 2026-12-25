# StudyVerse

**3.8.0 · Live lessons and adaptive tutoring**

[Open StudyVerse](https://studyverse.streamlit.app/) · [Release checks](https://github.com/rudrasharma26/ai-study-assistant/actions/workflows/checks.yml) · [Deployment guide](docs/operations.md)

StudyVerse turns a question, a PDF or a set of notes into a lesson and a practice plan. Quiz results guide what you revisit, exam dates guide when you study, and the mistake notebook keeps track of what you changed after a wrong answer.

![StudyVerse observatory at sunset](frontend/horizon.svg)

## Start here

1. Open [StudyVerse](https://studyverse.streamlit.app/) and choose **Explore the demo** or sign in. On **Desk**, select **Start walkthrough**. The **Getting started** page also explains where each tool lives and links directly to it.
2. Choose **Add Black holes to Library**. This prepared example includes a [NASA diagram](https://science.nasa.gov/universe/black-holes/anatomy/) link and three questions. It occupies one library slot. Reopening the example keeps your work.
3. Read the definition, select **Try the quiz**, choose an option and press **Check answer**. **Continue to Review** opens the due queue. Try a card from memory before revealing the answer. Quiz answers and card ratings count toward real progress in your current workspace.
4. **Hide tips** dismisses the invitation. **Getting started** stays available on the Desk and in the sidebar.

## Create your own lesson

Sign in and scroll to **New lesson** on Desk. Type a question, choose **Learn** for an explanation, **Revision** for a recap or **Exam** for a quiz, then select **Create lesson**. To skip AI, attach a text PDF, TXT or Markdown document and choose **Local practice**. In the demo, open **Try your own text or PDF**.

**Try an instant lesson.** Type “Define Total Internal Reflection.” and press Enter to apply the topic. Select **Save and open instant lesson** for an explanation, a worked example and three questions based on [OpenStax University Physics](https://openstax.org/books/university-physics-volume-3/pages/1-4-total-internal-reflection). This path works without an AI call. Simple requests for black holes and the three starter topics also have prepared material. Attaching a document or image hides these suggestions. In the demo the topic field is inside **Try your own text or PDF**.

**Create lesson** shows a plain-text preview of the first part of the explanation as the model writes. A draft disappears if generation fails. StudyVerse checks for an explanation, a summary and the requested number of parsed questions before saving (3 Learn, 4 Revision, 10 Exam).

### What's new in 3.8

- **Reopen saved lesson** appears on Desk when the exact topic, subject, mode and level match a lesson in your library. Press Enter after typing to check for a match. Reopening keeps your notes and grades and uses no AI. **Generate fresh copy** makes a separate lesson. Uploads and prepared examples are excluded from reuse.
- **Adapt to my quiz results** in **Discuss** is optional. The app selects a teaching instruction locally based on the current lesson’s results. A repeated miss prompts an analogy and a misconception check. Three or more correct results with no current misses prompt a challenge. You can read the instruction before sending. No scores, private corrections or student quiz responses are added to the request.
- **Generation details** on Desk shows the last eight attempts in this session with their route, time and result. Reset the history to restore the default order. No prompts or outputs are kept in this history.

Text and document requests start with `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` or `openrouter/free`. For five minutes after a text attempt, StudyVerse favors a successful route or switches away from a failing one. Images use the free pool throughout. A pool request can select the same model again.

The first attempt has 25 seconds. A stall, disconnection, incomplete response or temporary provider failure can trigger one shorter, non-streaming retry with the same input. Both attempts share a 55-second limit, excluding file processing and saving. Each uses free quota with zero price caps. Account rate limits, authentication errors and explicit refusals stop immediately. Free capacity varies and a response is never guaranteed.

If neither attempt produces a usable lesson, the topic stays in the form. You can retry later, use your own document or try the prepared walkthrough. A matching prepared lesson remains available after a timeout.

## What changed in 3.6 and 3.7

**3.6 · Study on a phone.** Below 761 pixels wide, **Home**, **Books**, **Revise** and **Tests** open Desk, Library, Review and Practice. The sidebar still contains every destination. Cards stack on smaller phones. Dictation and the focus timer have larger controls and visible keyboard focus.

Open **Appearance** in the sidebar. Try **Simplify backgrounds** to remove scenic banners and blur, **Larger study text** for reading and practice, or **Higher contrast** and **Reduce motion**. Select **Save appearance** to keep these settings in your synced workspace. Without saving, changes apply only in the current session. The demo is temporary.

**3.7 · Keep work in progress.** Open a lesson, choose **Notes**, type a sentence and leave the text field. Wait for **Unsaved draft**. Switch to Summary, then return to Notes. You can save the draft or discard it. If a recall exercise has updated the saved notes, compare both versions before replacing them.

Drafts stay in the active app session and are excluded from exports and sync. **Save notes** before refreshing, closing the tab, changing accounts or signing out. Check the sync status before switching devices.

The focus timer now stops ticking while paused or finished. It catches up after the browser sleeps and falls back to 25 minutes if its local state is damaged. These changes need no new services, model credits or database migration.

## Try Daily Orbit

1. Open **Explore the demo → Desk → Daily Orbit**. Choose **Play Daily Orbit** to draw up to five short pairs across lessons. The same date and unchanged library give you the same challenge.
2. Match each prompt. Your first finish of the UTC day counts, even if you needed retries. The result shows first-try matches, picks and your longest combo. Copy the text or choose **Download scorecard** for an illustrated SVG you can open in a browser. It contains no name, questions or answers.
3. Choose **Change round** to see the last seven days and personal bests. A full star marks a perfect day, a sparkle marks a finish with retries, and a dash marks no finish. **Remix same cards** starts free play and leaves your record intact.

Daily Orbit needs at least two eligible pairs. You can leave and resume a round within the tab. At 00:00 UTC, an unfinished challenge becomes free play. Missing a day resets your current run and keeps your best run, highest combo and total perfect days.

Daily results sync with your workspace when connected. Only the latest seven days of scores and summary counters are kept, without card references. The demo lasts for the current session. Lesson imports do not transfer personal records. The challenge runs without AI calls and leaves XP, grades, study streak rules and review dates unchanged.

## Play Orbit Match

1. Choose **Explore the demo → Rewards → Orbit Match** or open the game from the Practice test builder. Choose a subject and start with two to six pairs.
2. Pick the answer that matches each prompt with a button or its number key. Each match lights a star. Consecutive matches build a combo. A miss shows the correct pair and returns the prompt to the queue. All choices stay available through the last match.
3. Check your first-try score and best combo. **Remix same cards** shuffles the round. **Practice tricky cards** opens a graded test with only the prompts you missed.

The game uses saved questions up to 260 characters and answers up to 120, skipping repeated wording and resolving multiple-choice letters to answer text. It runs in the current session without AI calls. A round leaves scores, XP and review dates alone. Finish an active test before playing. Only submitting a separate graded test records grades.

## Earn your first badge

1. Choose **Explore the demo → View rewards → Review cards**. Reveal one answer and rate it. You’ll earn 10 XP even if you choose **Again**.
2. Open **Rewards**, choose **First light** and **Pin title**. Return to **Desk** to see your new title and progress toward level 2.
3. Try **Practice**. Complete five items, get five graded answers right or practice on three different days in a week. Each mission pays 25 XP once, automatically. Missions refresh Monday at 00:00 UTC. Every 100 XP adds a level.

The first 20 distinct questions you answer or cards you rate each UTC day earn 10 XP each. A question and its review card share one spot. A successful retry can count toward the accuracy mission and unlock **Comeback**. Repeating a correct answer adds no extra credit that day. Daily goals and review schedules still work after the XP limit. Opening a page, flipping a card or leaving an exam answer blank earns nothing.

Rewards start with your first practice in 3.3. Earlier scores stay intact. Your six collectible badges and XP stay in your workspace across weeks. Demo progress lasts for the session. Lesson imports do not transfer account rewards. [Scoring](backend/rewards.py) runs without AI calls or external services.

## Try a timed mock exam

1. [Explore the demo](https://studyverse.streamlit.app/) and open **Practice → Build a test**. Choose **Multiple choice** to try three demo questions.
2. Check **Exam readiness** for the full filtered question bank. Choose the test size, enable **Timed exam** and set a time limit between 1 and 60 minutes. Untimed practice remains the default.
3. Start the test. The countdown shows the time available per unanswered question. Use **Save and continue**, **Answer sheet** or **Save and exit** to record the current response. The clock keeps running when you leave.
4. Submit early after answering every question or let the timer expire. Compare accuracy by format, elapsed time, average time per saved answer and unanswered questions. Retry missed questions without a timer. Recent results retain pace and scores for timed exams.

### Timing and scoring

The server checks the saved deadline. Save each answer before the deadline, allowing for network delay. Text still in an unsent form cannot count. If your browser sleeps or you leave Practice, the app processes expiry when you return. A signed-in session can reopen a synced draft on another device. The demo stays in one browser session.

Unanswered questions score zero without changing earlier grades, review dates or daily activity. Written responses that need self-marking remain available after submission. Marking time is excluded from the pace report. The timer is a practice aid for individual study.

### Reading the readiness report

| Indicator | Evidence from the latest graded answer |
| --- | --- |
| On track | Correct, not due and no uncertainty recorded |
| Review | Correct but due again or marked Guess or Unsure |
| Missed / partial | Incorrect or partly correct |
| Untested | No graded answer recorded |

The report covers all matching questions before random selection. It describes your saved practice history and cannot predict an exam grade. No AI credits are needed.

## Study several documents

1. [Explore the demo](https://studyverse.streamlit.app/) and open **Sources → Try sample notes**. Alternatively, upload up to four PDFs, TXT or Markdown files and choose **Read documents**.
2. Review the summary for each document. Select **carbon** under **Words in common** or enter **How does photosynthesis affect carbon dioxide?** and press Enter.
3. Expand a citation such as **D2 · block 1** to read nearby text. D1 and D2 follow the displayed file order. PDF references use page numbers and text references use 3,000-character blocks.
4. **Download cited notes** or **Save as lesson** to keep the selection and practice with fill-in-the-gap questions. Clear the question to save the broader summary.

Sources ranks sentences on the app server using recurring words and query overlap. It shows excerpts with normalized whitespace and can miss synonyms, incomplete sentences and text across block boundaries. A match alone does not establish that a claim is true. It makes no AI requests.

The combined limit is 8 MB. Each PDF can have up to 40 pages with selectable text. Extraction keeps up to 12,000 characters per page. TXT and Markdown files accept up to 120,000 characters each. Leaving Sources clears the working set. Saved lessons, downloads and study packs include selected quotes and document numbers, so review them before sharing. Keep your own mapping of document numbers to filenames.

## Try a guided session

1. [Open StudyVerse](https://studyverse.streamlit.app/) and choose **Explore the demo**. On the Desk, select **5 min**. The demo has a computer science exam in five days.
2. Open **Why this plan?** to see the checkpoint topics. Choose **Start session** and explain the main idea before revealing the recap.
3. Select **Start recall** and try the warm-up from memory. Reveal the answer, then choose **Start checkpoint**. The warm-up and checkpoint use different question IDs.
4. To test adaptation, choose **A** on the binary search question, mark **Sure** and save. Enter **7** on the second question and submit. Only the two graded answers count toward the goal.
5. Choose **Back to desk**. The plan now highlights a confident miss. Open **Progress → Focus → Practice weak spots**, retry with **B**, then submit. Return to **Focus** to see the corrected answer.

Use **Save and exit** to pause a guided session. **Resume test** returns to the same step. Demo work stays in that browser session. Signed-in work uses the existing encrypted practice draft.

### How the plan adapts

The coach uses your workspace on the app server. It makes no AI requests. Only questions due today or earlier qualify. Exams today or tomorrow take priority, followed by misses, confidence, repeated mistakes, upcoming exams and review history. It reserves the first ranked question for the checkpoint. A previous mistake can bring up a reflection prompt, your correction and a relevant lesson section.

| Time available | Warm-ups, up to | Graded questions, up to |
| --- | ---: | ---: |
| 5 minutes | 1 | 2 |
| 10 minutes | 2 | 5 |
| 20 minutes | 3 | 10 |

Times are estimates. The plan respects rest days, the remaining planner capacity and the daily practice goal. If the focus lesson has no other eligible questions, recall is skipped. Warm-ups leave grades and review dates alone. **Daily mix** remains a separate option. Manual retries from **Focus** can include correct guesses before their due date.

The focus report uses the latest grade for each attempted question. A correction means a previously missed question was answered correctly. These counts describe practice history and do not predict an exam score.

## Print a practice exam

The paper builder, reading controls and workspace recovery work without model credits.

1. Choose **Explore the demo → Practice → Printable exam**. Finish any active test first.
2. Use the first five questions or choose up to 20 in print order. Filter by subject, question type or missed and partial answers. Shuffle if you want a different order.
3. Choose A4 or Letter, set the writing space and select **Prepare paper**.
4. Check the preview. Download **Worksheet** and **Answer key** separately. Each new set has a matching code on both files.

Printing leaves scores, goals and review dates unchanged. PDF works for shorter sets with supported characters. For longer papers or other scripts, open the printable HTML file in a browser and print or save as PDF. Review the questions for accuracy and personal details before sharing. The files omit private note fields and previous responses.

## Adjust the reading experience

Open **Appearance** in the sidebar to adjust reading settings and optionally save them. Keyboard focus has a two-tone outline. The lesson tabs and paper controls wrap on narrow screens.

## If sync pauses

Keep the tab open. Download your workspace and copy any unfinished edits separately. **Compare cloud copy** lists lessons unique to each copy and those that differ. Confirm only after saving what you need. **Load cloud copy** replaces the current tab after a second check. If either copy changed, compare again.

To recover missing lessons from your download, use **Library → Study packs → Import lessons**. Existing lesson edits, settings and test drafts require separate attention. See the [recovery guide](docs/operations.md#storage-and-recovery).

## Build a deck in a minute

1. [Open StudyVerse](https://studyverse.streamlit.app/) and choose **Explore the demo → Library → Build a deck**.
2. Choose **Try a sample deck** to load five space terms. Move the preview slider to check each card and its answer, then select **Save deck · 5**.
3. Select **Flip card** or press Space. Choose **Mark for practice** on the first answer and **Got it** on the rest.
4. Select **Practice marked · 1** to take a test on that one card. You can also use **Flip marked again** for another ungraded pass.

For your own deck, enter a name and paste two columns from a spreadsheet without the header row. You can also type one pair per line like this.

```text
Orbit | Path an object follows around another body
Eclipse | Event when one body blocks light from another
Nebula | Cloud of gas and dust in space
Light-year | Distance light travels in a year
```

- **Swap front and back** changes the direction before saving. Use 1–30 distinct prompts and up to 700 characters per side. A tab takes precedence over a pipe.
- **Written** uses the back as the reference answer. **Multiple choice** needs at least four pairs with distinct answers. The three alternatives come from your other answers. Preview them to check that only one fits.
- **Flip cards** works in existing lessons with quiz questions too. Marks and unfinished drafts last in the current session. Restarting or shuffling resets marks. Flipping leaves grades, daily goals and review dates unchanged. Graded practice uses the normal scoring and review schedule.
- A saved deck takes one library slot and works with Review, Planner, tests and study packs. The demo expires with the session. Download a private backup to keep it or sign in before creating a deck for cloud sync. Deck building and flipping use no AI calls.

## Try the confidence report

Two answers can earn the same score even when one was a guess. Rate your confidence before checking an answer to see which questions deserve another look.

1. [Open StudyVerse](https://studyverse.streamlit.app/) and choose **Explore the demo**. Open **Binary search → Test yourself**.
2. On the first question, choose **A** and **Sure**. Select **Check answer → Confidence report**. The question appears under **Confident misses**.
3. Select **Retry confident misses**, choose **B** and **Guess**, then **Save and continue → Submit test**.
4. Open **Confidence report** again. The question now appears under **Correct guesses**. Use **Check guesses** to try explaining why the array has to be sorted.

Ratings are optional on lesson quizzes and practice tests. Choose **Guess**, **Unsure** or **Sure**, or select the same rating again to clear it. The report and retries use no model calls.

- **Progress → Confidence** compares accuracy for each rating, across all subjects or one subject. It counts each question once, using its latest graded answer. An unrated retry removes the previous rating. A flashcard review leaves it alone.
- **Confident misses** includes partial and incorrect answers marked Sure. **Correct guesses** includes fully correct answers marked Guess. Preview and retry up to 20 questions at a time. A saved test must be finished or discarded first.
- **Test results** show the ratings from that test. A saved draft affects the report only after all answers are graded. Ratings never change a score or review date. Graded retries update both as usual.

## Try a study pack

1. [Open StudyVerse](https://studyverse.streamlit.app/) and choose **Explore the demo → Library → Study packs**.
2. Turn on **Try sample pack**. Preview [three probability lessons](assets/probability.json) with nine questions on dice, conditional probability and drawing without replacement.
3. Select the lessons you want and add them to your library. Open **Why seven beats two** to try the first quiz. Importing the same pack again skips matching material.

The demo lasts for one session. Creating, previewing and importing packs use no model calls.

| File | How to make it | What importing does |
| --- | --- | --- |
| Study pack | **Library → Study packs → Create a pack** | Adds the selected material with fresh progress. Notes, chats, grades, confidence ratings, review dates and corrections stay out. |
| Private backup | **Download workspace** under **Account** or **Demo options** | Recovers missing lessons with notes, discussions, saved excerpts, bookmarks, grades, confidence ratings, corrections and review dates. Skips existing lesson IDs. |

Upload trusted StudyVerse JSON files up to 8 MB under **Import lessons**. Both paths preserve existing lessons, tests, exam dates, settings and activity totals. The 4 MB encrypted workspace limit still applies to synced accounts.

**Keep workspace downloads private.** Before sharing a pack, use **Inspect file contents** to review each lesson. Packs include titles, subjects, levels, study modes, answer keys and custom flashcards. Lesson text can quote uploaded sources.

## Try the notebook in a minute

1. [Open the demo](https://studyverse.streamlit.app/) and choose **Explore the demo**. Open **Binary search** and select **Test yourself**.
2. Choose **A** on the first question, then **Check answer → Review mistake**. The example asks when it is safe to discard half an array.
3. Open **Reference and lesson**. Choose **Concept gap** and save a correction such as “Check that the array is sorted before discarding half.”
4. Select **Retry question**, choose **B**, then **Save and continue → Submit test → View notebook**. The question moves to **Recovered** and keeps your note.

This walkthrough needs no account, API key or model request. Demo changes expire with the session. Sign in to sync your workspace across devices.

## Learn from a missed question

**Mistakes** collects incorrect and partial answers from lesson quizzes and finished tests. Repeated misses appear first. Filter by subject or reason, search questions and notes, then retry one question or practice a page of up to five. **Export notes** downloads every matching entry as plain text, including references and personal corrections.

- A correct graded retry moves the question to **Recovered**. A later miss brings it back. Rating a flashcard changes its review date only.
- **Reference and lesson** suggests a reading section using shared words in the question, reference and lesson. Check suggested passages against your sources.
- Corrections are optional, up to 400 characters each. Save before switching questions. Clearing a note and saving removes its text. Deleting a lesson also removes its notebook entries.
- Workspaces created before 2.4 contribute one recorded miss for each latest incorrect or partial grade. Earlier attempts cannot be reconstructed.

## Practice across lessons

Start **Daily mix** from the desk for up to five due questions. The mix puts misses first and alternates between lessons. It shrinks to fit the remaining daily goal. For a custom mock exam, open **Practice**, pick subjects and a question type, then select up to 20 questions.

Flag uncertain answers and edit them on the answer sheet. **Save and exit** keeps one unfinished test in the workspace. After submission, multiple-choice and exact answers are checked locally. Compare other written answers with their references and mark them yourself. Finishing updates the review schedule and records each question once. Retry misses, explore results by subject, or download the correction sheet before completing another test.

## Plan your week

Open **Planner → Study days** to save your daily limit and weekly rest days. Set one exam date per subject in **Exam dates**. The seven-day view uses UTC. Select a date to see its lessons and exam reminders. The planner counts completed answers and reviews against today's limit. It schedules each pending question once, reserves places for upcoming exams through the exam day, and can move reviews earlier for those exams. It suggests a higher limit only when the new limit fits the outstanding work.

**Start plan** opens today's scheduled questions in batches of up to 20. **Targeted practice** is optional extra practice for a single subject, starting with missed and partial answers, then untested questions. Both use your existing questions, support saving and resuming, and need no AI requests. Your calendar download is a snapshot. Export it again after schedule changes.

## What you can do

| Area | Workflow |
| --- | --- |
| Desk | Play Daily Orbit or resume a round. Start a guided session or a daily mix. Create a lesson from a topic, speech, an image, a text PDF, TXT or Markdown. Choose Learn, Revision or Exam mode. |
| Sources | Compare documents, check cited excerpts and save selected passages as practice. |
| Guided reader | Resume at your last section, jump through the outline, or test your memory with the lesson hidden. |
| Focus timer | Choose a 5, 15, 25 or 45 minute session from the sidebar. The countdown runs in your tab. |
| Quiz | Choose a round length under **Quiz settings**, shuffle the deck, retry misses or show all answers for revision. Each check updates the saved grade and review date. Round order is session-only. |
| Appearance | Choose a sky, adjust glow, simplify backgrounds and save reading preferences. |
| Library | Build flashcard decks, organize lessons by subject, search notes and conversations, mark favorites, export text or PDF. |
| Practice | Combine subjects in a timed or untimed mock exam, flag answers, resume a saved test and export a correction sheet. |
| Mistakes | Track repeat misses, write corrections, retry selected questions and revisit recovered answers. |
| Review | Practice missed questions, write your own flashcards and rate recall. |
| Planner | Set exam dates and a daily card budget. Download a seven-day calendar file. |
| Rewards | Track three weekly missions, collect six permanent badges and pin a title to the Desk. |
| Progress | Find weak spots by lesson, retry mistakes and guesses, check weekly activity and compare confidence with accuracy. Change the daily practice goal in Account. |
| Compare | Generate a side-by-side explanation, decision guide and export. |

## Wider beta

The automated checks include printable file contents, concurrent saves, backup imports and a fresh-session note read using a simulated account and an in-memory database transport. Before inviting a wider group, verify real Google sign-in and persistence with a dedicated test account, then gather feedback from students using their own materials.

## Local development

Use Python 3.11 or later. The demo runs without credentials.

```sh
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS or Linux
# source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m streamlit run app.py
```

For a separate development environment, copy [.streamlit/secrets.example.toml](.streamlit/secrets.example.toml) to `.streamlit/secrets.toml`. Follow the [deployment guide](docs/operations.md) for Google, Supabase and OpenRouter. Keep secrets out of Git.

```sh
ruff check .
ruff format --check .
python -m pytest -q
node --test tests/voice.test.mjs tests/countdown.test.mjs tests/timer.test.mjs  # Node 22.12+
```

Tests use simulated identities, HTTP transports and model replies. They exercise the real Streamlit widgets and Supabase client without sending study data to external services.

## Design

The Streamlit interface delegates scheduling, grading and persistence to separate Python modules. The notebook and planner use the same lesson IDs and question indices as Practice, so a retry updates the original question.

- [Multi-document study](backend/research.py) ranks each document independently and keeps each excerpt tied to its page or text block.
- [Daily coach](backend/coach.py) ranks due cards and builds a bounded session. The [session interface](frontend/coach.py) uses existing practice drafts, mistake records and lesson content.
- [Printable exams](backend/worksheets.py) render a single ordered selection into separate question and solution files. The [paper builder](frontend/printing.py) keeps downloads in the active session.
- [Recovery comparison](backend/recovery.py) compares lessons by ID. Switching copies requires a fresh read and an unchanged preview.
- [Deck builder](backend/decks.py) checks pasted pairs and builds regular lessons with stable answer keys. The [card player](frontend/cards.py) passes marked question references to the existing practice engine.
- [Confidence reporting](backend/confidence.py) groups the latest graded questions or a completed test by rating. It reuses question references to build practice sets without copying submitted answers.
- [Study packs](backend/transfer.py) validate versioned JSON, export only selected material fields and build a separate workspace for a single save. A failed save leaves the current library in place.
- [Mistake notebook](backend/notebook.py) derives open and recovered entries from grades and compact per-question history. It stores no extra copy of submitted answers. Corrections stay out of model prompts.
- [Practice engine](backend/exams.py) separates draft answers from completed grades and keeps a correction sheet for the latest test.
- [Session boundary](frontend/session.py) separates guest data from authenticated sessions and reports sync failures.
- [Learning engine](backend/learning.py) schedules recall at 1, 3, 7, 14, 30 and 60 days. Repeating a correct answer on the same day cannot accelerate the schedule. The [planner](backend/planner.py) budgets upcoming work in UTC.
- [Source processing](backend/sources.py) ranks overlapping excerpts locally, preserving page or block references. Local practice produces extractive summaries and fill-in-the-gap questions. AI mode can discuss retrieved passages and analyze images.
- [AI gateway](backend/ai_handler.py) uses free-only models and [OpenRouter's free model pool](https://openrouter.ai/docs/guides/routing/routers/free-router) with [zero price caps](https://openrouter.ai/docs/guides/routing/provider-selection). No paid fallback or model requests on page navigation. Image analysis depends on compatible free models.
- [Dictation](frontend/voice.js) uses the [browser speech API](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition). Audio may be sent to the browser's recognition provider. Only confirmed text enters the topic field. If unavailable, use keyboard dictation in the same field. No OpenRouter audio request is made.
- [Persistence](utils/storage.py) uses encrypted, per-account snapshots with optimistic concurrency. The first load imports previous topics, favorites and streaks without updating the original row.

## Data and limits

The hosted app is designed for individual study. Each workspace holds up to 20 subjects, 40 lessons and 12 exchanges per lesson, with a 4 MB encrypted snapshot ceiling. Each save writes a complete snapshot. Workspace and notebook downloads contain private text. Keep them out of public repositories. An institutional deployment would benefit from separate relational records and a review of access policies, retention, key rotation and provider terms.

AI answers and citations can be wrong. Local written-answer scores estimate similarity. Verify important material against your course sources. Text export preserves Unicode. Lesson PDFs use Latin-1 fonts. Printable exams offer HTML for full Unicode text.

Built by [Rudra Sharma](https://github.com/rudrasharma26).
