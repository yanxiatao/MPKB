"""Local static publisher with serial mutation, checked closure and cold restore.

No hosted deployment, external network fetch, or automatic garbage collection.
All previous immutable paths are kept in local public roots. Fresh upload
snapshots select verified archived closures via core.retention.
"""
from pathlib import Path
import os
import tempfile
import shutil
import fcntl
from contextlib import contextmanager
from protocol.strict import canonical,loads,sha256,fail
from .source import safe_path
from .documents import page,esc,link
from .storage import norm_name

def managed_path(root,path):
    p=Path(root)
    if p.is_symlink():fail("symlink managed root")
    for part in safe_path(path).split("/"):
        p=p/part
        if p.is_symlink():fail("symlink managed path: "+path)
    return p

def checked(root,loc):
    if not isinstance(loc,dict) or set(loc)!={"node","path","hash","bytes"} or loc["node"] not in ("web","data","index","docs"):
        fail("invalid asset locator")
    path=safe_path(loc["path"])
    p=managed_path(root,path)
    size=loc["bytes"]
    if type(size) is not int or not 0<size<=16*1024*1024 or not p.is_file() or p.stat().st_size!=size:
        fail("missing or oversized asset: "+path)
    raw=p.read_bytes()
    if len(raw)!=size or sha256(raw)!=loc["hash"]:fail("asset integrity: "+path)
    return raw

def asset_closure(root,locator,*,check_assets=True):
    result={};visited=set()
    def walk(loc,depth):
        if depth>12 or len(visited)>1000000:fail("asset manifest budget")
        if loc["path"] in visited:
            if result[loc["path"]]!=loc:fail("conflicting asset locator")
            return
        visited.add(loc["path"]);result[loc["path"]]=loc
        value=loads(checked(root,loc))
        if value["format"]=="mpkb-assets/1":
            for asset in value["assets"]:
                if asset["path"] in result and result[asset["path"]]!=asset:fail("conflicting asset")
                if check_assets:checked(root,asset)
                result[asset["path"]]=asset
        elif value["format"]=="mpkb-asset-directory/1":
            for child in value["children"]:walk(child["locator"],depth+1)
        else:fail("invalid asset directory")
    walk(locator,0)
    return result

def verify(root,current=None,*,semantic=True):
    root=Path(root)
    current=loads((root/"current.json").read_bytes()) if current is None else current
    if current["format"]!="mpkb-current/1" or current["release_id"]!=current["release"]["hash"]:fail("invalid current")
    release=loads(checked(root,current["release"]))
    if release["format"]!="mpkb-release/1" or release["instance_id"]!=current["instance_id"]:fail("invalid release")
    closure=asset_closure(root,release["assets"],check_assets=False)
    if current["release"]["path"] in closure and closure[current["release"]["path"]]!=current["release"]:fail("release path collision")
    closure[current["release"]["path"]]=current["release"]
    # Verify every strong locator referenced by generated JSON. No speculative
    # network traversal, and external links are not internal assets.
    def refs(value):
        if isinstance(value,list):
            for x in value:yield from refs(x)
        elif isinstance(value,dict):
            if set(value)=={"node","path","hash","bytes"}:yield value
            else:
                for x in value.values():yield from refs(x)
    for loc in closure.values():
        raw=checked(root,loc)
        if loc["path"].endswith(".json"):
            for ref in refs(loads(raw)):
                if closure.get(ref["path"])!=ref:fail("unclosed reference: "+ref["path"])
    for v in release["views"]:
        if v["document"] not in closure:fail("missing fixed document")
        m=loads(checked(root,v["manifest"]))
        if m["view_id"]!=v["view_id"] or m["instance_id"]!=release["instance_id"]:fail("view identity mismatch")
        if semantic:
            from .index_verify import verify_view
            verify_view(root,m,closure,checked,release["rules"])
    return release,closure

def _verify_known_bytes(root,assets):
    """In-process copy check, NOT a public verification/receipt interface.

    Call only for the exact closure returned by verify() in this operation.
    Re-read every destination and compare byte length and full SHA256.
    Equal bytes imply identical parsed JSON, references, and semantic hashes.
    Never trust an external cached verification receipt or file mtime.
    """
    for loc in assets.values():checked(root,loc)

@contextmanager
def lock(root):
    # Linux/POSIX local publisher. Single lock covers all writers of this root.
    path=Path(root).resolve();path.parent.mkdir(parents=True,exist_ok=True)
    with (path.parent/("."+path.name+".publish.lock")).open("a+b") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        try:yield
        finally:fcntl.flock(f,fcntl.LOCK_UN)

def atomic(root,path,raw):
    p=managed_path(root,path)
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix=".tmp-")
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def pointer(root):
    p=managed_path(root,"current.json")
    return loads(p.read_bytes()) if p.exists() else None

def _copy(root,loc,source):
    raw=checked(source,loc)
    p=managed_path(root,loc["path"])
    if p.exists():
        if checked(root,loc)!=raw:fail("immutable path mismatch")
    else:atomic(root,loc["path"],raw)

def _catalog(release):
    packs=[]
    for v in release["views"]:
        if v["kind"]!="pack":continue
        p=v["pack"]
        packs.append({"pack_id":p["id"],"name":p["name"],"aliases":p["aliases"],"minecraft":v["target"]["minecraft"],"supported_version":p["version"],
            "profile":v["target"].get("profile"),"instance_id":release["instance_id"],"source":"local","project_refs":p["projects"],"entry":v["current_document"],"instance_endpoint":"mpkb.json","plan_id":v["plan_id"]})
    return {"format":"mpkb-catalog/1","instance_id":release["instance_id"],"packs":packs,"incomplete":False,"unavailable":[]}

def render_catalog(catalog):
    body="<h1>MPKB 整合包目录</h1><p>来源独立；目录是发现提示，请核对目标当前知识。"+("</p><p>部分来源不可用或超限。" if catalog["incomplete"] else "")+"</p><ul>"
    for p in catalog["packs"]:
        href=p["entry"] if p["source"]=="peer" else "../"+p["entry"]
        body+='<li><a href="'+esc(href)+'">'+esc(p["name"]+" · "+p["minecraft"]+" · "+p["supported_version"]+" · "+p["instance_id"]+" · "+", ".join(p["aliases"]))+"</a></li>"
    body+="</ul>"
    raw=page("MPKB 目录",body)
    if len(raw)>96*1024:fail("catalog HTML exceeds M2 bound")
    return raw

def _entrances(root,release,peers=(),aggregate=None):
    instance=release["instance_id"]
    local=_catalog(release)
    desc={"format":"mpkb-instance/1","instance_id":instance,"name":instance,"catalog":"./catalog.json","local_catalog":"./catalog-local.json",
        "catalog_html":"./catalog/index.html","current":"./current.json","llms":"./llms.txt","peers":"./peers.json","capabilities":["static_query"]}
    atomic(root,"mpkb.json",canonical(desc))
    atomic(root,"catalog-local.json",canonical(local))
    atomic(root,"peers.json",canonical({"format":"mpkb-peers/1","peers":list(peers)}))
    aggregate=aggregate or local
    atomic(root,"catalog.json",canonical(aggregate));atomic(root,"catalog/index.html",render_catalog(aggregate))
    for v in release["views"]:
        path=v["current_document"]
        body="<h1>"+esc(v["title"])+"</h1><p>"+esc(instance+" · "+v["target"]["minecraft"]+" · "+str(v["target"].get("version","baseline")))+"</p><p>"+link(path,v["document"],"打开固定有效知识与名称导航")+"</p>"
        atomic(root,path,page(v["title"],body))
    baseline="<h1>Minecraft 与 Mod 基线</h1><ul>"
    for v in release["views"]:
        if v["kind"]!="pack":baseline+="<li>"+link("minecraft/index.html",v["current_document"],v["title"])+"</li>"
    atomic(root,"minecraft/index.html",page("Minecraft 与 Mod 基线",baseline+"</ul>"))
    atomic(root,"llms.txt",("# "+instance+"\n\n- [整合包目录](catalog/index.html)\n- [Minecraft 与 Mod 基线](minecraft/index.html)\n- [实例描述](mpkb.json)\n\n先核对目标版本与固定修订；区分声明、静态预测、推定、未知及参考。不要将未收录或屏蔽候选当作确认事实。\n").encode())
    atomic(root,"index.html",page(instance,'<h1>'+esc(instance)+'</h1><p>合成知识库 M2 本地预览。</p><p><a href="catalog/index.html">整合包目录</a> · <a href="minecraft/index.html">Minecraft 与 Mod 基线</a> · <a href="llms.txt">LLM 导航</a></p>'))

def publish(staged,root,archive,*,expected=None,max_files=16000,max_bytes=8*1024**3,fail_before_switch=False):
    staged,root,archive=map(Path,(staged,root,archive))
    if root.resolve()==archive.resolve() or root.resolve() in archive.resolve().parents or archive.resolve() in root.resolve().parents:
        fail("archive must be separate from public root")
    current=pointer(staged)
    if not current:fail("staged release missing")
    release,assets=verify(staged,current)
    from .retention import read_history,record_publication
    with lock(root),lock(archive):
        history=read_history(archive,current["instance_id"])
        old=pointer(root)
        if expected is not None and (old or {}).get("release_id")!=expected:fail("publish prestate changed")
        if old and old["instance_id"]!=current["instance_id"]:fail("instance mismatch")
        # Count the actual retained file paths, not just logical objects.
        existing={p.relative_to(root).as_posix():p.stat().st_size for p in root.rglob("*") if p.is_file()} if root.exists() else {}
        merged={**existing,**{p:x["bytes"] for p,x in assets.items()}}
        # Precompute the mutable output too, including retired entry overhead.
        with tempfile.TemporaryDirectory() as temp:
            temp=Path(temp);_entrances(temp,release);atomic(temp,"current.json",canonical(current))
            mutable={p.relative_to(temp).as_posix():p.read_bytes() for p in temp.rglob("*") if p.is_file()}
            retired={}
            if old:
                old_release=loads(checked(root,old["release"]))
                now={v["current_document"] for v in release["views"]}
                for v in old_release["views"]:
                    path=v["current_document"]
                    if path not in now:retired[path]=page("已退役","<h1>已退役</h1><p>该入口不再受支持。</p>")
            if (set(mutable)|set(retired))&set(assets):fail("mutable/immutable path collision")
            if set(retired)&set(mutable):fail("retired/mutable path collision")
            # Also protect old immutable paths, not only the new release.
            # A retired or active entrance must live in the mutable namespace.
            if any(not path.startswith("views-current/") or not path.endswith("/index.html") for path in
                   [v["current_document"] for v in release["views"]]+list(retired)):
                fail("invalid mutable view entrance")
            merged.update({p:len(raw) for p,raw in {**mutable,**retired}.items()})
            if len(merged)>max_files or sum(merged.values())>max_bytes:fail("retained capacity exceeds budget")
            # Save fixed archive and verify before serving.
            cold=archive/current["release_id"][7:]
            cold.mkdir(parents=True,exist_ok=True)
            for loc in assets.values():_copy(cold,loc,staged)
            atomic(cold,"current.json",canonical(current))
            _verify_known_bytes(cold,assets)
            if pointer(cold)!=current:fail("archive pointer mismatch")
            for loc in assets.values():_copy(root,loc,staged)
            if fail_before_switch:fail("injected failure before current switch")
            # Mutable entrances cannot overlap the verified immutable closure.
            for path,raw in {**mutable,**retired}.items():
                if path!="current.json":atomic(root,path,raw)
            # Independently read back every immutable byte AFTER mutable writes
            # and BEFORE switching current. No need to parse the same checked
            # byte sequence in a different directory again.
            _verify_known_bytes(root,assets)
            atomic(root,"current.json",canonical(current))
            if pointer(root)!=current:fail("public pointer mismatch")
            record_publication(archive,current["instance_id"],history,(old or {}).get("release_id"),current["release_id"])
    return current

def rollback(root,archive,release_id,*,expected=None,max_files=16000,max_bytes=8*1024**3):
    if not isinstance(release_id,str) or not release_id.startswith("sha256:") or len(release_id)!=71:fail("invalid release ID")
    path=release_id[7:]
    if any(c not in "0123456789abcdef" for c in path):fail("invalid release hash")
    cold=Path(archive)/path
    if pointer(cold)["release_id"]!=release_id:fail("archive identity mismatch")
    return publish(cold,root,archive,expected=expected,max_files=max_files,max_bytes=max_bytes)

def refresh_catalog(root,expected,peer_rows,peers=(),unavailable=()):
    # Network acquisition happens outside the lock. Caller supplies only
    # already checked direct-peer catalog entries. Never replace current.
    root=Path(root)
    with lock(root):
        current=pointer(root)
        if not current or current["release_id"]!=expected:fail("catalog prestate changed")
        release,_=verify(root,current,semantic=False);local=_catalog(release)
        seen={p["instance_id"]: "local" for p in local["packs"]}
        valid=[];identities=set()
        for p in peer_rows:
            if p["source"]!="peer" or p["instance_id"]==local["instance_id"]:fail("peer identity collision")
            origin=p["instance_endpoint"]
            if p["instance_id"] in seen and seen[p["instance_id"]]!=origin:fail("peer identity collision")
            seen[p["instance_id"]]=origin
            identity=(p["instance_id"],p["pack_id"],p["supported_version"],p.get("profile"))
            if identity in identities:continue
            identities.add(identity);valid.append(p)
        aggregate={**local,"packs":local["packs"]+sorted(valid,key=lambda p:(p["instance_id"],p["pack_id"],p.get("profile") or "")),"incomplete":bool(unavailable),"unavailable":list(unavailable)}
        raw=canonical(aggregate)
        if len(aggregate["packs"])>2000 or len(raw)>2*1024*1024:fail("aggregate catalog budget")
        html=render_catalog(aggregate)
        atomic(root,"catalog.json",raw);atomic(root,"catalog/index.html",html)
        atomic(root,"peers.json",canonical({"format":"mpkb-peers/1","peers":list(peers)}))
        return aggregate
