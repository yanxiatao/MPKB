"""Build a fresh, bounded Pages upload snapshot from verified release closures.

The archive is never garbage-collected. Existing roots and upload directories
are never pruned or overwritten. The caller must serialize actual hosting
deployments and honor any previously promised session/cache window.
"""
from pathlib import Path
import os
import shutil
import tempfile
import stat
from protocol.strict import canonical,loads,fail
from .capacity import pages_capacity

HISTORY="publication-history.json"
HISTORY_LIMIT=4096
MUTABLE=("current.json","mpkb.json","catalog.json","catalog-local.json","peers.json",
         "catalog/index.html","minecraft/index.html","llms.txt","index.html")
RESERVED={"data","index","docs","views","views-current","manifests","releases","catalog","minecraft"}

def release_id(value):
    if not isinstance(value,str) or len(value)!=71 or not value.startswith("sha256:") or any(c not in "0123456789abcdef" for c in value[7:]):
        fail("invalid retained release ID")
    return value

def separate(*paths):
    for i,a in enumerate(paths):
        a=Path(a).resolve()
        for b in paths[i+1:]:
            b=Path(b).resolve()
            if a==b or a in b.parents or b in a.parents:
                fail("source, archive, frontend and output directories must be separate")

def regular(root,relative):
    from .source import safe_path
    path=Path(root)
    if path.is_symlink():fail("symlink root")
    for part in safe_path(relative).split("/"):
        path=path/part
        if path.is_symlink():fail("symlink in managed path")
    if not path.is_file() or not stat.S_ISREG(path.lstat().st_mode):
        fail("missing or non-regular managed file: "+relative)
    return path

def read_history(archive,instance):
    p=Path(archive)/HISTORY
    if not p.exists():
        if p.is_symlink():fail("symlink publication history")
        return []
    value=loads(regular(archive,HISTORY).read_bytes())
    if not isinstance(value,dict) or set(value)!={"format","instance_id","releases"} or value["format"]!="mpkb-local-publication-history/1" or value["instance_id"]!=instance:
        fail("archive publication history mismatch")
    ids=value["releases"]
    if not isinstance(ids,list) or len(ids)>HISTORY_LIMIT:
        fail("publication history budget")
    for rid in ids:release_id(rid)
    if len(set(ids))!=len(ids):fail("duplicate publication history")
    return ids

def record_publication(archive,instance,history,old,current):
    """Called only by the local publisher under both root and archive locks.

    If a crash interrupts recording after the pointer switch, snapshot export
    rejects stale history until the publisher is run again.
    """
    from .publish import atomic
    ids=list(history)
    if old is not None and old not in ids:ids.append(release_id(old))
    current=release_id(current)
    if current in ids:ids.remove(current)
    ids.append(current)
    atomic(archive,HISTORY,canonical({"format":"mpkb-local-publication-history/1",
           "instance_id":instance,"releases":ids[-HISTORY_LIMIT:]}))

def prepare_pages(root,archive,output,*,online_releases=2,protected=(),frontend=None,
                  expected=None,max_files=20000,reserve_files=4000,max_bytes=8*1024**3):
    from .publish import (pointer,verify,lock,atomic,checked,_verify_known_bytes)
    from .documents import page
    root,archive,output=map(Path,(root,archive,output))
    frontend=Path(frontend) if frontend is not None else None
    separate(root,archive,output,*([frontend] if frontend is not None else []))
    if type(online_releases) is not int or not 1<=online_releases<=100:
        fail("online release count must be 1..100")
    if len(protected)>128 or type(max_bytes) is not int or max_bytes<=0:
        fail("retention configuration limit")
    protected=[release_id(x) for x in protected]
    if output.exists() or output.is_symlink():fail("upload output already exists")
    if not root.is_dir() or not archive.is_dir() or root.is_symlink() or archive.is_symlink():
        fail("publication and archive roots must be real directories")
    output.parent.mkdir(parents=True,exist_ok=True)
    # Lock order matches publish: current root, archive, then output.
    with lock(root),lock(archive),lock(output):
        if output.exists() or output.is_symlink():fail("upload output already exists")
        regular(root,"current.json")
        current=pointer(root)
        if not current:fail("missing current publication")
        rid=release_id(current["release_id"])
        if expected is not None and rid!=expected:fail("snapshot prestate changed")
        instance=current["instance_id"]
        history=read_history(archive,instance)
        if history and history[-1]!=rid:fail("local publication history is stale; republish current before exporting")
        if not history and online_releases>1 and not protected:
            # Legacy archives may contain unpublished candidates. Their directory
            # mtimes are not proof of activation order; never guess.
            fail("no publication history; republish or choose --online-releases 1 and explicit protected releases")
        ordered=list(dict.fromkeys([rid,*reversed(history[:-1])][:online_releases]+protected))
        assets={};sources={};views={};current_release=None
        for keep in ordered:
            cold=archive/keep[7:]
            regular(cold,"current.json")
            cp=pointer(cold)
            if not cp or cp["release_id"]!=keep or cp["instance_id"]!=instance:
                fail("retained archive identity mismatch")
            if keep==rid and cp!=current:fail("current/archive pointer mismatch")
            # Archived bytes were semantically checked at publish time.
            # Recheck complete byte integrity and closure for every selected root.
            rel,closure=verify(cold,cp,semantic=False)
            if keep==rid:current_release=rel
            for v in rel["views"]:
                views.setdefault(v["current_document"],v)
            for path,loc in closure.items():
                if path in assets and assets[path]!=loc:fail("retained immutable path collision")
                assets[path]=loc;sources.setdefault(path,cold)
        if current_release is None:fail("missing current archive")
        active={v["current_document"] for v in current_release["views"]}
        # The current public entrances are trusted local publisher output;
        # preserve a refreshed peer catalogue rather than reconstructing it.
        mutable={p:regular(root,p).read_bytes() for p in MUTABLE}
        for path in active:mutable[path]=regular(root,path).read_bytes()
        for path in views:
            if path not in active:
                mutable[path]=page("已退役","<h1>已退役</h1><p>该入口不再受支持。固定历史页面仍按在线保留政策提供。</p>")
        if set(mutable)&set(assets):fail("mutable/immutable path collision")
        # Explicit frontend overlay: preserve the Rspress home page, but
        # refuse collisions with all knowledge assets and reserved namespaces.
        front={}
        if frontend is not None:
            pages_capacity(frontend,max_files=1000000,reserve_files=0)
            for path in sorted(frontend.rglob("*")):
                if path.is_file():
                    name=path.relative_to(frontend).as_posix()
                    if name!="index.html" and (name in mutable or name in assets or name.split("/",1)[0] in RESERVED):
                        fail("frontend conflicts with managed knowledge path: "+name)
                    front[name]=path
        sizes={p:v["bytes"] for p,v in assets.items()}
        sizes.update({p:len(v) for p,v in mutable.items()})
        sizes.update({p:v.stat().st_size for p,v in front.items()})
        # Reject oversize before copying the physical union.
        if type(max_files) is not int or type(reserve_files) is not int or not 0<=reserve_files<max_files<=1000000:
            fail("invalid upload capacity budget")
        if len(sizes)>max_files-reserve_files or sum(sizes.values())>max_bytes or any(n>25*1024*1024 for n in sizes.values()):
            fail("retained upload capacity exceeds budget: "+str(len(sizes))+" files, "+str(sum(sizes.values()))+" bytes")
        with tempfile.TemporaryDirectory(prefix=".mpkb-upload-",dir=output.parent) as td:
            target=Path(td)/"snapshot";target.mkdir()
            for path,loc in sorted(assets.items()):
                # checked() hashes source bytes; never hard-link mutable or
                # archive files into an independently managed deployment tree.
                dest=target/path;dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(checked(sources[path],loc))
            for path,raw in mutable.items():atomic(target,path,raw)
            for path,src in front.items():
                dest=target/path;dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,dest)
            stats=pages_capacity(target,max_files=max_files,reserve_files=reserve_files)
            if not stats["fits_reserved_budget"] or stats["bytes"]!=sum(sizes.values()) or stats["bytes"]>max_bytes or stats["files"]!=len(sizes):
                fail("final upload capacity mismatch")
            # Every archived closure was independently parsed/checked above.
            # Read and hash the exact union once at the destination. This
            # proves byte equality without repeating closure parsing N times.
            _verify_known_bytes(target,assets)
            if pointer(target)!=current:fail("snapshot pointer mismatch")
            if output.exists() or output.is_symlink():fail("upload output already exists")
            os.rename(target,output)
        return {"format":"mpkb-pages-snapshot/1","instance_id":instance,
                "current_release":rid,"online_releases":ordered,
                "cold_only_known_releases":[x for x in history if x not in ordered],
                "capacity":stats,"frontend_included":frontend is not None,
                "output":str(output),"archive_preserved":True,
                "note":"Local upload candidate; no remote deployment or deletion. Protect all releases inside the promised session/cache window."}
