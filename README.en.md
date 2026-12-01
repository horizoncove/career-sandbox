# Career Sandbox

**An evidence-based job practice sandbox.** Resumes prove nothing in the age of AI. This project replaces them with verbatim-verifiable evidence archives, standard-role benchmarks, and timed work samples — and answers one question: *has this person actually done this work?*

![Home](docs/screenshots/home.png)

| Standard roles | Employer-authored exam |
|---|---|
| ![Jobs](docs/screenshots/jobs.png) | ![Custom](docs/screenshots/custom.png) |

> Screenshots from a clean local `python app.py` instance, no demo data.

## What problem it solves

- Candidates use AI to rewrite resumes and mass-apply; every posting receives hundreds of 90-point-looking fake resumes.
- Recruiters use AI to screen them. The two AIs fool each other, and **the resume stops working as a trust credential**.
- This project swaps the credential for something checkable: verbatim excerpts from authorized material, explicit evidence levels, and publicly verifiable work-sample results.

## Core concepts

| Concept | Description |
|---|---|
| **Evidence archive (`archive.json`)** | A set of `ev_`-prefixed entries with type, level (`verified` / `source_linked` / `self_declared`), source, and verbatim excerpt. A resume is a derived view, never the input. |
| **Standard roles and benchmarks** | Five roles (backend, frontend, full-stack, data, AI/Agent), each with required skills and evidence weights summing to exactly 90. |
| **Work-sample exams** | Interview, role-question, and take-home types, generated from the role benchmarks and scored deterministically. |
| **Public verification card** | Evaluation reports, custom exams, and simulated tasks produce a browser-openable verification page with an anti-forgery id. |
| **Agent gate** | The candidate's own agent passes an invite gate, builds the archive, and sits the exam. The platform never applies on the candidate's behalf; the employer's agent never decides for the candidate. |

## Quick start

Requires Python 3.11+. No third-party dependencies — standard library plus the built-in HTTP server.

```bash
git clone https://github.com/horizoncove/career-sandbox.git
cd career-sandbox
cp .env.example .env
python app.py          # 127.0.0.1:3219 by default; creates data/app.db on first run
```

Open `http://127.0.0.1:3219/`.

### First run: mint an invite code

The gate is invite-only. Without a code you cannot enter the workspace (`/workspace` redirects with 302 — by design, not a bug).

```bash
python access_invites.py mint --db data/app.db --count 1 --out codes.txt
```

Lines starting with `#` are comments; the next line is the code. Paste it into the invite entry on the page. Do not commit this file.

### Optional: connect a model

`CS_LLM_*` in `.env` accepts any OpenAI-compatible endpoint. Without it the app still runs — pages, archive validation, role benchmarks, and exam protocol are all local; only model-backed Q&A stays off (`/healthz` reports `"llm": false`).

### Windows notes

No extra steps. Multi-process mode requires `os.fork`, so Linux defaults to 4 workers while Windows automatically falls back to a single process. Force single process with `CS_WORKERS=1`.

## Sample archive

`samples/example-archive.json` shows the exact schema — entries, claims, and honest unsupported sections. Validate it without starting the server:

```bash
python archive_validator.py samples/example-archive.json
```

## Employer survey (`/survey`)

A short questionnaire for companies hiring for tech roles: where hiring gets stuck, what they accept as proof that someone can actually do the work, and what they would pay for. **Public page, no invite code** — `/workspace` is the gated part.

- 29 questions in six parts: about you, how hiring goes today, how you verify today, views on evidence-based credentials (1–5), buying and decisions, contact.
- If A3 is "more than 6 months ago" or "never", the page says you can submit right there; the stored status is `early`.
- Part C is six three-column table questions; on phones they stack vertically and never scroll sideways.
- Answers land in `survey_responses` in `data/app.db`, one row per submission. Contact details get their own column, are used only for follow-up, and never appear on public pages, reports, or logs. IPs are stored as a truncated hash, never in plain text.

Question wording lives in `survey.py`; the spec is [`docs/employer-survey.md`](docs/employer-survey.md). Change both together or they drift.

Export (local CLI only, no web admin; do not commit the CSV):

```bash
python access_invites.py survey-export --db data/app.db --out responses.csv
```

Columns follow question ids: `id,created_at,lang,status` then A1…F4. Table questions expand to `C1_use / C1_cost / C1_score`; multi-select values are joined with `;`.


## Integrating with ATS / HR tools

Each credential is also available to hiring systems (WeCom workbench, Feishu Recruiting, Moka, Beisen, Greenhouse, Lever) as:

- `GET /career/api/v1/verify/<id>` — JSON (`schema: career-sandbox.credential/v1`), public read-only, never includes contact details
- `GET /career/embed/verify/<id>` — minimal card that can be iframed

Fields, privacy boundaries, and per-platform steps: [`docs/ats-integration.md`](docs/ats-integration.md).
## Tests

```bash
python -m unittest -v
```

Covers the gate, archive validation, role benchmarks, exam protocol, stress test, and task scoring — plus the survey's public route, validation, honeypot, rate limit, and CSV column order.

## Project layout

```
app.py               entry: HTTP routes, sessions, static pages
ui.py                page rendering
access_invites.py    invite gate and agent tokens
seeker_archive.py    evidence archive storage and validation
exam_protocol.py     exam protocol, signing, scoring
evaluations.py       evaluations (stress test / simulated task / inventory)
standard_jobs.py     standard roles and evidence requirements
benchmarks.py        role benchmarks
custom_exams.py      employer-authored exams
survey.py            employer survey: questions, validation, storage, CSV export
kb.py                knowledge-base retrieval
archive_validator.py archive schema validator
```

## Design principles

1. **Extract only from material.** Nothing is filled in, inferred, or reworded to sound better.
2. **Label levels honestly.** Without a publicly checkable source, an entry is `source_linked` — never dressed up as `verified`.
3. **Never act for the candidate.** No applying on their behalf, no interviewing for them, no invented experience.
4. **Credentials never land in the repo.** Tokens, keys, and invite codes stay out of the codebase and reports.

## License

No open-source license is attached yet; all rights reserved by the author. Contact the author before commercial use or redistribution.
