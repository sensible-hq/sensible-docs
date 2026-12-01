"""Write TRANSCRIPT.md: every call from the 2026-11-30 batch API tests as a curl command you can
paste into a terminal, with the response it got, read byte for byte from files/.

Run from anywhere: python3 build_transcript.py. The commands are built from the saved request
bodies, so the transcript can't drift from what ran.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = HERE / "files"
API = "https://api.sensible.so/v0"
PERSONAL_KEY = "SENSIBLE_API_KEY"
TEST_KEY = "SENSIBLE_TEST_API_KEY"
STATUS = "-w '\\nHTTP %{http_code}\\n'"


def read(name):
    return (FILES / name).read_text().rstrip("\n")


def body(request_name):
    # one key per line with arrays inline, as the page's example writes it
    request = json.loads(read(request_name))
    return "{\n" + ",\n".join(f"    {json.dumps(k)}: {json.dumps(v)}" for k, v in request.items()) + "\n}"


def post_batch(request_name, key, capture=None):
    command = (
        f"curl -s {'' if capture else STATUS + ' '}'{API}/extract/batch' \\\n"
        "  --header 'Content-Type: application/json' \\\n"
        f'  --header "Authorization: Bearer ${key}" \\\n'
        f"  --data '{body(request_name)}'"
    )
    if capture:
        return f"{capture}=$({command} | jq -r .)\necho \"$BATCH_ID\""
    return command


def section(title, intro, command, response_name, fence="json"):
    response = read(response_name)
    lines = [f"### {title}", "", intro, "", "```bash", command, "```", "", f"Response on 2026-11-30 (`files/{response_name}`):", ""]
    if len(response) > 4000:
        lines += ["<details><summary>Long response; click to expand</summary>", "", f"```{fence}", response, "```", "", "</details>"]
    else:
        lines += [f"```{fence}", response, "```"]
    return "\n".join(lines) + "\n"


def response_file(run):
    return next(f"response_{run}.{ext}" for ext in ("json", "txt") if (FILES / f"response_{run}.{ext}").exists())


API_RUNS = [
    ("Neither Doc Type nor Portfolio Doc Types", "neither", "HTTP 400"),
    ("Both Doc Type and Portfolio Doc Types", "both", "HTTP 400"),
    ("Doc Type alone (control)", "doctype_only", "HTTP 200"),
    ("Portfolio Doc Types alone (control)", "portfolio_only", "HTTP 200"),
    ("Segment Documents With on a Doc Type batch", "segment_with_doctype", "HTTP 400"),
    ("Segment Documents With on a Portfolio Doc Types batch (control)", "segment_with_portfolio", "HTTP 200"),
]

parts = [
    "# Calls and responses from the 2026-11-30 batch API tests",
    "",
    "Every call behind this folder's evidence, as a curl command you can paste into a terminal, followed by the response "
    "it got on 2026-11-30. `build_transcript.py` writes this file from the saved request and response files in `files/`, "
    "so the request bodies are the ones that ran. All calls go to production.",
    "",
    "Before you start:",
    "",
    "- Run the commands from the root of the sensible-docs repo, in one terminal session: later commands use variables earlier ones set.",
    f"- The example uses `${PERSONAL_KEY}`, whose account has the out-of-the-box **bank statements**, **pay stubs**, and **1040s** document types.",
    f"- The parameter rules use `${TEST_KEY}`, the docs test account, which has **1040s**.",
    "- You need `curl` and `jq`.",
    "",
    "Your IDs differ from the ones in the saved responses. Signed upload URLs in the saved responses have their query strings removed.",
    "",
    "## The page's example",
    "",
    section(
        "1. Create the batch",
        "Saves the batch ID in `BATCH_ID`.",
        post_batch("request_portfolio_example.json", PERSONAL_KEY, capture="BATCH_ID"),
        "response_portfolio_example_create.json",
    ),
    section(
        "2. Get the upload URL",
        "Saves the URL for document index 0 in `UPLOAD_URL`. This endpoint takes `GET`.",
        f'UPLOAD_URL=$(curl -s "{API}/extract/batch/upload_urls/$BATCH_ID/0/0" \\\n'
        f'  --header "Authorization: Bearer ${PERSONAL_KEY}" | jq -r \'.[0]\')\necho "$UPLOAD_URL"',
        "response_portfolio_example_upload_urls.json",
    ),
    "### 3. Upload the document\n\n"
    "Uploading starts the extraction. Expect `HTTP 200` with an empty body.\n\n"
    "```bash\ncurl -s -w 'HTTP %{http_code}\\n' --request PUT \"$UPLOAD_URL\" \\\n"
    "  --header 'Content-Type: application/pdf' \\\n"
    "  --data-binary @assets/pdfs/portfolio_bank_paystub_tax.pdf\n```\n",
    section(
        "4. Wait for the batch",
        "Checks the batch every 15 seconds until no extraction is waiting, then prints it. The extraction took about 90 seconds.",
        f'until [ "$(curl -s "{API}/extract/batch/$BATCH_ID" --header "Authorization: Bearer ${PERSONAL_KEY}" | jq .waiting)" = 0 ]; do sleep 15; done\n'
        f'curl -s "{API}/extract/batch/$BATCH_ID" --header "Authorization: Bearer ${PERSONAL_KEY}" | jq .',
        "response_portfolio_example_batch.json",
    ),
    section(
        "5. Get the extraction",
        "Prints the segmentation the page's Output block shows. To see the whole response, drop the `jq` filter.",
        f'EXTRACTION_ID=$(curl -s "{API}/extract/batch/$BATCH_ID" --header "Authorization: Bearer ${PERSONAL_KEY}" | jq -r \'.extraction_ids[0]\')\n'
        f'curl -s "{API}/documents/$EXTRACTION_ID" --header "Authorization: Bearer ${PERSONAL_KEY}" \\\n'
        "  | jq '{status, documents: [.documents[] | {documentType, configuration, startPage, endPage}]}'",
        "response_portfolio_example.json",
    ),
    "The saved response is the whole extraction, with `actor` and `download_url` removed.",
    "",
    "## Parameter rules",
    "",
]
for i, (title, run, expected) in enumerate(API_RUNS, 1):
    name = response_file(run)
    parts.append(
        section(
            f"{i}. {title}",
            f"Expect `{expected}`.",
            post_batch(f"request_{run}.json", TEST_KEY),
            name,
            "json" if name.endswith(".json") else "text",
        )
    )

(HERE / "TRANSCRIPT.md").write_text("\n".join(parts))
print("wrote TRANSCRIPT.md")
