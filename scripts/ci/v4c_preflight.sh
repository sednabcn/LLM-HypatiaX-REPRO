#!/usr/bin/env bash
# One 1-token call before any worker starts. It catches an empty balance or a bad key;
# it cannot tell whether the balance covers the whole run.
set -euo pipefail
body='{"model":"claude-sonnet-4-6","max_tokens":1,"messages":[{"role":"user","content":"ok"}]}'
reply=$(mktemp)
code=$(curl -sS --max-time 60 -o "$reply" -w '%{http_code}' https://api.anthropic.com/v1/messages \
  -H "x-api-key: ${ANTHROPIC_API_KEY:?ANTHROPIC_API_KEY is not set}" \
  -H "anthropic-version: 2023-06-01" -H "content-type: application/json" -d "$body") || code=000
if [[ "$code" != 200 ]]; then
  echo "::error::API test call failed (HTTP $code): $(head -c 400 "$reply")"
  exit 1
fi
echo "API test call accepted"
