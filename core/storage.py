"""Deterministic byte-bounded blocks and paged static inverted indexes."""
from pathlib import Path
from collections import defaultdict
import hashlib
import json
from protocol.strict import canonical,digest,sha256,fail,loads
from protocol.model import key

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

def wire(value):
    # Physical envelopes contain only trusted compiler-generated JSON.
    # Actual bytes are hash-verified; semantic identities still use strict JCS.
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")

class Store:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True)
        self.assets={}
    def put(self,path,raw,node="web",*,known_hash=None):
        from .source import safe_path
        safe_path(path)
        p=self.root/path
        h=known_hash or sha256(raw)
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
        raw=wire(v)
        if len(raw)>hard:fail("oversized block")
        h=sha256(raw)
        return self.put(prefix+"/"+h[7:9]+"/"+h[7:]+".json",raw,node,known_hash=h)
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
    # Measure trusted physical envelopes once per entry, not strict-JCS
    # traversal of the same growing page on every split.
    overhead=len(wire(make([])))
    part=[];size=overhead
    for item in items:
        n=len(wire(item))+1
        if n+overhead>hard:fail("single record exceeds hard block budget")
        if part and size+n>target:
            yield part
            part=[];size=overhead
        part.append(item);size+=n
    if part:yield part

class ContentWriter:
    def __init__(self,store):
        self.store=store
        self.locators={}
    def add(self,contents):
        unique={}
        for h,c in contents:
            if h not in self.locators:unique[h]={"content_hash":h,"content":c}
        make=lambda rows:{"format":"mpkb-content/1","rows":rows}
        for part in grouped((unique[h] for h in sorted(unique)),make):
            loc=self.store.block("data/content",make(part),"data",BLOCK_HARD)
            for i,x in enumerate(part):
                self.locators[x["content_hash"]]={"block":loc,"row":i,"content_hash":x["content_hash"]}
        return self.locators

class RowPage:
    """Lossless dictionaries for semantic fields and direct content locators."""
    def __init__(self):
        self.fields=[];self.values=[];self.blocks=[];self.rows=[]
        self.field_map={};self.value_map={};self.block_map={}
    def add(self,i,contents):
        sem=i["semantic"];ch=i["content_hash"];c=contents[ch]
        fields=[]
        for k,v in sorted(sem.items()):
            field=CompactPage.intern(k,self.fields,self.field_map)
            value=CompactPage.intern(v,self.values,self.value_map)
            fields.extend((field,value))
        block=CompactPage.intern(c["block"],self.blocks,self.block_map)
        self.rows.append([i["row_hash"][7:],ch[7:],block,c["row"],fields])
    def envelope(self):
        return {"format":"mpkb-rows/2","fields":self.fields,"values":self.values,"blocks":self.blocks,"rows":self.rows}

def write_rows(store,items,contents):
    targets={}
    def emit(part):
        p=RowPage()
        for i in part:p.add(i,contents)
        value=p.envelope()
        if len(wire(value))>BLOCK_TARGET and len(part)>1:
            m=len(part)//2;emit(part[:m]);emit(part[m:]);return
        loc=store.block("data/rows",value,"data",BLOCK_HARD)
        for j,i in enumerate(part):
            rh=i["row_hash"]
            targets[rh]={"block":loc,"row":j,"row_hash":rh,"content_hash":i["content_hash"]}
    part=[];size=512
    for i in sorted(items,key=lambda x:x["row_hash"]):
        # A conservative estimate; actual packed size is checked above.
        n=200+len(wire(i["semantic"]))
        if part and size+n>BLOCK_TARGET*2:
            emit(part);part=[];size=512
        part.append(i);size+=n
    if part:emit(part)
    return targets

SUMMARY_FIELDS=("title","text","type","state","applicability","claim_kind","polarity","cell","impact","domain")

class CompactPage:
    """Local dictionaries, dense hit IDs, no cross-page summary fetches."""
    def __init__(self):
        self.values=[];self.blocks=[];self.docs=[];self.rows=[];self.matches=[]
        self._values={};self._blocks={};self._docs={};self._rows={};self._matches={}
    @staticmethod
    def intern(value,table,lookup):
        k=value if isinstance(value,str) else wire(value)
        if k not in lookup:
            lookup[k]=len(table);table.append(value)
        return lookup[k]
    def hit(self,h):
        rh=h["row_hash"]
        if rh not in self._rows:
            t=h["target"];doc=h["document"]
            if doc["anchor"]!="r-"+rh[7:]:fail("unexpected anchor")
            self._rows[rh]=len(self.rows)
            self.rows.append([rh[7:],t["content_hash"][7:],
                self.intern(t["block"],self.blocks,self._blocks),t["row"],
                self.intern(doc["path"],self.docs,self._docs),
                *[self.intern(h["summary"][k],self.values,self._values) for k in SUMMARY_FIELDS]])
        match=self.intern(h["matches"],self.matches,self._matches)
        return [self._rows[rh],match]
    def envelope(self,fmt,**fields):
        return {"format":fmt,"values":self.values,"blocks":self.blocks,"docs":self.docs,
            "rows":self.rows,"matches":self.matches,**fields}

def _posting_page(hits):
    p=CompactPage()
    return p.envelope("mpkb-posting/2",hits=[p.hit(h) for h in hits])

def _index_page(kind,entries,summary_refs):
    p=CompactPage();out=[];summaries=[];summary_map={}
    for _,entry,_ in entries:
        if "posting" in entry:out.append(entry)
        elif len(entry["hits"])<=4 and all(h["row_hash"] in summary_refs for h in entry["hits"]):
            refs=[]
            for h in entry["hits"]:
                loc,row=summary_refs[h["row_hash"]]
                block=p.intern(loc,summaries,summary_map)
                match=p.intern(h["matches"],p.matches,p._matches)
                refs.append([block,row,match])
            out.append({"key":entry["key"],"count":entry["count"],"refs":refs})
        else:out.append({"key":entry["key"],"count":entry["count"],"hits":[p.hit(h) for h in entry["hits"]]})
    return p.envelope("mpkb-index-leaf/3",kind=kind,entries=out,summaries=summaries)

def write_summaries(store,items,targets,documents):
    """One summary table per view; small postings share it across index kinds.

    Keep blocks below 96 KiB for the four-reference cold-query bound.
    Large postings retain covering inline summaries to avoid random fanout.
    """
    refs={}
    def emit(part):
        p=CompactPage()
        for h in part:p.hit(h)
        value=p.envelope("mpkb-summary/1")
        if len(wire(value))>INDEX_TARGET:
            if len(part)==1:return  # leave exceptionally large entries inline
            mid=len(part)//2;emit(part[:mid]);emit(part[mid:]);return
        loc=store.block("index/summary",value,"index",INDEX_HARD)
        for j,h in enumerate(part):refs[h["row_hash"]]=(loc,j)
    part=[];size=512;sizes={}
    for i in items:
        rh=i["row_hash"]
        h={"row_hash":rh,"summary":i["summary"],"target":targets[rh],"document":documents[rh],"matches":[]}
        n=_size_hint(h,sizes)
        if part and size+n>INDEX_TARGET:
            emit(part);part=[];size=512
        part.append(h);size+=n
    if part:emit(part)
    return refs

def _size_hint(h,cache):
    # Shared across all key occurrences. Conservative approximate independent
    # cost; actual encoded page is measured before writing. No repeated JCS.
    rh=h["row_hash"]
    if rh not in cache:
        t=h["target"];s=h["summary"]
        cache[rh]=160+len(wire([s[k] for k in SUMMARY_FIELDS]))+len(wire(t["block"]))//8+len(h["document"]["path"])//8
    return cache[rh]+len(wire(h["matches"]))+12

def write_posting(store,hits,sizes):
    pages=[]
    def emit(chunk):
        value=_posting_page(chunk)
        if len(wire(value))>INDEX_TARGET and len(chunk)>1:
            mid=len(chunk)//2;emit(chunk[:mid]);emit(chunk[mid:]);return
        pages.append({"count":len(chunk),"locator":store.block("index/posting",value,"index",INDEX_HARD)})
    part=[];size=512
    for h in hits:
        n=_size_hint(h,sizes)
        if part and size+n>INDEX_TARGET:
            emit(part);part=[];size=512
        part.append(h);size+=n
    if part:emit(part)
    if len(pages)==1:return pages[0]
    while len(pages)>128:
        new=[]
        for i in range(0,len(pages),128):
            chunk=pages[i:i+128]
            new.append({"count":sum(x["count"] for x in chunk),"locator":store.block("index/posting",{"format":"mpkb-posting-directory/1","children":chunk},"index",INDEX_HARD)})
        pages=new
    return {"count":len(hits),"locator":store.block("index/posting",{"format":"mpkb-posting-directory/1","children":pages},"index",INDEX_HARD)}

def write_index(store,kind,items,sizes=None,summary_refs=None):
    # Sorted full-key hash ranges pack unrelated small postings together.
    # Lookup compares full canonical key; equal hashes are kept together.
    sizes={} if sizes is None else sizes
    summary_refs={} if summary_refs is None else summary_refs
    entries=[]
    for kb,(k,hits) in items.items():
        ordered=sorted(hits,key=lambda hit:hit["row_hash"])
        entry={"key":k,"count":len(ordered)}
        n=sum(_size_hint(h,sizes) for h in ordered)+len(kb)+40
        # Only truly large lists get independent posting pages.
        if n>INDEX_TARGET*3//4:
            entry["posting"]=write_posting(store,ordered,sizes)
            n=len(wire(entry))+32
        else:
            entry["hits"]=ordered
            if len(ordered)<=4 and all(h["row_hash"] in summary_refs for h in ordered):
                # Include full locator estimate; actual shared directory/leaf
                # is measured at emit time.
                n=len(kb)+64+sum(220+len(wire(h["matches"])) for h in ordered)
        entries.append((hashlib.sha256(kb).hexdigest(),entry,n))
    entries.sort(key=lambda x:(x[0],wire(x[1]["key"])))
    children=[]
    def emit(chunk):
        value=_index_page(kind,chunk,summary_refs)
        if len(wire(value))>INDEX_TARGET and len(chunk)>1:
            mid=len(chunk)//2
            while mid<len(chunk) and chunk[mid-1][0]==chunk[mid][0]:mid+=1
            if mid<len(chunk):
                emit(chunk[:mid]);emit(chunk[mid:]);return
        loc=store.block("index/"+kind,value,"index",INDEX_HARD)
        children.append({"upper":chunk[-1][0] if chunk else "f"*64,"locator":loc})
    part=[];size=512
    for entry in entries:
        if part and size+entry[2]>INDEX_TARGET and part[-1][0]!=entry[0]:
            emit(part);part=[];size=512
        part.append(entry);size+=entry[2]
    if part or not children:emit(part)
    if len(children)==1:return children[0]["locator"]
    while len(children)>128:
        new=[]
        for i in range(0,len(children),128):
            chunk=children[i:i+128]
            loc=store.block("index/"+kind,{"format":"mpkb-index-range/2","kind":kind,"children":chunk},"index",INDEX_HARD)
            new.append({"upper":chunk[-1]["upper"],"locator":loc})
        children=new
    return store.block("index/"+kind,{"format":"mpkb-index-range/2","kind":kind,"children":children},"index",INDEX_HARD)
