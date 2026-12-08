Draft comment for sensible-hq/sensible#3521, for Frances to post:

Suggestion: when a batch sends both `docType` and `portfolioDocTypes`, return "Specify docType or portfolioDocTypes, not both" (and the same for `configuration` with `portfolioDocTypes`).

Right now it returns `400 Specified document type does not exist`, even though the doc type exists:

    curl 'https://api.sensible.so/v0/extract/batch' \
      --header 'Content-Type: application/json' \
      --header "Authorization: Bearer $SENSIBLE_API_KEY" \
      --data '{"documentNames": ["doc1.pdf"], "docType": "1040s", "portfolioDocTypes": ["1040s"]}'

Source: `batchPostHandler` in `src/api/extract/batch.ts` returns `INVALID_DOCUMENT_TYPE_RESPONSE` for this case.
