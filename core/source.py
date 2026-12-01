"""Read fixed Git data, never execute a contribution's code."""
from pathlib import Path, PurePosixPath
import re
import subprocess
import sqlite3
from tempfile import TemporaryDirectory
from contextlib import contextmanager
import json
from protocol.strict import loads, canonical, sha256, digest, fail, ProtocolError
from protocol.model import normalize_record, validate_catalog, key, _content_hash_normalized
from protocol.schema import validate
from protocol.compose import validate_override

def safe_path(path):
    if not isinstance(path,str) or not re.fullmatch(r"[A-Za-z0-9_.\-/]+",path) or path.startswith("/") or any(s in ("",".","..") for s in path.split("/")):
        fail("unsafe relative path")
    return path

def git(repo,*args):
    p=subprocess.run(["git","-C",str(repo),*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    if p.returncode:
        fail("git failed: "+p.stderr.decode(errors="replace")[:240])
    return p.stdout

def commit_id(repo,ref):
    if not isinstance(ref,str) or not re.fullmatch(r"[0-9a-f]{40}",ref):
        fail("use a full fixed Git commit SHA")
    if git(repo,"rev-parse","--verify",ref+"^{commit}").decode().strip()!=ref:
        fail("not a commit SHA")
    return ref

def read_blob(repo,commit,path):
    path=safe_path(path)
    obj=commit+":"+path
    if git(repo,"cat-file","-t",obj).strip()!=b"blob":
        fail("source object is not a blob")
    if int(git(repo,"cat-file","-s",obj))>16*1024*1024:
        fail("source blob exceeds JSON budget")
    return git(repo,"show",obj)

class ValidatedSource(dict):
    """Compiler-owned normalized data, never deserialized as a trust marker."""

class DiskRows:
    def __init__(self,db,table):
        if table not in ("knowledge","overrides","coverage"):fail("source table")
        self.db=db;self.table=table
    def __iter__(self):
        order="body" if self.table=="coverage" else "id"
        for raw, in self.db.execute("SELECT body FROM "+self.table+" ORDER BY "+order):
            yield json.loads(raw)
    def __len__(self):
        return self.db.execute("SELECT count(*) FROM "+self.table).fetchone()[0]

@contextmanager
def open_source(repo,commit,path="knowledge/manifest.json",*,cache=None):
    """Read/validate each fixed Git batch once; cross-batch checks use disk indexes."""
    commit=commit_id(repo,commit)
    raw=read_blob(repo,commit,path)
    manifest=loads(raw)
    if not isinstance(manifest,dict) or set(manifest)!={"format","catalog","batches","views"} or manifest["format"]!="mpkb-source-manifest/1":
        fail("invalid source manifest")
    if not isinstance(manifest["batches"],list) or not 1<=len(manifest["batches"])<=1024:
        fail("source batch budget")
    catalog=loads(read_blob(repo,commit,manifest["catalog"]))
    validate_catalog(catalog)
    pack_versions={p["id"]:p["current_version"] for p in catalog["packs"]}
    catalogs={"mod_family":{v["id"] for v in catalog["families"]},
              "mod_distribution":{v["id"] for v in catalog["distributions"]},
              "pack":set(pack_versions)}
    with TemporaryDirectory(prefix="mpkb-source-") as tmp:
        db=sqlite3.connect(Path(tmp)/"source.sqlite")
        try:
            db.executescript("""
                PRAGMA journal_mode=OFF;
                PRAGMA synchronous=OFF;
                PRAGMA temp_store=FILE;
                PRAGMA cache_size=-8192;
                CREATE TABLE knowledge(id TEXT PRIMARY KEY,body BLOB NOT NULL) WITHOUT ROWID;
                CREATE TABLE overrides(id TEXT PRIMARY KEY,body BLOB NOT NULL) WITHOUT ROWID;
                CREATE TABLE coverage(body BLOB NOT NULL);
                CREATE TABLE records(id TEXT PRIMARY KEY,body BLOB NOT NULL) WITHOUT ROWID;
                CREATE TABLE pending_refs(id TEXT NOT NULL,hash TEXT);
            """)
            def insert(table,r):
                encoded=canonical(r)
                try:db.execute("INSERT INTO "+table+" VALUES (?,?)",(r["id"],encoded))
                except sqlite3.IntegrityError:fail("duplicate source ID: "+r["id"])
                return encoded
            def register(r,allow_identical=False,encoded=None):
                if encoded is None:encoded=canonical(r)
                old=db.execute("SELECT body FROM records WHERE id=?",(r["id"],)).fetchone()
                if old:
                    if allow_identical and old[0]==encoded:return
                    fail("replacement record ID collision: "+r["id"])
                db.execute("INSERT INTO records VALUES (?,?)",(r["id"],encoded))
                p=r["payload"]
                if r["type"]=="mpkb:document":
                    db.executemany("INSERT INTO pending_refs VALUES (?,?)",
                        ((v["id"],v["content_hash"] if v["kind"]=="pinned" else None)
                         for v in p.get("references",[])))
                elif r["type"]=="mpkb:external_resource":
                    for v in p["subjects"]:
                        if v.get("unresolved",False):continue
                        if v["kind"]=="knowledge":
                            db.execute("INSERT INTO pending_refs VALUES (?,NULL)",(v["id"],))
                        elif v["kind"] in catalogs and v["id"] not in catalogs[v["kind"]]:
                            fail("unknown external resource subject")
            paths=set()
            for b in manifest["batches"]:
                if not isinstance(b,dict) or set(b)!={"path","sha256"} or not isinstance(b["path"],str) or b["path"] in paths:
                    fail("invalid or duplicate batch")
                paths.add(b["path"])
                payload=read_blob(repo,commit,b["path"])
                if sha256(payload)!=b["sha256"]:fail("batch integrity")
                batch=loads(payload)
                if not isinstance(batch,dict) or set(batch)!={"knowledge","overrides","coverage"}:
                    fail("batch format")
                for k in batch:
                    if not isinstance(batch[k],list) or len(batch[k])>10000:fail("batch row budget")
                for r in batch["knowledge"]:
                    r=cache.normalize("knowledge",r,normalize_record) if cache is not None else normalize_record(r)
                    encoded=insert("knowledge",r)
                    # A replacement may have appeared in an earlier batch.
                    register(r,allow_identical=True,encoded=encoded)
                for ov in batch["overrides"]:
                    ov=cache.normalize("override",ov,validate_override) if cache is not None else validate_override(ov)
                    if pack_versions.get(ov["target"]["pack"])!=ov["target"]["version"]:
                        fail("override target not current supported pack")
                    insert("overrides",ov)
                    if "record" in ov:register(ov["record"],allow_identical=True)
                for c in batch["coverage"]:
                    c=cache.normalize("coverage",c,lambda v:validate("coverage",v)) if cache is not None else validate("coverage",c)
                    db.execute("INSERT INTO coverage VALUES (?)",(canonical(c),))
                db.commit()
                if cache is not None:cache.flush()
                del batch,payload
            if db.execute("SELECT 1 FROM records JOIN overrides USING(id) LIMIT 1").fetchone():
                fail("duplicate source ID")
            # Required forward references resolve after the final batch.
            # One indexed join; pinned fingerprints calculated once per target.
            from itertools import groupby
            cursor=db.execute("SELECT p.id,p.hash,r.body FROM pending_refs p LEFT JOIN records r ON r.id=p.id ORDER BY p.id")
            for rid,rows in groupby(cursor,key=lambda row:row[0]):
                actual=None
                for _,expected,body in rows:
                    if body is None:fail("missing required reference: "+rid)
                    if expected is not None:
                        if actual is None:actual=_content_hash_normalized(json.loads(body))
                        if actual!=expected:fail("mismatched required reference: "+rid)
            views=loads(read_blob(repo,commit,manifest["views"]))
            if not isinstance(views,list) or not 1<=len(views)<=256:fail("invalid view plans")
            seen=set()
            for plan in views:
                validate_plan(plan,catalog)
                if plan["id"] in seen:fail("duplicate view plan")
                seen.add(plan["id"])
            for p in catalog["packs"]:
                if not any(v["kind"]=="pack" and v["pack"]==p["id"] for v in views):
                    fail("missing current pack view")
            source=ValidatedSource(format="mpks-source/1",catalog=catalog,
                knowledge=DiskRows(db,"knowledge"),overrides=DiskRows(db,"overrides"),
                coverage=DiskRows(db,"coverage"))
            yield source,sorted(views,key=lambda p:p["id"]),{"knowledge_commit":commit,"manifest_hash":sha256(raw)}
        finally:db.close()

def load_source(repo,commit,path="knowledge/manifest.json"):
    """Explicit in-memory convenience for small tests/tools, not production build."""
    with open_source(repo,commit,path) as (source,views,provenance):
        return {k:list(v) if isinstance(v,DiskRows) else v for k,v in source.items()},views,provenance

def validate_plan(plan,catalog):
    if not isinstance(plan,dict):fail("view plan object")
    allowed={"id","kind","minecraft","pack","distribution","artifact","mappings","condition_domain","impacted_domains","input_hash"}
    if set(plan)-allowed or not {"id","kind","minecraft","mappings","impacted_domains"}<=set(plan):
        fail("view plan fields")
    if not isinstance(plan["id"],str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}",plan["id"]):
        fail("view id")
    validate("atom",plan["minecraft"])
    if plan["kind"]=="pack":
        p=next((p for p in catalog["packs"] if p["id"]==plan.get("pack")),None)
        if not p or p["environment"]["minecraft"]!=plan["minecraft"] or "artifact" in plan or "distribution" in plan:
            fail("pack view mismatch")
    elif plan["kind"]=="mod":
        if "pack" in plan or not any(a["distribution"]==plan.get("distribution") and a["hash"]==plan.get("artifact") and a["minecraft"]==plan["minecraft"] for a in catalog["artifacts"]):
            fail("mod view mismatch")
    elif plan["kind"]=="vanilla":
        if any(k in plan for k in ("pack","distribution","artifact")):fail("vanilla plan mismatch")
    else:fail("unknown view kind")
    if not isinstance(plan["mappings"],list) or len(plan["mappings"])>10000:fail("mapping budget")
    for m in plan["mappings"]:validate("mapping",m)
    if not isinstance(plan["impacted_domains"],list) or len(plan["impacted_domains"])>1000:fail("impact budget")
    for d in plan["impacted_domains"]:validate("id",d)
    if "condition_domain" in plan:validate("condition_domain",plan["condition_domain"])
    if "input_hash" in plan:validate("hash",plan["input_hash"])
    return plan

def propose(repo,base,path,output):
    """Validate a complete replacement batch and write a candidate only.

    Actual acceptance is a reviewed Git commit. The caller must update the
    manifest's hash and validate that fixed commit before publishing.
    """
    base=commit_id(repo,base)
    if git(repo,"rev-parse","HEAD").decode().strip()!=base:fail("proposal base moved")
    data=loads(Path(path).read_bytes())
    if not isinstance(data,dict) or set(data)!={"knowledge","overrides","coverage"}:
        fail("proposal batch fields")
    result={"knowledge":sorted([normalize_record(x) for x in data["knowledge"]],key=lambda r:r["id"]),
            "overrides":sorted([validate_override(x) for x in data["overrides"]],key=lambda r:r["id"]),
            "coverage":sorted([validate("coverage",x) for x in data["coverage"]],key=key)}
    if any(len(result[k])>10000 for k in result):fail("proposal batch budget")
    ids=[r["id"] for r in result["knowledge"]+result["overrides"]]
    if len(set(ids))!=len(ids):fail("duplicate proposal IDs")
    raw=canonical(result)
    with Path(output).open("xb") as f:f.write(raw)
    return {"base_commit":base,"sha256":sha256(raw),"candidate":str(output),"accepted":False}
