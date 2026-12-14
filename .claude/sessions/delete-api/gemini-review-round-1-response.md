# Response to Gemini review, round 1

### round-1-example-1

Changed: the description now opens its behavior with the reader's situation: "Use this endpoint to remove a document from Sensible when you no longer need it, for example to meet your data retention policy or a customer's request to delete their data." (commit 8ce769e43)

I didn't add the suggested curl block. ReadMe's interactive explorer renders a request for every operation from the spec, and the sibling DELETE operations in `reference/openapi_configuration.json` (for example `delete-document-type`) carry no hand-written curl. The endpoints that do, such as `generate-an-upload-url`, need one because their flow has several steps; this is one call with one path parameter.

### round-1-gaps-1

Disagree: the suggested sentence describes something that can't happen. Sensible assigns every extraction a new UUID, so no new extraction can have "the same IDs" as the deleted one. A combined spreadsheet is stored under an md5 of its extraction IDs (`makeFileRoutes.ts` in sensible-hq/sensible#3535), and the Get Excel and Get CSV routes return 404 whenever any ID in the request is a deleted extraction, so the file can never be served again. The draft already says Sensible stops serving it.

### round-1-brief-1

Disagree: there is no brief for this run; step 1 ran before the pipeline wrote briefs, and the checklist records that. On the substance, this PR documents one endpoint, and Frances's review of it cut cross-page additions: she asked to remove the sentence added to Retrieve extraction by ID and to point readers at the Delete extraction endpoint instead. The docs have no data-retention page to extend, and writing one is a separate docs decision, not part of documenting sensible-hq/sensible#3535.
