#!/usr/bin/env bash
# Prints the curl command and real output for checks 1, 3, 4, 5 and 6.
#   BASE_URL=https://your-app.onrender.com ./scripts/acceptance.sh
# Optional: LOG_FILE=server.log   (check 4, local server only)
#           CURL_OPTS="-k"        (self-signed cert)    HTTP_URL=...  (override check 5 URL)
BASE_URL="${BASE_URL:?set BASE_URL, e.g. https://localhost:8443}"
HTTP_URL="${HTTP_URL:-${BASE_URL/https:/http:}}"
run() { echo; printf '$ curl'; printf " '%s'" "$@"; echo; curl -sS $CURL_OPTS "$@"; echo; }

echo "=== Check 1: two calls, different passwords ==="
run "$BASE_URL/password?length=20&symbols=true"
run "$BASE_URL/password?length=20&symbols=true"

echo "=== Check 3: headers (curl -i, gzip/brotli offered) ==="
run -i -H "Accept-Encoding: gzip, br" "$BASE_URL/password?length=20&symbols=true"

echo "=== Check 4: grep the server log for a returned password ==="
if [ -n "$LOG_FILE" ]; then
  PW=$(curl -sS $CURL_OPTS "$BASE_URL/password?length=24" | python3 -c 'import json,sys; print(json.load(sys.stdin)["password"])')
  echo "password returned by the API: $PW"
  echo "\$ grep -F -e '<that password>' $LOG_FILE"
  grep -F -e "$PW" "$LOG_FILE"; echo "(grep exit status $? : 1 = no match)"
  echo "log tail:"; tail -n 5 "$LOG_FILE"
else
  echo "Set LOG_FILE=<path to captured server log> to run this check."
fi

echo; echo "=== Check 5: plain http is redirected ==="
run -i "$HTTP_URL/password?length=20"

echo "=== Check 6: invalid lengths ==="
for v in 7 129 abc; do run -i "$BASE_URL/password?length=$v"; done
