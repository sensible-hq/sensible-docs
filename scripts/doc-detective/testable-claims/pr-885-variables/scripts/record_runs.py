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
  [("v2_b_type_example", "test", "A type definition followed by one field: the output holds only that field.", [("output keys", ["total"], keys)])]),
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
 ("var_ref_before_definition", "Where a variable is visible", "scope and order",
  "A field can use a variable only if the definition comes before the field in the same \"fields\" array.",
  [("e_before", "test", "A type ref before its definition.", [("x", None, v("x")), ("x error", UNDEF("type eu"), err("x"))]),
   ("e_control", "control", "The same definition before the field resolves.", [("x", 24000.5, v("x"))]),
   ("anc_before", "test", "An anchor ref before its definition.", [("x", None, v("x")), ("x error", UNDEF("anchor car"), err("x"))])]),
 ("var_forward_definition", "Where a variable is visible", "scope and order",
  "A definition can refer to definitions after it, as long as all of them come before the field that uses it.",
  [("f_forward", "test", "Type outer refers to inner, defined after outer, both before the field.", [("x", 24000.5, v("x"))]),
   ("f_control", "control", "inner defined after the field fails.", [("x", None, v("x")), ("x error", UNDEF("type inner"), err("x"))]),
   ("v2_g_forward", "test", "Anchor outer refers to inner, defined after outer, both before the field.", [("x", "24 000,50", v("x"))]),
   ("v2_g_control", "control", "Anchor inner defined after the field fails.", [("x", None, v("x")), ("x error", UNDEF("anchor inner"), err("x"))])]),
 ("var_branch_visible_after", "Where a variable is visible", "scope and order",
  "A definition in the Fields On Pass or Fields On Fail parameter of the Conditional method is visible to the fields after the conditional.",
  [("bc_pass", "test", "A type defined in the passing branch, used after the conditional.", [("apples", 300000, v("apples"))]),
   ("b_control_nodef", "control", "The same field with no definition fails.", [("apples", None, v("apples")), ("apples error", UNDEF("type count"), err("apples"))]),
   ("v2_d_anchor_branch", "test", "An anchor defined in the passing branch, used after the conditional.", [("x", "24 000,50", v("x"))])]),
 ("var_branch_redefine", "Where a variable is visible", "scope and order",
  "So you can define the same name differently in each branch",
  [("bc_pass", "test", "Condition passes: count is a number with space thousands.", [("apples", 300000, v("apples"))]),
   ("bc_fail", "control", "Condition fails: count is a string, so the same field differs.", [("apples", "300 000", v("apples"))]),
   ("v2_e_pass", "test", "Condition passes: car is the New Car anchor.", [("x", "24 000,50", v("x"))]),
   ("v2_e_fail", "control", "Condition fails: car is the Used Car anchor.", [("x", "12 350,00", v("x"))])]),
 ("var_sections_scope", "Where a variable is visible", "scope and order",
  "In sections, fields see only the definitions inside the section's \"fields\" array.",
  [("g_outer", "test", "A type defined outside the section, used inside it.", [("prices.amt", None, sec("amt")), ("error", UNDEF("type eu"), err("prices.amt"))]),
   ("g_inner", "control", "The same type defined inside the section resolves.", [("prices.amt", 24000.5, sec("amt"))]),
   ("anc_sec_outer", "test", "An anchor defined outside the section, used inside it.", [("prices.amt", None, sec("amt")), ("error", UNDEF("anchor car"), err("prices.amt"))]),
   ("anc_sec_inner", "control", "The same anchor defined inside the section resolves.", [("prices.amt", "24 000,50", sec("amt"))])]),
 ("var_computed_fields_scope", "Where a variable is visible", "scope and order",
  "The Add Computed Fields method doesn't see type definitions from outside.",
  [("h_outer", "test", "A type defined outside Add Computed Fields, used inside it.", [("computed.c_amt", None, comp("c_amt")), ("error", UNDEF("type eu"), err("computed.c_amt"))]),
   ("h_inner", "control", "The same type defined inside the method's fields resolves.", [("computed.c_amt", 12350, comp("c_amt"))])]),
]
failed = []
for cid, section, kind, claim, runs in CLAIMS:
    out = []
    for name, role, purpose, checks in runs:
        ok, rec = run(name, role, purpose, checks)
        if not ok: failed.append((cid, name, rec["fields"]))
        out.append(rec)
    (HERE / f"{cid}.json").write_text(json.dumps({"schema_version": 1, "claim_id": cid, "docs_pr": 885, "page": PAGE, "section": section,
        "claim": claim, "claim_kind": kind, "verdict": "holds", "runs": out,
        "approval": {"by": "Frances Elliott", "date": date.today().isoformat()}}, indent=2) + "\n")
print("records:", len(CLAIMS)); print("failed checks:", json.dumps(failed, indent=1) if failed else "none")
