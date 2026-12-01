"""Plain HTML effective summaries and bounded semantic navigation."""
from html import escape,unescape
import re
import base64
import json
from collections import defaultdict
from protocol.strict import canonical,digest,fail

# Separate physical HTML bytes from text visible to an ordinary reader.
HTML_TARGET=80*1024
HTML_HARD=96*1024
VISIBLE_TARGET=28*1024
VISIBLE_HARD=32*1024
_TAG=re.compile(r"<[^>]*>")
def visible_size(body):
    # Only compiler-generated escaped markup enters here.
    return len(unescape(_TAG.sub(" ",body)).encode("utf-8"))

def bounded_page(title,body):
    raw=page(title,body)
    if len(raw)>HTML_HARD or visible_size(body)>VISIBLE_HARD:
        fail("fixed HTML page budget")
    return raw

def esc(s):return escape(str(s),quote=True)
def compact_hash(h):
    if not isinstance(h,str) or len(h)!=64 or any(c not in "0123456789abcdef" for c in h):
        fail("invalid full hash")
    return base64.urlsafe_b64encode(bytes.fromhex(h)).decode("ascii").rstrip("=")

def expand_hash(h):
    if not isinstance(h,str) or len(h)!=43 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-" for c in h):
        fail("invalid compact hash")
    result=base64.urlsafe_b64decode(h+"=").hex()
    if compact_hash(result)!=h:fail("noncanonical compact hash")
    return result

def anchor_id(kind,h):
    return kind+"-"+compact_hash(h)

def summary_document(index_path,revision,number):
    if (not isinstance(index_path,str) or not isinstance(revision,str) or len(revision)!=64 or
        any(c not in "0123456789abcdef" for c in revision) or
        not index_path.startswith("docs/") or not index_path.endswith("/"+revision+"/index.html") or
        type(number) is not int or not 0<=number<=999999999):
        fail("invalid summary document position")
    return index_path[:-len("index.html")]+"summary/"+str(number).zfill(5)+".html"

def link(from_path,to_path,caption,anchor=None):
    # All compiler paths are normalized relative POSIX paths; no cwd/stat work.
    a=from_path.split("/")[:-1];b=to_path.split("/")
    common=0
    while common<len(a) and common<len(b)-1 and a[common]==b[common]:common+=1
    path="../"*(len(a)-common)+"/".join(b[common:])
    if anchor:path+="#"+anchor
    return '<a href="'+esc(path)+'">'+esc(caption)+'</a>'
def page(title,body):
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+esc(title)+'</title><style>body{font:16px/1.65 system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#263238}article{border-top:1px solid #ccc;padding:1rem 0}a{color:#235ea4}code{overflow-wrap:anywhere}small{color:#556}table{border-collapse:collapse}td,th{padding:.3rem .6rem;border:1px solid #ccc}</style></head><body><main>'+body+'</main></body></html>').encode("utf-8")

def display_value(value):
    return value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))

def text_summary(s,c):
    p=s.get("resolved_payload",c["payload"]);t=c["type"]
    if t=="minecraft:recipe":
        def refname(r):
            if r["kind"]=="stack":return refname(r["variant"])+" [stack data]"
            if r["kind"]=="variant":return refname(r["resource"])+" [variant]"
            return r["id"]+(" [collection]" if r["kind"]=="collection" else "")
        inputs=[x["role"]+" "+x["amount"]+" "+x["unit"]+" "+refname(x["ref"])+(" alt="+x["alternative_group"] if "alternative_group" in x else "")+(" optional" if x.get("optional") else "")+(" match="+x["match"] if "match" in x else "") for x in p["inputs"]]
        outputs=[x["role"]+" "+x["amount"]+" "+x["unit"]+" "+refname(x["ref"])+" (p="+x["probability"]+")"+(" optional" if x.get("optional") else "") for x in p["outputs"]]
        title=", ".join(refname(x["ref"]) for x in p["outputs"])
        detail="; ".join(inputs)+" → "+"; ".join(outputs)
        if "machine" in p:detail+="; machine="+refname(p["machine"])
        if "processing_ticks" in p:detail+="; "+str(p["processing_ticks"])+" ticks"
        return title,detail
    if t=="mpkb:entity":return p["name"],p["resource"]["id"]
    if t=="mpkb:fact":return p["predicate"],display_value(p["value"])
    if t=="mpkb:relation":return p["predicate"],display_value(p["object"])
    if t=="minecraft:membership":return p["collection"]["id"],display_value(p["member"])+" match="+p["match"]
    if t=="mpkb:external_resource":return p["title"],p["kind"]+" · "+p["url"]+" · "+display_value(p["subjects"])
    if t=="mpkb:document":return p["title"]," | ".join(x["title"]+": "+x["text"] for x in p["sections"])
    return s["id"],display_value(p)

def summary(s,c):
    title,detail=text_summary(s,c)
    # No silent truncation: oversized summaries explicitly link to detail.
    small=detail if len(detail.encode())<=2048 else "详细内容较长；请读取固定详情。"
    return {"title":title if len(title.encode())<=512 else s["id"],"text":small,
        "detail_available":True,"type":c["type"],"state":s["state"],"applicability":s["applicability"],
        "claim_kind":s["claim_kind"],"polarity":s["polarity"],"cell":s["cell"],"impact":s["impact"],"domain":s["domain"]}

def documents(store,view,items,revision,instance):
    root="docs/"+view["plan_id"]+"/"+revision
    current="views-current/"+view["plan_id"]+"/index.html"
    index=root+"/index.html"
    context=instance+" · "+view["title"]+" · MC "+view["target"]["minecraft"]+" · "+str(view["target"].get("version","baseline"))+" · "+str(view["target"].get("profile","default"))+" · "+revision
    results={};pages=[]
    # Group by output/title for direct acquisition navigation. Stable row hash
    # avoids accidental anchor collisions, including condition cells.
    batch=[];size=visible=0;page_no=0
    def flush():
        nonlocal batch,size,visible,page_no
        if not batch:return
        path=root+"/summary/"+str(page_no).zfill(5)+".html";page_no+=1
        parts=["<h1>有效知识摘要</h1><p>"+esc(context)+"</p><p>固定知识修订，可能已被替代。"+link(path,current,"核对当前知识")+" · "+link(path,index,"返回固定导航")+"</p>"]
        for row,article in batch:
            anchor=anchor_id("r",row["row_hash"][7:])
            parts.append(article)
            s=row["semantic"]
            results[row["row_hash"]]={"path":path,"anchor":anchor,"page":page_no-1,"label":row["summary"]["title"]+" · "+s["state"]+" / "+s["applicability"]+(" · "+str(s["cell"]) if s["cell"] is not None else "")}
        raw=bounded_page(context,"".join(parts))
        store.put(path,raw,"docs");pages.append(path);batch=[];size=visible=0
    for row in items:
        title=row["summary"]["title"]
        s,c=row["semantic"],row["content"]
        detail=row["summary"]["text"]
        if detail=="详细内容较长；请读取固定详情。":_,detail=text_summary(s,c)
        anchor=anchor_id("r",row["row_hash"][7:])
        status=s["claim_kind"]+" · "+s["state"]+" · "+s["applicability"]+" · "+s["impact"]
        prefix="屏蔽候选（不推荐为当前获取方式）：" if s["state"]=="masked" else "候选/参考（非确认事实）：" if s["state"]!="selected" or s["applicability"] not in {"confirmed","statically_resolved","inferred"} else ""
        evidence="; ".join(e["method"]+" "+e["source"]+" ["+e["relation"]+"]" for e in s["evidence"])
        if "override" in s:
            evidence+="; override: "+s["override"]["reason"]+"; "+"; ".join(e["method"]+" "+e["source"] for e in s["override"]["evidence"])
        article='<article id="'+anchor+'"><h2>'+esc(title)+'</h2><p>'+esc(prefix+detail)+'</p><p>状态：'+esc(status)+'；条件：'+esc(s["cell"])+'</p><p>来源：'+esc(s["id"])+'；证据：'+esc(evidence or "未建立")+'</p>'
        if c["type"]=="mpkb:external_resource":
            article+='<p><a rel="noopener noreferrer" href="'+esc(c["payload"]["url"])+'">外部参考链接（未自动验证正文）</a></p>'
        article+="</article>"
        n=len(article.encode());v=visible_size(article)
        if n>HTML_TARGET or v>VISIBLE_TARGET:fail("single HTML article exceeds M2 limit; split source document")
        if batch and (size+n>HTML_TARGET or visible+v>VISIBLE_TARGET or len(batch)>=256):flush()
        batch.append((row,article));size+=n;visible+=v
    flush()
    return {"root":root,"index":index,"current":current,"context":context,"targets":results,"summary_pages":pages}

def navigation(store,doc,view,entries):
    # Entries are exact aliases, display labels and relation keys, all pointing
    # to the same fixed summary anchors; no separate per-alias body files.
    root=doc["root"];nav=[]
    for kind,values in sorted(entries.items()):
        # Measure actual relative HTML links, not absolute destination URLs.
        # Page-local bounds cover both LLM-visible bytes and HTML overhead.
        chunks=[];part=[];size=0;visible=0
        prototype=root+"/nav/"+kind+"/00000.html"
        for label,dest in sorted(set(values)):
            dest,anchor=dest.split("#",1)
            entry="<li>"+link(prototype,dest,label,anchor)+"</li>"
            n=len(entry.encode());v=visible_size(entry)
            if n>HTML_TARGET or v>VISIBLE_TARGET:fail("single navigation entry exceeds budget")
            if part and (size+n>HTML_TARGET or visible+v>VISIBLE_TARGET or len(part)>=512):
                chunks.append(part);part=[];size=0;visible=0
            part.append((label,entry));size+=n;visible+=v
        if part:chunks.append(part)
        for i,chunk in enumerate(chunks):
            path=root+"/nav/"+kind+"/"+str(i).zfill(5)+".html"
            body="<h1>"+esc(kind)+"</h1><p>"+esc(doc["context"])+"</p><p>"+link(path,doc["index"],"固定导航")+"</p><ul>"
            body+="".join(entry for label,entry in chunk)+"</ul>"
            raw=bounded_page(kind,body)
            store.put(path,raw,"docs")
            nav.append((kind,chunk[0][0],chunk[-1][0],path))
    # The initial pack landing page is bounded, with a second-level directory
    # only if necessary. Links remain ordinary HTML.
    index=doc["index"]
    sections=[]
    for i in range(0,len(nav),120):
        chunk=nav[i:i+120]
        path=root+"/navigation-"+str(i//120).zfill(4)+".html"
        body="<h1>知识名称及关系导航</h1><p>"+esc(doc["context"])+"</p><p>"+link(path,index,"返回固定首页")+"</p><ul>"
        for kind,a,b,dest in chunk:body+="<li>"+link(path,dest,kind+"："+a+" ～ "+b)+"</li>"
        body+="</ul>"
        raw=bounded_page(doc["context"],body)
        store.put(path,raw,"docs")
        sections.append((chunk[0][0]+"："+chunk[0][1],chunk[-1][0]+"："+chunk[-1][2],path))
    body="<h1>"+esc(doc["context"])+"</h1><p>固定有效知识；不是游戏完整性保证。"+link(index,doc["current"],"核对当前知识")+"</p>"
    if view["unknown_domains"]:body+="<p>未知影响："+esc(", ".join(view["unknown_domains"]))+"</p>"
    body+="<p>覆盖：未知或部分（见机器清单中的具体覆盖记录）；未收录不等于不存在。</p><ul>"
    if len(nav)<=120:
        for k,a,b,path in nav:body+="<li>"+link(index,path,k+"："+a+" ～ "+b)+"</li>"
    else:
        for a,b,path in sections:body+="<li>"+link(index,path,a+" ～ "+b)+"</li>"
    body+="</ul>"
    raw=bounded_page(doc["context"],body)
    store.put(index,raw,"docs")
