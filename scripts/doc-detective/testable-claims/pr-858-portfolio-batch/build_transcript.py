"""Write TRANSCRIPT.md: every call from the 2026-11-30 batch API tests as a curl command, with the
response it got, read byte for byte from files/.

Run from anywhere: python3 build_transcript.py. The curl commands are built from the saved request
bodies, so the transcript can't drift from what ran.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = HERE / "files"
API = "https://api.sensible.so/v0"


def read(name):
    return (FILES / name).read_text().rstrip("\n")


def post_batch(request_name):
    # one key per line with arrays inline, as the page's example writes it
    request = json.loads(read(request_name))
    body = "{\n" + ",\n".join(f"    {json.dumps(k)}: {json.dumps(v)}" for k, v in request.items()) + "\n}"
    return (
        f"curl '{API}/extract/batch' \\\n"
        "--header 'Content-Type: application/json' \\\n"
        "--header 'Authorization: Bearer YOUR_API_KEY' \\\n"
        f"--data '{body}'"
    )


def get(path):
    return f"curl '{API}/{path}' \\\n--header 'Authorization: Bearer YOUR_API_KEY'"


def call(title, account, command, status, response_name, fence="json", note=""):
    response = read(response_name)
    lines = [
        f"### {title}",
        "",
        f"Account: {account}. Response file: `files/{response_name}`.{(' ' + note) if note else ''}",
        "",
        "```bash",
        command,
        "```",
        "",
        f"HTTP {status}",
        "",
    ]
    if len(response) > 4000:
        lines += ["<details><summary>Response (long; click to expand)</summary>", "", f"```{fence}", response, "```", "", "</details>"]
    else:
        lines += [f"```{fence}", response, "```"]
    return "\n".join(lines) + "\n"


def fence_for(name):
    return "json" if name.endswith(".json") else "text"


TEST = "docs test account"
PERSONAL = "Frances's account"

API_RUNS = [
    ("Neither Doc Type nor Portfolio Doc Types", "neither", 400),
    ("Both Doc Type and Portfolio Doc Types", "both", 400),
    ("Doc Type alone (control)", "doctype_only", 200),
    ("Portfolio Doc Types alone (control)", "portfolio_only", 200),
    ("Segment Documents With on a Doc Type batch", "segment_with_doctype", 400),
    ("Segment Documents With on a Portfolio Doc Types batch (control)", "segment_with_portfolio", 200),
]


def response_file(run):
    return next(f"response_{run}.{ext}" for ext in ("json", "txt") if (FILES / f"response_{run}.{ext}").exists())


extraction_id = json.loads(read("response_portfolio_example_batch.json"))["extraction_ids"][0]
batch_id = json.loads(read("response_portfolio_example_create.json"))

parts = [
    "# Calls and responses from the 2026-11-30 batch API tests",
    "",
    "Every call that produced this folder's evidence, as a curl command with the response it got. "
    "`build_transcript.py` writes this file from the saved request and response files in `files/`, "
    "so each command and response is what ran. All calls went to production. "
    "`YOUR_API_KEY` stands in for the key, and signed upload URLs have their query strings removed.",
    "",
    "## The page's example",
    "",
    call("1. Create the batch", PERSONAL, post_batch("request_portfolio_example.json"), 200, "response_portfolio_example_create.json"),
    call(
        "2. Get the upload URL",
        PERSONAL,
        get(f"extract/batch/upload_urls/{batch_id}/0/0"),
        200,
        "response_portfolio_example_upload_urls.json",
    ),
    "### 3. Upload the document\n\n"
    "Account: none; the signed URL authorizes the upload.\n\n"
    "```bash\ncurl --request PUT '<upload URL from step 2>' \\\n"
    "--header 'Content-Type: application/pdf' \\\n"
    "--data-binary @assets/pdfs/portfolio_bank_paystub_tax.pdf\n```\n\n"
    "HTTP 200, with an empty body.\n",
    call(
        "4. Check the batch",
        PERSONAL,
        get(f"extract/batch/{batch_id}"),
        200,
        "response_portfolio_example_batch.json",
        note="Fetched once `waiting` reached 0.",
    ),
    call(
        "5. Get the extraction",
        PERSONAL,
        get(f"documents/{extraction_id}"),
        200,
        "response_portfolio_example.json",
        note="`actor` and `download_url` are removed.",
    ),
    "## Parameter rules",
    "",
]
for i, (title, run, status) in enumerate(API_RUNS, 1):
    name = response_file(run)
    parts.append(call(f"{i}. {title}", TEST, post_batch(f"request_{run}.json"), status, name, fence_for(name)))

(HERE / "TRANSCRIPT.md").write_text("\n".join(parts))
print("wrote TRANSCRIPT.md")
