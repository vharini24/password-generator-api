# Password Generator API

Team: Harini V and Prabhanjan Balamurugan · Hashi Tech backend intern project, brief 03
Live URL: `https://password-generator-api-jqhw.onrender.com`

An HTTPS-only API that returns a cryptographically random password. The password exists only in memory and in
the response body: it is never logged, stored, cached, compressed, or placed in a URL, header or cookie.

## API contract

`GET /password?length=20&lowercase=true&uppercase=true&digits=true&symbols=true`

| Parameter | Type | Default | Rule |
|---|---|---|---|
| `length` | integer | 16 | ASCII digits only, 8 to 128 |
| `lowercase`, `uppercase`, `digits`, `symbols` | `true`/`false` (or `1`/`0`) | `true` | each at most once; at least one must be enabled |

Unknown, repeated, or all-disabled class parameters return 400.

```
200 {"password": "kR7#vQ2m!xL9pW4tZa8N", "length": 20, "entropyBits": 131.1, "classes": ["lower","upper","digit","symbol"]}
400 {"error": "INVALID_LENGTH",    "message": "length must be an integer from 8 to 128"}
400 {"error": "INVALID_PARAMETER", "message": "..."}
429 {"error": "RATE_LIMITED",      "message": "30 requests per minute"}   (+ Retry-After header)
GET /health -> 200 {"status": "ok"}
```

Every response carries `Strict-Transport-Security`. Every `/password` response (200, 400, 429, 500) also carries
`Cache-Control: no-store, no-cache, must-revalidate, private` and `Pragma: no-cache`, and is never compressed.
Plain `http` requests receive `301` to the `https` URL.

Symbols: `!@#$%^&*()-_=+[]{};:,.?` (23). Alphabet sizes: lower 26, upper 26, digit 10, symbol 23.

## Design decisions

* **Randomness:** `secrets.choice` only (OS CSPRNG). No other random source is imported anywhere.
* **Class guarantee by rejection sampling:** every position is drawn uniformly from the whole alphabet; if an enabled
  class is missing, the whole password is discarded and redrawn. No class is favoured. `entropyBits` is
  `length x log2(alphabet size)` as the brief defines it. Strictly, excluding passwords that miss a class removes a
  little entropy (about 1 bit at length 8, negligible above that), so the reported figure is a slight upper bound.
* **Access log:** `method path status duration` to stdout. The query string is never read by the logger, and
  uvicorn's own access log (which includes it) is switched off.
* **HTTPS only:** the app refuses to start unless it holds TLS keys (`TLS_CERT` + `TLS_KEY`) or the operator declares
  `BEHIND_TLS_PROXY=1` (hosting platform terminates TLS). Both `run.py` and the app's startup hook enforce this.
  In proxy mode the scheme comes from `X-Forwarded-Proto`; anything not `https` gets the 301.
* **Rate limit:** 30 requests/minute/IP on `/password`, sliding window, in memory (`app/ratelimit.py`).
* **No compression:** no gzip middleware; any `Content-Encoding` header is stripped defensively.
* No `/docs` or `/openapi.json` endpoints, to keep the surface small.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest                                   # 24 tests

# direct HTTPS with a throwaway self-signed certificate
./scripts/gen_cert.sh
TLS_CERT=certs/dev.crt TLS_KEY=certs/dev.key PORT=8443 python -u run.py | tee server.log

# proxy mode (shows the http -> https 301 locally)
BEHIND_TLS_PROXY=1 PORT=8000 python run.py
curl -i http://localhost:8000/password
```

## Deploy (Render, free web service)

1. Push the repo to GitHub, create a *Web Service* from it on Render, plan **Free** (Blueprint: `render.yaml`).
2. Build `pip install -r requirements.txt`, start `python run.py`, env `BEHIND_TLS_PROXY=1`.
3. Optional hardening: `ALLOWED_HOSTS=<your-app>.onrender.com`.

Check the free plan still asks for no card before you start. Verify check 3 against the **live** URL: if the
platform's edge adds `Content-Encoding`, report it and ask your mentor how to proceed.

## Acceptance checks

Generate the pasted output with the scripts, then paste it under each heading.

```bash
BASE_URL=https://<your-app>.onrender.com ./scripts/acceptance.sh        # checks 1, 3, 5, 6
python scripts/bulk_checks.py                                           # checks 2, 7, 8, 9
LOG_FILE=server.log BASE_URL=https://localhost:8443 CURL_OPTS=-k ./scripts/acceptance.sh   # check 4 (local log)
./scripts/static_checks.sh                                              # checks 10, 11
```

Checks 2, 7, 8 and 9 run through the real ASGI app in-process with the rate limit raised, because the live limit
(30/min) would make thousands of calls take hours. Say so when you present them.

### 1. Two calls in a row return different passwords
<img width="1410" height="172" alt="image" src="https://github.com/user-attachments/assets/031c0b4d-35ed-47f5-bf30-68ae7177eac9" />


### 2. 10,000 passwords, no duplicates
<img width="1887" height="199" alt="image" src="https://github.com/user-attachments/assets/dc379306-f87b-4f98-b400-312c9f2e30b4" />

### 3. Headers: HSTS, no-store, no Content-Encoding
<img width="1482" height="469" alt="image" src="https://github.com/user-attachments/assets/efd5cf11-9cf5-4617-9a46-5a06b2929b3e" />


### 4. Server log contains none of the passwords
<img width="755" height="151" alt="image" src="https://github.com/user-attachments/assets/82578b69-18f0-415e-9004-ca062a285be9" />

### 5. Plain http returns 301 to https
<img width="1230" height="344" alt="image" src="https://github.com/user-attachments/assets/0b55f420-d2eb-4aa7-adde-80c0fa35fb4f" />


### 6. length=7, 129, abc return 400 INVALID_LENGTH

<img width="1278" height="978" alt="image" src="https://github.com/user-attachments/assets/fb6f4f60-fe1d-4031-a47e-a2b2d3c579b9" />

<img width="1213" height="494" alt="image" src="https://github.com/user-attachments/assets/1a6c1337-31b0-4bd3-9bc5-6d303cb5d4db" />


### 7. symbols=false x 1000: never a symbol
<img width="1899" height="182" alt="image" src="https://github.com/user-attachments/assets/63758729-aef1-4c5c-a355-d170694521ad" />

### 8. uppercase=false and digits=false x 1000: never an uppercase letter or digit
<img width="1899" height="204" alt="image" src="https://github.com/user-attachments/assets/b91e0757-b157-4dcb-88fe-3cd9dbceaae7" />

### 9. entropyBits matches length x log2(alphabet)
<img width="1581" height="175" alt="image" src="https://github.com/user-attachments/assets/38b56085-4681-490b-9b08-0b1713bf502e" />

### 10. No banned randomness in the source
```
No prohibited random functions found
```
<img width="1882" height="83" alt="image" src="https://github.com/user-attachments/assets/9d4fc4b6-8260-4626-b56d-90e9b021d631" />

### 11. git history has no password, key or .env
<img width="1547" height="543" alt="image" src="https://github.com/user-attachments/assets/3e4d7dc2-073f-44ab-9dce-eebaf2c41d2f" />

