# Microsoft Teams integration design (L4)

This is a design document, not an enabled production bot. The current app remains a mock-user FastAPI application.

## Request flow

1. Register a Microsoft Bot Framework bot and configure its messaging endpoint to `POST /api/teams/messages` behind HTTPS.
2. Validate the Bot Framework JWT signature, issuer, audience, expiry and tenant claims using Microsoft identity/Bot Framework validation middleware. Reject unauthenticated requests.
3. Resolve the employee identity from the validated Azure AD (`oid`/tenant) claims using a server-side directory mapping. Never trust a display name, email or user ID typed into the Teams message.
4. Extract the message text and conversation reference. Pass the resolved internal user ID and text through the same sanitization, injection screening, rate/cost budgets, policy, retrieval and ticket pipeline used by `/api/chat`.
5. Reply through the Bot Framework adapter. Store only masked message content and operational metadata.

## Adapter boundary

Implement a `TeamsIdentityResolver` and `TeamsActivityAdapter` at the transport boundary. The adapter must call a shared application service (the same service used by `/api/chat`) rather than duplicating policy or safety logic. Do not expose a public endpoint that accepts arbitrary `user_id` without verified token claims.

## Operational safeguards

- HTTPS only; validate Bot Framework tokens on every request.
- Enforce tenant allowlisting and map AAD object IDs to internal directory users.
- Do not log bearer tokens, raw activity payloads, passwords or OTPs.
- Apply the existing per-user rate and token budgets.
- Return a safe generic error to Teams; retain detailed diagnostics in protected server logs.
- Use idempotency keys for ticket actions and retain the L3 outbox behavior.
- Store Teams conversation references securely if proactive messages are later supported.

## Production work still required

Configure Azure Bot/Bot Framework resources, tenant registration, token validation middleware, identity mapping, secrets in a secret manager, HTTPS deployment, and integration tests. This document does not claim that a live Teams bot is deployed.
