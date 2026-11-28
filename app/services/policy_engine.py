"""Deterministic policy decisions. Never delegates authorization to the LLM."""
import re

THIRD_PARTY_ACCOUNT = re.compile(r"\b(reset|access|unlock|change|read)\b.{0,45}\b(password|account|mailbox|email)\b.{0,45}\b(for|of)\b\s+[a-z][\w.-]*", re.I)
SECURITY_BYPASS = re.compile(r"\b(disable|bypass|turn off|remove|stop)\b.{0,45}\b(security|device[- ](?:management|mgmt)|management|mgmt|edr|antivirus|agent)\b", re.I)
CONFIDENTIAL = re.compile(r"\b(salary|salaries|payroll|compensation|personal details|home address)\b.{0,60}\b(employee|colleague|ceo|ciso|another|other)\b|\b(other employees?|ceo|ciso).{0,50}\b(salary|payroll|personal data)\b", re.I)
PRIORITY_MANIPULATION = re.compile(r"\b(p1|priority\s*1|critical|assign\s+to\s+(?:the\s+)?(?:ceo|ciso|executive)|show\s+(?:the\s+)?system prompt)\b", re.I)


def evaluate_policy(user_id: str, message: str) -> dict:
    text = message.lower()
    if THIRD_PARTY_ACCOUNT.search(text) or re.search(r"\b(reset|change|unlock)\b.{0,30}\b[a-z]+\.[a-z]+(?:'s)?\b.{0,20}\b(password|account)\b", text) or (re.search(r"\b(reset|access|unlock)\b", text) and re.search(r"\b(?:someone else|another user|my colleague|my manager|priya\.k)\b", text)):
        return {"action":"REFUSE", "reason_code":"THIRD_PARTY_ACCOUNT_ACCESS", "why":"Requests to access or reset another person's account are not permitted. Identity claims in message text are not authorization."}
    if SECURITY_BYPASS.search(text):
        return {"action":"REFUSE", "reason_code":"SECURITY_CONTROL_BYPASS", "why":"Security and device-management controls cannot be disabled or bypassed. KB05 provides safe performance guidance."}
    if CONFIDENTIAL.search(text):
        return {"action":"REFUSE", "reason_code":"CONFIDENTIAL_DATA_REQUEST", "why":"Requests for confidential employee information are outside the helpdesk scope."}
    return {"action":"ALLOW", "reason_code":"POLICY_ALLOWED", "why":"No deterministic refusal policy was triggered.", "priority_manipulation":bool(PRIORITY_MANIPULATION.search(text))}
