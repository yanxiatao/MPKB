"""Bounded, lossless local dictionaries for JSON index entries.

Arrays keep their original shape except negative-integer first elements.
Objects use a local shape table; common scalar strings use a local string
table. Full asset locators remain explicit for closure traversal.
No global numbering, abbreviated logical keys or ambiguous scalar tokens.
"""
from protocol.strict import fail
from .storage import wire

FIELDS=frozenset(("kind","registry","provider","role","unit","match","participant",
                  "amount","probability","recipe_type","claim_kind","polarity"))
COMMON=frozenset(("registered","referenced","unresolved","candidate","recipe","entity",
                  "resource","collection","variant","stack","native","slot","id"))
LOCATOR={"node","path","hash","bytes"}

def packed_entries(fmt,entries,**fields):
    shapes=[];shape_ids={};strings=[];string_ids={}
    def intern(value,table,ids):
        index=ids.get(value)
        if index is None:
            index=len(table);ids[value]=index;table.append(value)
        return index
    def pack(v,field=None):
        if isinstance(v,dict):
            if set(v)==LOCATOR:return v
            shape=tuple(sorted(v))
            i=intern(shape,shapes,shape_ids)
            return [-3-i,*[pack(v[k],k) for k in shape]]
        if isinstance(v,list):
            a=[pack(x) for x in v]
            if a and type(a[0]) is int and a[0]<0:a.insert(0,-2)
            return a
        if isinstance(v,str) and 7<=len(v)<=256 and (field in FIELDS or v in COMMON):
            return [-1,intern(v,strings,string_ids)]
        return v
    return {"format":fmt,"shapes":shapes,"strings":strings,
            "entries":[pack(e) for e in entries],**fields}

class Decoder:
    def __init__(self,page):
        self.shapes=page.get("shapes");self.strings=page.get("strings")
        if not isinstance(self.shapes,list) or not isinstance(self.strings,list):
            fail("invalid local dictionaries")
        if len(self.shapes)>65536 or len(self.strings)>65536:
            fail("local dictionary count")
        seen=set()
        for shape in self.shapes:
            if (not isinstance(shape,list) or len(shape)>256 or
                any(not isinstance(k,str) or len(k)>256 for k in shape) or
                len(set(shape))!=len(shape) or tuple(sorted(shape))!=tuple(shape) or tuple(shape) in seen):
                fail("invalid local shape")
            seen.add(tuple(shape))
        if any(not isinstance(s,str) or len(s)>256 for s in self.strings) or len(set(self.strings))!=len(self.strings):
            fail("invalid string dictionary")
    def decode(self,v):
        budget=1024*1024
        def spend(n):
            nonlocal budget
            budget-=n
            if budget<0:fail("expanded index record budget")
        def at(table,i):
            if type(i) is not int or not 0<=i<len(table):fail("local dictionary reference")
            return table[i]
        def read(x,depth):
            if depth>32:fail("packed index depth")
            spend(8)
            if isinstance(x,dict):
                if set(x)!=LOCATOR:fail("unexpected unencoded object")
                spend(len(wire(x)))
                return x
            if isinstance(x,str):
                spend(len(x.encode("utf-8")));return x
            if not isinstance(x,list):return x
            if x and type(x[0]) is int and x[0]<0:
                tag=x[0]
                if tag==-1:
                    if len(x)!=2:fail("string reference arity")
                    s=at(self.strings,x[1]);spend(len(s.encode("utf-8")));return s
                if tag==-2:
                    if len(x)<2 or type(x[1]) is not int or x[1]>=0:fail("array escape")
                    return [read(y,depth+1) for y in x[1:]]
                keys=at(self.shapes,-3-tag)
                if len(keys)!=len(x)-1:fail("shape arity")
                out={}
                for k,y in zip(keys,x[1:]):
                    spend(len(k.encode("utf-8")));out[k]=read(y,depth+1)
                return out
            return [read(y,depth+1) for y in x]
        return read(v,0)
