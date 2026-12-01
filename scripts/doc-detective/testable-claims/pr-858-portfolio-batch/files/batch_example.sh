#!/usr/bin/env bash
# Reruns the portfolio batch example for sensible-hq/sensible#3521 against the
# account in SENSIBLE_API_KEY, then shows the 400 for a portfolio option on a
# single-doctype batch. Needs curl and jq, and the account needs the
# bank_statements, pay_stubs, and 1040s document types.
# Run from the sensible-docs repo root so the PDF path resolves.
set -euo pipefail

API=https://api.sensible.so/v0
AUTH="Authorization: Bearer $SENSIBLE_API_KEY"
PDF=assets/pdfs/portfolio_bank_paystub_tax.pdf

# 1. Create a portfolio batch. The response is the batch ID as a JSON string.
BATCH_ID=$(curl -sf -X POST "$API/extract/batch" \
  --header 'Content-Type: application/json' \
  --header "$AUTH" \
  --data '{
    "documentNames": ["portfolio_bank_paystub_tax.pdf"],
    "contentTypes": ["application/pdf"],
    "description": "loan application portfolios",
    "portfolioDocTypes": ["bank_statements", "pay_stubs", "1040s"],
    "segmentDocumentsWith": "llm"
  }' | jq -r .)
echo "batch: $BATCH_ID"

# 2. Get the upload URL for document index 0. This endpoint takes GET, not PUT.
UPLOAD_URL=$(curl -sf "$API/extract/batch/upload_urls/$BATCH_ID/0/0" \
  --header "$AUTH" | jq -r '.[0]')

# 3. Upload the PDF, which starts the extraction. Expect 200.
curl -sf -o /dev/null -w 'upload: %{http_code}\n' -X PUT "$UPLOAD_URL" \
  --header 'Content-Type: application/pdf' \
  --data-binary @"$PDF"

# 4. Poll the batch until no extraction is waiting.
for _ in $(seq 1 40); do
  BATCH=$(curl -sf "$API/extract/batch/$BATCH_ID" --header "$AUTH")
  [ "$(echo "$BATCH" | jq '.waiting // 0')" = 0 ] && break
  sleep 15
done
echo "$BATCH" | jq .

# 5. Fetch the extraction and show how the portfolio was segmented.
EXTRACTION_ID=$(echo "$BATCH" | jq -r '.extraction_ids[0]')
curl -sf "$API/documents/$EXTRACTION_ID" --header "$AUTH" \
  | jq '{id, status, batchId, documents: [.documents[] | {documentType, startPage, endPage}]}'

# 6. A single-doctype batch with a portfolio option. Expect 400.
curl -s -w ' %{http_code}\n' -X POST "$API/extract/batch" \
  --header 'Content-Type: application/json' \
  --header "$AUTH" \
  --data '{"documentNames":["doc1.pdf"],"docType":"bank_statements","segmentDocumentsWith":"llm"}'
