"""Real, fixed upstream repository declarations, not installed-game coverage.

Extract only checked-in source data. All rows are declaration claims; unknown
providers, recipe execution and pack mode are never promoted to effective game
behavior. Use real source values, no padding to an arbitrary record count.
The physical benchmark deliberately retains unresolved declaration objects so
we can measure their storage even where the full M1 compiler rejects the slot.
No upstream scripts execute; only aggregate measurements are exported.
"""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import re
import resource
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
from protocol.strict import canonical,sha256,loads,ProtocolError
from protocol.model import normalize_record,_claim_fingerprint_normalized
from core.build import build_view,finish_release,build
from core.storage import Store,ContentWriter
from core.publish import publish
from core.retention import prepare_pages
from core.capacity import pages_capacity

PACKS={
 "e6e":("EnigmaticaModpacks/Enigmatica6","edf25e0f50ce6b8ff052f7d10ff3c748bb90eafe","1.16.5","E6/E6E repository"),
 "atm9":("AllTheMods/ATM-9","255ca23b91cebbb57130074e0bf7b86c266ac2a6","1.20.1","ATM9 repository"),
 "gtnh":("GTNewHorizons/GT-New-Horizons-Modpack","488755505ed08eb7a48e2c6f90a4b0cb286fa867","1.7.10","GTNH repository"),
}
INSTANCE="real-repository-benchmark"
ID=re.compile(r"^[a-z0-9_.-]+:[a-z0-9_./-]+$")
LANG=re.compile(r"^(.*)/lang/(en_us|zh_cn)\.(json|lang|properties)$",re.I)
MODERN_LANG=re.compile(r"^(item|block)\.([a-z0-9_-]+)\.([a-z0-9_./-]+)$")
TOKEN=re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}\[\]:,;]|[^\s{}\[\]:,;]+',re.S)
def compact(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args]).decode("utf-8").strip()
def digest_text(s):return hashlib.sha256(s.encode("utf-8")).hexdigest()
def scope_for(pack):
    repo,ref,mc,title=PACKS[pack]
    return {"minecraft":mc,"loader":"forge","pack":"benchmark:"+pack,"version":ref,"profile":"repository-snapshot"}
def selector(s):return {k:{"kind":"exact","value":v} for k,v in s.items()}
def tracked(root,ref):
    if git(root,"rev-parse","HEAD")!=ref:raise ValueError("wrong upstream revision")
    raw=subprocess.check_output(["git","-C",str(root),"ls-tree","-rz","--full-tree",ref])
    for row in raw.split(b"\0"):
        if not row:continue
        meta,path=row.split(b"\t",1)
        if meta.split()[0] not in (b"100644",b"100755"):continue
        name=path.decode("utf-8");p=root/name
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError("invalid tracked path")
        yield name

class SNBT:
    """Small bounded FTB SNBT reader: optional commas, nested values, typed
    arrays, quoted escapes, bare tokens. Preserve the original source slice."""
    def __init__(self,text):
        self.text=text;self.tokens=list(TOKEN.finditer(text));self.i=0
        if len(self.tokens)>500000:raise ValueError("token budget")
        end=0
        for t in self.tokens:
            if text[end:t.start()].strip():raise ValueError("unrecognized SNBT")
            end=t.end()
        if text[end:].strip():raise ValueError("unrecognized SNBT tail")
    def peek(self):
        return self.tokens[self.i].group() if self.i<len(self.tokens) else None
    def pop(self):
        s=self.peek()
        if s is None:raise ValueError("truncated SNBT")
        self.i+=1;return s
    def need(self,s):
        if self.pop()!=s:raise ValueError("SNBT delimiter")
    def key(self):
        s=self.pop()
        if s.startswith('"'):
            try:return json.loads(s)
            except ValueError:return s[1:-1]
        if s.startswith("'"):return s[1:-1]
        if s in "{}[]:,;":raise ValueError("SNBT key")
        return s
    def value(self,depth=0):
        if depth>64:raise ValueError("SNBT nesting")
        t=self.peek()
        if t=="{":
            self.pop();d={}
            while self.peek()!="}":
                if self.peek()==",":self.pop();continue
                k=self.key();self.need(":");d[k]=self.value(depth+1)
            self.pop();return d
        if t=="[":
            self.pop();a=[]
            if self.peek() in ("B","I","L") and self.i+1<len(self.tokens) and self.tokens[self.i+1].group()==";":
                self.pop();self.pop()
            while self.peek()!="]":
                if self.peek()==",":self.pop();continue
                a.append(self.value(depth+1))
            self.pop();return a
        s=self.key()
        # Bare namespace identifiers (quoted values need no extension).
        if t and not t.startswith(('"',"'")) and self.peek()==":":
            # In an array or object value, a following colon directly after
            # the bare token belongs to a namespaced value, not a new key.
            prev=self.tokens[self.i-1];nxt=self.tokens[self.i]
            if prev.end()==nxt.start():self.pop();s+=":"+self.key()
        return s
    def quests(self):
        self.need("{")
        result=None
        while self.peek()!="}":
            if self.peek()==",":self.pop();continue
            k=self.key();self.need(":")
            if k!="quests":self.value(1);continue
            self.need("[");result=[]
            while self.peek()!="]":
                if self.peek()==",":self.pop();continue
                a=self.i;obj=self.value(2)
                if not isinstance(obj,dict):raise ValueError("quest must be compound")
                raw=" ".join(t.group() for t in self.tokens[a:self.i])
                result.append((obj,raw))
            self.pop()
        self.pop()
        if self.peek() is not None or result is None:raise ValueError("missing quest array")
        return result

def game_ref(id,registry="minecraft:item",kind="resource"):
    if not isinstance(id,str):raise ValueError("nonliteral reference")
    if ":" not in id:id="minecraft:"+id
    if len(id)>240 or not ID.fullmatch(id):raise ValueError("unsupported native ID")
    # Registry namespace is not proof of a provider. Keep it unresolved.
    return {"kind":kind,"registry":registry,"id":id}
def ingredient(v):
    if isinstance(v,str):
        return game_ref(v[1:],"minecraft:item_tag","collection") if v.startswith("#") else game_ref(v)
    if not isinstance(v,dict) or len(v)!=1:raise ValueError("complex ingredient")
    if "item" in v:return game_ref(v["item"])
    if "tag" in v:return game_ref(v["tag"],"minecraft:item_tag","collection")
    raise ValueError("unsupported ingredient")
def product(v):
    if isinstance(v,str):return game_ref(v),"1"
    if not isinstance(v,dict) or not set(v)<={"item","id","count"}:raise ValueError("complex result")
    item=v.get("item",v.get("id"));n=v.get("count",1)
    if type(n) is not int or not 1<=n<=2**31-1:raise ValueError("unsupported result count")
    return game_ref(item),str(n)
def recipe_projection(d):
    """Only familiar vanilla item recipe formats. Companion raw declaration
    retains pattern, conditions, experience and fields not modeled by M1."""
    if not isinstance(d,dict):raise ValueError("recipe object")
    t=d.get("type")
    if t=="minecraft:crafting_shaped":
        if not isinstance(d.get("pattern"),list) or not isinstance(d.get("key"),dict):raise ValueError("shape")
        raw=[d["key"][ch] for row in d["pattern"] for ch in row if ch!=" "];ordered=True
    elif t=="minecraft:crafting_shapeless":raw=d["ingredients"];ordered=False
    elif t in ("minecraft:smelting","minecraft:blasting","minecraft:smoking","minecraft:campfire_cooking"):
        raw=[d["ingredient"]];ordered=False
    else:raise ValueError("unsupported recipe serializer")
    items=[]
    for i,v in enumerate(raw):
        group=v if isinstance(v,list) else [v]
        if not group:raise ValueError("empty ingredient alternatives")
        for a in group:
            x={"ref":ingredient(a),"role":"consumes","amount":"1","unit":"item"}
            if len(group)>1:x["alternative_group"]="position-"+str(i)
            items.append(x)
    out,count=product(d["result"])
    if len(items)>256:raise ValueError("ingredient limit")
    p={"identity":{"kind":"unknown"},"recipe_type":t,"inputs":items,"outputs":[{"ref":out,"role":"produces","amount":count,"unit":"item","probability":"1"}],"ordered":ordered}
    ticks=d.get("cookingtime")
    if type(ticks) is int and 0<=ticks<=2**31-1:p["processing_ticks"]=ticks
    return p
def literal_recipe(call):
    method,args=call["method"],call["args"]
    if method=="custom" and len(args)==1 and isinstance(args[0],dict):return args[0]
    if method=="shaped" and len(args)==3:return {"type":"minecraft:crafting_shaped","result":args[0],"pattern":args[1],"key":args[2]}
    if method=="shapeless" and len(args)==2:return {"type":"minecraft:crafting_shapeless","result":args[0],"ingredients":args[1]}
    if method in ("smelting","blasting","smoking","campfireCooking") and len(args)==2:return {"type":"minecraft:"+("campfire_cooking" if method=="campfireCooking" else method),"result":args[0],"ingredient":args[1]}
    return None

class Extraction:
    def __init__(self,pack,root):
        self.pack=pack;self.root=root
        self.repo,self.ref,self.mc,self.title=PACKS[pack]
        self.target=scope_for(pack);self.input_hash=sha256((self.repo+"@"+self.ref).encode())
        self.counts=Counter();self.types=Counter();self.issues=Counter();self.records=[];self.ids=set()
        self.translations={}
    def read(self,path):
        p=self.root/path
        if p.stat().st_size>8*1024*1024:raise ValueError("source file budget")
        raw=p.read_bytes()
        self.counts["read_bytes"]+=len(raw)
        return raw.decode("utf-8-sig")
    def source_ref(self,path):
        return "https://github.com/"+self.repo+"/blob/"+self.ref+"/"+path
    def add(self,category,kind,payload,path,key,*,location=None,unknown=False):
        kid="mpkb:"+self.pack+"/"+category+"/"+digest_text(path+"\0"+key)
        if kid in self.ids:raise ValueError("duplicate declaration ID")
        self.ids.add(kid)
        r={"id":kid,"type":kind,"type_version":"1.0.0","claim_kind":"declaration",
           "polarity":"positive","domain":"benchmark:"+category,"scope":selector(self.target),
           "condition":{"kind":"unconditional"},"payload":payload,"evidence":[]}
        r=normalize_record(r)
        ev={"method":"file_declaration","relation":"supports","claim_ref":_claim_fingerprint_normalized(r),
            "observation_scope":r["scope"],"observation_condition":r["condition"],
            "source":self.source_ref(path),
            "input_hash":self.input_hash,"coverage":"complete",
            "limits":"Source declaration only; installed inventory, script evaluation and runtime behavior not verified."}
        if location is not None:ev["location"]=str(location)
        r["evidence"]=[ev];self.records.append((r,unknown))
        self.counts["rows_"+category]+=1;self.types[kind]+=1
    def doc(self,cat,title,text,path,key,location=None):
        title=str(title or key).strip()[:380] or "Source declaration"
        # Byte-bounded article segments, not repeated or truncated text.
        pieces=[];part=[];size=0
        for ch in text:
            n=len(ch.encode("utf-8"))
            if part and size+n>10000:pieces.append("".join(part));part=[];size=0
            part.append(ch);size+=n
        if part:pieces.append("".join(part))
        if not pieces:pieces=["(empty declaration)"]
        for i,chunk in enumerate(pieces):
            name=title+(" ["+str(i+1)+"/"+str(len(pieces))+"]" if len(pieces)>1 else "")
            self.add(cat,"mpkb:document",{"title":name,"language":"und","sections":[{"title":"Source declaration","text":chunk}]},path,key+"/"+str(i),location=location)
        self.counts["document_segments_extra"]+=len(pieces)-1
    def resolve_text(self,value):
        if not isinstance(value,str):return None
        m=re.fullmatch(r"\{([^{}]+)\}",value)
        return self.translations.get(m.group(1),value) if m else self.translations.get(value,value)
    def extract(self):
        paths=sorted(tracked(self.root,self.ref));self.counts["tracked_files"]=len(paths)
        langs=defaultdict(list)
        for p in paths:
            m=LANG.fullmatch(p)
            if not m:continue
            self.counts["language_files"]+=1
            try:
                text=self.read(p)
                if m.group(3).lower()=="json":d=json.loads(text)
                else:d=dict(line.split("=",1) for line in text.splitlines() if "=" in line and not line.lstrip().startswith(("#","!")))
                if not isinstance(d,dict):raise ValueError("language dictionary")
                for k,v in d.items():
                    if not isinstance(k,str) or not isinstance(v,str) or not v.strip():continue
                    self.counts["language_entries"]+=1
                    if m.group(2).lower()=="en_us":self.translations.setdefault(k,v)
                    if k.startswith(("item.","block.","tile.")):
                        langs[(m.group(1),k)].append((m.group(2).lower(),v,p))
            except (ValueError,UnicodeError,OSError):self.issues["language_parse_failed"]+=1
        for (root,k),names in sorted(langs.items()):
            self.counts["item_block_translation_keys"]+=1
            ordered=sorted(names,key=lambda x:(x[0]!="en_us",x[0],x[2]))
            _,primary,source=ordered[0]
            m=MODERN_LANG.fullmatch(k) if self.pack!="gtnh" else None
            if m and len(primary)<=512 and all(len(v)<=512 for _,v,_ in ordered):
                ref=game_ref(m.group(2)+":"+m.group(3),"minecraft:"+m.group(1))
                aliases=sorted(set(v for _,v,_ in ordered)-{primary})
                self.add("names","mpkb:entity",{"resource":ref,"name":primary,"aliases":aliases},source,k,unknown=True)
                # Preserve all language sources; no claim of registry existence.
                r=self.records[-1][0]
                for lang,v,path in ordered[1:]:
                    r["evidence"].append({**r["evidence"][0],"source":"https://github.com/"+self.repo+"/blob/"+self.ref+"/"+path,"location":lang+":"+k})
            else:
                self.doc("legacy_names",primary,k+"\n"+compact({lang:v for lang,v,p in ordered}),source,k)
        scripts=[]
        for p in paths:
            if re.search(r"/server_scripts/.*\.js$",p):scripts.append(p)
            is_recipe=bool(re.search(r"/data/[^/]+/recipes/.+\.json$",p))
            is_tag=bool(re.search(r"/data/[^/]+/tags/(items|blocks)/.+\.json$",p))
            ftb="/ftbquests/quests/chapters/" in p and p.endswith(".snbt")
            bq="/DefaultQuests/Quests/" in p and p.endswith(".json")
            if not (is_recipe or is_tag or ftb or bq):continue
            category="recipe" if is_recipe else "tag" if is_tag else "ftb_quest" if ftb else "bq_quest"
            self.counts[category+"_files"]+=1
            try:
                text=self.read(p)
                if ftb:
                    quests=SNBT(text).quests()
                    self.counts["ftb_quests"]+=len(quests)
                    for i,(q,raw) in enumerate(quests):
                        qid=str(q.get("id",i))
                        task=next((x for x in q.get("tasks",[]) if isinstance(x,dict)),{})
                        title=self.resolve_text(q.get("title") or task.get("title")) or qid
                        self.doc("quests",title,raw,p,qid+"/"+str(i))
                elif bq:
                    d=json.loads(text)
                    if not isinstance(d,dict):raise ValueError("quest object")
                    props=d.get("properties:10",{}).get("betterquesting:10",{})
                    title=props.get("name:8") or Path(p).stem
                    self.counts["bq_quests"]+=1
                    self.doc("quests",title,compact(d),p,"quest")
                elif is_recipe:
                    d=json.loads(text)
                    self.counts["recipe_json_declarations"]+=1
                    self.doc("recipe_declarations",Path(p).stem,compact(d),p,"raw")
                    try:q=recipe_projection(d)
                    except (ValueError,TypeError,KeyError):self.issues["unsupported_recipe_serializer_or_fields"]+=1
                    else:self.add("recipe_projection","minecraft:recipe",q,p,"projection",unknown=True)
                else:
                    d=json.loads(text)
                    self.doc("tag_declarations",Path(p).stem,compact(d),p,"raw")
                    m=re.search(r"/data/([^/]+)/tags/(items|blocks)/(.+)\.json$",p)
                    registry="minecraft:item" if m.group(2)=="items" else "minecraft:block"
                    col=game_ref(m.group(1)+":"+m.group(3),registry+"_tag","collection")
                    for i,v in enumerate(d.get("values",[])):
                        try:
                            if isinstance(v,dict):v=v["id"]
                            if not isinstance(v,str):raise ValueError("tag reference")
                            ref=game_ref(v[1:],registry+"_tag","collection") if v.startswith("#") else game_ref(v,registry)
                        except (ValueError,KeyError,TypeError):self.issues["unsupported_tag_member"]+=1;continue
                        self.add("tag_projection","minecraft:membership",{"collection":col,"member":ref,"match":"exact"},p,"member/"+str(i),unknown=True)
            except (ValueError,UnicodeError,KeyError,TypeError,OSError,AttributeError):
                self.issues[category+"_parse_failed"]+=1
                # Never silently lose an entire source file: count it separately.
        self.counts["server_scripts"]=len(scripts)
        if scripts:
            r=subprocess.run(["node","tools/real_pack_literals.mjs",str(self.root)],input=json.dumps(scripts),text=True,capture_output=True,check=True,timeout=180)
            result=json.loads(r.stdout)
            self.counts.update({"js_"+k:v for k,v in result["stats"].items()})
            for call in result["rows"]:
                p=call["path"];key=str(call["offset"]);loc="line "+str(call["line"])
                self.doc("script_declarations",Path(p).stem+" · "+call["method"]+" · "+loc,call["raw"],p,key,loc)
                try:q=recipe_projection(literal_recipe(call))
                except (ValueError,KeyError,TypeError):self.issues["unsupported_literal_recipe_projection"]+=1
                else:self.add("recipe_projection","minecraft:recipe",q,p,key+"/projection",location=loc,unknown=True)
        return self
    def pairs(self):
        for r,unknown in self.records:
            s={k:r[k] for k in ("id","slot","claim_kind","polarity","domain","scope","condition","evidence")}
            s.update(cell=None,state="selected",applicability="unknown" if unknown else "confirmed",impact="potential" if unknown else "none_known",target=self.target)
            yield s,{k:r[k] for k in ("type","type_version","payload")}
    def pack_info(self):
        return {"id":self.target["pack"],"name":self.title,"aliases":[self.pack],"projects":[{"platform":"official","id":"https://github.com/"+self.repo}],"version":self.ref}
    def view(self):
        return {"kind":"pack","plan_id":self.pack,"title":self.title,"target":self.target,
          "mods":[],"inventory_complete":False,"pack":self.pack_info(),"coverage":[],
          "diagnostics":[],"unknown_domains":["benchmark:runtime"],"input_hash":self.input_hash,"rows":self.pairs()}

def assets_stats(assets):
    counts=Counter();sizes=Counter()
    for v in assets.values():counts[v["node"]]+=1;sizes[v["node"]]+=v["bytes"]
    return {"files":len(assets),"bytes":sum(sizes.values()),"files_by_role":dict(counts),"bytes_by_role":dict(sizes)}
def emit(row):print(json.dumps(row,ensure_ascii=True,sort_keys=True),flush=True)

def make_source(root,extractions):
    knowledge=root/"knowledge";knowledge.mkdir(parents=True)
    catalog={"format":"mpks-catalog/1","instance_id":INSTANCE,"families":[],"distributions":[],"artifacts":[],"packs":[]}
    plans=[];entries=[];batch=[]
    def flush():
        if not batch:return
        p="batch-"+str(len(entries)).zfill(5)+".json"
        raw=canonical({"knowledge":batch,"overrides":[],"coverage":[]})
        (knowledge/p).write_bytes(raw);entries.append({"path":"knowledge/"+p,"sha256":sha256(raw)})
        batch.clear()
    for e in extractions:
        info=e.pack_info()
        catalog["packs"].append({"id":info["id"],"name":info["name"],"aliases":info["aliases"],"projects":info["projects"],"current_version":e.ref,"environment":{**e.target,"mods":[],"inventory_complete":False}})
        plans.append({"id":e.pack,"kind":"pack","pack":info["id"],"minecraft":e.mc,"mappings":[],"impacted_domains":[],"input_hash":e.input_hash})
        for r,_ in e.records:
            batch.append(r)
            if len(batch)>=200:flush()
    flush()
    for p,v in [("catalog.json",catalog),("views.json",plans),("manifest.json",{"format":"mpkb-source-manifest/1","catalog":"knowledge/catalog.json","views":"knowledge/views.json","batches":entries})]:
        (knowledge/p).write_bytes(canonical(v))
    git(root,"init","-q");git(root,"config","user.name","MPKB benchmark");git(root,"config","user.email","benchmark@example.invalid")
    git(root,"add","knowledge");git(root,"commit","-qm","Fixed upstream declaration projection (temporary)")
    return git(root,"rev-parse","HEAD")

def run(inputs,frontend=None,full_source=False):
    report={"mode":"real-repository-declarations","synthetic":False,
      "scope":"Fixed public repository files only; E6/E6E shared tree, not resolved Expert profile; no installed mod JARs, vanilla registry or live recipe dump. Declaration projections, no claim of effective recipe coverage.",
      "packs":[]}
    with TemporaryDirectory(prefix="mpkb-real-packs-") as tmp:
        tmp=Path(tmp);store=Store(tmp/"stage");writer=ContentWriter(store);views=[];extractions=[]
        for pack,root in inputs:
            t=perf_counter();e=Extraction(pack,Path(root)).extract();extract_seconds=perf_counter()-t
            if not e.records:raise ValueError("empty real declaration extraction")
            before=set(store.assets);timings={};t=perf_counter()
            v=build_view(store,writer,e.view(),INSTANCE,timings=timings)
            elapsed=perf_counter()-t
            if v["row_count"]!=len(e.records):raise ValueError("unexpected physical row loss")
            views.append(v);extractions.append(e)
            stats=assets_stats({p:loc for p,loc in store.assets.items() if p not in before})
            row={"pack":pack,"repository":e.repo,"commit":e.ref,"minecraft":e.mc,"counts":dict(e.counts),"row_types":dict(e.types),"unparsed":dict(e.issues),
                 "declaration_rows":len(e.records),"physical_rows":v["row_count"],"extraction_seconds":round(extract_seconds,3),"build_seconds":round(elapsed,3),
                 "stage_seconds":{k:round(x,3) for k,x in timings.items()},"incremental_assets":stats,"index_counts":v["index_counts"],
                 "peak_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
            report["packs"].append(row);emit({"pack_result":row})
        report["physical_assets"]=assets_stats(store.assets)
        report["physical_build_seconds"]=round(sum(x["build_seconds"] for x in report["packs"]),3)
        report["extraction_seconds"]=round(sum(x["extraction_seconds"] for x in report["packs"]),3)
        # Real inputs are retained only in a temporary local Git repository.
        source=tmp/"knowledge-repo";source.mkdir()
        t=perf_counter();commit=make_source(source,extractions)
        report["source_staging_seconds"]=round(perf_counter()-t,3)
        code=git(Path.cwd(),"rev-parse","HEAD")
        finish_release(store,views,INSTANCE,{"knowledge_commit":commit,"code_commit":code,"benchmark":"real-declarations-not-effective-game"})
        t=perf_counter();publish(tmp/"stage",tmp/"public",tmp/"archive",max_files=1000000)
        report["publish_verify_seconds"]=round(perf_counter()-t,3)
        report["public_capacity"]=pages_capacity(tmp/"public")
        t=perf_counter()
        overlay=None
        if frontend is not None:
            overlay=tmp/"frontend"
            shutil.copytree(frontend,overlay)
            # The knowledge publisher supersedes the Rspress text entry.
            removed=[]
            for name in ("llms.txt","llms-full.txt"):
                p=overlay/name
                if p.is_file():p.unlink();removed.append(name)
            report["frontend_superseded_files"]=removed
        snapshot=prepare_pages(tmp/"public",tmp/"archive",tmp/"upload",online_releases=1,frontend=overlay,max_files=1000000,reserve_files=0)
        report["snapshot_seconds"]=round(perf_counter()-t,3)
        report["upload_capacity"]=pages_capacity(tmp/"upload")
        if full_source:
            timings={};t=perf_counter()
            try:
                current=build(source,commit,tmp/"compiled",timings=timings)
                release=loads((tmp/"compiled"/current["release"]["path"]).read_bytes())
                report["full_source"]={"status":"success","build_seconds":round(perf_counter()-t,3),"stage_seconds":{k:round(x,3) for k,x in timings.items()},
                   "compiled_rows_by_pack":{v["plan_id"]:v["row_count"] for v in release["views"]},
                   "input_rows_by_pack":{e.pack:len(e.records) for e in extractions},
                   "stage_capacity":pages_capacity(tmp/"compiled"),
                   "note":"Unresolved base rows are retained as diagnostic candidates, not effective coverage."}
                if report["full_source"]["compiled_rows_by_pack"]!=report["full_source"]["input_rows_by_pack"]:
                    raise ValueError("unexpected declaration row loss in fixed-view compilation")
            except (ProtocolError,ValueError,OSError) as err:
                report["full_source"]={"status":"failed","error_type":type(err).__name__,"error":str(err)[:240],
                    "elapsed_seconds":round(perf_counter()-t,3),"stage_seconds":{k:round(x,3) for k,x in timings.items()}}
        report["peak_rss_kib_linux"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in PACKS:p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--frontend",type=Path);p.add_argument("--full-source",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();result=run([(k,getattr(a,k)) for k in PACKS],a.frontend,a.full_source)
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    emit({"real_pack_result":result})
    if result.get("full_source",{}).get("status")=="failed":raise SystemExit("Full source benchmark failed; physical result retained")
