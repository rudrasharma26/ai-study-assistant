# StudyVerse

[Open StudyVerse](https://studyverse.streamlit.app/) · [Release checks](https://github.com/rudrasharma26/ai-study-assistant/actions/workflows/checks.yml) · [Deployment guide](docs/operations.md)

StudyVerse turns a topic or course material into a personal study plan. Each lesson has a quiz, a notebook and a follow-up conversation. A missed question becomes a review card, and an upcoming exam can bring a review forward.

![StudyVerse observatory at sunset](frontend/horizon.svg)

## Try it in a minute

Choose **Explore the demo**. Open **Binary search**, turn on **Recall mode**, and explain the idea without looking. Compare it with the section and save your version to Notes. Answer the first quiz question, and switch to **Review**. Rate a card, then open **Planner** to see when it returns. No account or model request is needed. Demo changes expire with the session.

## Practice across lessons

Start **Daily mix** from the desk for up to five due questions. The mix puts misses first and alternates between lessons. It shrinks to fit the remaining daily goal. For a custom mock exam, open **Practice**, pick subjects and a question type, then select up to 20 questions.

Flag uncertain answers and edit them on the answer sheet. **Save and exit** keeps one unfinished test in the workspace. After submission, multiple-choice and exact answers are checked locally. Compare other written answers with their references and mark them yourself. Finishing updates the review schedule and records each question once. Retry misses, explore results by subject, or download the correction sheet before completing another test.

## Plan your week

Open **Planner → Study days** to save your daily limit and weekly rest days. Set one exam date per subject in **Exam dates**. The seven-day view uses UTC. Select a date to see its lessons and exam reminders. The planner counts completed answers and reviews against today's limit. It schedules each pending question once, reserves places for upcoming exams through the exam day, and can move reviews earlier for those exams. It suggests a higher limit only when the new limit fits the outstanding work.

**Start plan** opens today's scheduled questions in batches of up to 20. **Targeted practice** is optional extra practice for a single subject, starting with missed and partial answers, then untested questions. Both use your existing questions, support saving and resuming, and need no AI requests. Your calendar download is a snapshot. Export it again after schedule changes.

## What you can do

| Area | Workflow |
| --- | --- |
| Desk | Start from a topic, speech, an image, a text PDF, TXT or Markdown. Choose Learn, Revision or Exam mode. |
| Guided reader | Resume at your last section, jump through the outline, or test your memory with the lesson hidden. |
| Focus timer | Choose a 5, 15, 25 or 45 minute session from the sidebar. The countdown runs in your tab. |
| Quiz | Choose a round length under **Quiz settings**, shuffle the deck, retry misses or show all answers for revision. Each check updates the saved grade and review date. Round order is session-only. |
| Appearance | Pick Aurora, Lagoon or Sunset in the sidebar. Adjust the sky glow or reduce motion. |
| Library | Organize lessons by subject, search notes and conversations, mark favorites, export text or PDF. |
| Review | Practice missed questions, write your own flashcards and rate recall. |
| Planner | Set exam dates and a daily card budget. Download a seven-day calendar file. |
| Progress | See last-checked scores by subject and seven days of practice milestones, ratings and accuracy. Change the daily practice goal in Account. |
| Compare | Generate a side-by-side explanation, decision guide and export. |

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
node --test tests/voice.test.mjs  # Node 22.12+ for browser speech event tests
```

Tests use simulated identities, HTTP transports and model replies. They exercise the real Streamlit widgets and Supabase client without sending study data to external services.

## Design

- [Session boundary](frontend/session.py) separates guest data from authenticated sessions and reports sync failures.
- [Learning engine](backend/learning.py) schedules recall at 1, 3, 7, 14, 30 and 60 days. Repeating a correct answer on the same day cannot accelerate the schedule. The [planner](backend/planner.py) budgets upcoming work in UTC.
- [Source processing](backend/sources.py) ranks overlapping excerpts locally, preserving page or block references. Local practice produces extractive summaries and fill-in-the-gap questions. AI mode can discuss retrieved passages and analyze images.
- [AI gateway](backend/ai_handler.py) routes explicit requests through [OpenRouter's free model pool](https://openrouter.ai/docs/guides/routing/routers/free-router) with [zero price caps](https://openrouter.ai/docs/guides/routing/provider-selection). No paid fallback or model requests on page navigation. Image analysis depends on compatible free models.
- [Dictation](frontend/voice.js) uses the [browser speech API](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition). Audio may be sent to the browser's recognition provider. Only confirmed text enters the topic field. If unavailable, use keyboard dictation in the same field. No OpenRouter audio request is made.
- [Persistence](utils/storage.py) uses encrypted, per-account snapshots with optimistic concurrency. The first load imports previous topics, favorites and streaks without updating the original row.

## Limits

The hosted app is designed for individual study. Each workspace holds up to 20 subjects, 40 lessons and 12 exchanges per lesson, with a 4 MB encrypted snapshot ceiling. A whole snapshot is saved per change. An institutional deployment would benefit from separate relational records and a review of access policies, retention, key rotation and provider terms.

AI answers and citations can be wrong. Local written-answer scores estimate similarity. Verify important material against your course sources. Text export preserves Unicode. PDF uses Latin-1 fonts.

Built by [Rudra Sharma](https://github.com/rudrasharma26).
