import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from protocol.strict import canonical,sha256,ProtocolError
from protocol.model import content_hash
from protocol.compose import compose
from core.source import open_source,load_source
from core.effective import compile_view
from core.build import build
from core.publish import verify
from fixtures.synthetic import make,record,ref,MC,PACK
from tests.m2.test_core import git

class BatchedSourceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.repo=self.root/"repo";self.repo.mkdir()
        git(self.repo,"init","-q");git(self.repo,"config","user.name","test");git(self.repo,"config","user.email","test@example.org")
    def tearDown(self):self.tmp.cleanup()
    def write(self,batches,catalog,plans):
        d=self.repo/"knowledge";d.mkdir(exist_ok=True)
        (d/"catalog.json").write_bytes(canonical(catalog))
        (d/"views.json").write_bytes(canonical(plans))
        entries=[]
        for i,b in enumerate(batches):
            name="batch-"+str(i)+".json";raw=canonical(b)
            (d/name).write_bytes(raw);entries.append({"path":"knowledge/"+name,"sha256":sha256(raw)})
        (d/"manifest.json").write_bytes(canonical({"format":"mpkb-source-manifest/1","catalog":"knowledge/catalog.json","views":"knowledge/views.json","batches":entries}))
        git(self.repo,"add","knowledge");git(self.repo,"commit","-qm","test source")
        return git(self.repo,"rev-parse","HEAD")
    def batch(self,records,overrides=(),coverage=()):
        return {"knowledge":list(records),"overrides":list(overrides),"coverage":list(coverage)}
    def test_forward_references_and_cross_batch_duplicates(self):
        s,p=make()
        ext=deepcopy(s["knowledge"][-1])
        ext["payload"]["subjects"]=[{"kind":"knowledge","id":s["knowledge"][0]["id"],"declared_scope":{}}]
        batches=[self.batch([ext]),self.batch(s["knowledge"][:-1],s["overrides"])]
        commit=self.write(batches,s["catalog"],p)
        with open_source(self.repo,commit) as (loaded,plans,_):
            self.assertEqual(len(loaded["knowledge"]),len(s["knowledge"]))
            self.assertEqual(len(list(loaded["knowledge"])),len(s["knowledge"]))
        bad=self.write(batches+[self.batch([s["knowledge"][0]])],s["catalog"],p)
        with self.assertRaises(ProtocolError):load_source(self.repo,bad)
        ext["payload"]["subjects"][0]["id"]="mpkb:synthetic/recipe/absent"
        bad=self.write([self.batch([ext]),batches[1]],s["catalog"],p)
        with self.assertRaises(ProtocolError):load_source(self.repo,bad)
    def test_replacement_collision_across_batch_order(self):
        s,p=make()
        replacement=deepcopy(s["overrides"][0]["record"])
        replacement["payload"]["processing_ticks"]+=1
        for batches in ([self.batch([],s["overrides"]),self.batch(s["knowledge"]+[replacement])],
                        [self.batch(s["knowledge"]+[replacement]),self.batch([],s["overrides"])]):
            commit=self.write(batches,s["catalog"],p)
            with self.assertRaises(ProtocolError):load_source(self.repo,commit)
    def test_compile_once_and_identical_fixed_manifest(self):
        s,p=make();commit=self.write([self.batch(s["knowledge"][:3]),self.batch(s["knowledge"][3:],s["overrides"])],s["catalog"],p)
        with patch("core.build.compile_view",wraps=compile_view) as compiled:
            out=build(self.repo,commit,self.root/"stage")
            self.assertEqual(compiled.call_count,len(p))
        release,_=verify(self.root/"stage")
        self.assertEqual(len(release["views"]),len(p))
        source,plans,_=load_source(self.repo,commit)
        # Materialized convenience data is mutable and is not a trust marker.
        with open_source(self.repo,commit) as (validated,_,__):
            for plan in plans:
                expected=compile_view(source,plan)
                actual=compile_view(validated,plan)
                self.assertEqual(expected,actual)
                stream=compile_view(validated,plan,stream=True)
                self.assertEqual(sorted(stream["rows"],key=lambda x:canonical(list(x))),
                                 sorted(expected["rows"],key=lambda x:canonical(list(x))))
    def test_source_benchmark_smoke(self):
        from tools.benchmark_source import run
        r=run(21,10)
        self.assertEqual(r["source_rows"],21)
        self.assertEqual(r["effective_rows"],21)
        self.assertEqual(r["batches"],3)
        self.assertTrue(r["published"])
