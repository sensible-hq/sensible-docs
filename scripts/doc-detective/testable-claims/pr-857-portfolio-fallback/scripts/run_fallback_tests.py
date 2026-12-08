import json, os, sys, time, urllib.request, urllib.error
API="https://api.sensible.so/v0"; KEY=os.environ["SENSIBLE_TEST_API_KEY"]; PD=sys.argv[1]; OUT=sys.argv[2]
def call(method, path, body=None):
    req=urllib.request.Request(API+path, method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization":"Bearer "+KEY,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req) as r: t=r.read().decode(); return r.status, (json.loads(t) if t.strip()[:1] in "[{\"" else t)
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
types={d["name"]:d for d in call("GET","/document_types")[1]}
def ensure(name, description, config_name, config_text):
    if name not in types:
        st,r=call("POST","/document_types",{"name":name,"schema":{"description":description} if description else {}}); assert st in(200,201),(st,r); types[name]=r
    tid=types[name]["id"]
    st,r=call("GET",f"/document_types/{tid}/configurations/{config_name}")
    if st!=200:
        st,r=call("POST",f"/document_types/{tid}/configurations",{"name":config_name,"configuration":config_text,"publish_as":"production"}); assert st in(200,201),(st,r)
    print(f"fixture {name}/{config_name} ready")
catch_all=json.dumps(json.load(open(os.path.join(PD,"..","catch_all.json"))))
ensure("other_documents",None,"catch_all",catch_all)
ensure("w9_forms","IRS Form W-9, Request for Taxpayer Identification Number and Certification","catch_all",catch_all)
FPS={"auto_insurance_quotes":{"tests":[{"page":"first","match":[[{"text":"outline of quoted","type":"startsWith"},{"text":"deductible","type":"includes"}]]},
  {"page":"last","match":[{"text":"for a full explanation of coverages","type":"includes"},{"text":"please be sure to review your contract ","type":"includes"}]}]},
 "loss_run_reports":{"tests":[{"page":"first","match":[{"text":"claimant","type":"includes"},{"text":"within 90 days","type":"includes"}]},
  {"page":"last","match":[{"text":"total claims","type":"includes"}]}]}}
import re as _re
for src,fp in FPS.items():
    st,r=call("GET",f"/document_types/{types[src]['id']}/configurations/portfolio"); cfg=json.loads(_re.sub(r"/\*.*?\*/","",r["configuration"],flags=_re.S))
    cfg["fingerprint"]=fp; ensure("fb_"+src,None,"docs_fingerprint",json.dumps(cfg))
for src,desc in (("auto_insurance_quotes","An auto insurance quote that lists coverages, limits, and premiums for a car insurance policy"),
                 ("loss_run_reports","A loss run report that lists an insured's past insurance claims and their totals")):
    st,r=call("GET",f"/document_types/{types[src]['id']}/configurations/portfolio"); assert st==200,(st,r)
    ensure("llm_"+src,desc,"portfolio",r["configuration"])
def run(label, pdf, doc_types, seg, fallback):
    body={"types":doc_types,"segment_documents_with":seg,"content_type":"application/pdf"}
    if fallback: body["fallback_type"]=fallback
    st,r=call("POST","/generate_upload_url?environment=production&document_name="+label,body); assert st==200,(label,st,r)
    urllib.request.urlopen(urllib.request.Request(r["upload_url"],method="PUT",data=open(os.path.join(PD,pdf),"rb").read(),headers={"Content-Type":"application/pdf"})).read()
    eid=r["id"]
    for _ in range(90):
        time.sleep(5); st,d=call("GET",f"/documents/{eid}")
        if isinstance(d,dict) and d.get("status") in("COMPLETE","FAILED"): break
    docs=[(x["documentType"],x["configuration"],x["startPage"],x["endPage"]) for x in d.get("documents") or []]
    res={"label":label,"pdf":pdf,"request":body,"extraction_id":eid,"status":d.get("status"),"error":d.get("error"),"errors":d.get("errors"),"documents":docs,
         "parsed":{f'{x["documentType"]}@{x["startPage"]}':x["output"]["parsedDocument"] for x in d.get("documents") or []}}
    print(f"\n## {label} ({eid}) {res['status']}\n  documents: {docs}\n  errors: {json.dumps(res['errors'])}\n  error: {res['error']}")
    return res
FP=["fb_auto_insurance_quotes","fb_loss_run_reports","other_documents"]; LLM=["llm_auto_insurance_quotes","llm_loss_run_reports","w9_forms"]
results=[
 run("fb2_consecutive","consecutive.pdf",FP,"fingerprints","other_documents"),
 run("fb2_interleaved_example","example.pdf",FP,"fingerprints","other_documents"),
 run("fb2_blank_gap","blank_gap.pdf",FP,"fingerprints","other_documents"),
 run("fb2_text_gap_control","text_gap.pdf",FP,"fingerprints","other_documents"),
 run("fb2_none_errors","example.pdf",FP,"fingerprints",None),
 run("fb2_llm","example.pdf",LLM,"llm","w9_forms"),
 run("fb2_llm_control","example.pdf",LLM,"llm",None),
]
json.dump(results,open(OUT,"w"),indent=1)
