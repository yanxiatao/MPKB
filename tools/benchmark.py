"""Synthetic physical-stage benchmark, not complete source validation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,time,resource,subprocess,threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from collections import Counter
from protocol.strict import sha256
from core.build import build_view,finish_release
from core.publish import _entrances
from protocol.strict import loads
from core.storage import Store,ContentWriter
from fixtures.synthetic import ref,recipe

def make_view(pack,rows):
    target={"minecraft":"1.12.2","loader":"forge","pack":"synthetic:pack-"+str(pack),"version":"1.0"}
    pairs=[]
    for i in range(rows):
        suffix=str(i) if i%10 else str(pack)+"-"+str(i)
        if i%20==1:
            content={"type":"mpkb:entity","type_version":"1.0.0","payload":{"resource":ref("item-"+suffix),"name":"物品 "+suffix,"aliases":["Item "+suffix]}}
            slot=["entity",content["payload"]["resource"]]
            status="confirmed"
        else:
            p=recipe("recipe-"+suffix,"4" if i%10==0 else "2",ref("dusts","collection") if i%7==0 else ref("input-"+str(i%500)))
            p["outputs"][0]["ref"]=ref("item-"+suffix)
            if i%11==0:
                p["inputs"].append({"ref":ref("catalyst"),"role":"catalyst","amount":"1","unit":"item"})
                p["outputs"].append({"ref":ref("slag"),"role":"byproduct","amount":"1","unit":"item","probability":"0.1"})
            content={"type":"minecraft:recipe","type_version":"1.0.0","payload":p}
            slot=["recipe",p["recipe_type"],p["identity"]]
            status="unknown" if i%17==0 else "statically_resolved"
        state="masked" if i%23==0 else "selected"
        sem={"id":"mpkb:synthetic/record/"+suffix,"slot":slot,"claim_kind":"effective_behavior","cell":None,
             "domain":"example:recipes","state":state,"scope":{},"condition":{"kind":"unconditional"},
             "polarity":"positive","applicability":"unknown" if state=="masked" else status,
             "impact":"potential" if status=="unknown" else "changed" if i%10==0 else "none_known",
             "evidence":[],"target":target}
        pairs.append((sem,content))
    return {"kind":"pack","plan_id":"pack-"+str(pack),"title":"Synthetic Pack "+str(pack),"target":target,"mods":[],"inventory_complete":True,
        "pack":{"id":target["pack"],"name":"Synthetic Pack "+str(pack),"aliases":[],"projects":[],"version":"1.0"},
        "coverage":[],"diagnostics":[],"unknown_domains":["example:recipes"],"input_hash":sha256(b"benchmark"),"rows":pairs}

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def query_probe(tmp,store,view):
    current=finish_release(store,[view],"benchmark",{"knowledge_commit":"synthetic","code_commit":"synthetic"})
    release=loads((Path(tmp)/current["release"]["path"]).read_bytes())
    _entrances(Path(tmp),release)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=tmp))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        process=subprocess.run(["node","tests/m2/benchmark_read.mjs","http://127.0.0.1:"+str(server.server_port)+"/mpkb.json"],capture_output=True,text=True,timeout=90)
        if process.returncode:raise RuntimeError(process.stderr[-4000:]+"\n"+process.stdout[-2000:])
        return json.loads(process.stdout)
    finally:server.shutdown();server.server_close();thread.join()

def run(total,rows_per_pack,probe=False):
    if total<1 or rows_per_pack<1 or rows_per_pack>10000 or total>1000000:
        raise ValueError("benchmark range")
    seen={};roles=Counter();files=Counter();postings=Counter();keys=Counter()
    start=time.perf_counter();count=0;pack=0;max_partition=0;query=None;probe_seconds=0.0
    while count<total:
        n=min(rows_per_pack,total-count)
        with TemporaryDirectory(prefix="mpkb-bench-") as tmp:
            store=Store(tmp);writer=ContentWriter(store)
            v=build_view(store,writer,make_view(pack,n),"benchmark")
            max_partition=max(max_partition,sum(x["bytes"] for x in store.assets.values()))
            for path,loc in store.assets.items():
                old=seen.get(path)
                if old is not None:
                    if old!=loc["hash"]:raise RuntimeError("immutable collision")
                    continue
                seen[path]=loc["hash"];roles[loc["node"]]+=loc["bytes"];files[loc["node"]]+=1
            for kind,c in v["index_counts"].items():postings[kind]+=c["postings"];keys[kind]+=c["keys"]
            if probe and pack==0:
                begin=time.perf_counter();query=query_probe(tmp,store,v);probe_seconds=time.perf_counter()-begin
        count+=n;pack+=1
        if pack==1 or pack%10==0 or count==total:
            print(json.dumps({"progress_rows":count,"packs":pack,"seconds":round(time.perf_counter()-start-probe_seconds,3)}),flush=True)
    return {"mode":"physical-stage partition benchmark","rows":count,"packs":pack,"rows_per_pack":rows_per_pack,
        "unique_paths":len(seen),"bytes_by_role":dict(roles),"files_by_role":dict(files),"total_bytes":sum(roles.values()),
        "posting_counts":dict(postings),"index_key_counts":dict(keys),"peak_partition_bytes":max_partition,
        "peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"wall_seconds":round(time.perf_counter()-start-probe_seconds,3),
        "query_first_partition":query,"query_probe_seconds":round(probe_seconds,3),
        "limitations":["synthetic effective rows, not full M1 validation/analysis","view partitions, no release/asset root manifests or retained second release","no real LLM or hosting benchmark","not empirical knowledge distribution"]}

def gate(result):
    # Initial engineering thresholds, not production capacity guarantees.
    limits={"wall_seconds":25,"total_bytes":90*1024*1024,"unique_paths":1500}
    if result["rows"]!=10000 or result["rows_per_pack"]!=10000:
        raise ValueError("gate requires 10k rows in one view")
    checks={k:{"actual":result[k],"limit":v,"pass":result[k]<=v} for k,v in limits.items()}
    q=result.get("query_first_partition")
    checks["cold_search"]={"actual":q,"limit":{"requests":12,"bytes":1024*1024},"pass":bool(q and q["max_search_requests"]<=12 and q["max_search_bytes"]<=1024*1024 and q["searches"]>=20 and q["large_posting_pages"]>=2)}
    return {"pass":all(c["pass"] for c in checks.values()),"checks":checks}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--rows",type=int,default=10000);p.add_argument("--rows-per-pack",type=int,default=10000)
    p.add_argument("--output");p.add_argument("--query",action="store_true");p.add_argument("--gate",action="store_true")
    a=p.parse_args()
    result=run(a.rows,a.rows_per_pack,probe=a.query or a.gate)
    if a.gate:result["gate"]=gate(result)
    print(json.dumps(result,sort_keys=True),flush=True)
    if a.output:Path(a.output).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    if a.gate and not result["gate"]["pass"]:raise SystemExit("10k performance gate failed; do not run 100k")
