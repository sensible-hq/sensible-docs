"""Runs for the fingerprint portfolio error claims (sensible-docs#890, sensible-hq/sensible#3524).

Creates or updates the experiment doc types in the docs test account (SENSIBLE_TEST_API_KEY), then makes one
fingerprint-segmented portfolio extraction per run and writes files/<run>.request.json and files/response_<run>.json.
The fixture_fallback_* doc types come from scripts/doc-detective/fixtures/portfolio_fallback/ and match pages 2 and 4.

    python3 -I run_fingerprint_errors_tests.py <record folder> [run ...]
"""
import json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://api.sensible.so/v0"
KEY = os.environ["SENSIBLE_TEST_API_KEY"]
PDF = "https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_fallback.pdf"
FIXTURES = ["fixture_fallback_auto_insurance_quotes", "fixture_fallback_loss_run_reports"]
# doc type -> {config name: file}
DOC_TYPES = {
    # one config, no fingerprint
    "exp_fperr_nofp": {"any_insurer": "any_insurer.json"},
    # one config whose fingerprint never matches, one config without a fingerprint
    "exp_fperr_mixed": {"unmatched": "any_insurer_unmatched_fingerprint.json", "any_insurer": "any_insurer.json"},
}
# run -> (types, fallback_type)
RUNS = {
    "no_fingerprints": (["exp_fperr_nofp"], None),
    "no_fingerprints_fallback": (["exp_fperr_nofp"], "exp_fperr_nofp"),
    "doc_type_without_fingerprints": (FIXTURES + ["exp_fperr_nofp"], None),
    "doc_type_without_fingerprints_fallback": (FIXTURES + ["exp_fperr_nofp"], "exp_fperr_nofp"),
    "no_documents_found": (["exp_fperr_mixed"], None),
    "documents_found_mixed": (FIXTURES + ["exp_fperr_mixed"], None),
}


def api(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def setup(files):
    existing = {t["name"]: t["id"] for t in api("GET", "/document_types")[1]}
    for name, configs in DOC_TYPES.items():
        schema = {"fingerprint_mode": "fallback_to_all", "ocr_engine": "amazon"}
        if name in existing:
            type_id = existing[name]
            api("PUT", f"/document_types/{type_id}", {"name": name, "schema": schema})
        else:
            type_id = api("POST", "/document_types", {"name": name, "schema": schema})[1]["id"]
        for config, file in configs.items():
            body = {"configuration": open(os.path.join(files, file)).read(), "publish_as": "production"}
            status, _ = api("PUT", f"/document_types/{type_id}/configurations/{config}", body)
            if status == 404:
                status, _ = api("POST", f"/document_types/{type_id}/configurations", {"name": config, **body})
            assert status < 300, (name, config, status)


def run(run_id, files):
    types, fallback = RUNS[run_id]
    body = {"document_url": PDF, "types": types, "segment_documents_with": "fingerprints"}
    if fallback:
        body["fallback_type"] = fallback
    request = {"body": body, "doc_types": {t: {"configs": DOC_TYPES[t]} for t in types if t in DOC_TYPES},
               "fixtures": "fixture_fallback_* doc types: scripts/doc-detective/fixtures/portfolio_fallback/"}
    json.dump(request, open(os.path.join(files, f"{run_id}.request.json"), "w"), indent=2)
    status, started = api("POST", "/extract_from_url?environment=production&document_name=" + run_id, body)
    assert status < 300, (run_id, status, started)
    time.sleep(15)
    while True:
        _, result = api("GET", f"/documents/{started['id']}")
        if result.get("status") in ("COMPLETE", "FAILED"):
            break
        time.sleep(5)
    kept = {k: result.get(k) for k in ("id", "status", "types", "segment_documents_with", "fallback_type",
                                       "errors", "error", "page_count")}
    kept["request_status"] = status  # the POST's HTTP status; portfolio extraction is asynchronous
    kept["documents"] = [{k: d.get(k) for k in ("documentType", "configuration", "startPage", "endPage")}
                         for d in result.get("documents", [])]
    json.dump(kept, open(os.path.join(files, f"response_{run_id}.json"), "w"), indent=2)
    return run_id, kept["id"], kept["status"]


if __name__ == "__main__":
    files = os.path.join(sys.argv[1], "files")
    runs = sys.argv[2:] or list(RUNS)
    setup(files)
    with ThreadPoolExecutor(len(runs)) as pool:
        for row in pool.map(lambda r: run(r, files), runs):
            print(*row)
