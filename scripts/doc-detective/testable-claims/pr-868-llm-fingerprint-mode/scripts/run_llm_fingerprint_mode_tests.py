"""Runs for the Fingerprint Mode in LLM-segmented portfolios claims (sensible-docs#868, sensible-hq/sensible#3215).

Creates or updates the experiment doc types in the docs test account (SENSIBLE_TEST_API_KEY), then makes one
portfolio extraction per run and writes files/<run>.request.json and files/response_<run>.json.

    python3 -I run_llm_fingerprint_mode_tests.py <record folder>
"""
import json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://api.sensible.so/v0"
KEY = os.environ["SENSIBLE_TEST_API_KEY"]
PDF = "https://raw.githubusercontent.com/sensible-hq/sensible-docs/strict-fingerprints-llm-portfolio/assets/pdfs/portfolio_insurance_quotes.pdf"
DESC = "An insurance quote that lists the coverages, limits, and premiums an insurer offers for a policy"
# doc type -> (Fingerprint Mode, {config name: file})
DOC_TYPES = {
    "exp_llm_fpm_normal": ("fallback_to_all", {"anyco": "anyco.json", "any_insurer": "any_insurer.json"}),
    "exp_llm_fpm_strict": ("strict", {"anyco": "anyco.json", "any_insurer": "any_insurer.json"}),
    "exp_llm_fpm_allfp": ("fallback_to_all", {"anyco": "anyco.json", "any_insurer": "any_insurer_unmatched_fingerprint.json"}),
    "exp_llm_fpm_strict_nofp": ("strict", {"any_insurer": "any_insurer.json"}),
}
RUNS = {
    "llm_normal": (["exp_llm_fpm_normal"], "llm", None),
    "llm_strict": (["exp_llm_fpm_strict"], "llm", None),
    "llm_all_fingerprinted": (["exp_llm_fpm_allfp"], "llm", None),
    "llm_strict_no_fingerprints": (["exp_llm_fpm_strict_nofp"], "llm", None),
    "llm_strict_fallback": (["exp_llm_fpm_strict", "other_documents"], "llm", "other_documents"),
    "fingerprints_normal": (["exp_llm_fpm_normal"], "fingerprints", None),
    "fingerprints_strict": (["exp_llm_fpm_strict"], "fingerprints", None),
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
    for name, (mode, configs) in DOC_TYPES.items():
        schema = {"description": DESC, "fingerprint_mode": mode, "ocr_engine": "amazon"}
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
    types, segmentation, fallback = RUNS[run_id]
    body = {"document_url": PDF, "types": types, "segment_documents_with": segmentation}
    if fallback:
        body["fallback_type"] = fallback
    request = {"body": body, "doc_types": {t: {"fingerprint_mode": DOC_TYPES[t][0], "description": DESC, "configs": DOC_TYPES[t][1]}
                                           for t in types if t in DOC_TYPES}}
    json.dump(request, open(os.path.join(files, f"{run_id}.request.json"), "w"), indent=2)
    status, started = api("POST", "/extract_from_url?environment=production&document_name=" + run_id, body)
    assert status < 300, (run_id, status, started)
    time.sleep(15)
    while True:
        _, result = api("GET", f"/documents/{started['id']}")
        if result.get("status") in ("COMPLETE", "FAILED"):
            break
        time.sleep(5)
    kept = {k: result.get(k) for k in ("id", "status", "types", "segment_documents_with", "errors", "page_count")}
    kept["documents"] = [{k: d.get(k) for k in ("documentType", "configuration", "startPage", "endPage")} |
                         {"parsedDocument": d["output"].get("parsedDocument"),
                          "configsRun": [c["configuration"] for c in d["output"].get("classificationSummary", [])]}
                         for d in result.get("documents", [])]
    json.dump(kept, open(os.path.join(files, f"response_{run_id}.json"), "w"), indent=2)
    return run_id, kept["id"]


if __name__ == "__main__":
    files = os.path.join(sys.argv[1], "files")
    setup(files)
    with ThreadPoolExecutor(len(RUNS)) as pool:
        for run_id, extraction_id in pool.map(lambda r: run(r, files), RUNS):
            print(run_id, extraction_id)
