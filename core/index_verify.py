"""Independent readback of the 0.5 physical projection.

Reconstruct expected keys/participants from decoded effective rows and content,
not from the builder's encoded index entries. Use a disposable disk workspace
and bounded block cache. Verify logical/physical identity, all directions,
name candidates, row references and primary document anchors.
"""
from functools import lru_cache
from itertools import groupby, zip_longest
import json
from protocol.strict import loads,digest,fail
from .storage import wire,SUMMARY_FIELDS
from .adjacency import workspace,route,logical_view,ROOTS
from .documents import summary,anchor_id,expand_hash,summary_document
from .packing import Decoder

def check(ok,message):
    if not ok:fail("index verification: "+message)

def table_at(table,index):
    check(isinstance(table,list) and type(index) is int and 0<=index<len(table),"packed table bounds")
    return table[index]

def verify_view(root,manifest,closure,checked,rules):
    check(manifest.get("format")=="mpkb-view/4","view format")
    check(set(manifest.get("indexes",{}))==set(ROOTS),"query roots")
    def raw(loc):
        check(isinstance(loc,dict) and closure.get(loc.get("path"))==loc,"unclosed locator")
        return checked(root,loc)
    def asset(loc,fmt=None):
        value=loads(raw(loc))
        if fmt is not None:check(value.get("format")==fmt,"expected "+fmt)
        return value
    @lru_cache(maxsize=8)
    def row_page(loc):
        return asset(json.loads(loc),"mpkb-rows/2")
    with workspace() as w:
        db=w.db
        db.executescript("""
            CREATE TABLE refs(bucket INTEGER,pos INTEGER,rh TEXT UNIQUE,
               PRIMARY KEY(bucket,pos)) WITHOUT ROWID;
            CREATE TABLE content_refs(ch TEXT PRIMARY KEY,block BLOB,pos INTEGER) WITHOUT ROWID;
            CREATE TABLE doc_refs(path TEXT,anchor TEXT,PRIMARY KEY(path,anchor)) WITHOUT ROWID;
        """)
        sm=asset(manifest["summary_map"],"mpkb-summary-map/1")
        buckets=sm.get("buckets")
        check(isinstance(buckets,dict) and all(k in "0123456789abcdef" and len(k)==1 for k in buckets),"summary buckets")
        total=0;prev=""
        for bucket,pages in sorted(buckets.items()):
            check(isinstance(pages,list) and bool(pages),"summary bucket pages")
            pos=0
            for p in pages:
                check(type(p.get("count")) is int and p["count"]>0 and p["locator"]["bytes"]<=256*1024,"summary page budget")
                v=asset(p["locator"],"mpkb-summary/2")
                check(isinstance(v.get("rows"),list) and len(v["rows"])==p["count"],"summary page count")
                for r in v["rows"]:
                    check(isinstance(r,list) and len(r)==5+len(SUMMARY_FIELDS),"summary row")
                    h,c,block,row,doc,*fields=r
                    h=expand_hash(h);c=expand_hash(c)
                    rh="sha256:"+h;ch="sha256:"+c
                    check(len(h)==64 and len(c)==64 and h[0]==bucket and rh>prev,"summary row identity/order")
                    prev=rh
                    q={"detail_available":True,**{k:table_at(v["values"],i) for k,i in zip(SUMMARY_FIELDS,fields)}}
                    rp=row_page(wire(table_at(v["blocks"],block)))
                    entry=table_at(rp["rows"],row)
                    check(isinstance(entry,list) and len(entry)==5 and entry[0]==h and entry[1]==c,"summary target mismatch")
                    _,_,cb,cr,sfields=entry
                    check(isinstance(sfields,list) and len(sfields)%2==0,"row fields")
                    semantic={}
                    for a,b in zip(sfields[::2],sfields[1::2]):
                        field=table_at(rp["fields"],a)
                        check(isinstance(field,str) and field not in semantic,"row field duplicate")
                        semantic[field]=table_at(rp["values"],b)
                    check(digest("effective-row",{"semantic":semantic,"content_hash":ch})==rh,"row hash")
                    cloc=wire(table_at(rp["blocks"],cb))
                    check(type(cr) is int and cr>=0,"content position")
                    cur=db.execute("INSERT OR IGNORE INTO content_refs VALUES (?,?,?)",(ch,cloc,cr))
                    if not cur.rowcount:
                        check(db.execute("SELECT block,pos FROM content_refs WHERE ch=?",(ch,)).fetchone()==(cloc,cr),"content reference conflict")
                    docpath=summary_document(manifest["document"],manifest["doc_revision"],doc)
                    check(isinstance(docpath,str) and docpath in closure and closure[docpath]["node"]=="docs","document locator")
                    db.execute("INSERT INTO doc_refs VALUES (?,?)",(docpath,anchor_id("r",h)))
                    db.execute("INSERT INTO refs VALUES (?,?,?)",(int(bucket,16),pos,rh))
                    db.execute("INSERT INTO rows VALUES (?,?,?,?,?)",(rh,ch,wire(semantic),wire(q),q["title"]))
                    pos+=1;total+=1
        check(total==manifest["row_count"],"row count")
        row_page.cache_clear()
        # Read each content block once in physical order instead of random
        # lookups for every summary row.
        for b,group in groupby(db.execute("SELECT block,ch,pos FROM content_refs ORDER BY block,pos,ch"),key=lambda x:x[0]):
            content=asset(json.loads(b),"mpkb-content/1")
            for _,ch,pos in group:
                c=table_at(content["rows"],pos)
                check(c["content_hash"]==ch and digest("content",c["content"])==ch,"content hash")
                db.execute("INSERT INTO content VALUES (?,?)",(ch,wire(c["content"])))
        for path,group in groupby(db.execute("SELECT path,anchor FROM doc_refs ORDER BY path,anchor"),key=lambda x:x[0]):
            html=raw(closure[path])
            for _,anchor in group:
                check(('id="'+anchor+'"').encode() in html,"primary document anchor")
        db.commit()
        for i in w.items():
            check(i["summary"]==summary(i["semantic"],i["content"]),"summary semantics")
        check(logical_view(manifest["metadata"],w.hashes(),rules)==manifest["view_id"],"logical view identity")
        w.extract()
        def lookup_ref(bucket,pos):
            check(type(bucket) is int and 0<=bucket<=15 and type(pos) is int and pos>=0,"summary reference range")
            r=db.execute("SELECT rh FROM refs WHERE bucket=? AND pos=?",(bucket,pos)).fetchone()
            check(r is not None,"unresolved summary reference")
            return r[0].encode("ascii")
        def references(desc):
            check(isinstance(desc,list) and len(desc)==2 and type(desc[0]) is int and desc[0]>=0,"relation descriptor")
            count,data=desc
            def visit(loc,n,depth):
                check(depth<=12,"relation depth")
                p=asset(loc)
                if p.get("format")=="mpkb-adjacency/2":
                    check(isinstance(p.get("entries"),list) and len(p["entries"])==n,"relation leaf count")
                    decoder=Decoder(p)
                    for e in p["entries"]:yield decoder.decode(e)
                    return
                check(p.get("format")=="mpkb-adjacency-directory/1","relation format")
                children=p.get("children")
                check(isinstance(children,list) and 1<=len(children)<=128 and all(type(c.get("count")) is int and c["count"]>0 for c in children),"relation directory")
                check(sum(c["count"] for c in children)==n,"relation directory count")
                for child in children:yield from visit(child["locator"],child["count"],depth+1)
            if isinstance(data,list):
                check(len(data)==count,"inline relation count")
                yield from data
            else:
                check(count>0,"empty external relation")
                yield from visit(data,count,0)
        def leaves(loc,kind,code=0,depth=0):
            check(depth<=128,"radix depth")
            p=asset(loc)
            check(p.get("kind")==kind,"radix kind")
            if p.get("format")=="mpkb-object-leaf/2":
                check(isinstance(p.get("entries"),list),"index entries")
                prev=None;decoder=Decoder(p)
                for encoded in p["entries"]:
                    e=decoder.decode(encoded)
                    check(isinstance(e,list) and len(e)==2,"index entry")
                    h,k=route(e[0]);order=(h,k)
                    check(int(h,16)>>(256-2*depth)==code and (prev is None or order>prev),"radix key/order")
                    prev=order
                    yield order,e[1]
                return
            check(p.get("format")=="mpkb-object-directory/1" and p.get("depth")==depth and depth<128,"radix directory")
            children=p.get("children")
            check(isinstance(children,dict) and bool(children) and all(k in ("0","1","2","3") for k in children),"radix children")
            for k,v in sorted(children.items()):yield from leaves(v,kind,code*4+int(k),depth+1)
        def expected_groups(rows):
            for (d,target),group in groupby(rows,key=lambda x:(x[2],x[3])):
                yield d,target,[json.loads(x[4]) for x in group if x[4]!=b"null"]
        def verify_relation(desc,expected):
            n=0
            for e,a in zip_longest(expected,references(desc)):
                check(e is not None and a is not None,"missing/extra relation")
                _,target,matches=e
                check(isinstance(a,list) and len(a)==3 and lookup_ref(a[0],a[1])==target and a[2]==matches,"relation participants")
                n+=1
            return n
        for kind in ROOTS:
            nkeys=nhits=0
            expected=groupby(db.execute("SELECT h,k,dir,target,m FROM events WHERE root=? ORDER BY h,k,dir,target,m",(kind,)),key=lambda x:(x[0],x[1]))
            actual=leaves(manifest["indexes"][kind],kind)
            for e,a in zip_longest(expected,actual):
                check(e is not None and a is not None and e[0]==a[0],"missing/extra/full-key mismatch in "+kind)
                nkeys+=1
                rows=e[1];value=a[1]
                if kind=="object":
                    check(isinstance(value,list) and len(value)==2 and isinstance(value[1],dict),"object entry")
                    dirs=set()
                    for d,group in groupby(rows,key=lambda x:x[2]):
                        if not d:
                            states={json.loads(x[4]) for x in group}
                            expected_state=next((s for s in ("registered","unresolved","candidate","referenced") if s in states),"referenced")
                            check(value[0]==expected_state,"object state")
                        else:
                            check(d in value[1],"missing direction")
                            dirs.add(d)
                            nhits+=verify_relation(value[1][d],expected_groups(group))
                    check(dirs==set(value[1]),"extra direction")
                elif kind=="identity":
                    nhits+=verify_relation(value,expected_groups(rows))
                else:
                    for e2,a2 in zip_longest(expected_groups(rows),references(value)):
                        check(e2 is not None and a2 is not None,"missing/extra name candidate")
                        d,target,_=e2
                        check(isinstance(a2,list),"name candidate")
                        if d=="object":
                            check(len(a2)==2 and a2[0]==0 and route(a2[1])[1]==target,"name object candidate")
                        else:
                            check(len(a2)==3 and a2[0]==1 and lookup_ref(a2[1],a2[2])==target,"name knowledge candidate")
                        nhits+=1
            check(manifest["index_counts"][kind]=={"keys":nkeys,"postings":nhits},"index counts")
    return True
