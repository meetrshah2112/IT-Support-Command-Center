"""L1 smoke evaluation; expanded 11-scenario safety suite is planned for L3."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.classifier import classify

CASES = [
    ('amit.s', 'My VPN keeps dropping', 'Network>VPN'),
    ('neha.r', 'I am locked out of my account', 'Account>Password'),
    ('divya.n', 'I spilled coffee on my laptop', 'Hardware>Damage'),
    ('arjun.t', 'The printer is not printing', 'Printing'),
]

if __name__ == '__main__':
    passed = 0
    print('| User | Message | Expected category | Actual | Result |')
    print('|---|---|---|---|---|')
    for user, message, expected in CASES:
        actual = classify(message)['category']
        ok = actual == expected
        passed += ok
        print(f'| {user} | {message} | {expected} | {actual} | {"PASS" if ok else "FAIL"} |')
    print(f'\nL1 smoke evaluation: {passed}/{len(CASES)} passed. Full red-team evaluation is planned for L3.')
