"""Bounded real-data incremental compiler experiment.

Use the existing pinned GTNH export as a fixed source. The edit workload is
explicitly artificial: not observations of another actual GTNH release.
No source, cache, JAR, export or generated pages uploaded by the workflow.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from collections import Counter
import json
from core.build import build
from core.cache import BuildCache
from core.publish import verify
from protocol.strict import loads,canonical,sha256
from protocol.model import normalize_record
from core.source import git
from tools.gtnh_export_benchmark import GTNH
from tools.benchmark_real_packs import make_source,emit

def mutate(repo,n):
    root=repo/"knowledge";manifest=loads((root/"manifest.json").read_bytes());changed=0
    for b in manifest["batches"]:
        path=repo/b["path"];batch=loads(path.read_bytes());dirty=False
        for i,r in enumerate(batch["knowledge"]):
            if changed>=n:break
            if r["type"]!="minecraft:recipe":continue
            # Artificial same-version edit: no claim of actual game evidence.
            r["payload"]["processing_ticks"]=r["payload"].get("processing_ticks",0)+1
            r["evidence"]=[];r["synthetic"]=True;r.pop("slot",None)
            batch["knowledge"][i]=normalize_record(r);changed+=1;dirty=True
        if dirty:
            raw=canonical(batch);path.write_bytes(raw);b["sha256"]=sha256(raw)
        if changed==n:break
    if changed!=n:raise ValueError("not enough structured recipes")
    (root/"manifest.json").write_bytes(canonical(manifest))
    git(repo,"add","knowledge");git(repo,"commit","-qm","Artificial benchmark edit only")
    return git(repo,"rev-parse","HEAD").decode().strip(),changed

def run(data,recipes):
    with TemporaryDirectory(prefix="mpkb-incremental-") as tmp:
        root=Path(tmp);repo=root/"source";repo.mkdir();cache_dir=root/"cache"
        t=perf_counter();e=GTNH(data);e.scan_inventory();e.sample(recipes)
        a=make_source(repo,[e]);source_seconds=perf_counter()-t
        del e
        def one(label,sha,use_cache):
            out=root/label;timings={};t=perf_counter()
            if use_cache:
                with BuildCache(cache_dir) as c:
                    ptr=build(repo,sha,out,timings=timings,cache=c);stats=c.report()
            else:ptr=build(repo,sha,out,timings=timings);stats={}
            elapsed=perf_counter()-t;t=perf_counter();release,assets=verify(out)
            result={"label":label,"build_seconds":round(elapsed,3),"verify_seconds":round(perf_counter()-t,3),
                    "stages":{k:round(v,3) for k,v in timings.items()},"cache":stats,
                    "rows":sum(v["row_count"] for v in release["views"]),
                    "files":len(assets),"bytes":sum(x["bytes"] for x in assets.values()),"release_id":ptr["release_id"]}
            emit({"incremental_build":result})
            return ptr,assets,result
        first=one("cold-cache-prime",a,True)
        warm=one("unchanged",a,True)
        if first[:2]!=warm[:2]:raise ValueError("unchanged build differs")
        if warm[2]["cache"].get("view_hits")!=1 or warm[2]["cache"].get("record_misses",0)!=0:
            raise ValueError("unchanged cache did not hit")
        b,n=mutate(repo,max(1,recipes//100))
        incremental=one("incremental-edit",b,True)
        cold=one("cold-edit",b,False)
        if incremental[:2]!=cold[:2]:raise ValueError("incremental edit differs from cold")
        if incremental[2]["cache"].get("record_hits",0)<=0:raise ValueError("edited source did not reuse records")
        old,new=first[1],incremental[1];union={**old,**new}
        if any(old[p]!=new[p] for p in old.keys()&new.keys()):raise ValueError("immutable collision")
        added=set(new)-set(old)
        return {"scope":"GTNH pinned real data with artificial same-version edits, not actual cross-version diff",
                "recipes":recipes,"artificial_edits":n,"source_seconds":round(source_seconds,3),
                "builds":[x[2] for x in (first,warm,incremental,cold)],
                "new_files":len(added),"new_bytes":sum(new[p]["bytes"] for p in added),
                "retained_union_files":len(union),"retained_union_bytes":sum(x["bytes"] for x in union.values()),
                "exact_cold_equivalence":True}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True)
    p.add_argument("--recipes",type=int,default=1000,choices=(100,1000,10000))
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    report=run(a.data,a.recipes);a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n");emit(report)
