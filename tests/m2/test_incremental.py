"""Cache reuse never replaces final source and release validation."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from core.build import build
from core.cache import BuildCache,disjoint_cache
from core.effective import compile_view
from core.publish import verify,pointer
from core.source import open_source
from fixtures.synthetic import make,write
from protocol.strict import canonical,sha256,ProtocolError
from tests.m2.test_core import git,commit

class IncrementalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.repo=self.root/"repo";self.repo.mkdir()
        git(self.repo,"init","-q");git(self.repo,"config","user.name","test");git(self.repo,"config","user.email","test@example.org")
        self.cache=self.root/"cache"
    def run_build(self,sha,name,use_cache=True):
        out=self.root/name
        if use_cache:
            with BuildCache(self.cache) as c:
                current=build(self.repo,sha,out,cache=c)
                stats=c.report()
        else:current=build(self.repo,sha,out);stats={}
        release,assets=verify(out)
        return current,release,assets,stats
    def test_exact_reuse_and_pack_update(self):
        a=commit(self.repo)
        old=self.run_build(a,"a")
        self.assertEqual(old[3]["view_misses"],4)
        with patch("core.build.compile_view",wraps=compile_view) as calls:
            warm=self.run_build(a,"warm")
            self.assertEqual(calls.call_count,0)
        self.assertEqual(old[:3],warm[:3])
        self.assertEqual(warm[3]["view_hits"],4)
        self.assertEqual(warm[3].get("record_misses",0),0)
        b=commit(self.repo,"6")
        with patch("core.build.compile_view",wraps=compile_view) as calls:
            updated=self.run_build(b,"cached-b")
            self.assertEqual(calls.call_count,1)
        self.assertEqual(updated[3]["view_hits"],3)
        self.assertGreater(updated[3]["record_hits"],0)
        self.assertEqual(updated[:3],self.run_build(b,"cold-b",False)[:3])
        c=commit(self.repo,"6","2.1")
        updated_version=self.run_build(c,"cached-version")
        self.assertEqual(updated_version[3]["view_hits"],3)
        self.assertEqual(updated_version[:3],self.run_build(c,"cold-version",False)[:3])
        # A new target is not the old pack view just because content matches.
        before=next(v for v in updated[1]["views"] if v["plan_id"]=="pack-a")
        after=next(v for v in updated_version[1]["views"] if v["plan_id"]=="pack-a")
        self.assertNotEqual(before["view_id"],after["view_id"])
    def test_corrupt_cache_rebuild_and_rule_namespace(self):
        a=commit(self.repo);old=self.run_build(a,"a")
        with BuildCache(self.cache) as c:
            c.db.execute("UPDATE normalized SET body=?",(b'{}',))
            c.db.commit()
            for p in c.work.glob("*/work.sqlite"):
                raw=p.read_bytes();p.write_bytes(bytes([raw[0]^1])+raw[1:])
        rebuilt=self.run_build(a,"rebuilt")
        self.assertEqual(old[:3],rebuilt[:3])
        self.assertGreater(rebuilt[3]["record_corrupt"],0)
        self.assertEqual(rebuilt[3]["view_corrupt"],4)
        with patch("core.cache.code_key",return_value=sha256(b"different compiler ABI")):
            changed=self.run_build(a,"changed-rules")
        self.assertEqual(changed[3]["view_misses"],4)
        self.assertEqual(changed[3].get("record_hits",0),0)
        self.assertEqual(old[:3],changed[:3])
    def test_global_duplicate_checks_even_with_hits(self):
        a=commit(self.repo)
        self.run_build(a,"a")
        base=self.repo/"knowledge"
        raw=(base/"batch.json").read_bytes()
        from protocol.strict import loads
        manifest=loads((base/"manifest.json").read_bytes())
        (base/"duplicate.json").write_bytes(raw)
        manifest["batches"].append({"path":"knowledge/duplicate.json","sha256":sha256(raw)})
        (base/"manifest.json").write_bytes(canonical(manifest))
        git(self.repo,"add","knowledge");git(self.repo,"commit","-qm","duplicate cached batch")
        bad=git(self.repo,"rev-parse","HEAD")
        with BuildCache(self.cache) as c:
            with self.assertRaises(ProtocolError):build(self.repo,bad,self.root/"bad",cache=c)
            self.assertGreater(c.stats["record_hits"],0)
        self.assertFalse((self.root/"bad"/"current.json").exists())
    def test_cache_path_overlap(self):
        for p in (self.repo/"knowledge",self.root/"stage",self.root):
            with self.assertRaises(ProtocolError):disjoint_cache(p,self.root/"stage",self.repo,"knowledge/manifest.json")
