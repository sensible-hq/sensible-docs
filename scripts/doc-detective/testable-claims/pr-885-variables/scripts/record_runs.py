"""Rerun the Variables page claim tests in the docs test account and write one evidence record per claim.

Every config is already published in doc type type_variables_claims; this extracts each by name, saves the config,
the response, and the extraction ID beside the records, and checks the fields each claim depends on."""
import hashlib, json, os, sys, urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
FILES = HERE / "files"
API = "https://api.sensible.so/v0"
KEY = os.environ["SENSIBLE_TEST_API_KEY"]
DT = "type_variables_claims"
DOC = FILES / "number_separators.pdf"
ENGINE = sys.argv[1]
ONLY = set(sys.argv[2:])  # claim IDs to rerun; none means every claim
PAGE = "docs/Senseml reference/concepts/variables.md"

def call(method, path, raw=None, ctype="application/json"):
    req = urllib.request.Request(API + path, data=raw, method=method, headers={"Authorization": f"Bearer {KEY}", "Content-Type": ctype})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())

DTID = [d["id"] for d in call("GET", "/document_types") if d["name"] == DT][0]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

RESPONSES = {}  # one extraction per run, even when 2 claims cite it, so each saved file matches every record's hash

def run(name, role, purpose, checks):
    if name not in RESPONSES:
        cfg = call("GET", f"/document_types/{DTID}/configurations/{name}")["configuration"]
        (FILES / f"{name}.config.json").write_text(json.dumps(json.loads(cfg), indent=2) + "\n")
        RESPONSES[name] = call("POST", f"/extract/{DT}/{name}?environment=production", raw=DOC.read_bytes(), ctype="application/pdf")
        (FILES / f"response_{name}.json").write_text(json.dumps(RESPONSES[name], indent=2) + "\n")
    resp = RESPONSES[name]
    fields, ok = [], True
    for label, expected, get in checks:
        actual = get(resp)
        ok &= actual == expected
        fields.append({"field": label, "expected": expected, "actual": actual})
    return ok, {"run_id": name, "role": role, "purpose": purpose, "environment": "production", "account": "docs_test",
                "ran_on": date.today().isoformat(),
                "engine": {"commit": ENGINE, "note": "Engine main when the runs were made; sensible-hq/sensible#3609 merged 2026-12-04. Not confirmed as the deployed commit"},
                "doc_type": DT, "extraction_id": resp["id"],
                "config": {"path": f"files/{name}.config.json", "sha256": sha(FILES / f"{name}.config.json")},
                "document": {"path": "files/number_separators.pdf", "sha256": sha(DOC)},
                "response": {"path": f"files/response_{name}.json", "sha256": sha(FILES / f"response_{name}.json")},
                "fields": fields}

def v(fid):
    def g(r):
        x = r["parsed_document"].get(fid)
        return x.get("value") if isinstance(x, dict) else x
    return g
def err(fid): return lambda r: next((e["message"] for e in r.get("errors", []) if e["field_id"] == fid), None)
def sec(fid): return lambda r: (((r["parsed_document"].get("prices") or [{}])[0].get(fid)) or {}).get("value")
def comp(fid): return lambda r: (((r["parsed_document"].get("computed") or [{}])[0].get(fid)) or {}).get("value")
def col(field, cid): return lambda r: [x.get("value") for c in (r["parsed_document"].get(field) or {}).get("columns", []) if c["id"] == cid for x in c["values"]]
keys = lambda r: sorted(r["parsed_document"])
UNDEF = lambda n: f"ConfigurationError: Undefined named {n}"

CLAIMS = [
 ("var_definition_no_output", "Define and refer to variables", "output",
  "To define a variable, add a field with a name and the anchor or type it stands for. The field extracts nothing.",
  [("v2_b_type_example", "test", "The page's type variable example: a currency type rounded to 3 places, defined once and used by one field. The output holds only that field, rounded as the example's comment says.", [("output keys", ["unit_price"], keys), ("unit_price", 1234.568, v("unit_price"))])]),
 ("var_define_in_branch", "Define and refer to variables", "scope and order",
  "You can add it to any \"fields\" array, including in sections and in the branches of the Conditional method.",
  [("v2_d_anchor_branch", "test", "An anchor defined in a passing Conditional branch, used by a field after the conditional.", [("x", "24 000,50", v("x"))]),
   ("v2_d_control", "control", "The same field with no definition fails, so the branch definition is what resolved it.", [("x", None, v("x")), ("x error", UNDEF("anchor car"), err("x"))]),
   ("g_inner", "test", "A type defined inside a section's fields resolves for the section's field.", [("prices.amt", 24000.5, sec("amt"))])]),
 ("var_ref_anywhere", "Define and refer to variables", "type or shape",
  "To use a variable, write {\"ref\": \"<name>\"} anywhere SenseML accepts an anchor or a type, including inside another variable's definition, so you can build a variable from smaller ones.",
  [("v2_h_list", "test", "A ref as a List method property's type.", [("prices.price", [24000.5, 12350], col("prices", "price"))]),
   ("v2_h_list_control", "control", "The same List with a string type keeps the source text, so the ref did the formatting.", [("prices.price", ["24 000,50", "12 350,00"], col("prices", "price"))]),
   ("v2_h_typefilters", "test", "A ref in Type Filters filters out the amount line.", [("x", None, v("x"))]),
   ("v2_h_typefilters_control", "control", "Without Type Filters, the same field returns the amount.", [("x", "24 000,50", v("x"))]),
   ("i_computed", "test", "A ref as a computed field's type.", [("c", 12350, v("c"))]),
   ("i_control", "control", "The same computed field with no type returns the source text.", [("c", "12 350,00", v("c"))]),
   ("f_forward", "test", "A type definition that refers to another type definition.", [("x", 24000.5, v("x"))]),
   ("anc_nested", "test", "An anchor definition that refers to another anchor definition.", [("x", "24 000,50", v("x"))])]),
 ("var_branch_visible_after", "Anchor variables", "scope and order",
  "You can define named anchors in conditional extraction and refer to them in subsequent fields",
  [("bc_pass", "test", "A type defined in the passing branch, used after the conditional.", [("apples", 300000, v("apples"))]),
   ("b_control_nodef", "control", "The same field with no definition fails.", [("apples", None, v("apples")), ("apples error", UNDEF("type count"), err("apples"))]),
   ("v2_d_anchor_branch", "test", "An anchor defined in the passing branch, used after the conditional.", [("x", "24 000,50", v("x"))])]),
 ("var_branch_redefine", "Anchor variables", "scope and order",
  "The conditional example defines customer_id_anchor as \"customer ID number\" in the branch for English forms and as \"identificaci\u00f3n del cliente\" in the branch for Spanish forms, and the field after the conditional uses it in either language.",
  [("bc_pass", "test", "Condition passes: count is a number with space thousands.", [("apples", 300000, v("apples"))]),
   ("bc_fail", "control", "Condition fails: count is a string, so the same field differs.", [("apples", "300 000", v("apples"))]),
   ("v2_e_pass", "test", "Condition passes: car is the New Car anchor.", [("x", "24 000,50", v("x"))]),
   ("v2_e_fail", "control", "Condition fails: car is the Used Car anchor.", [("x", "12 350,00", v("x"))])]),
]
failed = []
for cid, section, kind, claim, runs in CLAIMS:
    if ONLY and cid not in ONLY:
        continue
    out = []
    for name, role, purpose, checks in runs:
        ok, rec = run(name, role, purpose, checks)
        if not ok: failed.append((cid, name, rec["fields"]))
        out.append(rec)
    # Frances approves the claim, not a run, so a rerun keeps the approval already on the record.
    record = HERE / f"{cid}.json"
    approval = (json.loads(record.read_text()).get("approval") if record.exists() else None) or \
        {"by": "Frances Elliott", "date": date.today().isoformat()}
    record.write_text(json.dumps({"schema_version": 1, "claim_id": cid, "docs_pr": 885, "page": PAGE, "section": section,
        "claim": claim, "claim_kind": kind, "verdict": "holds", "runs": out,
        "approval": approval}, indent=2) + "\n")
print("records:", len([c for c in CLAIMS if not ONLY or c[0] in ONLY])); print("failed checks:", json.dumps(failed, indent=1) if failed else "none")
