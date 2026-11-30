"""Read fixed Git data, never execute a contribution's code."""
from pathlib import Path, PurePosixPath
import re
import subprocess
from protocol.strict import loads, canonical, sha256, digest, fail, ProtocolError
from protocol.model import validate_source, normalize_record, validate_catalog, key
from protocol.schema import validate
from protocol.compose import validate_override

def safe_path(path):
    if not isinstance(path,str) or not re.fullmatch(r"[A-Za-z0-9_.\-/]+",path) or path.startswith("/") or any(s in ("",".","..") for s in path.split("/")):
        fail("unsafe relative path")
    return path

def git(repo,*args):
    p=subprocess.run(["git","-C",str(repo),*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    if p.returncode:
        fail("git failed: "+p.stderr.decode(errors="replace")[:240])
    return p.stdout

def commit_id(repo,ref):
    if not isinstance(ref,str) or not re.fullmatch(r"[0-9a-f]{40}",ref):
        fail("use a full fixed Git commit SHA")
    if git(repo,"rev-parse","--verify",ref+"^{commit}").decode().strip()!=ref:
        fail("not a commit SHA")
    return ref

def read_blob(repo,commit,path):
    path=safe_path(path)
    obj=commit+":"+path
    if git(repo,"cat-file","-t",obj).strip()!=b"blob":
        fail("source object is not a blob")
    if int(git(repo,"cat-file","-s",obj))>16*1024*1024:
        fail("source blob exceeds JSON budget")
    return git(repo,"show",obj)

def load_source(repo,commit,path="knowledge/manifest.json"):
    commit=commit_id(repo,commit)
    raw=read_blob(repo,commit,path)
    manifest=loads(raw)
    if not isinstance(manifest,dict) or set(manifest)!={"format","catalog","batches","views"} or manifest["format"]!="mpkb-source-manifest/1":
        fail("invalid source manifest")
    if not isinstance(manifest["batches"],list) or not 1<=len(manifest["batches"])<=1024:
        fail("source batch budget")
    catalog=loads(read_blob(repo,commit,manifest["catalog"]))
    validate_catalog(catalog)
    source={"format":"mpks-source/1","catalog":catalog,"knowledge":[],"overrides":[],"coverage":[]}
    paths=set()
    for b in manifest["batches"]:
        if not isinstance(b,dict) or set(b)!={"path","sha256"} or b["path"] in paths:
            fail("invalid or duplicate batch")
        paths.add(b["path"])
        payload=read_blob(repo,commit,b["path"])
        if sha256(payload)!=b["sha256"]:
            fail("batch integrity")
        batch=loads(payload)
        if not isinstance(batch,dict) or set(batch)!={"knowledge","overrides","coverage"}:
            fail("batch format")
        for k in ("knowledge","overrides","coverage"):
            if not isinstance(batch[k],list) or len(batch[k])>10000:
                fail("batch row budget")
            source[k].extend(batch[k])
    # M2 small accepted sources use the M1 aggregate schema. Large physical
    # experiments stream prevalidated synthetic projections separately.
    validate_source(source)
    source["knowledge"]=sorted([normalize_record(r) for r in source["knowledge"]],key=lambda r:r["id"])
    source["overrides"]=sorted([validate_override(r) for r in source["overrides"]],key=lambda r:r["id"])
    source["coverage"]=sorted(source["coverage"],key=key)
    views=loads(read_blob(repo,commit,manifest["views"]))
    if not isinstance(views,list) or not 1<=len(views)<=256:
        fail("invalid view plans")
    seen=set()
    for plan in views:
        validate_plan(plan,catalog)
        if plan["id"] in seen:fail("duplicate view plan")
        seen.add(plan["id"])
    # Every current pack profile needs its explicit view. No guessed latest.
    for p in catalog["packs"]:
        if not any(v["kind"]=="pack" and v["pack"]==p["id"] for v in views):
            fail("missing current pack view")
    return source,sorted(views,key=lambda p:p["id"]),{"knowledge_commit":commit,"manifest_hash":sha256(raw)}

def validate_plan(plan,catalog):
    if not isinstance(plan,dict):fail("view plan object")
    allowed={"id","kind","minecraft","pack","distribution","artifact","mappings","condition_domain","impacted_domains","input_hash"}
    if set(plan)-allowed or not {"id","kind","minecraft","mappings","impacted_domains"}<=set(plan):
        fail("view plan fields")
    if not isinstance(plan["id"],str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",plan["id"]):
        fail("view id")
    validate("atom",plan["minecraft"])
    if plan["kind"]=="pack":
        p=next((p for p in catalog["packs"] if p["id"]==plan.get("pack")),None)
        if not p or p["environment"]["minecraft"]!=plan["minecraft"] or "artifact" in plan or "distribution" in plan:
            fail("pack view mismatch")
    elif plan["kind"]=="mod":
        if "pack" in plan or not any(a["distribution"]==plan.get("distribution") and a["hash"]==plan.get("artifact") and a["minecraft"]==plan["minecraft"] for a in catalog["artifacts"]):
            fail("mod view mismatch")
    elif plan["kind"]=="vanilla":
        if any(k in plan for k in ("pack","distribution","artifact")):fail("vanilla plan mismatch")
    else:fail("unknown view kind")
    if not isinstance(plan["mappings"],list) or len(plan["mappings"])>10000:fail("mapping budget")
    for m in plan["mappings"]:validate("mapping",m)
    if not isinstance(plan["impacted_domains"],list) or len(plan["impacted_domains"])>1000:fail("impact budget")
    for d in plan["impacted_domains"]:validate("id",d)
    if "condition_domain" in plan:validate("condition_domain",plan["condition_domain"])
    if "input_hash" in plan:validate("hash",plan["input_hash"])
    return plan

def propose(repo,base,path,output):
    """Validate a complete replacement batch and write a candidate only.

    Actual acceptance is a reviewed Git commit. The caller must update the
    manifest's hash and validate that fixed commit before publishing.
    """
    base=commit_id(repo,base)
    if git(repo,"rev-parse","HEAD").decode().strip()!=base:fail("proposal base moved")
    data=loads(Path(path).read_bytes())
    if not isinstance(data,dict) or set(data)!={"knowledge","overrides","coverage"}:
        fail("proposal batch fields")
    result={"knowledge":sorted([normalize_record(x) for x in data["knowledge"]],key=lambda r:r["id"]),
            "overrides":sorted([validate_override(x) for x in data["overrides"]],key=lambda r:r["id"]),
            "coverage":sorted([validate("coverage",x) for x in data["coverage"]],key=key)}
    if any(len(result[k])>10000 for k in result):fail("proposal batch budget")
    ids=[r["id"] for r in result["knowledge"]+result["overrides"]]
    if len(set(ids))!=len(ids):fail("duplicate proposal IDs")
    raw=canonical(result)
    with Path(output).open("xb") as f:f.write(raw)
    return {"base_commit":base,"sha256":sha256(raw),"candidate":str(output),"accepted":False}
