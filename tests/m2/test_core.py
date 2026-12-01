import unittest
import tempfile
from pathlib import Path
import subprocess
from copy import deepcopy
import threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from protocol.strict import canonical,loads,sha256,ProtocolError
from core.source import load_source,propose
from core.build import build,join_partitions
from core.publish import publish,rollback,verify,pointer,refresh_catalog
from core.interop import refresh
from core.effective import compile_view
from fixtures.synthetic import make,write,PACK

def git(path,*args):
    return subprocess.check_output(["git","-C",str(path),*args],stderr=subprocess.STDOUT).decode().strip()
def commit(path,amount="4",version="2.0"):
    write(path,"synthetic-a",amount,version)
    git(path,"add","knowledge")
    git(path,"commit","-qm","synthetic source "+amount+" "+version)
    return git(path,"rev-parse","HEAD")

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

class M2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.base=Path(cls.tmp.name)
        cls.repo=cls.base/"repo";cls.repo.mkdir()
        git(cls.repo,"init","-q");git(cls.repo,"config","user.email","test@example.org");git(cls.repo,"config","user.name","test")
        cls.a=commit(cls.repo)
        cls.b=commit(cls.repo,"6")
        cls.stage_a=cls.base/"stage-a";cls.stage_b=cls.base/"stage-b"
        build(cls.repo,cls.a,cls.stage_a)
        build(cls.repo,cls.b,cls.stage_b)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_fixed_git_and_prestate(self):
        a,plans,prov=load_source(self.repo,self.a)
        b,_,_=load_source(self.repo,self.b)
        self.assertEqual(prov["knowledge_commit"],self.a)
        self.assertNotEqual(a["overrides"],b["overrides"])
        with self.assertRaises(ProtocolError):load_source(self.repo,"HEAD")
        candidate=self.base/"proposal.json"
        result=propose(self.repo,self.b,self.repo/"knowledge/batch.json",candidate)
        self.assertFalse(result["accepted"])
        self.assertEqual(sha256(candidate.read_bytes()),result["sha256"])
        with self.assertRaises(ProtocolError):propose(self.repo,self.a,self.repo/"knowledge/batch.json",self.base/"bad-proposal.json")

    def test_effective_and_unknown(self):
        s,p,_=load_source(self.repo,self.a)
        v=compile_view(s,next(x for x in p if x["kind"]=="pack"))
        self.assertEqual(v["diagnostics"],[])
        selected=[(r,c) for r,c in v["rows"] if c["type"]=="minecraft:recipe" and r["state"]=="selected"]
        self.assertEqual(len(selected),2)
        self.assertIn("4",[c["payload"]["inputs"][0]["amount"] for r,c in selected])
        self.assertTrue(all(r["applicability"]=="statically_resolved" for r,c in selected))
        self.assertEqual(sum(r["state"]=="masked" for r,c in v["rows"]),1)
        self.assertFalse(compile_view(s,next(x for x in p if x["id"]=="vanilla-1-16"))["rows"])
        plan=deepcopy(next(x for x in p if x["kind"]=="pack"));plan["input_hash"]=sha256(b"changed")
        stale=compile_view(s,plan)
        self.assertFalse(any(r["applicability"]=="statically_resolved" for r,c in stale["rows"]))
    def test_determinism_partitions(self):
        stage=self.base/"determinism";build(self.repo,self.a,stage)
        self.assertEqual(pointer(stage),pointer(self.stage_a))
        a=self.base/"part1";b=self.base/"part2";out=self.base/"joined"
        build(self.repo,self.a,a,selected=["pack-a","mod-1-12"])
        build(self.repo,self.a,b,selected=["vanilla-1-12","vanilla-1-16"])
        join_partitions([a,b],out)
        r,_=verify(out);full,_=verify(stage)
        self.assertEqual([(v["plan_id"],v["view_id"],v["manifest"]) for v in r["views"]],[(v["plan_id"],v["view_id"],v["manifest"]) for v in full["views"]])
        with self.assertRaises(ProtocolError):join_partitions([a],self.base/"incomplete")
    def test_publication_rollback_and_race(self):
        root=self.base/"public";archive=self.base/"archive"
        a=publish(self.stage_a,root,archive)
        with self.assertRaises(ProtocolError):publish(self.stage_b,root,archive,expected=a["release_id"],max_files=1)
        self.assertEqual(pointer(root),a)
        with self.assertRaises(ProtocolError):publish(self.stage_b,root,archive,expected=a["release_id"],fail_before_switch=True)
        self.assertEqual(pointer(root),a)
        b=publish(self.stage_b,root,archive,expected=a["release_id"])
        self.assertNotEqual(a,b)
        verify(root,a)
        with self.assertRaises(ProtocolError):refresh_catalog(root,a["release_id"],[])
        release,assets=verify(root,a)
        _,current_assets=verify(root,b)
        # Simulate old paths being cold, after online support has ended.
        for path in set(assets)-set(current_assets):
            (root/path).unlink()
        with self.assertRaises(ProtocolError):verify(root,a)
        self.assertEqual(rollback(root,archive,a["release_id"],expected=b["release_id"]),a)
        verify(root,a)
    def test_retained_upload_snapshot_and_cold_restore(self):
        from core.retention import prepare_pages,read_history,HISTORY
        from core.capacity import pages_capacity
        archive=self.base/"retention-archive";ra=self.base/"retention-local-a";rb=self.base/"retention-local-b"
        a=publish(self.stage_a,ra,archive)
        # Use fresh local roots to avoid growing a public scratch directory.
        b=publish(self.stage_b,rb,archive)
        aid,bid=a["release_id"],b["release_id"]
        self.assertEqual(read_history(archive,a["instance_id"]),[aid,bid])
        _,ac=verify(ra,a);_,bc=verify(rb,b)
        self.assertTrue(set(ac)-set(bc))
        frontend=self.base/"retention-frontend";frontend.mkdir()
        (frontend/"index.html").write_text("Rspress home")
        (frontend/"assets").mkdir();(frontend/"assets"/"site.js").write_text("/* test */")
        target=self.base/"retention-latest"
        report=prepare_pages(rb,archive,target,online_releases=1,frontend=frontend,expected=bid)
        self.assertEqual(report["online_releases"],[bid])
        self.assertEqual(report["cold_only_known_releases"],[aid])
        self.assertEqual(pointer(target),b)
        self.assertEqual((target/"index.html").read_text(),"Rspress home")
        self.assertTrue((target/"assets"/"site.js").is_file())
        self.assertEqual(report["capacity"],pages_capacity(target))
        self.assertTrue(all(not (target/p).exists() for p in set(ac)-set(bc)))
        self.assertFalse((target/HISTORY).exists())
        verify(target,b)
        with self.assertRaises(ProtocolError):verify(target,a)
        # Archive is not pruned, and explicit pins override the count.
        verify(archive/aid[7:],a)
        keep=self.base/"retention-pinned"
        kept=prepare_pages(rb,archive,keep,online_releases=1,protected=[aid])
        self.assertEqual(kept["online_releases"],[bid,aid])
        verify(keep,a);verify(keep,b)
        self.assertGreater(kept["capacity"]["files"],report["capacity"]["files"]-1)
        default=self.base/"retention-default"
        self.assertEqual(prepare_pages(rb,archive,default)["online_releases"],[bid,aid])
        # Failure never publishes a partial output or changes the archive/root.
        failed=self.base/"retention-too-small"
        with self.assertRaises(ProtocolError):prepare_pages(rb,archive,failed,max_files=1,reserve_files=0)
        self.assertFalse(failed.exists())
        with self.assertRaises(ProtocolError):prepare_pages(rb,archive,target)
        with self.assertRaises(ProtocolError):prepare_pages(rb,archive,failed,expected=aid)
        (frontend/"mpkb.json").write_text("{}")
        with self.assertRaises(ProtocolError):prepare_pages(rb,archive,failed,frontend=frontend)
        self.assertFalse(failed.exists())
        # Archive corruption is rejected even if the older public root still exists.
        oldfile=archive/aid[7:]/next(iter(set(ac)-set(bc)))
        oldraw=oldfile.read_bytes();oldfile.write_bytes(oldraw+b"corrupt")
        try:
            with self.assertRaises(ProtocolError):prepare_pages(rb,archive,failed)
            self.assertFalse(failed.exists())
        finally:oldfile.write_bytes(oldraw)
        self.assertEqual(pointer(rb),b)
        # Restore a cold-only release to a new root without relying on old public files.
        restored=self.base/"retention-restored"
        self.assertEqual(rollback(restored,archive,aid),a)
        self.assertEqual(read_history(archive,a["instance_id"]),[bid,aid])
        self.assertEqual(prepare_pages(restored,archive,self.base/"retention-rollback-upload")["online_releases"],[aid,bid])
        with self.assertRaises(ProtocolError):prepare_pages(rb,archive,failed)
        verify(restored,a)

    def test_catalog_refresh_and_offline(self):
        root=self.base/"peer-local";archive=self.base/"peer-local-archive"
        a=publish(self.stage_a,root,archive)
        stage=self.base/"peer-stage";remote=self.base/"peer-remote"
        build(self.repo,self.b,stage,instance="synthetic-b")
        publish(stage,remote,self.base/"peer-archive")
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=remote))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        endpoint="http://127.0.0.1:"+str(server.server_port)+"/mpkb.json"
        peers=[{"instance_id":"synthetic-b","endpoint":endpoint}]
        try:
            c=refresh(root,peers,allow_loopback=True)
            self.assertEqual(len(c["packs"]),2)
            self.assertEqual(pointer(root),a)
            with self.assertRaises(ProtocolError):refresh(root,[{"instance_id":"synthetic-a","endpoint":endpoint}],allow_loopback=True)
        finally:server.shutdown();server.server_close();thread.join()
        c=refresh(root,peers,allow_loopback=True)
        self.assertTrue(c["incomplete"]);self.assertEqual(len(c["packs"]),1)
        verify(root)
    def test_navigation_uses_actual_relative_link_bytes(self):
        from core.documents import navigation
        from core.storage import Store
        store=Store(self.base/"nav-packing")
        root="docs/pack-test/"+("a"*64)
        doc={"root":root,"index":root+"/index.html","current":"views-current/pack-test/index.html","context":"Synthetic context"}
        # 600 links with full revision prefixes, but short relative hrefs.
        entries={"name":[("item-"+str(i).zfill(5),root+"/summary/00001.html#r-"+format(i,"064x")) for i in range(600)]}
        navigation(store,doc,{"unknown_domains":[]},entries)
        paths=[p for p in store.assets if "/nav/name/" in p]
        self.assertEqual(len(paths),1)
        self.assertEqual(sum((store.root/p).read_text().count("<li>") for p in paths),600)
        for path in paths:
            html=(store.root/path).read_text()
            self.assertLessEqual(html.count("<li>"),1024)
            self.assertIn("../../summary/00001.html#r-",html)
            from core.documents import HTML_HARD
            self.assertLessEqual(len(html.encode()),HTML_HARD)

    def test_shared_content_and_packed_rows(self):
        from core.storage import Store,ContentWriter,write_rows
        from core.build import build_view
        from tools.benchmark import make_view
        from collections import Counter
        store=Store(self.base/"shared-physical")
        writer=ContentWriter(store)
        first=build_view(store,writer,make_view(0,50),"benchmark")
        old=set(writer.locators)
        second=build_view(store,writer,make_view(1,50),"benchmark")
        self.assertEqual(len(old),50)
        self.assertEqual(len(writer.locators),55)
        self.assertTrue(old<=set(writer.locators))
        self.assertNotEqual(first["view_id"],second["view_id"])
        packed=[loads((store.root/p).read_bytes()) for p in store.assets if p.startswith("data/rows/")]
        self.assertTrue(packed and all(p["format"]=="mpkb-rows/3" for p in packed))
        # Semantic hash after lossless expansion must be exactly the same.
        from protocol.strict import digest
        from core.data_codec import DataDecoder,row_entry
        for page in packed:
            decoder=DataDecoder(page)
            for i in range(len(page["rows"])):
                r=row_entry(page,decoder,i)
                self.assertEqual(r["row_hash"],digest("effective-row",{"semantic":r["semantic"],"content_hash":r["content_hash"]}))
                self.assertIn(r["content"]["block"]["path"],store.assets)
        self.assertTrue(any(p.startswith("index/summary/") for p in store.assets))
        m=loads((store.root/first["manifest"]["path"]).read_bytes())
        self.assertEqual(set(m["indexes"]),{"object","name","identity"})
        self.assertEqual(m["format"],"mpkb-view/4")

    def test_html_links_and_escaping(self):
        r,assets=verify(self.stage_a)
        v=next(v for v in r["views"] if v["kind"]=="pack")
        import re
        from urllib.parse import urlsplit
        from html import unescape
        from pathlib import PurePosixPath
        import posixpath
        pages=[p for p in assets if p.endswith(".html") and p.startswith("docs/pack-a/")]
        text="".join((self.stage_a/p).read_text() for p in pages)
        self.assertIn("consumes 4",text)
        self.assertIn("屏蔽候选",text)
        self.assertIn("钢锭",text)
        self.assertNotIn("<script",text)
        for path in pages:
            for href in re.findall(r'href="([^"]+)"',(self.stage_a/path).read_text()):
                href=unescape(href);u=urlsplit(href)
                if u.scheme:continue
                dest=posixpath.normpath(posixpath.join(posixpath.dirname(path),u.path)) if u.path else path
                if dest.startswith("views-current/"):continue
                self.assertIn(dest,assets)
                if u.fragment:self.assertIn('id="'+u.fragment+'"',(self.stage_a/dest).read_text())

    def test_publish_and_snapshot_recheck_copied_bytes(self):
        from unittest.mock import patch
        from core import publish as publish_module
        import importlib
        p=importlib.import_module("core.publish")
        from core.retention import prepare_pages
        root=self.base/"copy-integrity-public";archive=self.base/"copy-integrity-archive"
        original=p.atomic
        def corrupt_public(dest,path,raw):
            original(dest,path,raw)
            if Path(dest)==root and path.startswith("data/content/"):
                q=root/path;value=q.read_bytes()
                q.write_bytes(bytes([value[0]^1])+value[1:])
        with patch.object(p,"atomic",side_effect=corrupt_public):
            with self.assertRaises(ProtocolError):publish(self.stage_a,root,archive)
        self.assertIsNone(pointer(root))
        # An existing corrupt immutable asset must not be silently overwritten.
        with self.assertRaises(ProtocolError):publish(self.stage_a,root,archive)
        import shutil
        shutil.rmtree(root)
        a=publish(self.stage_a,root,archive)
        verify(root,a)
        target=self.base/"copy-integrity-upload"
        original_write=Path.write_bytes
        def corrupt_snapshot(path,raw):
            if ".mpkb-upload-" in str(path) and "/data/content/" in path.as_posix():
                raw=bytes([raw[0]^1])+raw[1:]
            return original_write(path,raw)
        with patch.object(Path,"write_bytes",corrupt_snapshot):
            with self.assertRaises(ProtocolError):prepare_pages(root,archive,target,online_releases=1)
        self.assertFalse(target.exists())
        self.assertEqual(pointer(root),a)
        prepare_pages(root,archive,target,online_releases=1)
        verify(target,a)

if __name__=="__main__":unittest.main()
