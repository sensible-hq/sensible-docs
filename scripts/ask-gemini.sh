#!/usr/bin/env bash
# Send one prompt to Gemini on Vertex AI and print the reply's text.
#
#   scripts/ask-gemini.sh "<prompt>"
#   scripts/ask-gemini.sh < prompt.txt
#
# Authenticates with the local gcloud login (gcloud auth application-default login), fetching a fresh
# token on every call, so there's no API key. Running it in CI or a cloud agent needs a service account.
# GEMINI_PROJECT, GEMINI_LOCATION and GEMINI_MODEL override the defaults below.
set -euo pipefail

project="${GEMINI_PROJECT:-sensible-vertex-ci}"
location="${GEMINI_LOCATION:-global}"
model="${GEMINI_MODEL:-gemini-3.1-flash-lite}"

if [ $# -gt 0 ]; then prompt="$*"; else prompt="$(cat)"; fi
[ -n "$prompt" ] || { echo "ask-gemini.sh: no prompt" >&2; exit 2; }

token="$(gcloud auth application-default print-access-token 2>/dev/null)" \
  || { echo "ask-gemini.sh: no gcloud login; run: gcloud auth application-default login" >&2; exit 2; }

body="$(jq -n --arg text "$prompt" '{contents: [{role: "user", parts: [{text: $text}]}]}')"
response="$(curl -s -X POST \
  -H "Authorization: Bearer $token" \
  -H "Content-Type: application/json" \
  "https://aiplatform.googleapis.com/v1/projects/$project/locations/$location/publishers/google/models/$model:generateContent" \
  -d "$body")"

text="$(jq -r '[.candidates[0].content.parts[]? | select(.thought != true) | .text // empty] | join("")' <<<"$response")"
if [ -z "$text" ]; then
  echo "ask-gemini.sh: no text in the reply: $(jq -c '.error // .promptFeedback // .' <<<"$response" | head -c 500)" >&2
  exit 1
fi
printf '%s\n' "$text"
