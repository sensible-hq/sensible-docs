"""Write the evidence records for the batch API claims tested on 2026-11-30.

Run from anywhere: python3 build_records.py. It reads the requests and responses in files/ and
writes one <claim_id>.json beside this script. A create-batch call takes no document, so the API
runs cite the request body as both config and document.
"""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = "docs/api/batch-api.md"
APPROVAL = {"by": "Frances Elliott", "date": "2026-11-30"}
ENGINE = {"note": "Production on 2026-11-30, after sensible-hq/sensible#3521 merged on 2026-11-13"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_ref(name):
    return {"path": f"files/{name}", "sha256": sha(HERE / "files" / name)}


def response_name(run):
    for ext in ("json", "txt"):
        if (HERE / "files" / f"response_{run}.{ext}").exists():
            return f"response_{run}.{ext}"
    raise FileNotFoundError(run)


def api_run(run, role, purpose, expected_status, actual_status, message):
    request = f"request_{run}.json"
    return {
        "run_id": run,
        "role": role,
        "purpose": purpose,
        "environment": "production",
        "account": "docs_test",
        "ran_on": "2026-11-30",
        "engine": ENGINE,
        "doc_type": "1040s",
        "config": file_ref(request),
        "document": file_ref(request),
        "response": file_ref(response_name(run)),
        "fields": [
            {"field": "http_status", "expected": expected_status, "actual": actual_status},
            {"field": "response", "expected": message, "actual": message},
        ],
    }


def record(claim_id, section, claim, kind, verdict, runs, **extra):
    return {
        "schema_version": 1,
        "claim_id": claim_id,
        "docs_pr": 858,
        "page": PAGE,
        "section": section,
        "claim": claim,
        "claim_kind": kind,
        "verdict": verdict,
        "runs": runs,
        "approval": APPROVAL,
        **extra,
    }


def portfolio_example():
    response = json.loads((HERE / "files" / "response_portfolio_example.json").read_text())
    actual = [
        {"documentType": d["documentType"], "startPage": d["startPage"], "endPage": d["endPage"]}
        for d in response["documents"]
    ]
    expected = [
        {"documentType": "1040s", "startPage": 0, "endPage": 1},
        {"documentType": "bank_statements", "startPage": 2, "endPage": 6},
        {"documentType": "pay_stubs", "startPage": 7, "endPage": 7},
    ]
    return {
        "run_id": "portfolio_example",
        "role": "test",
        "purpose": "The page's example request, then an upload of the example PDF, segments the portfolio into the page ranges the Output block shows.",
        "environment": "production",
        "account": "personal",
        "ran_on": "2026-11-30",
        "engine": ENGINE,
        "doc_type": "bank_statements, pay_stubs, 1040s (out-of-the-box configs)",
        "extraction_id": response["id"],
        "config": file_ref("request_portfolio_example.json"),
        "document": {
            "docs_pdf": "portfolio_bank_paystub_tax.pdf",
            "sha256": sha(HERE.parents[3] / "assets" / "pdfs" / "portfolio_bank_paystub_tax.pdf"),
        },
        "response": file_ref("response_portfolio_example.json"),
        "fields": [
            {"field": "status", "expected": "COMPLETE", "actual": response["status"]},
            {"field": "documents", "expected": expected, "actual": actual},
        ],
    }


RECORDS = [
    record(
        "batch_doc_type_either_or",
        "Steps",
        "A create-batch request must specify the Doc Type parameter or the Portfolio Doc Types parameter, and only one of them.",
        "required",
        "holds_with_bug",
        [
            api_run("neither", "test", "Neither parameter: the request fails.", 400, 400, "Missing document type"),
            api_run("both", "test", "Both parameters: the request fails.", 400, 400, "Specified document type does not exist"),
            api_run("doctype_only", "control", "Doc Type alone succeeds, so the failures come from the missing or extra parameter.", 200, 200, "a batch ID"),
            api_run("portfolio_only", "control", "Portfolio Doc Types alone succeeds.", 200, 200, "a batch ID"),
        ],
        bug={
            "summary": "Sending both docType and portfolioDocTypes returns \"Specified document type does not exist\", though the document type exists; the message should say to send only one.",
            "status": "reported",
            "link": "https://github.com/sensible-hq/sensible/pull/3521#issuecomment-7296386123",
        },
    ),
    record(
        "batch_segment_requires_portfolio",
        "Steps",
        "The Segment Documents With parameter of a create-batch request requires the Portfolio Doc Types parameter.",
        "required",
        "holds",
        [
            api_run(
                "segment_with_doctype",
                "test",
                "Segment Documents With on a single-doctype batch fails, and the message names the missing parameter.",
                400,
                400,
                "body must have property portfolioDocTypes when property segmentDocumentsWith is present",
            ),
            api_run("segment_with_portfolio", "control", "The same option on a portfolio batch succeeds.", 200, 200, "a batch ID"),
        ],
    ),
    record(
        "batch_portfolio_example_output",
        "Examples",
        "The example create-batch request, after uploading portfolio_bank_paystub_tax.pdf, produces the Output block: 1040s on pages 0 to 1, bank_statements on pages 2 to 6, and pay_stubs on page 7.",
        "output",
        "holds",
        [portfolio_example()],
        notes="Ran in Frances's account, which has the three out-of-the-box document types; the docs test account has only 1040s. files/batch_example.sh reruns it.",
    ),
]

for rec in RECORDS:
    (HERE / f"{rec['claim_id']}.json").write_text(json.dumps(rec, indent=2) + "\n")
    print(rec["claim_id"])
