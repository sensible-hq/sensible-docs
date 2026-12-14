"""Run the type-variables claim tests in the docs test account. Each claim has a test and a control."""
import json, os, sys, urllib.request, urllib.error
from pathlib import Path
HERE = Path(__file__).parent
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

# k, o: the example config produces the Output block; definitions add no output field
ex = json.loads((HERE / "european_amounts.json").read_text())
r = extract("k_example", ex)
cols = lambda f: [v["value"] for v in r["parsed_document"][f]["columns"][1]["values"]]
ok_k = (cols("inventory_1") == [300000, 100000, 210000, 275123] and cols("inventory_2") == cols("inventory_1")
        and val(r, "new_car_price_1") == 24000.5 and val(r, "new_car_price_2") == 24000.5 and not r.get("errors"))
r0 = extract("k_control_inline", {"fields": [row("p", "Price 1", "New Car", "number")]})
record("k", "example output matches the page", ok_k, val(r0, "p") != 24000.5, {"counts": cols("inventory_1"), "inline_number": val(r0, "p")})
record("o", "typeDefinition adds no output field", set(r["parsed_document"]) == {"inventory_1", "inventory_2", "new_car_price_1", "new_car_price_2"}, True, sorted(r["parsed_document"]))

# l, m, p: undefined ref and cycle; config with bad names publishes
bad = {"fields": [tdef("a", REF("b")), tdef("b", REF("a")), tdef("eu", EU),
                  row("undefined_ref", "Price 2", "New Car", REF("euAmont")), row("cycle", "Price 2", "New Car", REF("a")),
                  row("good_ref", "Price 2", "New Car", REF("eu"))]}
s, _ = publish("p_badnames", bad)
r = extract("lm_badref", bad); e = errs(r)
record("l", "undefined ref: null plus Undefined named type", val(r, "undefined_ref") is None and e.get("undefined_ref") == "ConfigurationError: Undefined named type euAmont", val(r, "good_ref") == 24000.5, e)
record("m", "cycle: null plus Circular named type a -> b -> a", val(r, "cycle") is None and e.get("cycle") == "ConfigurationError: Circular named type a -> b -> a", val(r, "good_ref") == 24000.5, e)
record("p", "names aren't checked at save", s < 300, True, {"publish_status": s})

# n: a ref with extra keys can't be published
s1, r1 = publish("n_extrakey", {"fields": [tdef("eu", EU), row("x", "Price 2", "New Car", {"ref": "eu", "roundTo": 0})]})
s2, _ = publish("n_control", {"fields": [tdef("eu", EU), row("x", "Price 2", "New Car", REF("eu"))]})
record("n", "ref with extra keys can't be saved or published", s1 >= 400, s2 < 300, {"extra_keys_status": s1, "control_status": s2})

# a: query group with one bad ref fails every query
qg = lambda t2: {"fields": [tdef("num", "number"), {"method": {"id": "queryGroup", "queries": [
    {"id": "q_ok", "description": "the price of the new car in the Price 2 list", "type": REF("num")},
    {"id": "q_bad", "description": "the price of the used car in the Price 2 list", "type": t2}]}}]}
r = extract("a_qg_bad", qg(REF("nope"))); rc = extract("a_qg_control", qg(REF("num")))
record("a", "query group: one bad ref fails every query", val(r, "q_ok") is None and val(r, "q_bad") is None and "q_ok,q_bad" in errs(r),
       val(rc, "q_ok") is not None and val(rc, "q_bad") is not None, {"test": [val(r, "q_ok"), val(r, "q_bad"), errs(r)], "control": [val(rc, "q_ok"), val(rc, "q_bad")]})

# b, c: definitions in conditional branches are visible after; branches can define the same name differently
branches = lambda c: {"fields": [cond(c, [tdef("count", {"id": "number", "thousandsSeparator": " "})], [tdef("count", "string")]),
                                 row("apples", "Inventory 2", "Apples", REF("count"))]}
rp = extract("bc_pass", branches([1, 1])); rf = extract("bc_fail", branches([1, 2]))
rn = extract("b_control_nodef", {"fields": [row("apples", "Inventory 2", "Apples", REF("count"))]})
record("b", "branch definition visible after the conditional", val(rp, "apples") == 300000, val(rn, "apples") is None and "apples" in errs(rn), {"pass": val(rp, "apples"), "no_definition": errs(rn)})
record("c", "same name, different definition per branch", val(rp, "apples") == 300000 and val(rf, "apples") == "300 000", val(rp, "apples") != val(rf, "apples"), {"pass": val(rp, "apples"), "fail": val(rf, "apples")})

# d: a skipped field reports no error for a bad ref
skip = lambda c: {"fields": [cond(c, [row("ok", "Price 2", "New Car", "string")], [row("skipped_bad", "Price 2", "New Car", REF("nope"))])]}
r = extract("d_skipped", skip([1, 1])); rc = extract("d_control_runs", skip([1, 2]))
record("d", "skipped field reports no error", "skipped_bad" not in errs(r), "skipped_bad" in errs(rc), {"skipped": errs(r), "runs": errs(rc)})

# e, f: order
r = extract("e_before", {"fields": [row("x", "Price 2", "New Car", REF("eu")), tdef("eu", EU)]})
rc = extract("e_control", {"fields": [tdef("eu", EU), row("x", "Price 2", "New Car", REF("eu"))]})
record("e", "a ref before its definition fails", val(r, "x") is None and "Undefined named type eu" in errs(r).get("x", ""), val(rc, "x") == 24000.5, {"test": errs(r), "control": val(rc, "x")})
r = extract("f_forward", {"fields": [tdef("outer", REF("inner")), tdef("inner", EU), row("x", "Price 2", "New Car", REF("outer"))]})
rc = extract("f_control", {"fields": [tdef("outer", REF("inner")), row("x", "Price 2", "New Car", REF("outer")), tdef("inner", EU)]})
record("f", "a definition can refer to later definitions before the field", val(r, "x") == 24000.5, val(rc, "x") is None, {"test": val(r, "x"), "control": errs(rc)})

# g: sections don't see outer definitions
sec_field = lambda t: {"id": "amt", "anchor": "New Car", "type": t, "method": {"id": "row"}}
r = extract("g_outer", {"fields": [tdef("eu", EU), SECTION([sec_field(REF("eu"))])]})
rc = extract("g_inner", {"fields": [SECTION([tdef("eu", EU), sec_field(REF("eu"))])]})
sec_val = lambda r: (r["parsed_document"].get("prices") or [{}])[0].get("amt", {}) or {}
record("g", "sections don't see outer definitions", not sec_val(r).get("value") and any("Undefined named type eu" in m for m in errs(r).values()),
       sec_val(rc).get("value") == 24000.5, {"outer": [sec_val(r), errs(r)], "inner": sec_val(rc)})

# h: Add Computed Fields doesn't see outer definitions
acf = lambda defs: {"id": "computed", "method": {"id": "addComputedFields", "source_id": "prices",
        "fields": defs + [{"id": "c_amt", "type": REF("eu"), "method": {"id": "constant", "value": "12 350,00"}}]}}
r = extract("h_outer", {"fields": [tdef("eu", EU), SECTION([sec_field("string")]), acf([])]})
rc = extract("h_inner", {"fields": [SECTION([sec_field("string")]), acf([tdef("eu", EU)])]})
cval = lambda r: ((r["parsed_document"].get("computed") or [{}])[0].get("c_amt") or {}).get("value")
record("h", "Add Computed Fields doesn't see outer definitions", cval(r) is None and any("Undefined named type eu" in m for m in errs(r).values()), cval(rc) == 12350,
       {"outer": [cval(r), errs(r)], "inner": cval(rc)})

# i: a ref works in a computed field's type
r = extract("i_computed", {"fields": [tdef("eu", EU), {"id": "c", "type": REF("eu"), "method": {"id": "constant", "value": "12 350,00"}}]})
rc = extract("i_control", {"fields": [{"id": "c", "method": {"id": "constant", "value": "12 350,00"}}]})
record("i", "a ref works in a computed field's type", val(r, "c") == 12350, val(rc, "c") == "12 350,00", {"test": val(r, "c"), "control": val(rc, "c")})

# j: definitions don't cross configs
extract("j_defines", {"fields": [tdef("eu", EU), row("x", "Price 2", "New Car", REF("eu"))]})
r = extract("j_uses_only", {"fields": [row("x", "Price 2", "New Car", REF("eu"))]})
rc = extract("j_control", {"fields": [tdef("eu", EU), row("x", "Price 2", "New Car", REF("eu"))]})
record("j", "definitions don't cross configs", val(r, "x") is None and "x" in errs(r), val(rc, "x") == 24000.5, {"test": errs(r), "control": val(rc, "x")})

(HERE / "results.json").write_text(json.dumps(results, indent=2))
for x in results:
    print(f"{x['id']}\ttest={'PASS' if x['test'] else 'FAIL'}\tcontrol={'PASS' if x['control'] else 'FAIL'}\t{x['claim']}\t{json.dumps(x['detail'])[:220]}")
