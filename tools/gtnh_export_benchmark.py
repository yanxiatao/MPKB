"""Read the pinned real ShadowTheAge format-5 GTNH 2.8.0 dump.

Format reference: dacurse/gtnh-recipe-browser at 3dec319ba17029dfdb98a1ea03334424b79fd6d5,
tools/pack-builder/{decoder,word-reader}.ts. Independent, bounded data-only
reader. No game, upstream code, texture or executable is loaded.

The exported goods IDs are opaque source-local identities, not Minecraft
registry/provider claims. Raw native metadata is kept as source_details.
Recipes are declaration projections; unrepresentable rows become documents.
"""
import argparse
from collections import Counter
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import sqlite3
import resource
import shutil
import threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
import subprocess
from time import perf_counter
from core.build import build_view,finish_release
from core.publish import verify,publish,pointer
from core.retention import prepare_pages
from core.capacity import pages_capacity
from core.storage import Store,ContentWriter,wire
from protocol.strict import sha256,ProtocolError
from .benchmark_real_packs import Extraction,compact,assets_stats,emit,digest_text

REPO="dacurse/gtnh-recipe-browser"
COMMIT="3dec319ba17029dfdb98a1ea03334424b79fd6d5"
PATH="tests/fixtures/shadowtheage-v5-2.8.0/data.bin"
HASH="b0ff8d63f3104e979628c64e650cab17bf0b442e01bdb00c1d8f54c458a3eccc"
SIZE=15379169
PROVIDER="benchmark:shadowtheage_gtnh_2.8.0"
URL="https://github.com/"+REPO+"/blob/"+COMMIT+"/"+PATH
MAX_DECODED=512*1024*1024

class Words:
    def __init__(self,path,*,pinned=True):
        path=Path(path)
        if path.is_symlink() or not path.is_file():raise ValueError("invalid export file")
        if pinned:
            with path.open("rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
            if path.stat().st_size!=SIZE or h!=HASH:raise ValueError("wrong fixed export bytes")
        with gzip.open(path,"rb") as f:self.raw=f.read(MAX_DECODED+1)
        if len(self.raw)>MAX_DECODED or len(self.raw)<32 or len(self.raw)%4:raise ValueError("decoded byte budget/alignment")
        self.n=len(self.raw)//4
        if self.i(0)!=5:raise ValueError("not format 5")
        self.cache={}
    def i(self,pos):
        if type(pos) is not int or not 0<=pos<self.n:raise ValueError("word bounds")
        return struct.unpack_from("<i",self.raw,pos*4)[0]
    def pointer(self,pos,nullable=False):
        p=self.i(pos)
        if nullable and p==-1:return None
        if not 0<=p<self.n:raise ValueError("pointer bounds")
        return p
    def array(self,pos):
        p=self.pointer(pos);n=self.i(p)
        if n<0 or p+1+n>self.n or n>2000000:raise ValueError("array bounds")
        return struct.unpack_from("<"+str(n)+"i",self.raw,(p+1)*4)
    def string(self,pos,nullable=False):
        p=self.pointer(pos,nullable)
        if p is None:return None
        if p in self.cache:return self.cache[p]
        n=self.i(p);start=(p+1)*4
        if n<0 or n>1024*1024 or start+n>len(self.raw):raise ValueError("string bounds")
        value=self.raw[start:start+n].decode("utf-8")
        if n<=512 and len(self.cache)<131072:self.cache[p]=value
        return value
    def dbl(self,pos):
        if not 0<=pos<self.n-1:raise ValueError("double bounds")
        # Strict MPKS numbers are safe integers; preserve exporter doubles
        # losslessly as textual IEEE-754 hex, with a readable representation.
        v=struct.unpack_from("<d",self.raw,pos*4)[0]
        return {"value":repr(v),"float64_hex":self.raw[pos*4:pos*4+8].hex()}

def source_id(raw):
    # Reversible UTF-8 byte escaping; ':' becomes '/', '_' and '/' must be
    # escaped, as must uppercase bytes. Distinct prefixes separate reversible
    # strings from full-digest fallback (long native IDs are kept in entities).
    encoded="".join(chr(b) if b in b"abcdefghijklmnopqrstuvwxyz0123456789.-" else "/" if b==58 else "_%02x"%b
                    for b in raw.encode("utf-8"))
    return "mpkb:v/"+encoded if len(encoded)<=233 else "mpkb:h/"+digest_text(raw)

def decode_source_id(id):
    if not id.startswith("mpkb:v/"):raise ValueError("non-reversible source ID")
    encoded=id[7:];out=bytearray();i=0
    while i<len(encoded):
        c=encoded[i];i+=1
        if c=="_":
            if i+2>len(encoded):raise ValueError("invalid escape")
            out.append(int(encoded[i:i+2],16));i+=2
        else:out.append(58 if c=="/" else ord(c))
    raw=out.decode("utf-8")
    if source_id(raw)!=id:raise ValueError("noncanonical source ID")
    return raw

def ref(kind,raw):
    # Source-local coordinate, NOT an original Minecraft registry/provider.
    registry={"item":"mpkb:exported_item","fluid":"mpkb:exported_fluid","collection":"mpkb:exported_ingredient_group"}[kind]
    return {"kind":"collection" if kind=="collection" else "resource","registry":registry,
            "id":source_id(raw),"provider":PROVIDER}

class DiskRecords:
    """Disposable append-only extraction spool; no source-supplied hashes
    trusted, no DB contents published. Retains normalized row bytes exactly."""
    def __init__(self,path):
        self.path=Path(path);self.db=sqlite3.connect(path)
        self.db.executescript("""
            PRAGMA journal_mode=OFF;
            PRAGMA synchronous=OFF;
            PRAGMA cache_size=-8192;
            CREATE TABLE records(seq INTEGER PRIMARY KEY, raw BLOB, uncertain INTEGER);
        """)
        self.n=0
    def append(self,pair):
        r,unknown=pair
        self.db.execute("INSERT INTO records(raw,uncertain) VALUES (?,?)",(wire(r),int(unknown)))
        self.n+=1
    def __iter__(self):
        self.db.commit()
        for raw,uncertain in self.db.execute("SELECT raw,uncertain FROM records ORDER BY seq"):
            yield json.loads(raw),bool(uncertain)
    def __len__(self):return self.n
    def close(self):self.db.close()

def decimal(n,scale=1):
    return format((Decimal(n)/scale).normalize(),"f")

class GTNH(Extraction):
    def __init__(self,path):
        super().__init__("gtnh",Path(path).parent)
        self.repo=REPO;self.ref="2.8.0";self.title="GTNH 2.8.0 public runtime export"
        self.target.update(version="2.8.0",profile="shadowtheage-format5-export")
        self.input_hash="sha256:"+HASH;self.w=Words(path)
        self.item_pointers=self.w.array(1);self.fluid_pointers=self.w.array(2)
        self.ore_pointers=self.w.array(3);self.type_pointers=self.w.array(4);self.recipe_pointers=self.w.array(5)
        self.types_by_ptr={}
        for pos in self.type_pointers:
            w=self.w;name=w.string(pos);category=w.string(pos+1)
            self.types_by_ptr[pos]={"name":name,"category":category,"ordered":w.i(pos+4)!=1,
                                  "dimensions":list(w.array(pos+2)),
                                  "recipe_type":"mpkb:exported/"+digest_text(category+"\0"+name+"\0"+str(pos))}
        self.goods={};self.groups=set();self.coordinates={}
        self.inventory_items=None;self.inventory_fluids=None;self.inventory_groups=None
    def source_ref(self,path):return URL
    def id_at(self,p):return self.w.string(p+4)
    def scan_inventory(self):
        w=self.w
        counts=Counter();types=Counter();groups=set(self.ore_pointers);items=set(self.item_pointers);fluids=set(self.fluid_pointers)
        for p in self.recipe_pointers:
            t=w.pointer(p+6)
            if t not in self.types_by_ptr:raise ValueError("unknown recipe type")
            types[self.types_by_ptr[t]["category"]+"/"+self.types_by_ptr[t]["name"]]+=1
            if w.pointer(p+7,True) is not None:counts["gt_metadata_recipes"]+=1
            packed=w.array(p+5)
            if len(packed)%5:raise ValueError("recipe participant shape")
            for i in range(0,len(packed),5):
                kind,g,slot,amount,prob=packed[i:i+5]
                if kind not in (0,1,2,3,4) or not 0<=g<w.n:raise ValueError("invalid participant")
                (items if kind in (0,3) else groups if kind==1 else fluids).add(g)
                counts["participants"]+=1
                counts["input_participants" if kind<=2 else "output_participants"]+=1
                if kind==1:counts["collection_inputs"]+=1
        items.update(w.array(6))
        for p in self.type_pointers:
            for offset in (3,5):items.update(x for x in w.array(p+offset) if x!=-1)
            default=w.pointer(p+6,True)
            if default is not None:items.add(default)
        for p in groups:
            members=w.array(p+5)
            items.update(members);counts["group_memberships"]+=len(members)
        done_items=set();done_fluids=set()
        while items-done_items or fluids-done_fluids:
            for p in sorted(items-done_items):
                done_items.add(p);container=w.pointer(p+17,True)
                if container is not None:
                    fluids.add(w.pointer(container))
                    empty=w.pointer(container+2,True)
                    if empty is not None:items.add(empty)
            for p in sorted(fluids-done_fluids):
                done_fluids.add(p)
                for idx in w.array(p+16):
                    if not 0<=idx<len(self.item_pointers):raise ValueError("container item bounds")
                    items.add(self.item_pointers[idx])
        counts["ore_dictionaries"]=sum(not self.id_at(p).startswith("g:") for p in groups)
        counts.update({"root_items":len(self.item_pointers),"root_fluids":len(self.fluid_pointers),
                       "root_groups":len(self.ore_pointers),"recipe_types":len(self.type_pointers),
                       "recipes":len(self.recipe_pointers),"referenced_items":len(items),
                       "referenced_fluids":len(fluids),"referenced_groups":len(groups)})
        if (counts["root_items"],counts["recipes"],counts["recipe_types"])!=(41091,190080,154) or counts["referenced_fluids"]!=1542 or counts["ore_dictionaries"]!=625:
            raise ValueError("unexpected fixed dataset inventory")
        self.inventory_items=items;self.inventory_fluids=fluids;self.inventory_groups=groups
        return {"counts":dict(counts),"recipes_by_type":dict(sorted(types.items()))}
    def coordinate(self,kind,raw):
        r=ref(kind,raw);key=(kind,r["id"])
        if self.coordinates.setdefault(key,raw)!=raw:raise ValueError("source coordinate collision")
        return r
    def goods_ref(self,kind,p):
        k=(kind,p)
        if k in self.goods:return self.goods[k]
        w=self.w;raw=self.id_at(p);r=self.coordinate(kind,raw)
        self.goods[k]=r
        details={"export_id":raw,"mod":w.string(p+6),"internal_name":w.string(p+7),
                 "numeric_id":w.i(p+8),"unlocalized_name":w.string(p+11,True),"nbt":w.string(p+12,True)}
        if kind=="item":details.update(stack_size=w.i(p+15),damage=w.i(p+16))
        else:details["is_gas"]=w.i(p+15)==1
        name=w.string(p+5)
        aliases=[raw] if raw!=name and len(raw)<=512 else []
        body=compact(details)
        payload={"resource":r,"name":name if name and len(name)<=512 else r["id"],"aliases":aliases}
        if len(body)<=8192 and len(body.encode())<=12000:payload["source_details"]=body
        else:self.doc("goods_details",name,body,PATH,"goods/"+kind+"/"+str(p))
        self.add("goods","mpkb:entity",payload,PATH,"goods/"+kind+"/"+str(p),unknown=True)
        return r
    def group_ref(self,p):
        r=self.coordinate("collection",self.id_at(p))
        if p not in self.groups:
            self.groups.add(p)
            for i,item in enumerate(self.w.array(p+5)):
                self.add("memberships","minecraft:membership",{"collection":r,"member":self.goods_ref("item",item),"match":"exact"},
                         PATH,"group/"+str(p)+"/"+str(i),unknown=True)
            self.doc("group_names",self.id_at(p),compact({"export_id":self.id_at(p),"coordinate":r}),PATH,"group/"+str(p)+"/name")
        return r
    def recipe(self,p):
        w=self.w;rid=self.id_at(p);typ=self.types_by_ptr[w.pointer(p+6)]
        packed=w.array(p+5);inputs=[];outputs=[];raw=[];raw_full=[]
        for i in range(0,len(packed),5):
            k,g,slot,amount,prob=packed[i:i+5]
            if k==1:r=self.group_ref(g);unit="item"
            else:
                r=self.goods_ref("fluid" if k in (2,4) else "item",g)
                unit="mB" if k in (2,4) else "item"
            # Participant identities are already present in the input/output
            # lists; preserve original slot, order, amount and raw probability
            # without another copy of every long source goods ID.
            raw.append([k,slot,amount,prob]);raw_full.append([k,self.id_at(g),slot,amount,prob])
            q={"ref":r,"amount":str(amount) if amount>0 else "unknown","unit":unit}
            if k<=2:inputs.append({**q,"role":"consumes" if amount>0 else "requires"})
            else:
                chance=decimal(prob,100) if 0<=prob<=100 else "unknown"
                outputs.append({**q,"role":"produces" if chance=="1" else "chance_output","probability":chance})
        gt=w.pointer(p+7,True)
        gt_info=None
        if gt is not None:
            gt_info={"voltage":w.i(gt),"duration_ticks":w.i(gt+1),"amperage":w.i(gt+2),
                     "tier":w.i(gt+3),"metadata":[{"key":w.string(q),"value":w.dbl(q+1)} for q in w.array(gt+4)],
                     "circuit_conflicts":w.i(gt+5),"special_value":w.i(gt+6)}
        details=compact({"export_id":rid,"type":typ,"slot_encoding":"io-order/kind,slot,amount,raw_probability","slots":raw,"gt":gt_info})
        payload={"identity":{"kind":"source","producer":"shadowtheage-format5","key":digest_text(rid),"provider":PROVIDER},
                 "recipe_type":typ["recipe_type"],"inputs":inputs,"outputs":outputs,
                 "ordered":True,"source_details":details}
        if gt_info and gt_info["duration_ticks"]>=0:payload["processing_ticks"]=gt_info["duration_ticks"]
        # Size bound is based on the visible primary article as well as schema.
        if not outputs or len(inputs)>256 or len(outputs)>256 or len(details)>8192 or len(details.encode())+len(compact([inputs,outputs]).encode())>20000:
            self.doc("unmodeled_recipes",typ["name"],compact({"export_id":rid,"type":typ,"slot_encoding":"kind,export_id,slot,amount,raw_probability","slots":raw_full,"gt":gt_info}),PATH,"recipe/"+str(p))
            self.issues["unmodeled_recipe"]+=1
        else:self.add("recipes","minecraft:recipe",payload,PATH,"recipe/"+str(p),unknown=True)
    def sample(self,limit):
        n=len(self.recipe_pointers);limit=min(limit,n)
        # Deterministically cover the source list, not a convenient first category.
        for i in range(limit):self.recipe(self.recipe_pointers[i*n//limit])
        self.counts["sampled_recipes"]=limit
        if limit==n:
            # Full export must also retain goods with no recipe incidence.
            for p in sorted(self.inventory_items):self.goods_ref("item",p)
            for p in sorted(self.inventory_fluids):self.goods_ref("fluid",p)
            for p in sorted(self.inventory_groups):self.group_ref(p)
            if len(self.goods)!=len(self.inventory_items)+len(self.inventory_fluids) or self.groups!=self.inventory_groups:
                raise ValueError("full export goods or groups missing")
            expected_memberships=sum(len(self.w.array(p+5)) for p in self.inventory_groups)
            if self.counts["rows_memberships"]!=expected_memberships:
                raise ValueError("full export membership loss")
        if self.counts["rows_recipes"]+self.issues["unmodeled_recipe"]!=limit:
            raise ValueError("recipe accounting mismatch")
        expected=sum(v for k,v in self.counts.items() if k.startswith("rows_"))
        if expected!=len(self.records):raise ValueError("extraction row accounting")

def checkpoint(report,output,phase):
    report["phase"]=phase
    report["peak_rss_kib_linux"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if output is not None:
        output=Path(output)
        tmp=output.with_name(output.name+".tmp")
        tmp.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
        tmp.replace(output)
    emit({"benchmark_phase":phase,"sampled_recipes":report.get("sampled_recipes"),"rows":report.get("rows"),
          "physical_assets":report.get("physical_assets"),"release_files":report.get("release_stage_capacity",{}).get("files"),
          "upload_files":report.get("upload_capacity",{}).get("files")})

def html_breakdown(root):
    # Count actual emitted paths, rather than estimating from row totals.
    roles=Counter();sizes=Counter()
    for p in (Path(root)/"docs").rglob("*.html"):
        parts=p.relative_to(root).parts
        role=next((x for x in ("summary","objects","relations","nav") if x in parts[3:-1]),"other")
        roles[role]+=1;sizes[role]+=p.stat().st_size
    return {"files_by_kind":dict(roles),"bytes_by_kind":dict(sizes)}

def asset_breakdown(store):
    counts=Counter();sizes=Counter()
    for path,loc in store.assets.items():
        if path.startswith("data/content/"):kind="content"
        elif path.startswith("data/rows/"):kind="effective_rows"
        elif path.startswith("index/summary/"):kind="shared_summary"
        elif path.startswith("index/"):kind="index_other"
        else:continue
        counts[kind]+=1;sizes[kind]+=loc["bytes"]
    return {"files":dict(counts),"bytes":dict(sizes)}

def probe_query(upload,knowledge_id):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(upload)))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        endpoint="http://127.0.0.1:"+str(server.server_port)+"/mpkb.json"
        result=subprocess.run(["node","tests/m2/gtnh_query_probe.mjs",endpoint,knowledge_id],
                              text=True,capture_output=True,timeout=60)
        if result.returncode!=0:return {"status":"failed","error":result.stderr[-500:]}
        return json.loads(result.stdout)
    except (OSError,subprocess.TimeoutExpired,ValueError) as err:
        return {"status":"failed","error":str(err)[:500]}
    finally:
        server.shutdown();server.server_close();thread.join()

def run(path,limit,verify_release=False,*,frontend=None,output=None,query=False):
    if query and frontend is None:raise ValueError("query benchmark requires assembled upload directory")
    if frontend is not None:
        frontend=Path(frontend).resolve()
        if not (frontend/"index.html").is_file():raise ValueError("built Rspress frontend missing")
        if not verify_release:raise ValueError("upload benchmark requires release verification")
    with tempfile.TemporaryDirectory(prefix="mpkb-gtnh-") as d:
        root=Path(d);spool=DiskRecords(root/"extract.sqlite")
        report={"source":URL,"source_sha256":HASH,"version":"2.8.0",
                "requested_recipes":limit,"scope":"pinned runtime export; diagnostic/source-local projection, not complete native provider or M1 proof",
                "initial_free_disk_bytes":shutil.disk_usage(root).free,
                "benchmark_harness_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        try:
            t=perf_counter();e=GTNH(path);inventory=e.scan_inventory();scan=perf_counter()-t
            e.records=spool
            t=perf_counter();e.sample(limit);spool.db.commit();extract=perf_counter()-t
            extraction_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            extract_bytes=spool.path.stat().st_size
            # Raw decoded input + temporary reader caches are not needed for
            # the physical phase. Keep only fixed metadata and spooled records.
            view=e.view();counts=dict(e.counts);issues=dict(e.issues);expected=len(spool)
            query_id=next((r["id"] for r,_ in spool if r["type"]=="minecraft:recipe" and r["payload"].get("source_details")),None) if query else None
            e.w=None;e.goods.clear();e.coordinates.clear();e.ids.clear()
            e.item_pointers=e.fluid_pointers=e.ore_pointers=e.type_pointers=e.recipe_pointers=()
            e.inventory_items=e.inventory_fluids=e.inventory_groups=None
            report.update(inventory=inventory,sampled_recipes=counts["sampled_recipes"],rows=expected,counts=counts,
                          unmodeled=issues,scan_seconds=round(scan,3),extraction_seconds=round(extract,3),
                          extraction_spool_bytes=extract_bytes,extraction_peak_rss_kib_linux=extraction_rss)
            checkpoint(report,output,"extracted")
            st=Store(root/"stage");timings={};t=perf_counter()
            v=build_view(st,ContentWriter(st),view,"gtnh-export-benchmark",timings=timings)
            elapsed=perf_counter()-t
            if v["row_count"]!=expected:raise ValueError("unexpected physical row loss")
            physical=assets_stats(st.assets)
            report.update(rows=v["row_count"],physical_assets=physical,build_seconds=round(elapsed,3),
                          stage_seconds={k:round(x,3) for k,x in timings.items()},index_counts=v["index_counts"],
                          html_breakdown=html_breakdown(st.root),view_id=v["view_id"],
                          storage_breakdown=asset_breakdown(st))
            checkpoint(report,output,"physical-built")
            # The extraction spool is no longer used; remove only disposable local bytes
            # before making multiple verified release copies.
            spool.close();spool=None
            (root/"extract.sqlite").unlink()
            if verify_release:
                code=subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()
                t=perf_counter()
                current=finish_release(st,[v],"gtnh-export-benchmark",{"code_commit":code,
                    "input_hash":"sha256:"+HASH,"source":URL,"sampled_recipes":counts["sampled_recipes"]})
                report["release_manifest_seconds"]=round(perf_counter()-t,3)
                # Physical stage capacity, including the release and manifests.
                # Not the complete upload (no Rspress/entrances/history).
                report["release_stage_capacity"]=pages_capacity(st.root)
                checkpoint(report,output,"release-staged")
                if frontend is None:
                    t=perf_counter();verify(st.root,current)
                    report["verify_seconds"]=round(perf_counter()-t,3)
                    report["verified_release"]=True
                else:
                    # Local-only measurement may exceed Pages quotas; do not
                    # change the production publisher's defaults. The actual
                    # Pages 20k/4k budget is assessed separately on the output.
                    t=perf_counter()
                    actual=publish(st.root,root/"public",root/"archive",max_files=1000000)
                    if actual!=current or pointer(root/"public")!=current:raise ValueError("wrong published release")
                    report["publish_verify_seconds"]=round(perf_counter()-t,3)
                    report["verified_release"]=True
                    report["public_capacity"]=pages_capacity(root/"public")
                    checkpoint(report,output,"published-locally")
                    overlay=root/"frontend"
                    shutil.copytree(frontend,overlay)
                    removed=[]
                    for name in ("llms.txt","llms-full.txt"):
                        p=overlay/name
                        if p.is_file():p.unlink();removed.append(name)
                    report["frontend_superseded_files"]=removed
                    report["frontend_capacity"]=pages_capacity(overlay)
                    t=perf_counter()
                    result=prepare_pages(root/"public",root/"archive",root/"upload",online_releases=1,
                                         frontend=overlay,expected=current["release_id"],max_files=1000000,reserve_files=0)
                    report["snapshot_seconds"]=round(perf_counter()-t,3)
                    report["upload_capacity"]=pages_capacity(root/"upload")
                    report["retained_online_releases"]=len(result["online_releases"])
                    report["deployment_scope"]="single current release with Rspress; no prior retained releases; no remote upload"
                    report["production_budget_passed"]=report["upload_capacity"]["fits_reserved_budget"]
                    report["platform_file_limit_passed"]=report["upload_capacity"]["within_platform_limits"]
                    if query:report["query_probe"]=probe_query(root/"upload",query_id) if query_id else {"status":"failed","error":"no structured sample recipe"}
            checkpoint(report,output,"complete")
            return report
        except Exception as err:
            report["failure"]={"type":type(err).__name__,"message":str(err)[:300],"last_successful_phase":report.get("phase","initial")}
            checkpoint(report,output,"failed")
            raise
        finally:
            if spool is not None:spool.close()

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True)
    p.add_argument("--recipes",type=int,default=10000);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--verify-release",action="store_true")
    p.add_argument("--frontend",type=Path,help="existing Rspress build; include verified local publish and exact upload capacity")
    p.add_argument("--query",action="store_true",help="probe a fixed real recipe through the public SDK")
    a=p.parse_args()
    if not 1<=a.recipes<=190080:raise SystemExit("recipe sample limit")
    r=run(a.data,a.recipes,a.verify_release,frontend=a.frontend,output=a.output,query=a.query);emit(r)
