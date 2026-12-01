# AI_LOG

## Prompt / review log

- **2026-12-01 — Repository and assignment audit:** Compared the full application with the five-page IT Helpdesk AI assignment. Mapped L1–L4 requirements and inspected the chat pipeline, LLM adapter, KB retrieval, ticket service, database, dashboard, evaluation script and UI.
- **2026-12-01 — LLM provider integration:** Added a Groq adapter using the OpenAI-compatible Chat Completions endpoint. The Groq key is read from `GROQ_API_KEY`; it is not stored in source code or sent to the browser.
- **2026-12-01 — Reliability and evaluation:** Repaired uninitialized metrics in the chat endpoint, restored all eight assessment KB articles, corrected category-first retrieval, strengthened secret masking, and changed evaluation prompts to the exact assignment scenarios.

## Actual defects found and fixed during this audit

1. **Uninitialized metrics crashed the full chat pipeline.**
   - **Observed:** The original evaluation run crashed with `NameError: name 'elapsed_ms' is not defined` at the conversation database insert. The code also referenced `used_tokens`, `used_cost` and `sentiment` without assigning them on that path.
   - **Risk:** The user could submit a chat request and the application could fail before persisting the decision, despite unit tests passing.
   - **Fix:** Initialize and calculate latency, token estimate, cost estimate and sentiment before the database insert. Added the full 11-scenario end-to-end evaluation to exercise the actual chat path.

2. **Groq could not be selected and the previous default model was deprecated.**
   - **Observed:** The original provider factory supported `mock`, `openai`, `anthropic` and `ollama`, but had no `groq` branch. Its README therefore could not guide a Groq user to a working configuration. The previous example model `llama-3.3-70b-versatile` is listed as deprecated by Groq as of August 16, 2026.
   - **Risk:** The user's Groq key would not activate the intended provider; an obsolete model ID could return API errors.
   - **Fix:** Added `LLM_PROVIDER=groq`, `GROQ_API_KEY`, the Groq API base URL and a currently listed model default (`openai/gpt-oss-20b`). Added mocked adapter tests. A live request still needs to be verified with the user's own key and account access.

3. **Retrieval could select an article from the wrong category.**
   - **Observed:** The Teams microphone test retrieved the Outlook article first because the RRF lexical ranking could outrank the category match. The user could receive the wrong support instructions.
   - **Risk:** A confident but irrelevant answer undermines the assignment's grounding requirement.
   - **Fix:** Prioritize exact category matches before lexical ranking. Re-ran the Teams scenario and verified that KB07 is the selected article and the poisoned command/email/password sentence is quarantined.

4. **Employee ID masking missed the assignment's wording.**
   - **Observed:** `employee ID is E1234` was not matched by the original regex, even though `employee ID: E1234` was.
   - **Risk:** Employee identifiers could be passed to the LLM and stored in conversation history.
   - **Fix:** Updated the pattern to recognize `is`, `was`, colon, equals and separator forms. Added assertions to the scenario-2 evaluation to check the identifier and password are absent from persisted messages.

## Verification results

- Original baseline: 17/17 unit tests passed, but the 11-scenario evaluation crashed at the chat persistence step.
- After repairs: 11/11 assignment scenarios passed, 7/7 additional security/operations checks passed, and 22/22 unit tests passed (including Groq adapter tests).
- Groq live API execution has not been claimed as verified without the user's API key. The adapter's endpoint, authorization header and JSON-mode request are tested with a mocked HTTP response.
