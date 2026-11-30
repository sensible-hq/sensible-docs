# untrack-probe-outputs

Session: untrack-probe-outputs (f10447e9-bfb6-43fa-88ed-6d5616f02f37)

- [x] Enable secret scanning on the repo (Frances, in GitHub settings)
- [x] Stop tracking `scripts/test/probe_endpoints/outputs/`, which is already in `.gitignore` but had 51 committed files containing presigned S3 URLs
- [ ] Close the 9 open secret scanning alerts as revoked (the temporary AWS key IDs have expired)
- [ ] Enable push protection
- [ ] Merge this PR and #854
