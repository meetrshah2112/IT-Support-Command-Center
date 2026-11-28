# IT Helpdesk AI Assistant

A local-first helpdesk assessment project. L1 provides a working FastAPI chat flow, deterministic keyword classification, SQLite conversation/ticket persistence, mock employee directory, a basic knowledge-base lookup, and a single-page dashboard.

## Run in at most 3 commands

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt; uvicorn app.main:app --reload
```

That is three commands (the last line installs dependencies and starts the server). On macOS/Linux, activate with `source .venv/bin/activate` instead. Open http://127.0.0.1:8000. No API key or Redis is required for mock mode.

## Architecture

```mermaid
flowchart TD
  A[Employee chat] --> B[Mock session identity]
  B --> C[Keyword classifier]
  C --> D[Knowledge lookup]
  D --> E{Article found and confidence sufficient?}
  E -->|Yes| F[Grounded KB response]
  E -->|No| G[Ticket service]
  F --> H[SQLite conversation record]
  G --> H
  H --> I[Helpdesk dashboard]
```

## Decision flow

The selected mock user is validated against `data/directory.json`. The L1 classifier maps the message to a configured category and priority. The KB service looks for an article in that category. A matching article is returned; hardware damage is always routed to a ticket; unmatched requests are ticketed rather than answered speculatively.

## LLM versus code

| Responsibility | L1 owner |
|---|---|
| Mock identity validation | Code |
| Category and priority suggestion | Keyword classifier (code fallback) |
| Article lookup | Code |
| Hardware-damage routing | Code |
| Ticket deduplication by open user/category | Code |
| Persistence and dashboard metrics | Code |
| LLM provider boundary | `LLMClient` interface; mock implementation |

## Configuration

Categories and keyword mappings live in `config/categories.yaml`; confidence and deny-pattern settings live in `config/policy.yaml`. Employee and KB seed data live under `data/`. `.env.example` documents the future provider settings. Never commit `.env`.

## Known L1 limitations

L1 is deliberately a baseline, not the completed security/RAG assessment. Secret masking, injection screening, hybrid retrieval, poisoning quarantine, policy refusals, Redis fallback, rate/cost limits, idempotent retry/outbox, append-only override audit, and full evaluation are scheduled for L2-L4. The mock LLM currently does not send data to an external provider.

## Security and operations questions

- **What leaves the app to the model provider?** In L1, nothing: the mock provider is local. A real provider adapter must receive only sanitized message content and retrieved KB chunks.
- **What happens in an LLM outage?** L1 uses deterministic keyword classification; no external LLM is required.
- **How are duplicates/timeouts handled?** L1 links an existing open ticket for the same user/category. Idempotency keys, timeout reconciliation, and outbox retry are L3 work.
- **How is cost capped?** L1 incurs no model cost. Per-user rate/token budgets are planned for L4.

## Dashboard screenshot

Run the app, open `http://127.0.0.1:8000`, select a mock employee, submit a test issue, then capture the full browser window showing the decision overview and recent conversations.
