"""Run the type-variables claim tests in the docs test account. Each claim has a test and a control."""
import json, os, sys, urllib.request, urllib.error
from pathlib import Path
HERE = Path("/home/franc/experiment-records/control-pipeline-3609/claim-tests")
API = "https://api.sensible.so/v0"
KEY = os.environ["SENSIBLE_TEST_API_KEY"]
PDF = (HERE / "number_separators.pdf").read_bytes()
DT = "type_variables_claims"

def req(method, path, body=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(API + path, data=data, method=method,
                               headers={"Authorization": f"Bearer {KEY}", "Content-Type": ctype})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]

def doc_type_id():
    _, dts = req("GET", "/document_types")
    for d in dts:
        if d["name"] == DT: return d["id"]
    return req("POST", "/document_types", {"name": DT, "schema": {}})[1]["id"]

DTID = doc_type_id()

def publish(name, config):
    body = {"name": name, "configuration": json.dumps(config), "publish_as": "production"}
    s, r = req("POST", f"/document_types/{DTID}/configurations", body)
    if s >= 300:
        s2, r2 = req("PUT", f"/document_types/{DTID}/configurations/{name}", body)
        if s2 < 300: return s2, r2
    return s, r

def extract(name, config):
    s, r = publish(name, config)
    if s >= 300: raise SystemExit(f"publish {name} failed: {s} {r}")
    s, r = req("POST", f"/extract/{DT}/{name}?environment=production", raw=PDF, ctype="application/pdf")
    if s >= 300: raise SystemExit(f"extract {name} failed: {s} {r}")
    return r

def val(r, fid):
    v = r["parsed_document"].get(fid)
    return v["value"] if isinstance(v, dict) and "value" in v else v

def errs(r):
    return {e["field_id"]: e["message"] for e in r.get("errors", [])}

EU = {"id": "compose", "types": [{"id": "replace", "pattern": "[ .]", "replaceWith": ""},
      {"id": "replace", "pattern": ",(\\d{2})$", "replaceWith": ".$1"}, "number"]}
def tdef(name, d): return {"type": "typeDefinition", "name": name, "definition": d}
def row(fid, start, match, t): return {"id": fid, "anchor": {"start": start, "match": match}, "type": t, "method": {"id": "row"}}
REF = lambda n: {"ref": n}
def cond(c, on_pass, on_fail=None):
    m = {"id": "conditional", "condition": {"==": c}, "fieldsOnPass": on_pass}
    if on_fail is not None: m["fieldsOnFail"] = on_fail
    return {"method": m}
SECTION = lambda inner: {"id": "prices", "type": "sections", "range": {"anchor": {"start": "Price 2", "match": "New Car"}}, "fields": inner}
results = []
def record(cid, claim, test_ok, control_ok, detail):
    results.append({"id": cid, "claim": claim, "test": test_ok, "control": control_ok, "detail": detail})


ROUNDED = {"id": "number", "roundTo": 2}
const = lambda fid, t: {"id": fid, "type": t, "method": {"id": "constant", "value": "1,234.567"}}
# b, c, i: the type example's definition and reference
r = extract("v2_b_type_example", {"fields": [tdef("roundedAmount", ROUNDED), const("total", REF("roundedAmount"))]})
rc = extract("v2_b_control", {"fields": [const("total", "number")]})
record("b", "a field that refers to roundedAmount returns a number rounded to 2 places", val(r, "total") == 1234.57, val(rc, "total") == 1234.567, {"test": val(r, "total"), "control": val(rc, "total")})
record("c", "roundTo 2 turns 1,234.567 into 1234.57", val(r, "total") == 1234.57, val(rc, "total") == 1234.567, {"test": val(r, "total"), "control": val(rc, "total")})
record("i", "a definition field adds no output field", set(r["parsed_document"]) == {"total"}, True, sorted(r["parsed_document"]))

adef = lambda n, a: {"type": "anchorDefinition", "name": n, "anchor": a}
afield = lambda fid, a: {"id": fid, "anchor": a, "method": {"id": "row"}}
NEW = {"start": "Price 2", "match": "New Car"}; USED = {"start": "Price 2", "match": "Used Car"}
# d, f: an anchor defined in a conditional branch is visible after the conditional
r = extract("v2_d_anchor_branch", {"fields": [cond([1, 1], [adef("car", NEW)]), afield("x", REF("car"))]})
rc = extract("v2_d_control", {"fields": [afield("x", REF("car"))]})
record("d", "anchor defined in a branch is visible after the conditional", val(r, "x") == "24 000,50", val(rc, "x") is None and "x" in errs(rc), {"test": val(r, "x"), "control": errs(rc)})
record("f", "you can define a variable in a Conditional branch", val(r, "x") == "24 000,50", True, val(r, "x"))
# e: the same anchor name, defined differently per branch
ab = lambda c: {"fields": [cond(c, [adef("car", NEW)], [adef("car", USED)]), afield("x", REF("car"))]}
rp = extract("v2_e_pass", ab([1, 1])); rf = extract("v2_e_fail", ab([1, 2]))
record("e", "the same anchor name defined differently per branch", val(rp, "x") == "24 000,50" and val(rf, "x") == "12 350,00", val(rp, "x") != val(rf, "x"), {"pass": val(rp, "x"), "fail": val(rf, "x")})
# g: an anchor definition can refer to a later definition, if both come before the field
r = extract("v2_g_forward", {"fields": [adef("outer", REF("inner")), adef("inner", NEW), afield("x", REF("outer"))]})
rc = extract("v2_g_control", {"fields": [adef("outer", REF("inner")), afield("x", REF("outer")), adef("inner", NEW)]})
record("g", "anchor definition can refer to a later definition before the field", val(r, "x") == "24 000,50", val(rc, "x") is None and "x" in errs(rc), {"test": val(r, "x"), "control": errs(rc)})
# h: a reference works in a List property's type and in Type Filters
lst = lambda t: {"fields": [tdef("eu", EU), {"id": "prices", "method": {"id": "list", "description": "cars and their prices in the Price 2 list",
        "properties": [{"id": "car", "description": "the car"}, {"id": "price", "description": "the price", "type": t}]}}]}
r = extract("v2_h_list", lst(REF("eu"))); rc = extract("v2_h_list_control", lst("string"))
def list_prices(r):
    cols = (r["parsed_document"].get("prices") or {}).get("columns", [])
    return [v.get("value") for c in cols if c["id"] == "price" for v in c["values"]]
record("h-list", "a ref works in a List property's type", all(isinstance(p, (int, float)) for p in list_prices(r)) and list_prices(r), all(isinstance(p, str) for p in list_prices(rc)), {"test": list_prices(r), "control": list_prices(rc)})
tf = lambda filt: {"fields": [tdef("eu", EU), {"id": "x", "anchor": NEW, "method": dict({"id": "row"}, **filt)}]}
r = extract("v2_h_typefilters", tf({"typeFilters": [REF("eu")]})); rc = extract("v2_h_typefilters_control", tf({}))
record("h-typefilters", "a ref works in Type Filters", val(r, "x") in (None, ""), val(rc, "x") == "24 000,50", {"test": val(r, "x"), "control": val(rc, "x"), "errors": errs(r)})
(HERE / "v2" / "results_v2.json").write_text(json.dumps(results, indent=2))
for x in results:
    print(f"{x['id']}\ttest={'PASS' if x['test'] else 'FAIL'}\tcontrol={'PASS' if x['control'] else 'FAIL'}\t{x['claim']}\t{json.dumps(x['detail'])[:200]}")
