"""Lossless block-local physical codec for Content and Effective Row.

No global ID assignment, cross-block dictionaries, or executable data.
Full locators stay explicit. Logical SHA256 and source bytes do not change.
Shapes, shared values, strings and optional canonical JSON-text are separate
domains. The decoder expands at most one bounded record at a time.
"""
from collections import Counter
import re
from protocol.strict import canonical,loads,fail
from .documents import compact_hash,expand_hash
from .storage import wire

MAX_TABLE=65536
MAX_RECORD=4*1024*1024
MAX_DEPTH=48
LOCATOR={"node","path","hash","bytes"}
SHARED=frozenset(("ref","resource","collection","member","subject","object","scope",
                  "target","condition","observation_scope","observation_condition","type"))
HASH=re.compile(r"sha256:[0-9a-f]{64}\Z")

class JSONText:
    def __init__(self,value):self.value=value

def has_locator(v):
    if isinstance(v,dict):
        return set(v)==LOCATOR or any(has_locator(x) for x in v.values())
    if isinstance(v,list):return any(has_locator(x) for x in v)
    return False

def text_tree_ok(v,depth=0):
    if depth>24:return False
    if isinstance(v,dict):return all(text_tree_ok(x,depth+1) for x in v.values())
    if isinstance(v,list):return all(text_tree_ok(x,depth+1) for x in v)
    return True

def prepare(v,field=None):
    if isinstance(v,dict):
        if set(v)==LOCATOR:return v
        return {k:prepare(x,k) for k,x in v.items()}
    if isinstance(v,list):return [prepare(x) for x in v]
    if field=="source_details" and isinstance(v,str) and len(v)>=96 and len(v)<=8192 and v.startswith("{"):
        # The tagged text must reconstruct precisely the original UTF-8.
        # Strict JSON rejects floats, duplicate keys, unsafe integers etc.
        # Never expose source-text locators to the strong-closure walker.
        try:
            decoded=loads(v)
            if isinstance(decoded,dict) and text_tree_ok(decoded) and not has_locator(decoded) and canonical(decoded).decode("utf-8")==v:
                return JSONText(decoded)
        except ValueError:pass
    return v

def encode_values(values):
    prepared=[prepare(v) for v in values]
    counts=Counter();shared_counts=Counter();shared_values={};shared_keys={}
    def shared_key(v,field):
        if field in SHARED and isinstance(v,(list,dict)) and not (isinstance(v,dict) and set(v)==LOCATOR):
            # These small source fields contain no JSONText wrapper. Future
            # opaque extension fields must fall back to normal packing.
            try:
                raw=wire(v)
                if 80<=len(raw)<=4096:return raw
            except (TypeError,ValueError):pass
        return None
    def count(v,field=None):
        if isinstance(v,JSONText):count(v.value);return
        if isinstance(v,dict) and set(v)==LOCATOR:return
        k=shared_key(v,field)
        if k is not None:
            shared_keys[id(v)]=k
            shared_counts[k]+=1
            if shared_counts[k]==1:shared_values[k]=v
        if isinstance(v,dict):
            for k,x in v.items():count(x,k)
        elif isinstance(v,list):
            for x in v:count(x)
        elif isinstance(v,str) and 8<=len(v)<=8192:counts[v]+=1
    for v in prepared:count(v)
    shapes=[];shape_ids={};strings=[];string_ids={};shared=[];shared_ids={}
    def intern(value,table,ids):
        i=ids.get(value)
        if i is None:
            if len(table)>=MAX_TABLE:fail("data dictionary count")
            i=len(table);ids[value]=i;table.append(value)
        return i
    # Shared entries contain no shared references, so expansion is acyclic.
    def pack(v,field=None,allow_shared=True):
        if isinstance(v,JSONText):return [-4,pack(v.value,allow_shared=allow_shared)]
        if isinstance(v,dict) and set(v)==LOCATOR:return v
        if allow_shared:
            k=shared_keys.get(id(v)) if field in SHARED else None
            if k is not None and shared_counts[k]>=2:
                i=shared_ids.get(k)
                if i is None:
                    if len(shared)>=MAX_TABLE:fail("data shared dictionary count")
                    i=len(shared);shared_ids[k]=i
                    shared.append(pack(shared_values[k],allow_shared=False))
                return [-5,i]
        if isinstance(v,dict):
            shape=tuple(sorted(v))
            i=intern(shape,shapes,shape_ids)
            return [-6-i,*[pack(v[k],k,allow_shared) for k in shape]]
        if isinstance(v,list):
            out=[pack(x,allow_shared=allow_shared) for x in v]
            if out and type(out[0]) is int and out[0]<0:out.insert(0,-2)
            return out
        if isinstance(v,str):
            # Only repeat strings that amortize a dictionary entry. A unique
            # long SHA string has a separate full, reversible binary spelling.
            n=len(v)
            if 8<=n<=8192 and counts[v]>=2 and (counts[v]-1)*(n+2)>counts[v]*8+2:
                return [-1,intern(v,strings,string_ids)]
            if n==71 and HASH.fullmatch(v):return [-3,compact_hash(v[7:])]
        return v
    encoded=[pack(v) for v in prepared]
    return {"shapes":[list(x) for x in shapes],"strings":strings,"shared":shared},encoded

class DataDecoder:
    def __init__(self,page):
        self.shapes=page.get("shapes");self.strings=page.get("strings");self.shared=page.get("shared")
        if any(not isinstance(t,list) or len(t)>MAX_TABLE for t in (self.shapes,self.strings,self.shared)):
            fail("invalid data dictionaries")
        seen=set()
        for shape in self.shapes:
            if (not isinstance(shape,list) or len(shape)>256 or
                any(not isinstance(k,str) or len(k)>256 for k in shape) or
                tuple(sorted(set(shape)))!=tuple(shape) or tuple(shape) in seen):fail("invalid data shape")
            seen.add(tuple(shape))
        if any(not isinstance(s,str) or len(s)>8192 for s in self.strings) or len(set(self.strings))!=len(self.strings):
            fail("invalid data strings")
    def decode_many(self,values):
        remaining=MAX_RECORD
        def spend(n):
            nonlocal remaining
            remaining-=n
            if remaining<0:fail("expanded data record budget")
        def at(table,i):
            if type(i) is not int or not 0<=i<len(table):fail("data dictionary reference")
            return table[i]
        def read(v,depth,allow_shared=True):
            if depth>MAX_DEPTH:fail("packed data depth")
            spend(8)
            if isinstance(v,dict):
                if set(v)!=LOCATOR:fail("unexpected unencoded data object")
                spend(len(wire(v)));return v
            if isinstance(v,str):spend(len(v.encode("utf-8")));return v
            if not isinstance(v,list):return v
            tag=v[0] if v else None
            if type(tag) is int and tag<0:
                if tag==-1:
                    if len(v)!=2:fail("data string arity")
                    x=at(self.strings,v[1]);spend(len(x.encode("utf-8")));return x
                if tag==-2:
                    if len(v)<2 or type(v[1]) is not int or v[1]>=0:fail("data array escape")
                    return [read(x,depth+1,allow_shared) for x in v[1:]]
                if tag==-3:
                    if len(v)!=2:fail("data hash arity")
                    spend(71);return "sha256:"+expand_hash(v[1])
                if tag==-4:
                    if len(v)!=2:fail("data JSON text arity")
                    obj=read(v[1],depth+1,allow_shared)
                    if not isinstance(obj,dict) or has_locator(obj):fail("data JSON text shape")
                    raw=canonical(obj);spend(len(raw))
                    if len(raw)>32768 or len(raw.decode("utf-8"))>8192:fail("data JSON text budget")
                    return raw.decode("utf-8")
                if tag==-5:
                    if len(v)!=2 or not allow_shared:fail("data shared reference cycle/arity")
                    return read(at(self.shared,v[1]),depth+1,False)
                keys=at(self.shapes,-6-tag)
                if len(keys)!=len(v)-1:fail("data shape arity")
                out={}
                for k,x in zip(keys,v[1:]):
                    spend(len(k.encode("utf-8")));out[k]=read(x,depth+1,allow_shared)
                return out
            return [read(x,depth+1,allow_shared) for x in v]
        return [read(x,0) for x in values]
    def decode(self,value):return self.decode_many([value])[0]

def content_entry(page,decoder,index):
    if page.get("format")!="mpkb-content/2":fail("content format")
    r=table_at(page.get("rows"),index)
    if not isinstance(r,list) or len(r)!=2:fail("packed content row")
    return {"content_hash":"sha256:"+expand_hash(r[0]),"content":decoder.decode(r[1])}

def table_at(table,index):
    if not isinstance(table,list) or type(index) is not int or not 0<=index<len(table):fail("data table bounds")
    return table[index]

def row_entry(page,decoder,index):
    if page.get("format")!="mpkb-rows/3":fail("row format")
    r=table_at(page.get("rows"),index)
    if not isinstance(r,list) or len(r)!=5:fail("packed row shape")
    rh,ch,block,row,fields=r
    if type(row) is not int or row<0 or not isinstance(fields,list) or len(fields)%2 or len(fields)>256:
        fail("packed row fields")
    names=[table_at(page["fields"],i) for i in fields[::2]]
    if any(not isinstance(k,str) for k in names) or len(set(names))!=len(names):fail("packed row field duplicate")
    values=decoder.decode_many([table_at(page["values"],i) for i in fields[1::2]])
    return {"row_hash":"sha256:"+expand_hash(rh),"content_hash":"sha256:"+expand_hash(ch),
            "semantic":dict(zip(names,values)),"content":{"block":table_at(page["blocks"],block),"row":row,
            "content_hash":"sha256:"+expand_hash(ch)}}
