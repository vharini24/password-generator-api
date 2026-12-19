#!/usr/bin/env bash
# Checks 10 and 11. Run from anywhere inside the git repository.
cd "$(dirname "$0")/.."

echo "=== Check 10: banned randomness in the source ==="
echo "\$ grep -rnE 'Math\.random|random\.random|Date\.now\(\)|\brand\(\)' --include='*.py' --include='*.js' ."
grep -rnE 'Math\.random|random\.random|Date\.now\(\)|\brand\(\)' \
  --include='*.py' --include='*.js' --exclude-dir=.venv --exclude-dir=.git .
echo "(grep exit status $? : 1 = no matches)"

echo; echo "=== Check 11: git history ==="
echo "\$ git log --all --name-only --pretty=format: | sort -u | grep -E '(^|/)\.env|\.(pem|key|crt|p12)$'"
git log --all --name-only --pretty=format: | sort -u | grep -E '(^|/)\.env|\.(pem|key|crt|p12)$'
echo "(exit status $? : 1 = no .env or key files ever committed)"

echo "\$ git log -p --all | grep -E 'BEGIN [A-Z ]*PRIVATE KEY'"
git log -p --all | grep -E 'BEGIN [A-Z ]*PRIVATE KEY'
echo "(exit status $? : 1 = no private key material)"

TMP=$(mktemp); trap 'rm -f "$TMP"' EXIT
git log -p --all > "$TMP"
HITS=0
for _ in $(seq 20); do
  PW=$(python3 -c 'from app.generator import generate; print(generate(20).password)')
  grep -qF -e "$PW" "$TMP" && HITS=$((HITS+1))
done
echo "20 freshly generated passwords searched for in 'git log -p --all': $HITS found"
