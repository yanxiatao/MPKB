"""Deterministic byte-bounded blocks and paged static inverted indexes."""
from pathlib import Path
from collections import defaultdict
import hashlib
from protocol.strict import canonical,digest,sha256,fail,loads
from protocol.model import key
import unicodedata

BLOCK_TARGET=384*1024
BLOCK_HARD=1024*1024
INDEX_TARGET=96*1024
INDEX_HARD=512*1024

def norm_name(s):
    # M2 exact aliases only; deterministic ASCII case fold; no Unicode
    # version-dependent NFKC/casefold divergence between Python and JS.
    return s.strip(" \t\r\n").translate(str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz"))

def label_ref(ref):
    if ref["kind"]=="stack":return label_ref(ref["variant"])
    if ref["kind"]=="variant":return label_ref(ref["resource"])
    return ref["id"]

def hash_key(k):return hashlib.sha256(canonical(k)).hexdigest()

class Store:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True)
        self.assets={}
    def put(self,path,raw,node="web"):
        from .source import safe_path
        safe_path(path)
        p=self.root/path
        h=sha256(raw)
        if p.exists():
            if p.read_bytes()!=raw:fail("immutable path collision: "+path)
        else:
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        loc={"node":node,"path":path,"hash":h,"bytes":len(raw)}
        self.assets[path]=loc
        return loc
    def json(self,path,v,node="web"):
        return self.put(path,canonical(v),node)
    def block(self,prefix,v,node,hard):
        raw=canonical(v)
        if len(raw)>hard:fail("oversized block")
        h=sha256(raw)[7:]
        return self.put(prefix+"/"+h[:2]+"/"+h+".json",raw,node)
    def asset_manifest(self):
        # Release binds a bounded tree of asset lists (not itself/current).
        items=[v for _,v in sorted(self.assets.items())]
        pages=[]
        for i in range(0,len(items),512):
            pages.append(self.block("manifests/assets",{"format":"mpkb-assets/1","assets":items[i:i+512]},"web",INDEX_HARD))
        return directory(self,pages,"manifests/assets","web","mpkb-asset-directory/1")

def directory(store,locators,prefix,node,fmt):
    children=[{"count":1,"locator":x} for x in locators]
    while len(children)>128:
        next_level=[]
        for i in range(0,len(children),128):
            chunk=children[i:i+128]
            loc=store.block(prefix,{"format":fmt,"children":chunk},""+node,INDEX_HARD)
            next_level.append({"count":sum(x["count"] for x in chunk),"locator":loc})
        children=next_level
    return store.block(prefix,{"format":fmt,"children":children},node,INDEX_HARD)

def grouped(items,make,target=BLOCK_TARGET,hard=BLOCK_HARD):
    # make is an envelope with a single sequence. Account encoded entries
    # independently, then verify actual JCS size of the completed envelope.
    part=[];size=len(canonical(make([])))
    for item in items:
        n=len(canonical(item))+1
        if n+len(canonical(make([])))>hard:fail("single record exceeds hard block budget")
        if part and size+n>target:
            yield part
            part=[];size=len(canonical(make([])))
        part.append(item);size+=n
    if part:yield part

class ContentWriter:
    def __init__(self,store):
        self.store=store
        self.locators={}
    def add(self,contents):
        unique={}
        for c in contents:
            h=digest("content",c)
            if h not in self.locators:unique[h]={"content_hash":h,"content":c}
        make=lambda rows:{"format":"mpkb-content/1","rows":rows}
        for part in grouped((unique[h] for h in sorted(unique)),make):
            loc=self.store.block("data/content",make(part),"data",BLOCK_HARD)
            for i,x in enumerate(part):
                self.locators[x["content_hash"]]={"block":loc,"row":i,"content_hash":x["content_hash"]}
        return self.locators

def write_rows(store,rows,contents):
    make=lambda rows:{"format":"mpkb-rows/1","rows":rows}
    entries=[]
    for sem,content in rows:
        h=digest("content",content)
        identity={"semantic":sem,"content_hash":h}
        rh=digest("effective-row",identity)
        entries.append({"row_hash":rh,**identity,"content":contents[h]})
    entries.sort(key=lambda r:r["row_hash"])
    seen=set();unique=[]
    for r in entries:
        if r["row_hash"] not in seen:
            seen.add(r["row_hash"]);unique.append(r)
    targets={}
    for part in grouped(unique,make):
        loc=store.block("data/rows",make(part),"data",BLOCK_HARD)
        for i,r in enumerate(part):
            targets[r["row_hash"]]={"block":loc,"row":i,"row_hash":r["row_hash"],"content_hash":r["content_hash"]}
    return targets

def write_posting(store,hits):
    make=lambda hits:{"format":"mpkb-posting/1","hits":hits}
    pages=[]
    for part in grouped(hits,make,INDEX_TARGET,INDEX_HARD):
        pages.append({"count":len(part),"locator":store.block("index/posting",make(part),"index",INDEX_HARD)})
    while len(pages)>128:
        new=[]
        for i in range(0,len(pages),128):
            chunk=pages[i:i+128]
            new.append({"count":sum(x["count"] for x in chunk),"locator":store.block("index/posting",{"format":"mpkb-posting-directory/1","children":chunk},"index",INDEX_HARD)})
        pages=new
    return {"count":len(hits),"locator":store.block("index/posting",{"format":"mpkb-posting-directory/1","children":pages},"index",INDEX_HARD)}

def write_index(store,kind,items):
    # items: canonical key bytes -> [original key, sorted summary hits].
    entries=[]
    for kb,(k,hits) in sorted(items.items()):
        ordered=sorted(hits,key=lambda hit:(hit["row_hash"],key(hit)))
        entry={"key":k,"count":len(ordered)}
        if sum(len(canonical(h))+1 for h in ordered)>24*1024:
            entry["posting"]=write_posting(store,ordered)
        else:entry["hits"]=ordered
        entries.append((hash_key(k),entry))
    def branch(items,depth):
        leaf={"format":"mpkb-index-leaf/1","kind":kind,"entries":[e for h,e in items]}
        # At most 128 KiB targets; use full-key equality at every leaf.
        if sum(len(canonical(e))+1 for h,e in items)+128<=INDEX_TARGET:
            return store.block("index/"+kind,leaf,"index",INDEX_HARD)
        if depth>=64:fail("hash collision / oversized index key")
        buckets=defaultdict(list)
        for h,e in items:buckets[h[depth]].append((h,e))
        children={p:branch(v,depth+1) for p,v in sorted(buckets.items())}
        return store.block("index/"+kind,{"format":"mpkb-index-directory/1","kind":kind,"depth":depth,"children":children},"index",INDEX_HARD)
    # Fixed first hex routing makes small incremental groups independent.
    return branch(entries,0)
