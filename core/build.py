"""M2 static build; no network or mutation of published roots."""
from pathlib import Path
from collections import defaultdict
import hashlib
from protocol.strict import canonical,digest,sha256,fail
from protocol.model import key
from .source import load_source
from .effective import compile_view,POSITIVE
from .storage import Store,ContentWriter,write_rows,write_index,norm_name,wire,write_summaries
from .documents import documents,navigation,summary,page,esc,link
from .storage import label_ref

from .storage import BLOCK_HARD, INDEX_HARD
from .source import commit_id,git,safe_path
from protocol.strict import loads
import re

RULES="mpkb-m2/3"
KINDS=("identity","name","recipe_input","recipe_output","diagnostic_input","diagnostic_output","membership","subject","external_resource")

def refkey(r):
    # Full typed reference and provider are preserved; ID strings are only
    # name discovery keys, not semantic matching keys.
    return r

def build_view(store,writer,view,instance):
    items=[];seen=set();content_cache={}
    # Physical serializer is only a cache key. The actual semantic hash uses
    # strict JCS exactly once for each unique content/row.
    for s,c in view["rows"]:
        ck=wire(c)
        ch=content_cache.get(ck)
        if ch is None:
            ch=digest("content",c);content_cache[ck]=ch
        rh=digest("effective-row",{"semantic":s,"content_hash":ch})
        if rh in seen:continue
        seen.add(rh)
        items.append({"semantic":s,"content":c,"content_hash":ch,"row_hash":rh,"summary":summary(s,c)})
    items.sort(key=lambda i:i["row_hash"])
    locators=writer.add((i["content_hash"],i["content"]) for i in items)
    targets=write_rows(store,items,locators)
    meta={k:v for k,v in view.items() if k!="rows"}
    view_id=digest("view",{"rules":RULES,"metadata":meta,"rows":sorted(seen)})
    revision=digest("doc-revision",{"view_id":view_id,"instance":instance,"rules":RULES})[7:]
    doc=documents(store,view,items,revision,instance)
    # Index accumulator groups the same effective row with all matching
    # relation roles. Collection edges are factored, not fully expanded.
    indexes={k:{} for k in KINDS}
    nav=defaultdict(list)
    names=defaultdict(set)
    for i in items:
        s,c=i["semantic"],i["content"];p=s.get("resolved_payload",c["payload"])
        if c["type"]=="mpkb:entity" and s["state"]=="selected" and s["applicability"] in POSITIVE:
            names[key(p["resource"])].update([p["name"],*p.get("aliases",[])])
    key_cache={}
    def index_key(k):
        raw=wire(k)
        if raw not in key_cache:key_cache[raw]=key(k)
        return key_cache[raw]
    def add(kind,k,item,match=None,labels=()):
        kb=index_key(k);bucket=indexes[kind].setdefault(kb,[k,{}])[1]
        h=item["row_hash"]
        if h not in bucket:
            bucket[h]={"row_hash":h,"summary":item["summary"],"target":targets[h],
                "document":doc["targets"][h],"matches":[]}
        if match is not None and match not in bucket[h]["matches"]:bucket[h]["matches"].append(match)
        dest=doc["targets"][h]["path"]+"#"+doc["targets"][h]["anchor"]
        for label in labels:nav[kind].append((label,dest))
    for i in items:
        s,c=i["semantic"],i["content"];p=s.get("resolved_payload",c["payload"]);t=c["type"]
        title=i["summary"]["title"]
        add("identity",s["id"],i)
        add("identity",s["slot"],i)
        add("name",norm_name(title),i,labels=[title])
        add("name",norm_name(s["id"]),i,labels=[s["id"]])
        def subject(r):
            add("subject",refkey(r),i,labels=[label_ref(r)])
            for name in sorted({label_ref(r),*names.get(index_key(r),set())}):
                add("name",norm_name(name),i,labels=[name])
        if t=="mpkb:entity":
            subject(p["resource"])
            for n in [p["name"],*p.get("aliases",[])]:add("name",norm_name(n),i,labels=[n])
        if t in ("mpkb:fact","mpkb:relation"):subject(p["subject"])
        if t=="minecraft:membership":
            subject(p["member"]);subject(p["collection"])
            # Exact, positive, unconditional membership is safe for automatic
            # joins; wildcard/unknown/conditional relations remain diagnostics.
            if s["state"]=="selected" and s["applicability"] in POSITIVE and s["claim_kind"]=="effective_behavior" and s["polarity"]=="positive":
                add("membership",refkey(p["member"]),i,{"collection":p["collection"],"match":p["match"],"cell":s["cell"]})
                add("membership",refkey(p["collection"]),i,{"member":p["member"],"match":p["match"],"cell":s["cell"]})
        if t=="minecraft:recipe":
            positive=s["state"]=="selected" and s["applicability"] in POSITIVE and s["claim_kind"]=="effective_behavior" and s["polarity"]=="positive"
            for field,suffix in (("inputs","input"),("outputs","output")):
                for r in p[field]:
                    ref=r["ref"];subject(ref)
                    kind=("recipe_" if positive else "diagnostic_")+suffix
                    add(kind,refkey(ref),i,{k:v for k,v in r.items() if k!="ref"},labels=sorted({label_ref(ref),*names.get(index_key(ref),set())}))
            if "machine" in p:subject(p["machine"])
        if t=="mpkb:external_resource":
            for sub in p["subjects"]:
                add("external_resource",[sub["kind"],sub["id"]],i,{"declared_scope":sub["declared_scope"],"unresolved":sub.get("unresolved",False)},labels=[sub["id"]+" · "+p["title"]])
    summary_refs=write_summaries(store,items,targets,doc["targets"])
    roots={}
    counts={}
    sizes={}
    for kind,entries in indexes.items():
        normalized={}
        for kb,(k,hits) in entries.items():
            for h in hits.values():h["matches"].sort(key=wire)
            normalized[kb]=[k,list(hits.values())]
        roots[kind]=write_index(store,kind,normalized,sizes,summary_refs)
        counts[kind]={"keys":len(entries),"postings":sum(len(hits) for k,hits in entries.values())}
    navigation(store,doc,view,nav)
    manifest={"format":"mpkb-view/1","view_id":view_id,"instance_id":instance,"metadata":meta,"doc_revision":revision,
        "document":doc["index"],"current_document":doc["current"],"indexes":roots,"row_count":len(items),"index_counts":counts,"normalization":"ascii-trim-lower/1"}
    locator=store.block("views/"+view_id[7:],manifest,"web",BLOCK_HARD)
    return {"plan_id":view["plan_id"],"kind":view["kind"],"target":view["target"],"title":view["title"],"pack":view["pack"],
        "view_id":view_id,"manifest":locator,"document":doc["index"],"current_document":doc["current"],"row_count":len(items),"index_counts":counts}

def build(repo,commit,output,*,instance=None,manifest="knowledge/manifest.json",selected=None,source=None,plans=None,provenance=None):
    # Internal source/plans are for tests and explicit synthetic benchmark only.
    if source is None:source,plans,provenance=load_source(repo,commit,manifest)
    provenance={**provenance,"view_plans":[p["id"] for p in plans]}
    instance=instance or source["catalog"]["instance_id"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",instance):fail("invalid instance ID")
    output=Path(output)
    if output.exists() and any(output.iterdir()):fail("build output must be empty")
    store=Store(output);writer=ContentWriter(store)
    views=[]
    for plan in plans:
        if selected is not None and plan["id"] not in selected:continue
        views.append(build_view(store,writer,compile_view(source,plan),instance))
    if not views:fail("no selected views")
    # Only a complete plan can become a release; partial builds expose a
    # partition descriptor, never a misleading current pointer.
    if selected is not None:
        part={"format":"mpkb-build-part/1","instance_id":instance,"rules":RULES,"provenance":provenance,"views":views,"assets":store.asset_manifest()}
        store.json("partition.json",part)
        return part
    return finish_release(store,views,instance,provenance)

def finish_release(store,views,instance,provenance):
    assets=store.asset_manifest()
    release={"format":"mpkb-release/1","instance_id":instance,"rules":RULES,"source":provenance,"views":sorted(views,key=lambda v:v["plan_id"]),
        "nodes":{k:{"root":"./"} for k in ("web","data","index","docs")},"assets":assets}
    loc=store.block("releases",release,"web",BLOCK_HARD)
    current={"format":"mpkb-current/1","instance_id":instance,"release":loc,"release_id":loc["hash"]}
    store.json("current.json",current)
    return current

def join_partitions(parts,output):
    # Reassemble independently generated views under a fixed source/rules plan.
    # Content block packing can differ physically from monolithic build; the
    # logical View ID must remain identical.
    from .publish import checked,asset_closure
    output=Path(output)
    if output.exists() and any(output.iterdir()):fail("join output must be empty")
    store=Store(output);views=[];provenance=None;instance=None;ids=set()
    for part_dir in parts:
        root=Path(part_dir);part=loads((root/"partition.json").read_bytes())
        if part["format"]!="mpkb-build-part/1" or part["rules"]!=RULES:fail("partition format")
        if provenance is None:provenance=part["provenance"];instance=part["instance_id"]
        if provenance!=part["provenance"] or instance!=part["instance_id"]:fail("mixed partition plan")
        for v in part["views"]:
            if v["plan_id"] in ids:fail("duplicate partition view")
            ids.add(v["plan_id"]);views.append(v)
        for loc in asset_closure(root,part["assets"]).values():store.put(loc["path"],checked(root,loc),loc["node"])
    if not views or set(provenance.get("view_plans",[]))!=ids:fail("incomplete partition set")
    return finish_release(store,views,instance,provenance)
