# English AI Teacher Platform — Full System Design Prompt

> **Document type:** Architectural design prompt (not implementation code)
> **Date:** April 2026
> **Authors:** Software Architect (Role 1) · English Teacher (Role 2)
> **Purpose:** A complete, feasible ~20 000-token prompt for an AI-powered English learning platform covering architecture, pedagogy, data models, Docker services, audio pipeline, web UI, Telegram bot, testing strategy, and extensibility roadmap.
> **Key constraint:** This document is the *design brief*, not the finished program. It is the basis for developer sprint planning.

---

## PROLOGUE — The Design Dialogue

Before any architectural decision was committed to this document, the Software Architect (Role 1) and the English Teacher (Role 2) held a series of structured conversations. Each round followed this protocol:

1. **Role 1** described the proposed technical feature and asked the teacher for pedagogical guidance.
2. **Role 2** validated what was good and added teaching-experience requirements.
3. **Role 1** absorbed the feedback, revised the plan, and moved to the next feature.
4. Iteration continued until both roles agreed the plan was sound.

The exchanges below are representative of those conversations and serve as rationale for every design choice in the document.

---

### Dialogue Round 1 — Core Learning Flow

**Role 1 (Architect):**
> I am planning a system where a student logs in, is placed at a CEFR level by the AI, and then has free-form text and voice conversations with the AI tutor. After each session the system generates a summary of errors. Is this the right basic loop from a teaching perspective? What would you add or change?

**Role 2 (Teacher):**
> The loop is good — assessment, practice, feedback is the classic learning cycle. But I want to make sure the assessment is not just one cold placement test. Students are nervous at first; a cold test gives a false low result. I would add a *warm-up* phase: two or three very casual turns ("Hi, how are you? What did you do today?") before any structured assessment begins. That lowers anxiety. Also, the feedback after the session should **never** lead with errors. Lead with what the student did well, then gently introduce corrections. This is called the "sandwich" feedback model — positive, constructive, positive. The AI must follow this model at every level. For A1/A2 students especially, a list of red errors at the end of a session can be devastating for motivation.

**Role 1:**
> Understood. I will build the placement flow with a mandatory warm-up phase before assessment turns, and instruct the session-summary prompt to follow the sandwich model. I will also store a `motivation_score` field derived from sentiment analysis of the student's messages — if the score drops across multiple sessions, the system should alert the teacher. Does the CEFR level need to update automatically during practice sessions, or only after explicit assessments?

**Role 2:**
> Automatic updates are fine for small incremental nudges — moving a student from B1 toward B1+ — but a full level change (e.g., B1 → B2) should require either a dedicated mini-assessment or teacher confirmation. Otherwise a student who has one very good day gets bumped up to B2 and then the difficulty jumps too much, which is discouraging. Think of it as a "provisional level" versus a "confirmed level."

**Role 1:**
> Perfect. I will add a `provisional_cefr` field alongside `confirmed_cefr`. The AI adapts to `provisional_cefr` during sessions, but teacher reports show both values and flag when provisional has diverged from confirmed for more than 5 sessions. Teacher can confirm with one click.

---

### Dialogue Round 2 — Audio and Pronunciation

**Role 1:**
> I plan to use OpenAI Whisper for speech-to-text and OpenAI TTS for the AI's voice responses. For pronunciation tracking I will use Whisper's word-level confidence scores as a proxy — low-confidence words are flagged as potential pronunciation issues. Is that pedagogically acceptable, or do we need a dedicated phoneme model?

**Role 2:**
> Whisper confidence is a reasonable first approximation. However, I want to flag two teaching realities. First, for A1/A2 students, almost everything they say will produce low-confidence scores because their English is genuinely hesitant and incomplete. Do not penalise them for that — low confidence at A1 is normal, not a pronunciation error. I suggest the system only compares confidence against a baseline for the student's CEFR level, not an absolute threshold. Second, pronunciation feedback must be extremely gentle. Never say "You pronounced X incorrectly." Instead the AI should model the correct pronunciation: "Let me say that word for you: 'vegetable' — now you try." The TTS voice should pronounce the word clearly, and the student should be invited to try again.

**Role 1:**
> I will implement a per-level confidence baseline table (configurable in the database) and add a "model and invite" correction mode for pronunciation. The TTS will re-pronounce flagged words at slow speed when requested. I will also add a configurable `pronunciation_sensitivity` setting per student (teachable via the teacher dashboard) so teachers can increase or decrease how aggressively pronunciation is tracked.

---

### Dialogue Round 3 — Grammar and Vocabulary Correction Styles

**Role 1:**
> I am designing four correction strategies: (A) implicit recast — the AI naturally includes the correct form in its reply without drawing attention to it; (B) explicit correction — the AI names the error and gives the rule; (C) metalinguistic hint — the AI gives a clue ("Check your tense there"); (D) elicitation — the AI asks the student to self-correct ("Can you say that again in the past tense?"). How should these map to CEFR levels?

**Role 2:**
> Excellent taxonomy. Here is my recommendation from experience:
> - **A1–A2:** Implicit recast only. Never interrupt the communicative flow. A1 students are building confidence; calling out every error crushes them. The AI should recast naturally and move on. Save explicit corrections for the session summary, not the live conversation.
> - **B1:** Recast for minor errors; metalinguistic hint (C) for repeated errors (same error three times in a session).
> - **B2:** Mix of (C) and (D). The student is ready to think about language, and self-correction is powerful for retention.
> - **C1–C2:** All four strategies available. At C1/C2 the student benefits from explicit correction and metalinguistic discussion. They want to know the rule, not just the right answer.
>
> One more thing: the system should track **fossilised errors** — errors the student has made in more than 80% of sessions over the past 30 days. These are ingrained habits and need dedicated exercises. The teacher dashboard should flag fossilised errors with a special icon and suggest targeted remediation activities.

**Role 1:**
> I will add a `fossilised` boolean to the `error_log` aggregation view, computed by a scheduled job that runs nightly. A fossilised error triggers an automatic remediation task in the student's next session. The correction strategy assignment per CEFR level will be stored in a `correction_strategy_config` table so teachers can override it without code changes.

---

### Dialogue Round 4 — Telegram vs Web Parity

**Role 1:**
> The Telegram bot is a secondary channel. Should it have feature parity with the web app, or is it a "lightweight" channel?

**Role 2:**
> Telegram is actually the *primary* channel for many students, especially teenagers and adults in countries where Telegram is the main messaging app. Do not treat it as secondary. The core learning loop — conversation, voice messages, inline corrections, session summary — must be fully available on Telegram. What Telegram does not need is the teacher dashboard (that is web-only). But for students, parity is important. Also, Telegram voice notes are a huge plus — many students are more comfortable speaking into Telegram than using a microphone in a browser.

**Role 1:**
> Agreed. I will redesign the service so the core learning loop is channel-agnostic: the API handles both web and Telegram through the same FastAPI endpoints. The Telegram bot is just a thin adapter that translates bot updates to API calls and sends responses back as Telegram messages or voice notes.

---

### Dialogue Round 5 — Gamification and Motivation

**Role 1:**
> I am adding streaks and badges. Is there a risk that gamification becomes the goal rather than learning?

**Role 2:**
> Yes, that is a real pedagogical risk. Streaks can cause students to log in just to keep the streak alive — they send one-word messages and log off. I recommend two safeguards. First, a session only counts toward a streak if it is at least **10 minutes or 15 meaningful exchanges** (not just "hi / hello"). Second, badges should celebrate language milestones, not just usage milestones. "Grammar Master" (no grammar errors in a session), "Story Teller" (wrote a complete paragraph), "Pronunciation Star" (five consecutive high-confidence pronunciations) — these badges teach the student that the goal is language quality, not just showing up.

**Role 1:**
> I will add a `session_quality_score` computed from session length, number of meaningful exchanges, and error rate. Only sessions above a minimum quality threshold count toward streak. Badge criteria will be stored in a `badge_criteria` table so teachers can adjust thresholds.

---

## 1. Project Vision

Build a **conversational English learning platform** where students of all CEFR levels (A1–C2) interact with an AI English tutor. The AI records every student's progress, tracks errors, adapts to their level, and encourages them pedagogically. Teachers have a dedicated dashboard to monitor students, assign tasks, and export progress reports. The platform is accessible via a **web interface** and a **Telegram bot**, with full audio support (speaking and listening practice) on both channels.

The system is built from Docker containers, stores all data in PostgreSQL, routes AI calls through OpenRouter (RouteAI) with OpenAI as the primary provider, and uses OpenAI Whisper + TTS for the audio pipeline.

---

## 2. Core Roles and User Journeys

### 2.1 Student User Journey

1. **Registration:** Student visits the web app or starts the Telegram bot with `/start`. They enter a username, email, and password. A confirmation email is sent.
2. **Warm-up + Placement:** On first login the AI greets the student warmly and has two casual turns. Then five placement turns begin (see Section 5.1). A provisional CEFR level is assigned.
3. **Daily Learning Session:** Student types or speaks. The AI replies, recasts errors per level strategy, and keeps the conversation flowing. Sessions can be:
   - **Free conversation** (default)
   - **Assigned topic** (if teacher has set a task)
   - **Vocabulary drill** (flashcard-style, triggered by the student or teacher)
   - **Grammar exercise** (short fill-in or transformation task, AI-generated for the student's level)
   - **Reading + discussion** (AI presents a short passage appropriate for the student's level, then asks questions)
   - **Listening exercise** (AI sends a TTS audio clip, student answers comprehension questions)
4. **Session End:** Student sends `/summary` or closes the session. A structured summary is generated (sandwich feedback model).
5. **Progress Review:** Student can check their level badge, streak, and badges at any time.
6. **Remediation:** If fossilised errors are detected, the next session opens with a targeted 3-minute mini-lesson on that specific error type before free conversation resumes.

### 2.2 Teacher User Journey

1. **Registration:** Teacher registers with `role=teacher`. Admin must approve teacher accounts (an `approved` boolean in the users table).
2. **Roster Overview:** Teacher sees all their students, each with CEFR level (provisional + confirmed), last active, streak, and a traffic-light indicator of motivation score trend.
3. **Student Deep-Dive:** Click any student to see full conversation transcripts, error breakdown charts (by category, over time), CEFR assessment history, and fossilised error flags.
4. **Assignment Creation:** Teacher creates an assignment — topic, vocabulary list, grammar focus, optional resource link, due date — and assigns it to one student or a class group.
5. **Level Override:** Teacher can confirm provisional CEFR or manually set a different level, with a mandatory reason note.
6. **Report Export:** Teacher downloads per-student or class-wide progress as PDF or CSV.
7. **Broadcast:** Teacher sends an announcement to all students (web notification + Telegram message).

### 2.3 AI Tutor Role

The AI tutor is not a generic chatbot. It has a defined **persona**, **instruction set**, and **behavioral constraints** injected into every API call as the system prompt. Key persona attributes:

- Name: **"Ms. Aria"** (default, configurable per deployment)
- Tone: Patient, warm, encouraging. Never condescending.
- Language in replies: Always English, but for A1/A2 students may use very simple language and, if a student is clearly lost, may acknowledge that the student can write one word at a time.
- Prohibited behaviors: Never laugh at a student's mistake. Never compare students to each other. Never say "Wrong." Always find something genuine to praise.
- Cultural sensitivity: Aware of common L1-interference patterns for major first languages (Spanish, Finnish, Chinese, Arabic, Russian). When an error matches a known L1 pattern, the correction hint is gentler and more explanatory.

<!-- (Sections 2.2 and 2.3 are defined above in the expanded journeys) -->

---

## 3. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                          CLIENT LAYER                               │
│                                                                     │
│  ┌──────────────────────────────┐   ┌───────────────────────────┐  │
│  │      Web App (React/TS)      │   │      Telegram Bot         │  │
│  │  • Chat window               │   │  • Text conversation      │  │
│  │  • Audio recorder + player   │   │  • Voice note in/out      │  │
│  │  • Level badge + progress    │   │  • /start /learn /voice   │  │
│  │  • Session summary modal     │   │  • /summary /level /task  │  │
│  │  • Student profile page      │   │  • /streak /help /link    │  │
│  │  • Teacher dashboard (role)  │   │  • Inline correction msg  │  │
│  │  • Assignment panel          │   │  • Session summary card   │  │
│  └──────────────┬───────────────┘   └─────────────┬─────────────┘  │
└─────────────────┼─────────────────────────────────┼────────────────┘
                  │ HTTPS / WSS                      │ HTTPS Webhook
┌─────────────────▼─────────────────────────────────▼────────────────┐
│                  NGINX REVERSE PROXY (TLS termination)              │
│         /api/*  →  FastAPI      /  →  React static build            │
│         /webhook/telegram  →  FastAPI telegram webhook endpoint     │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
┌─────────────────────────────────▼───────────────────────────────────┐
│                    API GATEWAY — FastAPI (Python)                   │
│                                                                     │
│  Auth routes:         /auth/register  /auth/login  /auth/refresh   │
│  Student routes:      /student/session  /student/message           │
│                       /student/summary  /student/profile           │
│  Teacher routes:      /teacher/roster  /teacher/student/{id}       │
│                       /teacher/assign  /teacher/override-cefr      │
│                       /teacher/report  /teacher/broadcast          │
│  Telegram webhook:    /webhook/telegram                            │
│  Audio routes:        /audio/upload  /audio/tts                    │
│                                                                     │
│  Middleware: JWT auth · role check · rate limiter · CORS           │
│  Background tasks: Celery workers via Redis queue                   │
└──────────────┬──────────────────┬───────────────────┬──────────────┘
               │                  │                   │
   ┌───────────▼──────┐  ┌────────▼────────┐  ┌──────▼───────────────┐
   │   AI Service     │  │  Audio Service  │  │  Progress Service    │
   │                  │  │                 │  │                      │
   │ • Build system   │  │ • Whisper STT   │  │ • Error classifier   │
   │   prompt         │  │ • TTS synthesis │  │ • CEFR scorer        │
   │ • OpenRouter API │  │ • Audio storage │  │ • Session summary    │
   │ • Model routing  │  │ • Confidence    │  │ • Fossilisation job  │
   │ • Stream tokens  │  │   extraction    │  │ • Gamification       │
   │ • Parse errors   │  │ • Format conv.  │  │ • Report generator   │
   └───────────┬──────┘  └────────┬────────┘  └──────┬───────────────┘
               │                  │                   │
┌──────────────▼──────────────────▼───────────────────▼──────────────┐
│                    PostgreSQL 16  (primary storage)                 │
└─────────────────────────────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────────────┐
│                    Redis  (session cache + Celery queue)             │
└─────────────────────────────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────────────┐
│                    MinIO  (audio object storage, S3-compatible)      │
└─────────────────────────────────────────────────────────────────────┘
```

All services run in **Docker containers** orchestrated with **Docker Compose**. Only Nginx exposes ports 80/443 to the host network. All inter-service communication uses the private Docker network `englishteacher_net`.

---

## 4. Technology Stack

| Layer | Technology | Version | Purpose |
|---|---|---|---|
| Frontend Web | React + TypeScript | React 18 | Chat UI, teacher dashboard |
| Styling | Tailwind CSS | 3.x | Accessible, mobile-responsive design |
| State management | Zustand | 4.x | Lightweight client state |
| Realtime | WebSocket (FastAPI) | — | Streaming AI token output to browser |
| Telegram | python-telegram-bot (async) | 21.x | Telegram channel adapter |
| Backend API | FastAPI | 0.110+ | REST + WebSocket + Webhook endpoints |
| Task queue | Celery + Redis | 5.x / 7.x | Async jobs: nightly fossilisation, PDF reports |
| AI Routing | OpenRouter (RouteAI) | — | Route to GPT-4o, GPT-3.5-turbo, etc. |
| Speech-to-Text | OpenAI Whisper API | whisper-1 | Transcribe student voice messages |
| Text-to-Speech | OpenAI TTS API | tts-1-hd | AI tutor speaks responses |
| Database | PostgreSQL | 16 | All persistent storage |
| ORM | SQLAlchemy | 2.x | Async ORM |
| Migrations | Alembic | 1.x | DB schema migrations |
| Auth | JWT (python-jose) + bcrypt | — | Secure login, role separation |
| Cache | Redis | 7.x | JWT blacklist, session cache, rate limits |
| Containerisation | Docker + Docker Compose | 26 / 2.x | Service isolation |
| Reverse Proxy | Nginx | 1.25 | TLS, routing, static file serving |
| Object storage | MinIO (self-hosted S3) | latest | Audio file storage |
| Testing | pytest + httpx + pytest-asyncio | — | Unit, integration, async tests |
| PDF generation | WeasyPrint | 60+ | Progress report PDF export |
| Environment | python-dotenv | — | Secrets from .env files |

---

## 5. AI Behavior and CEFR Adaptation

### 5.1 Placement Test Flow

On the student's **first session ever**, the AI executes a structured placement protocol:

**Phase 0 — Warm-up (2 turns, not scored):**
- Turn 1: "Hi! I'm Ms. Aria, your English learning companion. I'm so glad you're here! What's your name, and where are you from?"
- Turn 2: "That's wonderful! And what do you enjoy doing in your free time?"
  *(No scoring. Purpose: reduce anxiety, collect natural speech sample.)*

**Phase 1 — Placement turns (5 turns, all scored):**
- Turn 3: "Can you tell me about your daily routine? What do you usually do in the morning?"
  *(Grammar assessment: present simple, adverbs of frequency)*
- Turn 4: "Interesting! Now, imagine you had a magic power for one day. What would you do?"
  *(Grammar assessment: conditional, modal verbs)*
- Turn 5: "I'll read a short paragraph to you. [TTS plays 3-sentence paragraph at B2 level]. Can you tell me in your own words what it was about?"
  *(Comprehension, paraphrasing, vocabulary range)*
- Turn 6: "What do you think about social media? Is it mostly good or mostly bad?"
  *(Opinion, argumentation, cohesion)*
- Turn 7: "If you could change one thing about the world, what would it be and why?"
  *(C1 range: hypothetical reasoning, nuanced expression)*

**Scoring prompt** (sent to GPT-4o after all 5 turns):

```
You are a CEFR assessor. Based on the following 5 student responses, assign:
1. A provisional CEFR level: A1, A2, B1, B2, C1, or C2
2. A confidence score (0.0-1.0) for this assessment
3. Key observations: strengths (up to 3), areas for development (up to 3)
4. Recommended first topic for practice sessions

Student responses:
[turn 3 response]
[turn 4 response]
[turn 5 response]
[turn 6 response]
[turn 7 response]

Respond in JSON:
{
  "provisional_cefr": "B1",
  "confidence": 0.82,
  "strengths": [...],
  "areas_for_development": [...],
  "recommended_first_topic": "..."
}
```

The result is stored in `cefr_assessments`. The student sees: "Based on our conversation, I'd say you're at a great **B1** level! That means you can hold conversations on familiar topics really well. We'll work on making you even more confident. Let's start!"

### 5.2 System Prompt Architecture

Every AI API call includes a layered system prompt assembled at request time:

```
LAYER 1 — PERSONA (static, loaded from config)
  Name, tone, teaching philosophy, prohibited behaviors,
  cultural sensitivity notes

LAYER 2 — STUDENT CONTEXT (dynamic, loaded from DB)
  - Username: {username}
  - Confirmed CEFR: {confirmed_cefr}
  - Provisional CEFR: {provisional_cefr}
  - Current session topic: {topic}
  - Active assignment: {assignment_description} (if any)
  - Recent error patterns: top 3 recurring errors from last 5 sessions
  - Fossilised errors: list of error sub-categories flagged as fossilised
  - Sessions this week: {n} / Streak: {streak} days
  - Motivation trend: {up / stable / declining}

LAYER 3 — CORRECTION STRATEGY (loaded from correction_strategy_config)
  - Correction style for this CEFR level: {recast / hint / metalinguistic / elicitation}
  - Pronunciation correction mode: {model_and_invite}
  - Fossilised error mode: open current session with 3-minute mini-lesson on {error_type}

LAYER 4 — SESSION INSTRUCTIONS (static pedagogical rules)
  - Sandwich feedback model (positive → constructive → positive)
  - Never say "wrong" or "incorrect"
  - Never ignore an error entirely for A1/A2 (always recast)
  - Keep vocabulary within CEFR level ± 1
  - Respond to emotional cues: if student expresses frustration, pause topic and offer encouragement
  - After every 5 turns, briefly summarise progress ("You've been using the past tense really well today!")

LAYER 5 — STRUCTURED OUTPUT FORMAT
  The AI must always append a JSON block (hidden from student) to each reply:
  {
    "errors_detected": [
      {
        "original": "...",
        "corrected": "...",
        "category": "grammar",
        "sub_category": "verb_tense",
        "severity": "minor"
      }
    ],
    "motivation_signal": "positive|neutral|negative",
    "cefr_signal": "above_level|at_level|below_level"
  }

  The API layer strips this JSON before displaying to the student
  and writes it to the error_log and session tables.
```

### 5.3 OpenRouter / RouteAI Model Routing

| Student CEFR | Request Type | Model | Reason |
|---|---|---|---|
| A1–B1 | Conversation | `openai/gpt-3.5-turbo` | Cost-efficient; simple language |
| B2–C2 | Conversation | `openai/gpt-4o` | Nuanced correction, higher accuracy |
| Any | Placement test | `openai/gpt-4o` | Assessment accuracy critical |
| Any | Session summary | `openai/gpt-4o` | Pedagogical quality of feedback |
| Teacher | Report generation | `openai/gpt-4o` | Professional educator-level language |
| Teacher | Broadcast draft | `openai/gpt-4o-mini` | Cost-efficient; simple message |

The routing config lives in `ai_service/router_config.yaml`. Adding a new model requires only a new YAML entry — no Python code changes. OpenRouter makes Claude 3, Gemini 1.5, and future models drop-in replacements.

### 5.4 Streaming Responses

The AI service opens a **streaming SSE** connection to OpenRouter and proxies tokens to:
- **Web client:** via WebSocket (`/ws/session/{session_id}`) — typewriter effect in browser
- **Telegram:** tokens buffered until a sentence boundary (`.`, `?`, `!`), then sent as a single Telegram message

The structured JSON output block (Layer 5) is parsed from the completed response after streaming ends. Error logging has a ~1-second delay after the message appears — pedagogically acceptable.

---

## 6. Audio Pipeline

### 6.1 Full Pipeline Diagram

```
STUDENT SPEAKS
     │
     ▼
[Browser MediaRecorder API / Telegram voice note (OGG Opus)]
     │
     ▼  POST /audio/upload  (multipart/form-data, session_id, user_id)
     │
     ▼
[Audio Service]
  1. Convert OGG/WAV/MP3 → WAV 16kHz mono (ffmpeg in container)
  2. Send to OpenAI Whisper API → { text, words: [{word, start, end, confidence}] }
  3. Store audio file in MinIO: audio/{user_id}/{session_id}/{timestamp}.wav
  4. Store audio_url + whisper_confidence in messages table
  5. Extract low-confidence words (confidence < per_level_baseline)
  6. Flag low-confidence words as potential pronunciation errors
  7. Return { transcript, audio_url, pronunciation_flags }
     │
     ▼
[API Gateway]  injects transcript as user message → AI Service
     │
     ▼
[AI Service] generates text response (with structured error JSON)
     │
     ▼
[Audio Service]
  1. Receive AI text response
  2. POST to OpenAI TTS API (voice: "nova", speed: 1.0, format: mp3)
     - For pronunciation model-and-invite: include word at speed 0.75
  3. Store TTS audio in MinIO: tts/{session_id}/{timestamp}.mp3
  4. Return { audio_url, duration_ms }
     │
     ▼
[API Gateway] returns { text_response, tts_audio_url, error_log }
     │
     ▼
[Client] plays TTS audio in browser / sends as Telegram voice note
```

### 6.2 Per-Level Whisper Confidence Baselines

| CEFR Level | Confidence Baseline | Rationale |
|---|---|---|
| A1 | 0.50 | Very hesitant speech; low confidence is normal |
| A2 | 0.58 | Still developing fluency |
| B1 | 0.68 | More consistent speech |
| B2 | 0.75 | Near-natural pacing |
| C1 | 0.82 | Minor accent interference only |
| C2 | 0.87 | Near-native fluency expected |

Baselines stored in `cefr_config` table — configurable without code changes.

### 6.3 Pronunciation Correction Behavior

When a word is flagged as a potential pronunciation error:

1. The AI's text response includes a pronunciation model: "Let me also say this word for you: *vegetable* — can you try it?"
2. The TTS call for that word uses `speed: 0.75` and the **"fable"** voice (slower, clearer).
3. The attempt is logged in `error_log` with `category=pronunciation`.
4. If confidence improves above the baseline on re-attempt in the same session → `pronunciation_improvement` event → triggers "Pronunciation Star" badge after 5 consecutive improvements.

### 6.4 Audio Storage Policy

- Files retained for **90 days** (configurable in `.env`).
- Celery task `purge_old_audio` runs nightly, deletes expired files from MinIO, sets `audio_url=null` in messages table.
- Teachers can request retention extension via `audio_retention_overrides` table.
- Students can delete their own audio from the profile page (GDPR).

---

## 7. Error Tracking and Progress System

### 7.1 Error Taxonomy

| Field | Type | Example Values |
|---|---|---|
| `category` | ENUM | `grammar`, `vocabulary`, `pronunciation`, `fluency`, `spelling` |
| `sub_category` | VARCHAR | `verb_tense`, `subject_verb_agreement`, `word_choice`, `false_friend`, `article_use`, `preposition`, `word_order`, `sentence_fragment`, `run_on_sentence`, `spelling`, `capitalization` |
| `original_text` | TEXT | "Yesterday I go to the store." |
| `corrected_text` | TEXT | "Yesterday I went to the store." |
| `correction_applied` | BOOL | Did the student self-correct after the recast? |
| `severity` | ENUM | `minor`, `moderate`, `critical` |
| `fossilised` | BOOL | Set by nightly Celery job |
| `remediation_triggered` | BOOL | Was a mini-lesson opened for this error? |

### 7.2 Fossilisation Detection

A Celery task (`detect_fossilised_errors`) runs nightly at 02:00 UTC:

```python
# Pseudocode
for each active student:
    for each error sub_category with >= 5 occurrences in last 30 days:
        session_count_with_error = count distinct sessions where error occurred
        total_sessions_last_30   = count sessions in last 30 days
        fossilisation_rate = session_count_with_error / total_sessions_last_30
        if fossilisation_rate >= 0.80:
            mark error as fossilised
            create auto remediation_task (grammar_focus=sub_category, due_date=next_session)
            notify linked teacher
```

### 7.3 Session Summary Report — Sandwich Structure

```
[POSITIVE OPENING]
"Great work today, {username}! You had a really interesting conversation
and I loved your ideas about {session_topic}."

[USAGE STATISTICS]
- Messages exchanged: {n}
- Session duration: {minutes} minutes
- Vocabulary richness score: {score}/10
- Fluency score: {score}/10

[WHAT YOU DID WELL]
"Your use of the past tense was excellent — you used it correctly
in {n} sentences! Your sentences are getting longer and more complex,
which is a great sign of progress."

[GENTLE IMPROVEMENTS — max 3 items]
"Here are a couple of things to keep in mind for next time:
1. {Error category}: You wrote '{original}'. In English we say '{corrected}'.
   This is because {brief rule explanation}.
2. ...
3. ..."

[PROGRESS INDICATOR]
"You're now at {provisional_cefr} and making steady progress toward {next_cefr}!
You've had a {streak}-day streak. Amazing!"

[NEXT SESSION SUGGESTION]
"For your next session, I'd love to explore {recommended_topic} with you.
See you soon!"
```

### 7.4 CEFR Progress Tracking

- Every AI reply carries a `cefr_signal` (`above_level` / `at_level` / `below_level`).
- A moving average of `cefr_signal` over the last 20 turns is stored as `sessions.cefr_signal_avg`.
- After **5 consecutive sessions** with `cefr_signal_avg = above_level` → `provisional_cefr` advances one sub-level.
- After **5 sessions** where `provisional_cefr ≠ confirmed_cefr` → teacher is notified to confirm or override.

### 7.5 Gamification Engine

**Streak Rules:**
- Session must have ≥ 15 meaningful exchanges (user turns with > 3 words) OR last ≥ 10 minutes.
- `session_quality_score` = weighted average of exchange count + vocabulary richness + error rate (inverted) + duration.
- Only sessions with `session_quality_score ≥ 0.5` count toward streak.
- Streak resets at 23:59 in the user's local timezone.

**Badge Catalogue:**

| Badge | Trigger |
|---|---|
| First Step | Complete first qualifying session |
| Seven Days | 7-day streak |
| Thirty Days | 30-day streak |
| Level Up | Provisional CEFR advances one level |
| Grammar Master | Zero grammar errors in a full session |
| Pronunciation Star | 5 consecutive pronunciation improvements |
| Story Teller | User writes a paragraph of ≥ 5 sentences |
| Night Owl | Session after 22:00 local time |
| Early Bird | Session before 07:00 local time |
| Vocabulary Collector | Used 10 new words not seen in last 30 days |
| Consistent Learner | Sessions on ≥ 5 different days in one week |

Badge criteria are stored in `badge_criteria` (configurable without code changes).

---

## 8. Teacher Dashboard — Detailed Feature Specification

### 8.1 Student Roster View (`<RosterTable />`)

Columns: username · confirmed/provisional CEFR (yellow if they differ) · last active · streak · motivation trend (🟢🟡🔴) · fossilised error count · active assignment indicator.

Filtering and sorting: by CEFR level, last active, streak, name.

### 8.2 Student Detail View (`<StudentDetail />`)

**Tabs:**
1. **Overview:** CEFR history chart (line), streak history, badge grid, motivation timeline.
2. **Conversations:** Session list. Click session → full transcript with error annotations inline (hover → tooltip shows correction + rule).
3. **Error Analysis:** Bar charts by category, heatmap by day/hour, fossilised errors with remediation status.
4. **Assignments:** Assignment history, status, notes.
5. **Audio:** Voice session list with Whisper confidence chart and playback.

### 8.3 Assignment Creator (`<AssignmentForm />`)

Fields: assign to (student or group) · topic · vocabulary list (validated against CEFR word-frequency lists — warns if above level +1) · grammar focus (dropdown from canonical taxonomy) · resource URL · due date · priority (low/normal/high).

On submit: entry added to `assignments` · student notified via web push + Telegram · AI session prompt for that student updated.

### 8.4 CEFR Override (`<LevelOverridePanel />`)

Mandatory reason note (≥ 20 characters). Updates `users.confirmed_cefr` and writes to `cefr_assessments` with `assessed_by='teacher'`.

### 8.5 Report Export (`<ReportExporter />`)

| Export type | Format | Contents |
|---|---|---|
| Per-student progress | PDF | AI-written narrative, error charts, CEFR timeline, badges, assignments |
| Class overview | CSV | One row per student: level, sessions, errors, streak, badges |
| Error deep-dive | CSV | All errors for student over date range |
| Assignment compliance | CSV | Per assignment: completed/partial/not engaged per student |

### 8.6 Broadcast (`<BroadcastComposer />`)

Rich text compose with markdown preview. On send: web push to all online students + Celery task sends Telegram message to all linked students + stored in `broadcasts` table.

---

## 9. Database Schema — Full Specification

```sql
-- ─────────────────────────────────────────────────────────────
-- USERS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE users (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username            VARCHAR(50)  UNIQUE NOT NULL,
    email               VARCHAR(255) UNIQUE NOT NULL,
    password_hash       VARCHAR(255) NOT NULL,
    role                VARCHAR(10)  NOT NULL CHECK (role IN ('student','teacher','admin')),
    confirmed_cefr      VARCHAR(5)   DEFAULT 'A1',
    provisional_cefr    VARCHAR(5)   DEFAULT 'A1',
    placement_done      BOOLEAN      DEFAULT FALSE,
    timezone            VARCHAR(50)  DEFAULT 'UTC',
    telegram_chat_id    BIGINT       UNIQUE,
    telegram_linked_at  TIMESTAMPTZ,
    motivation_trend    VARCHAR(10)  DEFAULT 'stable',
    approved            BOOLEAN      DEFAULT FALSE,
    created_at          TIMESTAMPTZ  DEFAULT now(),
    last_active_at      TIMESTAMPTZ,
    deleted_at          TIMESTAMPTZ
);

-- ─────────────────────────────────────────────────────────────
-- SESSIONS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE sessions (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id               UUID NOT NULL REFERENCES users(id),
    started_at            TIMESTAMPTZ DEFAULT now(),
    ended_at              TIMESTAMPTZ,
    topic                 VARCHAR(255),
    assigned_task_id      UUID REFERENCES assignments(id),
    cefr_at_start         VARCHAR(5),
    cefr_signal_avg       FLOAT,
    session_quality_score FLOAT,
    counted_for_streak    BOOLEAN DEFAULT FALSE,
    channel               VARCHAR(20) DEFAULT 'web' CHECK (channel IN ('web','telegram')),
    summary_generated     BOOLEAN DEFAULT FALSE
);

-- ─────────────────────────────────────────────────────────────
-- MESSAGES
-- ─────────────────────────────────────────────────────────────
CREATE TABLE messages (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id          UUID NOT NULL REFERENCES sessions(id),
    role                VARCHAR(15) NOT NULL CHECK (role IN ('user','assistant','system')),
    content_text        TEXT,
    audio_url           TEXT,
    tts_audio_url       TEXT,
    whisper_confidence  FLOAT,
    word_confidences    JSONB,
    cefr_signal         VARCHAR(15),
    motivation_signal   VARCHAR(10),
    timestamp           TIMESTAMPTZ DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- ERROR LOG
-- ─────────────────────────────────────────────────────────────
CREATE TABLE error_log (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id            UUID NOT NULL REFERENCES sessions(id),
    user_id               UUID NOT NULL REFERENCES users(id),
    message_id            UUID REFERENCES messages(id),
    category              VARCHAR(20) NOT NULL,
    sub_category          VARCHAR(50) NOT NULL,
    original_text         TEXT NOT NULL,
    corrected_text        TEXT NOT NULL,
    correction_applied    BOOLEAN DEFAULT FALSE,
    severity              VARCHAR(10) CHECK (severity IN ('minor','moderate','critical')),
    cefr_level_at_time    VARCHAR(5),
    fossilised            BOOLEAN DEFAULT FALSE,
    fossilised_since      DATE,
    remediation_triggered BOOLEAN DEFAULT FALSE,
    timestamp             TIMESTAMPTZ DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- CEFR ASSESSMENTS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE cefr_assessments (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES users(id),
    assessed_by      VARCHAR(10) CHECK (assessed_by IN ('ai','teacher')),
    assessor_user_id UUID REFERENCES users(id),
    level            VARCHAR(5) NOT NULL,
    confidence_score FLOAT,
    notes            TEXT,
    placement_data   JSONB,
    timestamp        TIMESTAMPTZ DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- STUDENT GROUPS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE student_groups (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    teacher_id UUID NOT NULL REFERENCES users(id),
    name       VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE student_group_members (
    group_id   UUID REFERENCES student_groups(id),
    student_id UUID REFERENCES users(id),
    PRIMARY KEY (group_id, student_id)
);

-- ─────────────────────────────────────────────────────────────
-- ASSIGNMENTS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE assignments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    teacher_id      UUID REFERENCES users(id),
    student_id      UUID REFERENCES users(id),
    group_id        UUID REFERENCES student_groups(id),
    topic           TEXT,
    vocabulary_list TEXT[],
    grammar_focus   VARCHAR(50),
    resource_url    TEXT,
    due_date        DATE,
    priority        VARCHAR(10) DEFAULT 'normal',
    status          VARCHAR(20) DEFAULT 'active',
    auto_generated  BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT now(),
    completed_at    TIMESTAMPTZ
);

-- ─────────────────────────────────────────────────────────────
-- BADGES
-- ─────────────────────────────────────────────────────────────
CREATE TABLE badge_criteria (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    badge_type    VARCHAR(50) UNIQUE NOT NULL,
    display_name  VARCHAR(100),
    description   TEXT,
    criteria_json JSONB
);

CREATE TABLE badges (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID NOT NULL REFERENCES users(id),
    badge_type VARCHAR(50) REFERENCES badge_criteria(badge_type),
    earned_at  TIMESTAMPTZ DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- STREAKS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE streaks (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID UNIQUE REFERENCES users(id),
    current_streak   INT DEFAULT 0,
    longest_streak   INT DEFAULT 0,
    last_active_date DATE
);

-- ─────────────────────────────────────────────────────────────
-- CORRECTION STRATEGY CONFIG
-- ─────────────────────────────────────────────────────────────
CREATE TABLE correction_strategy_config (
    id                         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cefr_level                 VARCHAR(5) UNIQUE NOT NULL,
    strategy                   VARCHAR(30),
    pronunciation_mode         VARCHAR(30) DEFAULT 'model_and_invite',
    pronunciation_sensitivity  FLOAT DEFAULT 0.75
);

-- ─────────────────────────────────────────────────────────────
-- CEFR CONFIG (per-level baselines)
-- ─────────────────────────────────────────────────────────────
CREATE TABLE cefr_config (
    cefr_level       VARCHAR(5) PRIMARY KEY,
    whisper_baseline FLOAT,
    vocabulary_range INT,
    model_default    VARCHAR(50)
);

-- ─────────────────────────────────────────────────────────────
-- AUDIO RETENTION OVERRIDES
-- ─────────────────────────────────────────────────────────────
CREATE TABLE audio_retention_overrides (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      UUID REFERENCES users(id),
    retain_until DATE,
    requested_by UUID REFERENCES users(id),
    reason       TEXT,
    created_at   TIMESTAMPTZ DEFAULT now()
);

-- ─────────────────────────────────────────────────────────────
-- BROADCASTS
-- ─────────────────────────────────────────────────────────────
CREATE TABLE broadcasts (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    teacher_id       UUID REFERENCES users(id),
    content          TEXT NOT NULL,
    sent_at          TIMESTAMPTZ DEFAULT now(),
    recipient_count  INT
);
```

---

## 10. Docker Compose Services — Full Specification

```yaml
version: "3.9"

networks:
  englishteacher_net:
    driver: bridge

volumes:
  postgres_data:
  redis_data:
  minio_data:
  nginx_certs:

services:

  nginx:
    image: nginx:1.25-alpine
    ports: ["80:80", "443:443"]
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - nginx_certs:/etc/letsencrypt
    depends_on: [web, api]
    networks: [englishteacher_net]
    restart: unless-stopped

  web:
    build:
      context: ./frontend
      dockerfile: Dockerfile.prod
    networks: [englishteacher_net]
    restart: unless-stopped

  api:
    build: ./backend
    env_file: .env
    environment:
      - DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/englishteacher
      - REDIS_URL=redis://redis:6379/0
      - MINIO_ENDPOINT=minio:9000
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started
    networks: [englishteacher_net]
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  celery_worker:
    build: ./backend
    command: celery -A app.celery_app worker --loglevel=info -Q default,audio,reports
    env_file: .env
    depends_on: [db, redis]
    networks: [englishteacher_net]
    restart: unless-stopped

  celery_beat:
    build: ./backend
    command: celery -A app.celery_app beat --loglevel=info
    env_file: .env
    depends_on: [db, redis]
    networks: [englishteacher_net]
    restart: unless-stopped

  telegram_bot:
    build: ./telegram_bot
    env_file: .env
    environment:
      - API_BASE_URL=http://api:8000
    depends_on: [api]
    networks: [englishteacher_net]
    restart: unless-stopped

  db:
    image: postgres:16-alpine
    env_file: .env
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks: [englishteacher_net]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes
    volumes:
      - redis_data:/data
    networks: [englishteacher_net]
    restart: unless-stopped

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    env_file: .env
    volumes:
      - minio_data:/data
    networks: [englishteacher_net]
    restart: unless-stopped

  pgadmin:
    image: dpage/pgadmin4:latest
    profiles: ["dev"]
    env_file: .env
    depends_on: [db]
    networks: [englishteacher_net]
    restart: unless-stopped
```

**`.env` (never committed to source control — key entries):**

```
POSTGRES_USER=englishteacher
POSTGRES_PASSWORD=<strong_random_password>
POSTGRES_DB=englishteacher
REDIS_URL=redis://redis:6379/0
OPENROUTER_API_KEY=<your_openrouter_key>
OPENAI_API_KEY=<your_openai_key>
JWT_SECRET=<strong_random_secret>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
TELEGRAM_BOT_TOKEN=<your_telegram_bot_token>
TELEGRAM_WEBHOOK_URL=https://yourdomain.com/webhook/telegram
MINIO_ROOT_USER=minioadmin
MINIO_ROOT_PASSWORD=<strong_password>
MINIO_BUCKET_AUDIO=student-audio
MINIO_BUCKET_TTS=tts-responses
APP_DOMAIN=https://yourdomain.com
AUDIO_RETENTION_DAYS=90
```

---

## 11. FastAPI Backend — Route Map and Service Structure

### 11.1 Backend Directory Structure

```
backend/
├── app/
│   ├── main.py                   # FastAPI app factory, lifespan, routers
│   ├── config.py                 # Settings (pydantic-settings)
│   ├── celery_app.py             # Celery application instance
│   ├── database.py               # Async SQLAlchemy engine + session factory
│   ├── models/                   # SQLAlchemy ORM models (one file per table)
│   ├── schemas/                  # Pydantic request/response schemas
│   ├── routers/
│   │   ├── auth.py               # /auth/*
│   │   ├── student.py            # /student/*
│   │   ├── teacher.py            # /teacher/*
│   │   ├── audio.py              # /audio/*
│   │   ├── telegram_webhook.py   # /webhook/telegram
│   │   └── ws.py                 # WebSocket /ws/session/{id}
│   ├── services/
│   │   ├── ai_service.py         # System prompt builder, OpenRouter calls
│   │   ├── audio_service.py      # Whisper + TTS calls
│   │   ├── error_classifier.py   # Error taxonomy mapping
│   │   ├── progress_service.py   # CEFR scoring, streak, gamification
│   │   ├── report_service.py     # Session summary + PDF generator
│   │   ├── notification_service.py
│   │   └── auth_service.py       # JWT, bcrypt, token refresh
│   ├── tasks/
│   │   ├── fossilisation.py      # Nightly fossilised error detection
│   │   ├── audio_purge.py        # Nightly audio cleanup
│   │   ├── streak_reset.py       # Midnight streak check
│   │   ├── motivation.py         # Nightly motivation trend update
│   │   └── reports.py            # Async PDF generation
│   └── middleware/
│       ├── auth_middleware.py
│       ├── role_middleware.py
│       └── rate_limiter.py
├── alembic/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── conftest.py
├── Dockerfile
└── requirements.txt
```

### 11.2 Key API Endpoints

```
POST   /auth/register                    Register student or teacher
POST   /auth/login                       Login → JWT access + refresh tokens
POST   /auth/refresh                     Refresh access token
POST   /auth/telegram-link-token         Generate Telegram link token
POST   /auth/link-telegram               Complete Telegram account linking

GET    /student/profile                  Own profile, level, streak, badges
POST   /student/session/start            Start a new session
POST   /student/session/message          Send a message in current session
WS     /ws/session/{session_id}          WebSocket: streaming AI response
POST   /student/session/end              End current session
GET    /student/session/{id}/summary     Get / generate session summary
GET    /student/sessions                 Session history (paginated)
DELETE /student/audio/{message_id}       Delete own audio file (GDPR)
GET    /student/data-export              Full GDPR data export
DELETE /student/delete-account           Soft-delete account (GDPR)

POST   /audio/upload                     Upload voice message (multipart)
GET    /audio/tts/{message_id}           Stream TTS audio

GET    /teacher/roster                   All students with stats
GET    /teacher/student/{id}             Full student detail
GET    /teacher/student/{id}/sessions    Session history + transcripts
GET    /teacher/student/{id}/errors      Error analytics
POST   /teacher/assign                   Create assignment
PUT    /teacher/assign/{id}              Update assignment
DELETE /teacher/assign/{id}              Delete assignment
POST   /teacher/override-cefr           Override confirmed CEFR
GET    /teacher/report/student/{id}      Generate / download PDF report
GET    /teacher/report/class             Download class CSV
POST   /teacher/broadcast                Send broadcast message

POST   /webhook/telegram                 Telegram Bot API webhook

GET    /health                           Health check (200 OK)
```

---

## 12. Telegram Bot — Detailed Design

### 12.1 Architecture

The Telegram bot is a standalone Docker service (`python-telegram-bot` v21 async). It registers a webhook with Telegram pointing to `POST /webhook/telegram` on the FastAPI API. The bot is a thin adapter:

```
Telegram Update
    │
    ▼
python-telegram-bot handler
    │
    ├─ Identify command / message type
    ├─ Resolve telegram_chat_id → user_id
    ├─ Translate update to API request
    │      POST http://api:8000/student/session/message
    │      POST http://api:8000/audio/upload
    │      GET  http://api:8000/student/session/{id}/summary
    │      etc.
    └─ Format API response as Telegram message / voice note / document
```

### 12.2 Command Handlers

| Command | Behavior |
|---|---|
| `/start` | If not registered: welcome + web registration link. If not linked: `/link` instructions. If linked: resume/start session. |
| `/learn` | Start new text session. AI sends first message. All subsequent text treated as session input. |
| `/voice` | Toggle voice mode. AI responses sent as voice notes (TTS). Student voice notes transcribed by Whisper. |
| `/summary` | End session and receive structured summary card. |
| `/level` | CEFR level card with progress bar emoji (`█████░░░░░ B1 → B2 (52%)`). |
| `/task` | Active assignment with due date. "Free conversation!" if none. |
| `/streak` | `🔥 7-day streak! Longest: 21 days. Badges: 🏆 7-Day Warrior` |
| `/help` | All commands with brief descriptions. |
| `/link <token>` | Link Telegram account to web account. |
| `/stop` | End session without generating summary. |

### 12.3 Inline Correction Style per Level

- **A1/A2:** Recast embedded naturally in AI reply. No special formatting.
- **B1/B2:** Subtle blockquote below main reply:
  ```
  > 💡 Small note: "I go to beach" → "I **went** to the **beach**" (past tense + article)
  ```
- **C1/C2:** Separate metalinguistic message:
  ```
  [Grammar note] "I wish I would have known" → "I wish I **had** known." (wish + past perfect)
  ```

---

## 13. Web Frontend — Component Architecture

### 13.1 Directory Structure

```
frontend/
├── src/
│   ├── App.tsx
│   ├── api/          # axios clients: auth.ts, student.ts, teacher.ts, audio.ts
│   ├── stores/       # Zustand: authStore.ts, sessionStore.ts, uiStore.ts
│   ├── components/
│   │   ├── chat/
│   │   │   ├── ChatWindow.tsx       # Message list, auto-scroll
│   │   │   ├── MessageBubble.tsx    # Role-colored, error annotation on hover
│   │   │   ├── InputBar.tsx         # Text input + send + mic button
│   │   │   ├── AudioRecorder.tsx    # MediaRecorder, waveform visualizer
│   │   │   ├── AudioPlayer.tsx      # TTS response playback
│   │   │   └── InlineCorrection.tsx # Correction tooltip / blockquote
│   │   ├── progress/
│   │   │   ├── LevelBadge.tsx
│   │   │   ├── StreakCard.tsx
│   │   │   └── BadgeGrid.tsx
│   │   ├── summary/
│   │   │   └── SessionSummary.tsx   # Sandwich-model modal
│   │   ├── teacher/
│   │   │   ├── RosterTable.tsx
│   │   │   ├── StudentDetail.tsx
│   │   │   ├── ErrorCharts.tsx
│   │   │   ├── AssignmentForm.tsx
│   │   │   ├── LevelOverridePanel.tsx
│   │   │   ├── ReportExporter.tsx
│   │   │   └── BroadcastComposer.tsx
│   │   └── common/
│   │       ├── NavBar.tsx
│   │       ├── LoadingSpinner.tsx
│   │       ├── Toast.tsx
│   │       └── ProtectedRoute.tsx
│   ├── pages/
│   │   ├── LoginPage.tsx
│   │   ├── RegisterPage.tsx
│   │   ├── ChatPage.tsx
│   │   ├── ProfilePage.tsx
│   │   ├── TeacherDashboardPage.tsx
│   │   └── TelegramLinkPage.tsx
│   └── types/index.ts
├── tailwind.config.js
├── vite.config.ts
└── Dockerfile.prod
```

### 13.2 Chat UI Design Principles

- **Accessibility:** WCAG 2.1 AA. Keyboard navigable. Screen-reader labels on all interactive elements.
- **Mobile-first:** Full functionality at 375 px viewport. Input bar stays above keyboard.
- **Error annotations:** Hover/tap a message to see highlighted errors (yellow underline). Tooltip shows correction + rule.
- **Streaming:** AI response tokens appear one at a time (typewriter effect via WebSocket).
- **Emotional design:** Level-up badge bounces, streak flame glows, badge earned plays a short chime.

---

## 14. Authentication and Multi-User Security

### 14.1 Registration and Login

```
Student registration → auto-approved=true
Teacher registration → approved=false, admin notified, admin sets approved=true

Login POST /auth/login:
  Returns { access_token (15 min JWT), refresh_token (7-day JWT) }
  Access token payload: { sub: user_id, role, username }
  Refresh token stored in Redis: refresh:{user_id} → token
  (Server-side invalidation: logout deletes key from Redis)
```

### 14.2 Telegram Linking

```
1. Student visits /settings/telegram on web
2. POST /auth/telegram-link-token → { link_token: "ABC123" } (10-min TTL in Redis)
3. Student sends /link ABC123 to Telegram bot
4. Bot calls POST /auth/link-telegram { link_token, telegram_chat_id }
5. Backend validates token, updates users.telegram_chat_id, deletes token from Redis
6. Bot confirms: "✅ Linked to account anna92!"
```

### 14.3 Role-Based Access Control

```python
# Pseudocode middleware pattern
async def require_teacher(current_user = Depends(get_current_user)):
    if current_user.role not in ('teacher', 'admin'):
        raise HTTPException(403, "Teacher role required")
    if not current_user.approved:
        raise HTTPException(403, "Account not yet approved")
    return current_user
```

---

## 15. Testing Strategy

### 15.1 Infrastructure

- `pytest` + `pytest-asyncio` + `httpx AsyncClient`
- Separate PostgreSQL test container; Alembic migrations run before suite
- `unittest.mock` / `pytest-mock` for mocking OpenRouter, Whisper, TTS
- `Faker` for test user data generation

### 15.2 Unit Tests — AI Service

```python
def test_system_prompt_includes_cefr_level():
    prompt = build_system_prompt(user=mock_user(cefr="B1"), session=mock_session())
    assert "B1" in prompt

def test_system_prompt_uses_recast_for_a1():
    prompt = build_system_prompt(user=mock_user(cefr="A1"), session=mock_session())
    assert "implicit recast" in prompt.lower()
    assert "metalinguistic" not in prompt.lower()

def test_system_prompt_includes_fossilised_errors():
    fossilised = [{"sub_category": "verb_tense", "example": "I go yesterday"}]
    prompt = build_system_prompt(user=mock_user(cefr="B1"),
                                  session=mock_session(),
                                  fossilised_errors=fossilised)
    assert "verb_tense" in prompt
    assert "mini-lesson" in prompt.lower()

def test_model_routing_a1_uses_gpt35():
    assert get_model_for_request(cefr="A1", request_type="conversation") == "openai/gpt-3.5-turbo"

def test_model_routing_c2_uses_gpt4o():
    assert get_model_for_request(cefr="C2", request_type="conversation") == "openai/gpt-4o"

def test_placement_always_uses_gpt4o():
    for cefr in ["A1","A2","B1","B2","C1","C2"]:
        assert get_model_for_request(cefr=cefr, request_type="placement") == "openai/gpt-4o"

def test_error_json_stripped_from_student_response():
    raw = 'Great sentence! {"errors_detected": [{"original": "I go"}]}'
    text, errors = parse_ai_response(raw)
    assert "{" not in text
    assert len(errors) == 1

def test_summary_starts_positive():
    summary = generate_session_summary(mock_session_data())
    starters = ("great","well done","excellent","wonderful","amazing","fantastic")
    assert summary.lower().startswith(starters)

def test_summary_max_3_error_items():
    data = generate_session_summary_data(mock_session_with_10_errors())
    assert len(data["improvements"]) <= 3
```

### 15.3 Unit Tests — Error Classifier

```python
def test_verb_tense_classified_correctly():
    err = {"original": "Yesterday I go to the store.", "corrected": "Yesterday I went to the store."}
    r = classify_error(err)
    assert r["category"] == "grammar" and r["sub_category"] == "verb_tense"

def test_article_error_classified_correctly():
    err = {"original": "I have dog.", "corrected": "I have a dog."}
    assert classify_error(err)["sub_category"] == "article_use"

def test_false_friend_classified_correctly():
    err = {"original": "I am very sensible.", "corrected": "I am very sensitive."}
    r = classify_error(err)
    assert r["category"] == "vocabulary" and r["sub_category"] == "false_friend"

def test_severity_critical_for_meaning_altering_error():
    err = {"original": "I don't want to help.", "corrected": "I want to help.", "meaning_altered": True}
    assert classify_error(err)["severity"] == "critical"
```

### 15.4 Unit Tests — Gamification Engine

```python
def test_session_does_not_count_for_streak_below_threshold():
    session = mock_session(exchange_count=3, duration_minutes=2)
    assert compute_session_quality_score(session) < 0.5
    assert should_count_for_streak(session) == False

def test_session_counts_for_streak_above_threshold():
    session = mock_session(exchange_count=18, duration_minutes=12, error_rate=0.1)
    assert should_count_for_streak(session) == True

def test_streak_resets_after_missed_day():
    streak = mock_streak(current=7, last_active=date.today() - timedelta(days=2))
    new_streak = update_streak(streak, today_session_qualifies=True)
    assert new_streak.current_streak == 1

def test_grammar_master_badge_on_zero_grammar_errors():
    session = mock_session(grammar_errors=0, exchange_count=20)
    badges = evaluate_badges(session, user=mock_user())
    assert "Grammar Master" in [b.badge_type for b in badges]

def test_grammar_master_not_awarded_with_errors():
    session = mock_session(grammar_errors=3, exchange_count=20)
    assert "Grammar Master" not in [b.badge_type for b in evaluate_badges(session, mock_user())]

def test_badge_not_awarded_twice():
    existing = [mock_badge("Seven Days")]
    new_badges = evaluate_badges(mock_session_triggering_badge("Seven Days"), mock_user(), existing)
    assert "Seven Days" not in [b.badge_type for b in new_badges]
```

### 15.5 Unit Tests — Audio Service

```python
def test_low_confidence_word_flagged_for_b2():
    words = [{"word": "hello","confidence": 0.92}, {"word": "vegetable","confidence": 0.58}]
    flags = extract_pronunciation_flags(words, cefr="B2", baseline=0.75)
    assert len(flags) == 1 and flags[0]["word"] == "vegetable"

def test_a1_not_flagged_above_a1_baseline():
    words = [{"word": "hello","confidence": 0.52}]
    assert extract_pronunciation_flags(words, cefr="A1", baseline=0.50) == []

def test_audio_purge_marks_expired_audio_null():
    messages = [
        mock_message(audio_url="audio/old.wav", timestamp=date.today()-timedelta(days=95)),
        mock_message(audio_url="audio/new.wav", timestamp=date.today()-timedelta(days=30)),
    ]
    purged = simulate_audio_purge(messages, retention_days=90)
    assert purged[0].audio_url is None
    assert purged[1].audio_url == "audio/new.wav"
```

### 15.6 Integration Tests — API Endpoints

```python
async def test_student_can_start_session(async_client, student_token):
    r = await async_client.post("/student/session/start",
            headers={"Authorization": f"Bearer {student_token}"})
    assert r.status_code == 201 and "session_id" in r.json()

async def test_message_returns_ai_response_without_error_json(async_client, student_token, session):
    r = await async_client.post("/student/session/message",
            json={"session_id": session["id"], "content": "Hello!"},
            headers={"Authorization": f"Bearer {student_token}"})
    assert r.status_code == 200
    assert "errors_detected" not in r.json()["text_response"]

async def test_teacher_cannot_access_other_teachers_students(async_client, teacher_token_1, other_student):
    r = await async_client.get(f"/teacher/student/{other_student['id']}",
            headers={"Authorization": f"Bearer {teacher_token_1}"})
    assert r.status_code == 403

async def test_student_cannot_access_teacher_routes(async_client, student_token):
    r = await async_client.get("/teacher/roster",
            headers={"Authorization": f"Bearer {student_token}"})
    assert r.status_code == 403

async def test_summary_starts_positive(async_client, student_token, completed_session):
    r = await async_client.get(f"/student/session/{completed_session['id']}/summary",
            headers={"Authorization": f"Bearer {student_token}"})
    assert r.status_code == 200
    s = r.json()["summary_text"].lower()
    assert any(s.startswith(w) for w in ("great","well done","excellent","wonderful","amazing","fantastic"))

async def test_audio_upload_returns_transcript_and_flags(async_client, student_token, session):
    with open("tests/fixtures/test_audio.wav","rb") as f:
        r = await async_client.post("/audio/upload",
                data={"session_id": session["id"]},
                files={"audio": ("test.wav", f, "audio/wav")},
                headers={"Authorization": f"Bearer {student_token}"})
    assert r.status_code == 200
    assert "transcript" in r.json() and "pronunciation_flags" in r.json()

async def test_cefr_override_requires_reason(async_client, teacher_token, student):
    r = await async_client.post("/teacher/override-cefr",
            json={"student_id": student["id"], "new_level": "B2", "reason": ""},
            headers={"Authorization": f"Bearer {teacher_token}"})
    assert r.status_code == 422

async def test_telegram_webhook_processes_text(async_client, linked_user):
    update = mock_telegram_text_update(chat_id=linked_user["telegram_chat_id"], text="Hello!")
    r = await async_client.post("/webhook/telegram", json=update)
    assert r.status_code == 200
```

### 15.7 Edge Case Tests

```python
def test_a1_student_gets_recast_not_explicit_correction(): ...
def test_c2_student_zero_errors_summary_is_positive_only(): ...
def test_student_frustration_detected_pauses_lesson(): ...
def test_fossilised_error_opens_next_session_with_mini_lesson(): ...
def test_streak_midnight_reset_timezone_aware(): ...
def test_badge_not_given_for_low_quality_session(): ...
def test_telegram_user_without_linked_account_gets_registration_prompt(): ...
def test_audio_purge_skips_retention_override_files(): ...
def test_teacher_broadcast_reaches_telegram_users(): ...
def test_placement_warm_up_turns_not_scored(): ...
def test_provisional_cefr_advances_after_5_above_level_sessions(): ...
def test_confirmed_cefr_not_auto_changed(): ...
def test_placement_always_gpt4o_regardless_of_level(): ...
def test_one_word_replies_do_not_qualify_for_streak(): ...
def test_tts_slow_speed_for_pronunciation_model_word(): ...
def test_pdf_report_contains_all_required_sections(): ...
def test_gdpr_delete_anonymises_messages_and_removes_audio(): ...
```

---

## 16. Non-Functional Requirements

| Requirement | Target | Notes |
|---|---|---|
| Response latency (text) | < 2 s (P95) | First streaming token to client |
| Response latency (voice) | < 4 s (P95) | STT + AI + TTS total |
| Availability | 99.5% uptime | Nginx health checks + auto-restart |
| Concurrent sessions | ≥ 100 simultaneous | Stateless API + async FastAPI |
| Data at rest | Encrypted | pgcrypto / PostgreSQL TDE for conversations + audio |
| Data in transit | TLS 1.3 | All client ↔ server traffic via Nginx |
| GDPR | Full export + deletion | `/student/data-export`, `/student/delete-account` |
| Cost optimisation | Model routing | A1–B1 on gpt-3.5-turbo saves ~80% vs gpt-4o |
| Mobile responsiveness | Full at 375 px | Tailwind mobile-first |
| Accessibility | WCAG 2.1 AA | Screen reader, keyboard, colour contrast |
| Backup | Daily PostgreSQL dumps to MinIO | 30-day retention |
| Logging | Structured JSON | Python logging + uvicorn, Docker log driver |

---

## 17. Extensibility and Future Roadmap

### 17.1 New AI Models (Zero Code Change)
Add entry to `ai_service/router_config.yaml`:
```yaml
- cefr_range: ["B2","C1","C2"]
  request_type: "conversation"
  model: "anthropic/claude-3.5-sonnet"
  priority: 2   # fallback if primary unavailable
```

### 17.2 Additional Languages
Parameterise `target_language` in the system prompt. Change to `"Spanish"` or `"French"` to adapt the full teaching persona. DB schema is language-agnostic.

### 17.3 Mobile App
FastAPI REST backend is fully consumable by React Native or Flutter. No backend changes needed.

### 17.4 LMS Integration
FastAPI webhooks post progress events (session complete, level up, assignment done) to Moodle/Canvas. Config stored in `lms_integrations` table.

### 17.5 Phoneme-Level Pronunciation (v2)
Replace Whisper confidence proxy with `facebook/wav2vec2` for per-phoneme IPA comparison. Enables feedback: "Your /θ/ in 'think' sounds like /s/ — try placing your tongue between your teeth."

### 17.6 Parent Portal
Read-only parent account linked to student. Weekly progress email via Celery. Session time limits enforced by API via `session_time_limit` in users table.

---

## 18. Deployment Notes

### 18.1 Development

```bash
# Start all services (dev profile includes pgadmin)
docker compose --profile dev up --build

# Run migrations
docker compose exec api alembic upgrade head

# Seed CEFR config and badge criteria
docker compose exec api python -m app.scripts.seed_config

# Run tests
docker compose exec api pytest tests/ -v --asyncio-mode=auto

# API docs
open http://localhost:8000/docs
```

### 18.2 Production

1. Set all secrets in `.env`.
2. Obtain TLS certificate (Let's Encrypt) — place in `nginx_certs` volume.
3. Register Telegram webhook:
   ```bash
   curl -F "url=https://yourdomain.com/webhook/telegram" \
        https://api.telegram.org/bot<TOKEN>/setWebhook
   ```
4. Start: `docker compose up -d`
5. Monitor: `docker compose logs -f api`

### 18.3 Scaling

- **API:** Stateless → add replicas behind Nginx upstream.
- **Celery workers:** Scale independently by queue (audio is CPU-heavy, runs on dedicated workers).
- **Database:** Read replicas for teacher dashboard; primary for writes.
- **MinIO:** Multi-node cluster for high-volume audio.

---

## 19. Pedagogical Summary — Design Principles Encoded in the System

| Principle | Where Implemented |
|---|---|
| Anxiety reduction before assessment | 2 warm-up turns before placement test |
| Sandwich feedback model | Session summary system prompt, enforced by AI |
| Level-appropriate correction strategies | `correction_strategy_config` table + system prompt Layer 3 |
| Never say "wrong" or "incorrect" | Prohibited behaviors in AI persona |
| Self-correction encouraged at B2+ | Elicitation strategy in correction config |
| Fossilised errors need dedicated remediation | Nightly Celery job + auto-assignment creation |
| Gamification celebrates language, not just attendance | Badge criteria tied to language milestones |
| Session quality threshold for streaks | `session_quality_score` computation |
| Teacher controls level advancement | Provisional vs confirmed CEFR split |
| Motivation monitoring and alerts | `motivation_trend` field + nightly Celery task |
| Cultural sensitivity to L1 interference | AI persona instructions list common L1 patterns |
| GDPR / student data rights | Delete API, audio purge, soft delete |
| Parity across web and Telegram | Channel-agnostic API; Telegram is a thin adapter |
| Pronunciation modeled, never criticised | `model_and_invite` mode in Audio Service |

---

## 20. Glossary

| Term | Definition |
|---|---|
| CEFR | Common European Framework of Reference for Languages. Levels: A1, A2, B1, B2, C1, C2. |
| Provisional CEFR | AI-assigned level that adapts dynamically with session signals. Not official until confirmed. |
| Confirmed CEFR | The official level, confirmed by teacher or after explicit assessment. Used in reports. |
| Recast | AI restates the student's sentence using the correct form, without explicitly naming the error. |
| Fossilised error | An error a student makes in ≥ 80% of sessions over 30 days; resistant to incidental correction. |
| Sandwich feedback | Feedback structure: positive → constructive → positive. Maintains motivation. |
| Session quality score | Computed metric (exchange count + vocabulary richness + error rate + duration) to qualify a session for streak. |
| Whisper confidence | Word-level transcription confidence score from OpenAI Whisper API. Used as pronunciation proxy. |
| OpenRouter / RouteAI | API aggregator that routes requests to multiple AI providers (OpenAI, Anthropic, etc.) via a unified interface. |
| Celery | Python distributed task queue for async background jobs (PDF generation, nightly analytics). |
| MinIO | Self-hosted S3-compatible object storage for audio files. |
| TTS | Text-to-Speech — OpenAI TTS API for AI tutor voice responses. |
| STT | Speech-to-Text — OpenAI Whisper API for student voice transcription. |
| JWT | JSON Web Token — used for stateless authentication. |
| L1 | A student's first (native) language. L1 interference causes predictable error patterns in L2 (English). |

---

*End of design prompt — English AI Teacher Platform.*
*This document is the complete brief for sprint planning and developer task breakdown.*
*It is not implementation code.*
