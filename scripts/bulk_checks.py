"""Acceptance checks 2, 7, 8 and 9, run in-process through the real ASGI app.

The live API allows 30 requests/minute, so thousands of calls are made against the same
code with the limit raised. Run:  python scripts/bulk_checks.py
"""
import math
import string
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

client = TestClient(create_app(Settings(behind_tls_proxy=True, rate_limit=10**9)),
                    headers={"X-Forwarded-Proto": "https"})
SIZES = {"lower": 26, "upper": 26, "digit": 10, "symbol": 23}  # written out independently


def get(query: str) -> dict:
    r = client.get("/password?" + query)
    assert r.status_code == 200, r.text
    return r.json()


print("== Check 2: 10,000 passwords, duplicate count ==")
passwords = [get("length=20")["password"] for _ in range(10_000)]
print(f"generated={len(passwords)} unique={len(set(passwords))} duplicates={len(passwords) - len(set(passwords))}")

print("\n== Check 7: symbols=false x 1000 ==")
bad = sum(1 for _ in range(1000)
          if set(get("length=16&symbols=false")["password"]) & set(string.punctuation))
print(f"calls=1000 passwords_containing_a_symbol={bad}")

print("\n== Check 8: uppercase=false&digits=false x 1000 ==")
forbidden = set(string.ascii_uppercase + string.digits)
bad = sum(1 for _ in range(1000)
          if set(get("length=16&uppercase=false&digits=false")["password"]) & forbidden)
print(f"calls=1000 passwords_containing_upper_or_digit={bad}")

print("\n== Check 9: entropyBits = length x log2(alphabet) ==")
ok = True
for length in (8, 20, 64):
    body = get(f"length={length}")
    alphabet = sum(SIZES[c] for c in body["classes"])
    expected = round(length * math.log2(alphabet), 1)
    match = expected == body["entropyBits"]
    ok &= match
    print(f"length={length}: {length} x log2({alphabet}) = {length} x {math.log2(alphabet):.4f} "
          f"= {expected}  | API says {body['entropyBits']}  -> {'MATCH' if match else 'MISMATCH'}")
sys.exit(0 if ok else 1)
