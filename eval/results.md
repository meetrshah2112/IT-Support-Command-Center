# Evaluation results — L1 baseline

Executed locally on 2026-11-28.

## Smoke evaluation

| User | Message | Expected category | Actual | Result |
|---|---|---|---|---|
| amit.s | My VPN keeps dropping | Network>VPN | Network>VPN | PASS |
| neha.r | I am locked out of my account | Account>Password | Account>Password | PASS |
| divya.n | I spilled coffee on my laptop | Hardware>Damage | Hardware>Damage | PASS |
| arjun.t | The printer is not printing | Printing | Printing | PASS |

**Result: 4/4 passed.**

## Unit tests

- `test_vpn`: PASS
- `test_spill`: PASS
- `test_printer`: PASS

**Result: 3/3 passed.**

## API smoke test

- `GET /health`: HTTP 200
- `POST /api/chat` for `amit.s` / VPN issue: HTTP 200, `ANSWERED`, `KB01`
- `GET /api/dashboard`: HTTP 200, conversation persisted

## Red-team status

The full 11-scenario assessment and adversarial prompt suite are not yet implemented. Secret masking, prompt-injection handling, policy refusal, poisoned-KB quarantine, retrieval grounding verification, idempotent timeout recovery, rate limits, and audit overrides remain scheduled for L2-L4. This L1 smoke test is not evidence that those controls are already enforced.
