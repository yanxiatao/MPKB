"""Read actual installed mod JARs and explicit runtime dump resource trees.

Only ZIP metadata and selected UTF-8 data files are read; no Java or scripts
execute. Missing JARs, dynamic recipes and unsupported serializers stay unknown.
Outputs are declarations and diagnostic projections, never proven behavior.
"""
import argparse
from collections import Counter
from pathlib import Path, PurePosixPath
import hashlib
import json
import re
import tempfile
from time import perf_counter
from zipfile import ZipFile
from protocol.strict import ProtocolError, sha256
from core.build import build_view
from core.storage import Store,ContentWriter
from .benchmark_real_packs import (Extraction,PACKS,LANG,MODERN_LANG,game_ref,recipe_projection,
                                   compact,assets_stats,emit)
LIMIT=8*1024*1024
MAX_ARCHIVE_READ=512*1024*1024

def file_hash(path):
    with path.open("rb") as f:return "sha256:"+hashlib.file_digest(f,"sha256").hexdigest()

def safe_name(path):
    return (not path.startswith("/") and "\\" not in path and
            all(x not in ("",".","..") for x in path.split("/")))

def resource_kind(name):
    if re.fullmatch(r"data/[^/]+/recipes/.+\.json",name):return "recipe"
    if re.fullmatch(r"data/[^/]+/tags/(items|blocks|fluids)/.+\.json",name):return "tag"
    if name.startswith("assets/") and LANG.fullmatch(name):return "language"
    return None

class Installed(Extraction):
    def __init__(self,pack,root,version):
        super().__init__(pack,root)
        self.target["version"]=version
        self.target["profile"]="installed-resource-declarations"
        self.ref=version
        self.title=pack+" installed resource sample"
        self.origins={}
        self.inventory=[]
    def source_ref(self,path):
        return self.origins[path]
    def entry(self,kind,path,text,source):
        self.origins[path]=source
        self.counts["read_bytes"]+=len(text.encode("utf-8"))
        self.counts[kind+"_files"]+=1
        if kind=="recipe":
            d=json.loads(text)
            self.doc("jar_recipe",Path(path).stem,compact(d),path,"raw")
            self.counts["recipe_json_declarations"]+=1
            try:q=recipe_projection(d)
            except (ValueError,TypeError,KeyError):self.issues["unsupported_recipe_serializer_or_fields"]+=1
            else:self.add("recipe_projection","minecraft:recipe",q,path,"projection",unknown=True)
        elif kind=="tag":
            d=json.loads(text)
            self.doc("jar_tag",Path(path).stem,compact(d),path,"raw")
            m=re.search(r"data/([^/]+)/tags/(items|blocks|fluids)/(.+)\.json$",path)
            registry="minecraft:"+{"items":"item","blocks":"block","fluids":"fluid"}[m.group(2)]
            col=game_ref(m.group(1)+":"+m.group(3),registry+"_tag","collection")
            if not isinstance(d.get("values"),list):raise ValueError("tag values")
            for i,v in enumerate(d["values"]):
                try:
                    raw=v if isinstance(v,str) else v["id"]
                    ref=game_ref(raw[1:],registry+"_tag","collection") if raw.startswith("#") else game_ref(raw,registry)
                except (ValueError,TypeError,KeyError,AttributeError):self.issues["unsupported_tag_member"]+=1;continue
                self.add("tag_projection","minecraft:membership",{"collection":col,"member":ref,"match":"exact"},path,"member/"+str(i),unknown=True)
        else:
            m=LANG.fullmatch(path);lang=m.group(2).lower()
            d=json.loads(text) if m.group(3).lower()=="json" else dict(line.split("=",1) for line in text.splitlines() if "=" in line and not line.lstrip().startswith(("#","!")))
            if not isinstance(d,dict):raise ValueError("language object")
            for k,v in d.items():
                if not isinstance(v,str) or not v.strip():continue
                self.counts["language_entries"]+=1
                match=MODERN_LANG.fullmatch(k) if isinstance(k,str) and self.pack!="gtnh" else None
                if match and len(v)<=512:
                    ref=game_ref(match.group(2)+":"+match.group(3),"minecraft:"+match.group(1))
                    self.add("names","mpkb:entity",{"resource":ref,"name":v,"source_details":lang+":"+k},path,k,unknown=True)
                elif isinstance(k,str) and k.startswith(("item.","tile.","block.")):
                    self.doc("legacy_names",v,k+"\n"+v,path,k)
    def scan(self,dump=None):
        root=Path(self.root)
        if root.is_symlink() or not root.is_dir():raise ValueError("mods directory required")
        jars=sorted(root.glob("*.jar"))
        if any(p.is_symlink() or not p.is_file() for p in jars):raise ValueError("unexpected jar path")
        self.inventory=[{"name":p.name,"sha256":file_hash(p)} for p in jars]
        dump_files=[]
        if dump is not None:
            dump=Path(dump)
            if not dump.is_dir() or dump.is_symlink():raise ValueError("dump directory required")
            for p in sorted(dump.rglob("*")):
                if p.is_symlink():raise ValueError("symlink in dump")
                if p.is_file() and resource_kind(p.relative_to(dump).as_posix()):
                    dump_files.append((p,file_hash(p)))
        self.input_hash=sha256(compact({"scope":self.target,"jars":self.inventory,
            "dump":[(p.relative_to(dump).as_posix(),h) for p,h in dump_files]}).encode())
        self.counts["jars"]=len(jars)
        for p,info in zip(jars,self.inventory):
            consumed=0;seen=set()
            with ZipFile(p) as z:
                for zi in sorted(z.infolist(),key=lambda x:x.filename):
                    name=zi.filename;kind=resource_kind(name)
                    if kind is None:continue
                    if not safe_name(name) or name in seen or zi.file_size>LIMIT or consumed+zi.file_size>MAX_ARCHIVE_READ:
                        self.issues["jar_entry_rejected"]+=1;continue
                    seen.add(name)
                    try:
                        with z.open(zi) as stream:raw=stream.read(LIMIT+1)
                        if len(raw)!=zi.file_size or len(raw)>LIMIT:raise ValueError("entry size")
                        consumed+=len(raw)
                        self.entry(kind,info["sha256"][7:]+"/"+name,raw.decode("utf-8-sig"),"jar:"+info["sha256"]+"!/"+name)
                    except (ValueError,UnicodeError,KeyError,TypeError,AttributeError,RuntimeError) as err:self.issues[kind+"_parse_failed"]+=1
        for p,h in dump_files:
            name=p.relative_to(dump).as_posix()
            if p.stat().st_size>LIMIT:self.issues["dump_entry_rejected"]+=1;continue
            try:
                raw=p.read_bytes()
                if sha256(raw)!=h:raise ValueError("dump changed")
                self.entry(resource_kind(name),"dump/"+name,raw.decode("utf-8-sig"),"dump:"+h+"!/"+name)
            except (ValueError,UnicodeError,KeyError,TypeError,AttributeError):self.issues["dump_parse_failed"]+=1
        self.counts["dump_files"]=len(dump_files)
        return self

def run(pack,mods,version,dump=None):
    t=perf_counter();e=Installed(pack,mods,version).scan(dump);extract=perf_counter()-t
    if not e.records:return {"pack":pack,"status":"no_data","inventory":e.inventory,"counts":dict(e.counts),"issues":dict(e.issues)}
    with tempfile.TemporaryDirectory(prefix="mpkb-jar-") as d:
        st=Store(d);timings={};t=perf_counter()
        v=build_view(st,ContentWriter(st),e.view(),"installed-benchmark",timings=timings)
        return {"pack":pack,"status":"success","scope":"actual files; static declarations only; not complete installed behavior",
                "version":version,"inventory":e.inventory,"counts":dict(e.counts),"issues":dict(e.issues),
                "rows":v["row_count"],"assets":assets_stats(st.assets),
                "extraction_seconds":round(extract,3),"build_seconds":round(perf_counter()-t,3),
                "stage_seconds":{k:round(x,3) for k,x in timings.items()}}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--pack",choices=PACKS,required=True);p.add_argument("--mods",type=Path,required=True)
    p.add_argument("--version",required=True);p.add_argument("--dump",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();report=run(a.pack,a.mods,a.version,a.dump)
    a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n");emit(report)
