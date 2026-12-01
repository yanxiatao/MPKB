"""Private disposable local compiler cache. Not a source or verification receipt.

Only use an owner-controlled directory, never restore this from untrusted
artifacts. Hashes detect accidental corruption, not hostile local rewriting.
The source's final global validation and independent release verification stay.
"""
import fcntl
import hashlib
import importlib.metadata
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter
from protocol.strict import canonical,loads,sha256,fail,ProtocolError
from .storage import wire

ABI="mpkb-build-cache/1"
MAX_ENTRY=4*1024*1024

def code_key():
    root=Path(__file__).resolve().parents[1]
    files=[]
    for directory in ("core","protocol"):
        for p in sorted((root/directory).rglob("*")):
            if p.is_file() and (p.suffix in (".py",".json") or p.name=="requirements.txt"):
                files.append((p.relative_to(root).as_posix(),sha256(p.read_bytes())))
    libs={n:importlib.metadata.version(n) for n in ("jsonschema","referencing","rfc8785","jsonschema-specifications","rpds-py","attrs")}
    return sha256(canonical({"abi":ABI,"python":sys.version,"sqlite":sqlite3.sqlite_version,
                            "code":[list(x) for x in files],"dependencies":libs}))

def digest_file(path):
    with Path(path).open("rb") as stream:return "sha256:"+hashlib.file_digest(stream,"sha256").hexdigest()

def private_directory(path):
    path=Path(path)
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.is_symlink() or not path.is_dir():fail("invalid private cache directory")
    st=path.stat()
    if st.st_uid!=os.getuid() or st.st_mode&0o077:fail("cache must be private and owned by current user")
    return path

def disjoint_cache(cache,output,repo,manifest):
    if cache is None:return
    root=Path(cache).resolve()
    for p in (Path(output).resolve(),(Path(repo)/manifest).resolve().parent):
        if root==p or root in p.parents or p in root.parents:fail("cache must be separate from output and source data")

class BuildCache:
    def __init__(self,root,*,max_bytes=2*1024**3):
        if type(max_bytes) is not int or not 16*1024**2<=max_bytes<=32*1024**3:fail("cache size budget")
        self.root=Path(root);self.max_bytes=max_bytes;self.stats=Counter();self.db=None;self.fd=None
    def __enter__(self):
        private_directory(self.root)
        try:
            self.fd=os.open(self.root/"lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
            fcntl.flock(self.fd,fcntl.LOCK_EX)
            self.namespace=code_key()
            self.work=private_directory(self.root/"work")
            dbpath=self.root/"records.sqlite"
            if dbpath.is_symlink() or (dbpath.exists() and not dbpath.is_file()):fail("invalid cache DB")
            self.db=sqlite3.connect(dbpath)
            self.db.executescript("""
                PRAGMA journal_mode=DELETE;
                PRAGMA synchronous=NORMAL;
                PRAGMA cache_size=-8192;
                CREATE TABLE IF NOT EXISTS normalized(ns TEXT,kind TEXT,k TEXT,body BLOB NOT NULL,h TEXT NOT NULL,
                    PRIMARY KEY(ns,kind,k)) WITHOUT ROWID;
            """)
            page_size=self.db.execute("PRAGMA page_size").fetchone()[0]
            self.db.execute("PRAGMA max_page_count="+str(self.max_bytes//2//page_size))
            self.record_bytes=self.db.execute("SELECT coalesce(sum(length(body)+256),0) FROM normalized").fetchone()[0]
            self.work_bytes=sum(p.stat().st_size for p in self.work.rglob("*") if p.is_file() and not p.is_symlink())
            return self
        except BaseException:
            self.__exit__(*sys.exc_info())
            raise
    def __exit__(self,*exc):
        try:
            if self.db is not None:
                try:self.db.commit() if exc[0] is None else self.db.rollback()
                finally:self.db.close();self.db=None
        finally:
            if self.fd is not None:
                os.close(self.fd);self.fd=None
    def flush(self):
        if self.db is not None:self.db.commit()
    def normalize(self,kind,value,fn):
        # value has already passed strict JSON parsing of the source batch.
        k=sha256(wire(value))
        args=(self.namespace,kind,k)
        old=self.db.execute("SELECT body,h FROM normalized WHERE ns=? AND kind=? AND k=?",args).fetchone()
        if old:
            raw,h=old
            try:
                if len(raw)>MAX_ENTRY or sha256(raw)!=h:raise ValueError("cache corruption")
                result=loads(raw)
            except ValueError:
                self.stats["record_corrupt"]+=1
                self.db.execute("DELETE FROM normalized WHERE ns=? AND kind=? AND k=?",args)
            else:
                self.stats["record_hits"]+=1
                return result
        self.stats["record_misses"]+=1
        result=fn(value)
        raw=canonical(result)
        if len(raw)<=MAX_ENTRY and self.record_bytes+len(raw)+256<=self.max_bytes//2:
            try:
                self.db.execute("INSERT OR REPLACE INTO normalized VALUES (?,?,?,?,?)",(*args,raw,sha256(raw)))
                self.record_bytes+=len(raw)+256
            except sqlite3.OperationalError as e:
                if getattr(e,"sqlite_errorcode",None)!=sqlite3.SQLITE_FULL:raise
                self.stats["record_budget_skips"]+=1
                self.db.rollback()
        else:self.stats["record_budget_skips"]+=1
        return result
    def _entry(self,k):
        # Internal key already commits to compiler namespace and all inputs.
        if not isinstance(k,str) or len(k)!=71 or not k.startswith("sha256:") or any(c not in "0123456789abcdef" for c in k[7:]):
            fail("invalid work cache key")
        return self.work/k[7:]
    def restore_work(self,k,dest):
        entry=self._entry(k)
        if not entry.exists():
            self.stats["view_misses"]+=1;return None
        try:
            if entry.is_symlink() or not entry.is_dir():raise ValueError("cache entry path")
            paths=[entry/"meta.json",entry/"work.sqlite"]
            if any(p.is_symlink() or not p.is_file() for p in paths):raise ValueError("cache files")
            mp,db=paths
            if mp.stat().st_size>MAX_ENTRY or db.stat().st_size>self.max_bytes//2:raise ValueError("cache size")
            envelope=loads(mp.read_bytes())
            if envelope["key"]!=k or envelope["namespace"]!=self.namespace or sha256(canonical(envelope["meta"]))!=envelope["meta_hash"]:
                raise ValueError("cache metadata")
            shutil.copyfile(db,dest)
            if Path(dest).stat().st_size!=envelope["db_bytes"] or digest_file(dest)!=envelope["db_hash"]:
                raise ValueError("cache content")
            # SQLite file is a private trusted compiler-produced snapshot.
            # Verify structure before handing it to Work; never attach to a
            # source-provided or downloaded database.
            c=sqlite3.connect(dest)
            try:
                if c.execute("PRAGMA quick_check").fetchone()!=("ok",):raise ValueError("cache SQLite integrity")
                names={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if names!={"content","rows","events","entries","object_docs"}:raise ValueError("cache table layout")
            finally:c.close()
            self.stats["view_hits"]+=1
            return envelope["meta"]
        except (OSError,ValueError,KeyError,TypeError,sqlite3.DatabaseError):
            Path(dest).unlink(missing_ok=True)
            self.stats["view_corrupt"]+=1;self.stats["view_misses"]+=1
            return None
    def save_work(self,k,source,meta):
        entry=self._entry(k)
        if entry.exists():
            # Do not overwrite a cache snapshot (including an invalid one).
            # A damaged entry may be removed by clearing the private cache.
            return
        size=Path(source).stat().st_size
        mb=canonical(meta)
        if len(mb)>MAX_ENTRY//2 or self.work_bytes+size+len(mb)+1024>self.max_bytes//2:
            self.stats["view_budget_skips"]+=1;return
        with tempfile.TemporaryDirectory(prefix=".tmp-",dir=self.work) as tmp:
            p=Path(tmp)/"entry";p.mkdir(mode=0o700)
            dest=p/"work.sqlite";shutil.copyfile(source,dest)
            raw=canonical({"key":k,"namespace":self.namespace,"meta":meta,"meta_hash":sha256(mb),
                           "db_bytes":size,"db_hash":digest_file(dest)})
            (p/"meta.json").write_bytes(raw)
            p.rename(entry)
            self.work_bytes+=size+len(raw)
            self.stats["view_saved"]+=1
    def report(self):
        return {**dict(self.stats),"namespace":self.namespace,"record_bytes_estimate":self.record_bytes,
                "work_bytes":self.work_bytes,"budget_bytes":self.max_bytes}

def view_key(namespace,plan,prepared):
    """Same candidate set consumed by compile_view; no heuristic omissions."""
    h=hashlib.sha256()
    def add(value):
        raw=wire(value);h.update(len(raw).to_bytes(8,"big"));h.update(raw)
    add({"namespace":namespace,"plan":plan,"target":prepared["target"],"mods":prepared["mods"],
         "complete":prepared["complete"],"title":prepared["title"],"pack":prepared["pack"],
         "impacted":sorted(prepared["impacted"]),"coverage":prepared["coverage"]})
    for name in ("base","selected_overrides"):
        add(name);add(len(prepared[name]))
        for r in prepared[name]:add(r)
    return "sha256:"+h.hexdigest()
