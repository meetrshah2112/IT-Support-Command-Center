# Teams integration design (planned)

A Microsoft Bot Framework webhook should forward the activity text to the same helpdesk orchestration service used by `/api/chat`. Production identity must be derived from a validated Microsoft Entra ID/AAD token and mapped to the employee directory. Never accept identity or authorization claims from message text. The webhook should preserve the activity/conversation ID for idempotency and return the helpdesk outcome with a ticket reference when applicable.
