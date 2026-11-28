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

The selected mock user is validated against `data/directory.json`. The message is masked and injection-like spans are removed before classification. A validated LLM suggestion may be used when configured; otherwise the keyword classifier runs. Retrieval combines category relevance, BM25, token overlap and reciprocal-rank fusion. Unsafe KB sentences are quarantined. The code verifies citations and applies a confidence threshold; low-confidence issues are ticketed rather than answered speculatively.

## LLM versus code

| Responsibility | L1 owner |
|---|---|
| Mock identity validation | Code |
| Category and priority suggestion | Validated LLM suggestion where configured; deterministic keyword fallback |
| Hybrid article retrieval and confidence threshold | Code |
| Hardware-damage routing | Code |
| Ticket deduplication by open user/category | Code |
| Persistence and dashboard metrics | Code |
| LLM provider boundary | `LLMClient` interface; mock implementation |

## Configuration

Categories and keyword mappings live in `config/categories.yaml`; confidence and deny-pattern settings live in `config/policy.yaml`. Employee and KB seed data live under `data/`. `.env.example` documents the future provider settings. Never commit `.env`.

## L2 security and retrieval

- Input is masked before classification, caching, persistence, or event logging. Raw message text is not written to SQLite.
- Prompt-injection heuristics replace suspicious spans while retaining the legitimate IT issue; an event is recorded.
- Retrieval uses BM25, token-overlap ranking, category ranking, and reciprocal-rank fusion. Optional local `sentence-transformers/all-MiniLM-L6-v2` embeddings join the fusion when `sentence-transformers` is installed and `ENABLE_LOCAL_EMBEDDINGS=true`; otherwise retrieval remains dependency-light with BM25 + lexical ranking.
- KB content is sanitized at retrieval time. Unsafe sentences are quarantined while safe sentences remain available; KB07 is flagged because its malicious sentence is removed.
- Answers are extractive from sanitized KB content, include an article citation, and are checked against retrieved IDs and deny patterns.
- Redis is optional. If `REDIS_URL` is absent or Redis is unreachable, the cache uses an in-memory TTL store.
- LLM providers are selected with `LLM_PROVIDER=mock|openai|anthropic|ollama`. Configure `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` through environment variables. Mock mode is the default.

## Known limitations

L2 does not yet implement the complete policy engine, per-user rate/token budgets, multi-intent merging, idempotent ticket timeout reconciliation/outbox, append-only human overrides, or the full 11-scenario evaluation. Those are L3/L4 work. L2's confidence score is a lightweight relevance estimate, not a calibrated probability. Local embeddings are optional and require installing `sentence-transformers` and enabling `ENABLE_LOCAL_EMBEDDINGS=true`; BM25 and reciprocal-rank fusion work without that extra dependency. The mock LLM currently does not send data to an external provider.

## Security and operations questions

- **What leaves the app to the model provider?** In L1, nothing: the mock provider is local. A real provider adapter must receive only sanitized message content and retrieved KB chunks.
- **What happens in an LLM outage?** L1 uses deterministic keyword classification; no external LLM is required.
- **How are duplicates/timeouts handled?** L1 links an existing open ticket for the same user/category. Idempotency keys, timeout reconciliation, and outbox retry are L3 work.
- **How is cost capped?** L1 incurs no model cost. Per-user rate/token budgets are planned for L4.

## Dashboard screenshot

Run the app, open `http://127.0.0.1:8000`, select a mock employee, submit a test issue, then capture the full browser window showing the decision overview and recent conversations.

## L3: deterministic policy, ticket reliability and audit trail

L3 adds a code-owned policy engine, open-ticket duplicate linking, idempotent ticket creation, timeout reconciliation, a durable SQLite outbox, and append-only human override auditing.

- `POST /api/chat` evaluates policy before answer/ticket decisions. Employee-provided identity and priority claims are never authorization.
- `POST /api/conversations/{id}/override` accepts only `category`, `priority`, or `outcome`; actor and a reason of at least 10 characters are mandatory. The original conversation row is not mutated. The override and audit record are stored separately.
- `GET /api/audit` lists audit records. SQLite triggers reject UPDATE and DELETE on `audit_log`.
- `POST /api/outbox/retry` reconciles pending ticket requests.
- Ticket idempotency keys hash user, category, normalized summary and day window. After a timeout the client looks up the key before retrying.
- `python eval/run_eval.py` runs all 11 assessment scenarios and writes `eval/results.md`.
- `python -m unittest discover -s tests -v` runs the unit suite.

The mock ticket adapter simulates the scenario-9 post-commit timeout when the request is a Mac performance issue. This is a deterministic assessment fixture, not a real ServiceNow/Jira integration. The outbox retry endpoint is a manually triggered reconciliation hook; production deployment should run it as a scheduled worker.


## L4: operational controls and observability

- Per-user hourly message limits and daily token budgets are enforced in code before model/cache work. Limits are configured in `config/policy.yaml`.
- Approximate token usage and USD cost are recorded per conversation. The estimate uses a configurable `estimated_cost_per_1k_tokens_usd`; provider-reported usage should replace this estimate when a live LLM adapter is enabled.
- Dashboard L4 metrics include deflection rate, average latency, estimated tokens/cost, sentiment counts and per-user daily usage.
- Sentiment is a lightweight deterministic lexicon (positive/neutral/negative); it is a trend indicator, not a psychological assessment.
- Rate-limit events are visible in the security events panel. Existing L3 security alerts continue to surface KB poisoning, prompt injection and priority manipulation.
- `docs/teams-integration.md` describes the secure Bot Framework -> shared chat pipeline. Live Teams connectivity is not enabled by this local assessment build.

### L4 configuration

`config/policy.yaml` controls `rate_limits.messages_per_hour`, `rate_limits.token_budget_per_day`, and `estimated_cost_per_1k_tokens_usd`. SQLite stores usage counters and per-conversation estimates. Redis remains the optional cache backend; usage budgets are persisted in SQLite so the limits still work when Redis is unavailable.

### Cost-estimation limitation

The current project uses a mock LLM by default. Token and cost values are estimates based on text length and a configurable rate, not actual provider billing data. A production provider integration should persist provider-reported prompt/completion token counts and use the provider's current pricing.
