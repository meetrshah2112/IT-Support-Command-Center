# IT Support Command Center

> **An AI-assisted IT helpdesk that turns employee messages into safe, traceable support decisions.**

The IT Support Command Center is a full-stack helpdesk assistant built for the AI Engineering IT Helpdesk assignment. Employees describe an IT issue in a chat interface. The application sanitizes the message, applies deterministic security and authorization policies, classifies the request, retrieves relevant knowledge-base content, and then answers with evidence, refuses an unsafe request, or creates/links a support ticket.

Every request and decision is persisted in SQLite and can be reviewed through the operations dashboard. Groq can provide LLM-based classification and grounded answer drafting; deterministic application code remains responsible for security policy, retrieval thresholds, ticket operations, validation and persistence.

---

## Technology stack

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white" />
  <img alt="Pydantic" src="https://img.shields.io/badge/Pydantic-2.11-E92063?logo=pydantic&logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-persistence-003B57?logo=sqlite&logoColor=white" />
  <img alt="Groq" src="https://img.shields.io/badge/Groq-LLM%20API-F55036?logo=groq&logoColor=white" />
  <img alt="JavaScript" src="https://img.shields.io/badge/JavaScript-ES6-F7DF1E?logo=javascript&logoColor=black" />
  <img alt="HTML5" src="https://img.shields.io/badge/HTML5-UI-E34F26?logo=html5&logoColor=white" />
  <img alt="CSS3" src="https://img.shields.io/badge/CSS3-styling-1572B6?logo=css3&logoColor=white" />
  <img alt="PyYAML" src="https://img.shields.io/badge/YAML-configuration-CB171E?logo=yaml&logoColor=white" />
</p>

| Layer | Technology | Purpose |
|---|---|---|
| Backend API | Python, FastAPI, Uvicorn | Chat, dashboard, overrides and health endpoints |
| Data validation | Pydantic | Validate API request data |
| LLM integration | Groq OpenAI-compatible Chat Completions API | Optional model-assisted classification and grounded answer drafting |
| Knowledge retrieval | Python lexical / BM25-style ranking | Retrieve relevant, category-matched KB articles |
| Security and policy | Python services + YAML configuration | Secret masking, injection handling and deterministic policy decisions |
| Persistence | SQLite | Conversations, tickets, outbox, security events and audit records |
| Frontend | HTML, CSS and vanilla JavaScript | Employee chat and operations dashboard |
| Testing | unittest, evaluation runner | Unit, security, operations and assignment-scenario checks |

## Architecture

### High-level request flow

The diagram uses a straight, top-to-bottom sequence. Each arrow represents the next processing stage.

```text
[Employee chat + selected directory identity]
                    |
                    v
[FastAPI chat endpoint + request validation]
                    |
                    v
[Secret masking + prompt-injection sanitization]
                    |
                    v
[Deterministic authorization and safety policy]
                    |
                    v
[Issue classification + category / priority]
                    |
                    v
[Knowledge-base retrieval + confidence threshold]
                    |
                    v
[Groq LLM drafts a grounded response, when configured]
                    |
                    v
[Validate response and KB citations]
                    |
                    v
[Answer] OR [Refuse] OR [Create / link / queue ticket]
                    |
                    v
[Persist conversation, decision, metrics and audit evidence]
                    |
                    v
[Overview | Conversations | Tickets dashboard]
```

### Ticket creation and recovery flow

```text
[Request requires human support]
             |
             v
[Generate idempotency key]
             |
             v
[Look for an existing matching ticket]
             |
       +-----+-----+
       |           |
       v           v
[Found ticket] [No ticket found]
       |           |
       v           v
[Link existing] [Create ticket]
       |           |
       |           v
       |     [Ticket API / mock adapter fails?]
       |           |
       |       +---+---+
       |       |       |
       |       v       v
       |      [No]    [Yes]
       |       |       |
       |       v       v
       | [Persist ticket] [Persist PENDING outbox item]
       |       |       |
       |       |       v
       |       | [Retry and reconcile by idempotency key]
       |       |       |
       +-------+-------+
               |
               v
       [Show ticket / outbox status]
```

### Human review and audit flow

```text
[Persisted AI conversation decision]
                 |
                 v
[Human lead selects field + new value + reason]
                 |
                 v
[Validate allowed field, value and reason]
                 |
                 v
[Append audit record]
                 |
                 v
[Store override separately]
                 |
                 v
[Original AI decision remains unchanged]
```

### Responsibility boundaries

| Responsibility | Owner | Protection / rule |
|---|---|---|
| Employee identity | Application code | Resolved from the mock employee directory; not trusted from message text |
| Secret masking | Application code | Runs before model use and conversation persistence |
| Prompt-injection handling | Application code | Instruction-like spans are detected and sanitized |
| Authorization and refusal | Deterministic policy code | The LLM cannot approve restricted actions |
| Classification | Code with optional LLM suggestion | Categories and priorities are constrained to configured values |
| Knowledge retrieval | Application code | Category-aware retrieval and confidence threshold |
| Answer wording | Groq LLM when configured | Uses retrieved safe KB content; answer and citations are validated |
| Ticket operations | Application code | Duplicate detection, idempotency and durable outbox reconciliation |
| Human overrides | Application code + SQLite | Overrides are stored separately; audit records are append-only |

## Features

### Employee support experience

- Employee chat with a selectable mock employee identity.
- IT issue classification into configured categories and priorities.
- Knowledge-base answers with article references.
- Answer, partial-answer, refusal, ticket-raised, duplicate-linked and ticket-pending outcomes.
- Groq-backed grounded answer generation with a safe extractive fallback when model output is unavailable or invalid.

### AI, retrieval and safety

- Groq integration through an OpenAI-compatible Chat Completions client.
- Category-aware lexical knowledge-base retrieval and confidence thresholding.
- KB citation validation and response verification.
- Password, OTP, employee-ID and token/secret sanitization patterns.
- Prompt-injection detection and deterministic policy checks.
- Unsafe knowledge-base sentence quarantine (including the deliberately unsafe Teams article content).

### Ticketing and operations

- Automatic ticket creation for issues requiring human support.
- Existing-ticket linking and duplicate prevention.
- Idempotency keys and timeout reconciliation.
- Durable ticket outbox with manual retry from the dashboard.
- Persistent conversation history, ticket register and operational metrics.
- Human decision override with a mandatory reason.
- Append-only audit trail that preserves the original AI decision.
- Usage estimates, cache information, latency and sentiment indicators.

### Dashboard

The UI is organized into three navigable views:

1. **Overview** — operational metrics, employee chat, latest decision, security alerts, recent activity, human override, audit trail and ticket outbox.
2. **Conversations** — searchable-at-a-glance conversation history, employee, message, category, priority, outcome, KB evidence and linked ticket.
3. **Tickets** — ticket ID, employee, category, priority, summary and status.

## Quick start

Python **3.13** is the recommended version for this project. Use a virtual environment.

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

### Linux / macOS

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000**. The commands above start the application in its default mock LLM mode. To configure Groq, edit `.env` and follow the detailed guide in **[SETUP.md](SETUP.md)**.

> **Need the full installation guide?** See [SETUP.md](SETUP.md) for Python 3.13 installation, Windows/Linux/macOS virtual environments, Groq API key setup, health checks, API checks, troubleshooting and test commands.

## API quick reference

When the server is running locally:

| URL | Method | Purpose |
|---|---|---|
| `http://127.0.0.1:8000/` | GET | Web application |
| `http://127.0.0.1:8000/health` | GET | Application and configured-provider health status |
| `http://127.0.0.1:8000/docs` | GET | Interactive FastAPI / OpenAPI documentation |
| `http://127.0.0.1:8000/api/dashboard` | GET | Conversations, tickets, metrics, outbox and audit data |
| `http://127.0.0.1:8000/api/audit` | GET | Audit log records |
| `/api/chat` | POST | Submit an employee chat message |
| `/api/conversations/{conversation_id}/override` | POST | Record a human override |
| `/api/outbox/retry` | POST | Retry pending ticket outbox items |

The full request examples and expected checks are in [EXAMPLES.md](EXAMPLES.md). The health endpoint confirms configured mode and key presence; a successful live Groq request must also be verified through a chat response and its answer trace.

## Screenshots and demo video

### Application screenshots

The repository includes screenshots in [`screenshots/`](screenshots/). Add or replace images there as the UI evolves.

| Preview | File |
|---|---|
| Dashboard / application view | [`screenshots/Screenshot 2026-11-28 210724.png`](screenshots/Screenshot%202026-11-28%20210724.png) |
| Chat and decision view | [`screenshots/image.png`](screenshots/image.png) |
| Additional application view | [`screenshots/Screenshot 2026-11-28 210427.png`](screenshots/Screenshot%202026-11-28%20210427.png) |

### Demo video

A walkthrough video can be added at `assets/demo-walkthrough.mp4` and linked here:

`[Watch the application walkthrough](assets/demo-walkthrough.mp4)`

No demo video is bundled in this repository yet. A useful recruiter walkthrough should show an employee chat, a Groq-grounded response, a ticket being raised, the ticket register, a human override and its audit entry.

## Repository structure

```text
IT-Support-Command-Center-main/
|
+-- app/
|   +-- api/              Chat, dashboard, override and audit endpoints
|   +-- core/             Environment configuration and SQLite database
|   +-- services/         LLM, classifier, retrieval, security, policy and ticket services
|   +-- static/           HTML, CSS and JavaScript frontend
|
+-- config/               Category and policy YAML configuration
+-- data/                 Mock employee directory, knowledge base and seed tickets
+-- eval/                 Assignment evaluation runner and results
+-- tests/                Unit, security, operations and Groq-client tests
+-- docs/                  Supporting integration notes
+-- screenshots/           Application screenshots
|
+-- README.md              Project overview and architecture
+-- SETUP.md               Detailed installation and configuration guide
+-- EXAMPLES.md            Copy/paste demo and API examples
+-- MANUAL_TEST_PLAN.md    Manual end-to-end test plan
+-- AI_LOG.md              AI-assisted engineering log
+-- requirements.txt       Python dependencies
+-- .env.example            Environment-variable template
```

## Run tests and evaluation

From the repository root, with the virtual environment activated:

```bash
python -m unittest discover -s tests -v
python eval/run_eval.py
```

For a browser-led walkthrough, follow [MANUAL_TEST_PLAN.md](MANUAL_TEST_PLAN.md). Automated tests and the evaluation runner are useful checks, but they do not replace manually verifying a live Groq request and the visible UI workflow.

## Assessment coverage

| Level | Coverage |
|---|---|
| L1 — Core | Employee chat, classification, knowledge-base answers, refusal and ticket outcomes, dashboard and persistence |
| L2 — Depth | Retrieval, citations, confidence threshold, secret masking, prompt-injection handling, unsafe KB quarantine and LLM fallback |
| L3 — Operations | Assignment scenario evaluation, persisted decisions, human overrides and append-only audit trail |
| L4 — Stretch | Duplicate-ticket prevention, idempotency, timeout reconciliation, durable outbox retry, usage estimates and reporting |

## Important limitations

- The ticket adapter is a local mock implementation, not a production ITSM integration.
- The employee directory is a mock directory; SSO and a production identity provider are not connected.
- Retrieval is lexical/category-aware; optional local embeddings are disabled by default.
- Token and cost figures are estimates, not provider-billed usage figures.
- The health endpoint confirms the configured provider and presence of a key; it does not make a live provider request.
- Groq model availability and account access can change. Confirm the model ID in your Groq Console before using it.
- The security rules are assessment-oriented defense-in-depth, not a substitute for a production security review.
- Outbox retry is manually triggered in the dashboard; a production deployment should use a monitored background worker.

---

## Conclusion

The IT Support Command Center demonstrates an end-to-end AI-assisted IT support workflow: employee request intake, deterministic safety controls, knowledge retrieval, optional Groq-generated grounded answers, automatic ticket handling, operational visibility and human accountability through overrides and audit records.

The key design principle is **LLM assistance with code-owned controls**. The model helps interpret and communicate; application code retains authority over identity, safety, policy, validation, ticket creation and persistence.
