"""Full fixed-Git source benchmark; separate from physical projection numbers."""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import threading
import time
from protocol.strict import canonical,sha256,loads
from protocol.model import normalize_payload,_claim_fingerprint_normalized
from core.build import build
from core.publish import publish,pointer
from core.capacity import pages_capacity
from fixtures.synthetic import make,record,exact,h
from tools.benchmark import make_view

def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],stderr=subprocess.STDOUT).decode().strip()

def source_fixture(repo,n,batch_size):
    source,plans=make(instance="source-benchmark")
    plan=next(p for p in plans if p["kind"]=="pack")
    scope={k:v for k,v in source["catalog"]["packs"][0]["environment"].items()
           if k in ("minecraft","loader","pack","version","profile","config")}
    root=repo/"knowledge";root.mkdir(parents=True)
    (root/"catalog.json").write_bytes(canonical(source["catalog"]))
    (root/"views.json").write_bytes(canonical([plan]))
    entries=[];batch=[]
    def flush():
        if not batch:return
        name="batch-"+str(len(entries)).zfill(5)+".json"
        raw=canonical({"knowledge":batch,"overrides":[],"coverage":[]})
        (root/name).write_bytes(raw)
        entries.append({"path":"knowledge/"+name,"sha256":sha256(raw)})
        batch.clear()
    for i,(sem,c) in enumerate(make_view(0,n)["rows"]):
        r=record("source-"+str(i),c["type"],normalize_payload(c["type"],c["payload"]),scope)
        r["slot"]=sem["slot"]
        r["evidence"]=[{"method":"static_model","relation":"supports",
            "claim_ref":_claim_fingerprint_normalized(r),
            "observation_scope":{k:exact(v) for k,v in scope.items()},
            "observation_condition":r["condition"],"source":"synthetic/source.json",
            "input_hash":h("synthetic-input"),"coverage":"complete"}]
        batch.append(r)
        if len(batch)>=batch_size:flush()
    flush()
    (root/"manifest.json").write_bytes(canonical({"format":"mpkb-source-manifest/1",
        "catalog":"knowledge/catalog.json","batches":entries,"views":"knowledge/views.json"}))
    git(repo,"init","-q");git(repo,"config","user.name","MPKB benchmark")
    git(repo,"config","user.email","benchmark@example.org")
    git(repo,"add","knowledge");git(repo,"commit","-qm","synthetic multi-batch source")
    return git(repo,"rev-parse","HEAD"),len(entries)

def size_tree(root):
    total=0
    for p in root.rglob("*"):
        try:
            if p.is_file():total+=p.stat().st_size
        except FileNotFoundError:pass
    return total

def run(n,batch_size,publish_release=True):
    if not 1<=n<=100001 or not 1<=batch_size<=2000:
        raise ValueError("source benchmark limit")
    with tempfile.TemporaryDirectory(prefix="mpkb-source-bench-") as tmp:
        tmp=Path(tmp);repo=tmp/"repo";repo.mkdir();work=tmp/"work";work.mkdir()
        stage=tmp/"stage";public=tmp/"public";archive=tmp/"archive"
        t=time.perf_counter();commit,batches=source_fixture(repo,n,batch_size)
        generated=time.perf_counter()-t
        # Sample disposable workspaces independently from published output.
        # This is a lower bound, not an exact disk high-water measurement.
        previous=tempfile.tempdir;tempfile.tempdir=str(work)
        stop=threading.Event();peak=[0]
        def sample():
            while not stop.is_set():
                peak[0]=max(peak[0],size_tree(work));stop.wait(0.25)
        thread=threading.Thread(target=sample,daemon=True);thread.start()
        try:
            stages={};start=time.perf_counter()
            result=build(repo,commit,stage,timings=stages)
            build_seconds=time.perf_counter()-start
            release=loads((stage/result["release"]["path"]).read_bytes())
            rows=sum(v["row_count"] for v in release["views"])
            if rows!=n:raise AssertionError("missing or duplicate effective rows")
            manifest=loads((stage/release["views"][0]["manifest"]["path"]).read_bytes())
            if manifest["metadata"]["diagnostics"] or manifest["metadata"]["unknown_domains"]:
                raise AssertionError("unexpected source composition diagnostics")
            publish_seconds=None
            if publish_release:
                start=time.perf_counter()
                actual=publish(stage,public,archive,max_files=100000,max_bytes=8*1024**3)
                if actual!=result or pointer(public)!=result:raise AssertionError("wrong current pointer")
                publish_seconds=time.perf_counter()-start
        finally:
            stop.set();thread.join();tempfile.tempdir=previous
        return {"mode":"full-fixed-git-source","source_rows":n,"effective_rows":rows,
                "batches":batches,"fixture_seconds":round(generated,3),
                "build_seconds":round(build_seconds,3),
                "publish_seconds":None if publish_seconds is None else round(publish_seconds,3),
                "stage_seconds":{k:round(v,3) for k,v in stages.items()},
                "staged_bytes":size_tree(stage),"public_bytes":size_tree(public),
                "archive_bytes":size_tree(archive),
                "pages_capacity":pages_capacity(public) if publish_release else pages_capacity(stage),
                "sampled_workspace_peak_bytes":peak[0],
                "peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "published":publish_release,"synthetic":True,
                "limitations":["one pack scope, no real analyzer or game","fixture generation separate from build",
                    "RSS includes fixture generator and publication","workspace disk peak sampled every 250ms"]}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--rows",type=int,default=10001)
    p.add_argument("--batch-size",type=int,default=2000)
    p.add_argument("--no-publish",action="store_true")
    p.add_argument("--output")
    a=p.parse_args()
    result=run(a.rows,a.batch_size,not a.no_publish)
    print(json.dumps(result,sort_keys=True),flush=True)
    if a.output:Path(a.output).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
