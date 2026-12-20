#!/usr/bin/env bash
# Local self-signed certificate for testing direct HTTPS mode. certs/ is git-ignored: never commit it.
cd "$(dirname "$0")/.."
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=localhost" \
  -keyout certs/dev.key -out certs/dev.crt
echo "created certs/dev.crt and certs/dev.key (git-ignored)"
