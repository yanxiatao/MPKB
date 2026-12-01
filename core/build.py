"""M2 static build; no network or mutation of published roots."""
from pathlib import Path
from protocol.strict import canonical,digest,sha256,fail
from .source import open_source,ValidatedSource
from .effective import compile_view,prepare_view
from .cache import view_key,disjoint_cache
from .storage import Store,ContentWriter,write_rows,wire
from .documents import documents
from .adjacency import Work, workspace, logical_view, write_summary_map, build_indexes
from tempfile import TemporaryDirectory

from .storage import BLOCK_HARD, INDEX_HARD
from .source import commit_id,git,safe_path
from protocol.strict import loads
import re
from time import perf_counter

RULES="mpkb-object/2"

def add_timing(timings,name,elapsed):
    if timings is not None:timings[name]=timings.get(name,0.0)+elapsed

def build_view(store,writer,view,instance,*,timings=None):
    begin=perf_counter()
    with workspace() as w:
        w.load(view["rows"],writer.content_hash)
        add_timing(timings,"spool",perf_counter()-begin)
        return write_view(store,writer,{k:v for k,v in view.items() if k!="rows"},instance,w,timings=timings)

def write_view(store,writer,meta,instance,w,*,timings=None,content_ready=False):
    begin=perf_counter()
    def mark(name):
        nonlocal begin
        now=perf_counter()
        add_timing(timings,name,now-begin);begin=now
    n=w.count()
    view_id=logical_view(meta,w.hashes(),RULES)
    revision=digest("doc-revision",{"view_id":view_id,"instance":instance,"rules":RULES,"renderer":"shared-fields-html/4"})[7:]
    mark("logical_hash")
    locators=writer.locators if content_ready else writer.add_sorted(w.contents())
    mark("content")
    targets=write_rows(store,w.row_items(),locators)
    mark("rows")
    doc=documents(store,meta,w.items("title,rh"),revision,instance)
    mark("primary_html")
    summary_map,refs=write_summary_map(store,w.summary_items(),targets,doc["targets"])
    del targets
    mark("shared_summary")
    roots,counts=build_indexes(store,w,refs,doc,meta)
    mark("index_and_object_html")
    manifest={"format":"mpkb-view/4","view_id":view_id,"instance_id":instance,"metadata":meta,
        "doc_revision":revision,"document":doc["index"],"current_document":doc["current"],
        "indexes":roots,"summary_map":summary_map,"row_count":n,"index_counts":counts,
        "normalization":"ascii-trim-lower/1"}
    locator=store.block("views/"+view_id[7:],manifest,"web",BLOCK_HARD)
    return {"plan_id":meta["plan_id"],"kind":meta["kind"],"target":meta["target"],"title":meta["title"],"pack":meta["pack"],
        "view_id":view_id,"manifest":locator,"document":doc["index"],"current_document":doc["current"],"row_count":n,"index_counts":counts}

def build(repo,commit,output,*,instance=None,manifest="knowledge/manifest.json",selected=None,source=None,plans=None,provenance=None,timings=None,cache=None):
    # Real builds consume validated disk-backed batches. Each context is
    # disposed even when validation, composition or writing fails.
    if cache is not None:disjoint_cache(cache.root,output,repo,manifest)
    if source is None:
        begin=perf_counter()
        with open_source(repo,commit,manifest,cache=cache) as (s,p,prov):
            add_timing(timings,"source_validation",perf_counter()-begin)
            return build(repo,commit,output,instance=instance,selected=selected,source=s,
                         plans=p,provenance=prov,timings=timings,cache=cache)
    if cache is not None and not isinstance(source,ValidatedSource):fail("cache requires validated fixed source")
    provenance={**provenance,"view_plans":[p["id"] for p in plans]}
    instance=instance or source["catalog"]["instance_id"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",instance):fail("invalid instance ID")
    output=Path(output)
    if output.exists() and any(output.iterdir()):fail("build output must be empty")
    store=Store(output);writer=ContentWriter(store)
    # The content union is fixed across all views, even partition builds.
    # Compile every plan exactly once. Selected effective rows are spooled
    # to disposable per-view databases; unselected views contribute only content.
    views=[]
    selected_ids=set(p["id"] for p in plans) if selected is None else set(selected)
    if not selected_ids or not selected_ids<={p["id"] for p in plans}:fail("unknown or empty selected views")
    with TemporaryDirectory(prefix="mpkb-plan-") as temp:
        with workspace() as planwork:
            staged=[]
            for plan in plans:
                if cache is not None:
                    begin=perf_counter();prepared=prepare_view(source,plan);k=view_key(cache.namespace,plan,prepared)
                    add_timing(timings,"cache_plan",perf_counter()-begin)
                    dbpath=Path(temp)/(plan["id"]+".sqlite")
                    begin=perf_counter();meta=cache.restore_work(k,dbpath)
                    add_timing(timings,"cache_restore",perf_counter()-begin)
                    if meta is None:
                        begin=perf_counter()
                        compiled=compile_view(source,plan,stream=True,content_hasher=lambda c:writer.content_hash(c,wire(c)),prepared=prepared)
                        add_timing(timings,"compose",perf_counter()-begin)
                        begin=perf_counter();w=Work(dbpath)
                        try:w.load(compiled["rows"],writer.content_hash)
                        finally:w.close()
                        meta={key:v for key,v in compiled.items() if key!="rows"}
                        del compiled
                        add_timing(timings,"spool",perf_counter()-begin)
                        begin=perf_counter();cache.save_work(k,dbpath,meta);add_timing(timings,"cache_save",perf_counter()-begin)
                    del prepared
                    begin=perf_counter();w=Work(dbpath,create=False)
                    try:planwork.db.executemany("INSERT OR IGNORE INTO content VALUES (?,?)",w.raw_contents())
                    finally:w.close()
                    if plan["id"] in selected_ids:staged.append((dbpath,meta))
                    else:dbpath.unlink()
                    planwork.db.commit();add_timing(timings,"content_union",perf_counter()-begin)
                    continue
                begin=perf_counter()
                compiled=compile_view(source,plan,stream=True,content_hasher=lambda c:writer.content_hash(c,wire(c)))
                add_timing(timings,"compose",perf_counter()-begin)
                begin=perf_counter()
                if plan["id"] in selected_ids:
                    dbpath=Path(temp)/(plan["id"]+".sqlite")
                    w=Work(dbpath)
                    try:
                        w.load(compiled["rows"],writer.content_hash)
                        planwork.db.executemany("INSERT OR IGNORE INTO content VALUES (?,?)",w.raw_contents())
                        staged.append((dbpath,{k:v for k,v in compiled.items() if k!="rows"}))
                    finally:w.close()
                else:
                    for sem,content in compiled["rows"]:
                        raw=wire(content);ch=writer.content_hash(content,raw)
                        planwork.db.execute("INSERT OR IGNORE INTO content VALUES (?,?)",(ch,raw))
                del compiled
                planwork.db.commit()
                add_timing(timings,"spool",perf_counter()-begin)
            begin=perf_counter()
            writer.add_sorted(planwork.contents())
            add_timing(timings,"content_plan",perf_counter()-begin)
        for dbpath,meta in staged:
            w=Work(dbpath,create=False)
            try:views.append(write_view(store,writer,meta,instance,w,timings=timings,content_ready=True))
            finally:w.close()
            dbpath.unlink()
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
    # Reassemble independently generated views under a fixed source/rules/content plan.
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
