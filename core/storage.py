"""Deterministic byte-bounded content, effective rows and shared summary encoding."""
from pathlib import Path
from collections import OrderedDict
import hashlib
import json
from protocol.strict import canonical,digest,sha256,fail,loads,check_tree
from .documents import compact_hash
from protocol.model import key

BLOCK_TARGET=768*1024
BLOCK_HARD=1024*1024
INDEX_TARGET=384*1024
INDEX_HARD=512*1024
SUMMARY_TARGET=256*1024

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
        # Exact validated content-byte cache, bounded independently of row count.
        self._hashes=OrderedDict()
        self._hash_bytes=0
        self.hash_hits=0
        self.hash_misses=0
    def content_hash(self,content,raw):
        cached=self._hashes.get(raw)
        if cached is not None:
            # Never bypass semantic type validation on a cache hit (e.g. tuple
            # vs list can have identical Python JSON output).
            check_tree(content)
            self._hashes.move_to_end(raw)
            self.hash_hits+=1
            return cached
        h=digest("content",content)
        self.hash_misses+=1
        if len(raw)<=4096:
            self._hashes[raw]=h;self._hash_bytes+=len(raw)
            while self._hash_bytes>16*1024*1024 or len(self._hashes)>32768:
                k,_=self._hashes.popitem(last=False);self._hash_bytes-=len(k)
        return h
    def add(self,contents):
        unique={}
        for h,c in contents:
            if h not in self.locators:unique[h]={"content_hash":h,"content":c}
        return self.add_sorted((h,unique[h]["content"]) for h in sorted(unique))
    def add_sorted(self,contents):
        from .data_codec import encode_values
        make=lambda rows:{"format":"mpkb-content/2","rows":rows}
        stream=({"content_hash":h,"content":c} for h,c in contents if h not in self.locators)
        def emit(part):
            dictionaries,encoded=encode_values([x["content"] for x in part])
            value={"format":"mpkb-content/2",**dictionaries,
                   "rows":[[compact_hash(x["content_hash"][7:]),v] for x,v in zip(part,encoded)]}
            if len(wire(value))>BLOCK_TARGET and len(part)>1:
                mid=len(part)//2;emit(part[:mid]);emit(part[mid:]);return
            loc=self.store.block("data/content",value,"data",BLOCK_HARD)
            for i,x in enumerate(part):
                self.locators[x["content_hash"]]={"block":loc,"row":i,"content_hash":x["content_hash"]}
        # Bound raw inputs independently of compression ratio.
        for part in grouped(stream,make,target=BLOCK_TARGET*2):emit(part)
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
        self.rows.append([compact_hash(i["row_hash"][7:]),compact_hash(ch[7:]),block,c["row"],fields])
    def envelope(self):
        from .data_codec import encode_values
        dictionaries,values=encode_values(self.values)
        return {"format":"mpkb-rows/3","fields":self.fields,"values":values,"blocks":self.blocks,"rows":self.rows,**dictionaries}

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
    for i in items:
        # A conservative estimate; actual packed size is checked above.
        n=200+(i["semantic_bytes"] if "semantic_bytes" in i else len(wire(i["semantic"])))
        if part and size+n>BLOCK_TARGET*2:
            emit(part);part=[];size=512
        part.append(i);size+=n
    if part:emit(part)
    return targets

SUMMARY_FIELDS=("title","text","type","state","applicability","claim_kind","polarity","cell","impact","domain")

class CompactPage:
    """One summary projection, full hashes encoded losslessly and doc page numbers."""
    def __init__(self):
        self.values=[];self.blocks=[];self.rows=[]
        self._values={};self._blocks={}
    @staticmethod
    def intern(value,table,lookup):
        k=value if isinstance(value,str) else wire(value)
        if k not in lookup:
            lookup[k]=len(table);table.append(value)
        return lookup[k]
    def hit(self,h):
        rh=h["row_hash"];t=h["target"];doc=h["document"]
        rh64=compact_hash(rh[7:])
        if doc["anchor"]!="r-"+rh64:fail("unexpected anchor")
        number=doc["page"]
        if type(number) is not int or number<0 or number>999999999:
            fail("invalid primary document page number")
        self.rows.append([rh64,compact_hash(t["content_hash"][7:]),
            self.intern(t["block"],self.blocks,self._blocks),t["row"],number,
            *[self.intern(h["summary"][k],self.values,self._values) for k in SUMMARY_FIELDS]])
    def envelope(self,fmt,**fields):
        return {"format":fmt,"values":self.values,"blocks":self.blocks,
            "rows":self.rows,**fields}
