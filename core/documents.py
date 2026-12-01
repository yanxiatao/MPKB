"""Plain HTML effective summaries and bounded semantic navigation."""
from html import escape,unescape
import re
import base64
import json
from functools import lru_cache
from protocol.strict import canonical,digest,fail

# Separate physical HTML bytes from text visible to an ordinary reader.
HTML_TARGET=120*1024
HTML_HARD=128*1024
VISIBLE_TARGET=44*1024
VISIBLE_HARD=48*1024
_TAG=re.compile(r"<[^>]*>")
def visible_size(body):
    # Only compiler-generated escaped markup enters here.
    text=_TAG.sub(" ",body)
    return len((unescape(text) if "&" in text else text).encode("utf-8"))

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

def text_esc(s):return escape(str(s),quote=False)

@lru_cache(maxsize=4096)
def relative_path(directory,to_path):
    a=directory.split("/") if directory else [];b=to_path.split("/")
    common=0
    while common<len(a) and common<len(b)-1 and a[common]==b[common]:common+=1
    return "../"*(len(a)-common)+"/".join(b[common:])

def link(from_path,to_path,caption,anchor=None):
    path=relative_path(from_path.rpartition("/")[0],to_path)
    if anchor:path+="#"+anchor
    return '<a href="'+esc(path)+'">'+text_esc(caption)+'</a>'

# Human-readable, unambiguous labels. Machine enums and hashes are unchanged.
LABELS={"effective_behavior":"行为","declaration":"声明","reference":"参考",
        "selected":"已选","masked":"屏蔽","conflict":"冲突",
        "confirmed":"确认","statically_resolved":"静态解析","inferred":"推定",
        "baseline_only":"仅基线","unknown":"未知","not_applicable":"不适用",
        "none_known":"未见影响","potential":"潜在影响","changed":"已变",
        "positive":"肯定","negative":"否定","registered":"已注册",
        "referenced":"仅引用","unresolved":"未解析","candidate":"候选"}
DIRECTION_LABELS={"recipe_input":"用途（已选肯定）","recipe_output":"获取（已选肯定）",
    "diagnostic_input":"用途诊断","diagnostic_output":"获取诊断",
    "membership":"成员资格","diagnostic_membership":"成员资格诊断",
    "subject":"主题/机制","external_resource":"外部参考"}
def label(value):return LABELS.get(value,value)
def direction_label(value):return DIRECTION_LABELS.get(value,value)

def relation_caption(s,title):
    caption=title+" · "+label(s["state"])+"/"+label(s["applicability"])
    if s["polarity"]!="positive":caption+=" · "+label(s["polarity"])
    if s["cell"] is not None:caption+=" · "+display_value(s["cell"])
    return caption
def page(title,body):
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+esc(title)+'</title><style>body{font:16px/1.65 system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#263238}article{border-top:1px solid #ccc;padding:1rem 0}a{color:#235ea4}code{overflow-wrap:anywhere}small{color:#556}table{border-collapse:collapse}td,th{padding:.3rem .6rem;border:1px solid #ccc}</style></head><body><main>'+body+'</main></body></html>').encode("utf-8")

def display_value(value):
    return value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))

def text_summary(s,c,*,include_source=True,heading_output=None):
    p=s.get("resolved_payload",c["payload"]);t=c["type"]
    if t=="minecraft:recipe":
        def refname(r):
            if r["kind"]=="stack":return refname(r["variant"])+" [stack data]"
            if r["kind"]=="variant":return refname(r["resource"])+" [variant]"
            return r["id"]+(" [collection]" if r["kind"]=="collection" else "")
        inputs=[x["role"]+" "+x["amount"]+" "+x["unit"]+" "+refname(x["ref"])+(" alt="+x["alternative_group"] if "alternative_group" in x else "")+(" optional" if x.get("optional") else "")+(" match="+x["match"] if "match" in x else "") for x in p["inputs"]]
        outputs=[x["role"]+" "+x["amount"]+" "+x["unit"]+" "+refname(x["ref"])+" (p="+x["probability"]+")"+(" optional" if x.get("optional") else "") for x in p["outputs"]]
        title=", ".join(refname(x["ref"]) for x in p["outputs"])
        if len(outputs)==1 and heading_output==title and title:
            out=p["outputs"][0]
            outputs=[out["role"]+" "+out["amount"]+" "+out["unit"]+"（标题对象） (p="+out["probability"]+")"+(" optional" if out.get("optional") else "")]
        detail="; ".join(inputs)+" → "+"; ".join(outputs)
        if "machine" in p:detail+="; machine="+refname(p["machine"])
        if "processing_ticks" in p:detail+="; "+str(p["processing_ticks"])+" ticks"
        if include_source and "source_details" in p:detail+="; source details: "+p["source_details"]
        return title,detail
    if t=="mpkb:entity":return p["name"],p["resource"]["id"]+("; "+p["source_details"] if include_source and "source_details" in p else "")
    if t=="mpkb:fact":return p["predicate"],display_value(p["value"])
    if t=="mpkb:relation":return p["predicate"],display_value(p["object"])
    if t=="minecraft:membership":return p["collection"]["id"],display_value(p["member"])+" match="+p["match"]
    if t=="mpkb:external_resource":return p["title"],p["kind"]+" · "+p["url"]+" · "+display_value(p["subjects"])
    if t=="mpkb:document":return p["title"]," | ".join(x["title"]+": "+x["text"] for x in p["sections"])
    return s["id"],display_value(p)

def summary(s,c):
    title,detail=text_summary(s,c,include_source=False)
    if "source_details" in s.get("resolved_payload",c["payload"]) and c["type"] in ("minecraft:recipe","mpkb:entity"):
        detail+="；完整来源参数见固定详情。"
    # No silent truncation: oversized summaries explicitly link to detail.
    small=detail if len(detail.encode())<=2048 else "详细内容较长；请读取固定详情。"
    return {"title":title if len(title.encode())<=512 else s["id"],"text":small,
        "detail_available":True,"type":c["type"],"state":s["state"],"applicability":s["applicability"],
        "claim_kind":s["claim_kind"],"polarity":s["polarity"],"cell":s["cell"],"impact":s["impact"],"domain":s["domain"]}

def source_parts(value):
    """Exact top-level JSON-text parts, or a plain literal fallback.

    This is presentation only. Never interpret arbitrary text as executable
    markup, nor drop source fields which are absent from the typed projection.
    """
    if not isinstance(value,str) or not value.startswith("{"):return None
    try:
        obj=json.loads(value)
        if isinstance(obj,dict) and display_value(obj)==value:
            return [(k,display_value(v)) for k,v in sorted(obj.items())]
    except (ValueError,RecursionError):pass
    return None

def render_source(value,parts,anchor,shared):
    if value is None:return "",{}
    if parts is None:return "<p>来源详情："+text_esc(value)+"</p>",{}
    new={};segments=[]
    for i,(k,raw) in enumerate(parts):
        key=(k,raw)
        target=shared.get(key) or new.get(key)
        text=text_esc(raw)
        if target is not None:
            text='<a href="#'+target+'">同页值</a>'
        elif len(raw.encode("utf-8"))>=120:
            target="d-"+anchor+"-"+str(i)
            new[key]=target
            text='<span id="'+target+'">'+text+'</span>'
        segments.append(text_esc(display_value(k))+":"+text)
    return "<p>来源详情：{"+", ".join(segments)+"}</p>",new

def documents(store,view,items,revision,instance):
    root="docs/"+view["plan_id"]+"/"+revision
    current="views-current/"+view["plan_id"]+"/index.html"
    index=root+"/index.html"
    context=instance+" · "+view["title"]+" · MC "+view["target"]["minecraft"]+" · "+str(view["target"].get("version","baseline"))+" · "+str(view["target"].get("profile","default"))+" · "+revision
    results={};pages=[]
    # Group by output/title for direct acquisition navigation. Stable row hash
    # avoids accidental anchor collisions, including condition cells.
    batch=[];size=visible=0;page_no=0;seen_evidence={};seen_metadata={};seen_status={}
    def flush():
        nonlocal batch,size,visible,page_no
        if not batch:return
        path=root+"/summary/"+str(page_no).zfill(5)+".html";page_no+=1
        parts=["<h1>有效知识摘要</h1><p>"+text_esc(context)+"</p><p>固定知识修订，可能已被替代。"+link(path,current,"核对当前知识")+" · "+link(path,index,"返回固定导航")+"。同页重复证据、状态条件及来源字段链接到首次完整值；链接不表示省略知识。</p>"]
        for row,article in batch:
            anchor=anchor_id("r",row["row_hash"][7:])
            parts.append(article)
            s=row["semantic"]
            results[row["row_hash"]]={"path":path,"anchor":anchor,"page":page_no-1,"label":relation_caption(s,row["summary"]["title"])}
        raw=bounded_page(context,"".join(parts))
        store.put(path,raw,"docs");pages.append(path);batch=[];size=visible=0;seen_evidence.clear();seen_metadata.clear();seen_status.clear()
    for row in items:
        title=row["summary"]["title"]
        s,c=row["semantic"],row["content"]
        _,detail=text_summary(s,c,include_source=False,heading_output=title)
        source=s.get("resolved_payload",c["payload"]).get("source_details") if c["type"] in ("minecraft:recipe","mpkb:entity") else None
        parts=source_parts(source)
        anchor=anchor_id("r",row["row_hash"][7:])
        status=" / ".join(label(s[k]) for k in ("claim_kind","polarity","state","applicability","impact"))
        prefix="屏蔽候选（不推荐为当前获取方式）：" if s["state"]=="masked" else "未解析声明/候选（不是已生效事实）：" if s["state"]=="unresolved" or s["claim_kind"]=="declaration" else "候选/参考（非确认事实）：" if s["state"]!="selected" or s["applicability"] not in {"confirmed","statically_resolved","inferred"} else ""
        if s.get("resolution"):status+="；未解析："+", ".join(s["resolution"])
        evidence="; ".join(e["method"]+" "+e["source"]+" ["+e["relation"]+"]" for e in s["evidence"])
        if "override" in s:
            evidence+="; override: "+s["override"]["reason"]+"; "+"; ".join(e["method"]+" "+e["source"] for e in s["override"]["evidence"])
        # Evidence references stay within the same fixed physical page.
        # The first occurrence retains its full text and a stable local anchor.
        start='<article id="'+anchor+'"><h2>'+text_esc(title)+'</h2><p>'+text_esc(prefix+detail)+'</p>'
        condition=display_value(s["cell"]) if s["cell"] is not None else ("未确定；源条件 "+display_value(s["condition"]) if s["state"]=="unresolved" else "无条件单元")
        status_key=(status,condition)
        short_status=" / ".join(label(s[k]) for k in ("claim_kind","polarity","state","applicability"))
        source_id='<p>知识ID：'+text_esc(s["id"])+'；'
        tail=""
        if c["type"]=="mpkb:external_resource":
            tail='<p><a rel="noopener noreferrer" href="'+esc(c["payload"]["url"])+'">外部参考链接（未自动验证正文）</a></p>'
        tail+="</article>"
        def render():
            # Do not add overhead for small or empty evidence strings.
            if len(evidence.encode("utf-8"))<96:
                proof="证据："+text_esc(evidence or "未建立")
            elif evidence in seen_evidence:
                proof='证据：<a href="#'+seen_evidence[evidence]+'">同页完整证据</a>'
            else:
                proof='<span id="e-'+anchor+'">证据：'+text_esc(evidence)+'</span>'
            previous=seen_status.get(status_key)
            if previous:
                status_html='<p>状态：'+text_esc(short_status)+'；<a href="#'+previous+'">同页条件及影响</a></p>'
            else:
                status_html='<p id="s-'+anchor+'">状态：'+text_esc(status)+'；条件：'+text_esc(condition)+'</p>'
            source_html,new=render_source(source,parts,anchor,seen_metadata)
            return start+status_html+source_id+proof+"</p>"+source_html+tail,new
        article,new=render()
        n=len(article.encode());v=visible_size(article)
        if batch and (size+n>HTML_TARGET or visible+v>VISIBLE_TARGET or len(batch)>=512):
            flush()
            article,new=render();n=len(article.encode());v=visible_size(article)
        if n>HTML_TARGET or v>VISIBLE_TARGET:fail("single HTML article exceeds M2 limit; split source document")
        if len(evidence.encode("utf-8"))>=96:seen_evidence.setdefault(evidence,"e-"+anchor)
        seen_status.setdefault(status_key,"s-"+anchor);seen_metadata.update(new)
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
        part=[];size=visible=i=0
        prototype=root+"/nav/"+kind+"/00000.html"
        def flush():
            nonlocal part,size,visible,i
            if not part:return
            path=root+"/nav/"+kind+"/"+str(i).zfill(5)+".html";i+=1
            body="<h1>"+text_esc(kind)+"</h1><p>"+text_esc(doc["context"])+"</p><p>"+link(path,doc["index"],"固定导航")+"</p><ul>"
            body+="".join(entry for label,entry in part)+"</ul>"
            store.put(path,bounded_page(kind,body),"docs")
            nav.append((kind,part[0][0],part[-1][0],path))
            part=[];size=visible=0
        for label,dest in sorted(set(values)):
            dest,anchor=dest.split("#",1)
            entry="<li>"+link(prototype,dest,label,anchor)+"</li>"
            n=len(entry.encode());v=visible_size(entry)
            if n>HTML_TARGET or v>VISIBLE_TARGET:fail("single navigation entry exceeds budget")
            if part and (size+n>HTML_TARGET or visible+v>VISIBLE_TARGET or len(part)>=1024):flush()
            part.append((label,entry));size+=n;visible+=v
        flush()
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
