import gzip
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from fixtures.synthetic import make,record,ref
from core.effective import compile_view
from core.adjacency import workspace
from protocol.compose import compose
from protocol.model import normalize_record
from tools.installed_resources import Installed
from tools.gtnh_export_benchmark import Words,ref as export_ref,decimal,source_id,decode_source_id,DiskRecords

class CaptureTests(unittest.TestCase):
    def test_unresolved_base_retained_but_not_positive(self):
        source,plans=make()
        plan=next(p for p in plans if p["kind"]=="pack")
        env=source["catalog"]["packs"][0]["environment"]
        target={k:env[k] for k in ("minecraft","loader","pack","version")}
        symbol=ref("unknown");del symbol["provider"]
        r=record("unresolved","mpkb:entity",{"resource":symbol,"name":"Unresolved item"},target)
        original=normalize_record(r)
        v=compose([r],[],target)
        self.assertEqual(len(v["rows"]),1)
        self.assertEqual(v["rows"][0]["state"],"unresolved")
        self.assertEqual(v["rows"][0]["record"],original)
        self.assertEqual(v["rows"][0]["resolution"],["provider"])
        # An explicitly different target still must not leak this record.
        self.assertEqual(compose([r],[],{**target,"version":"different"})["rows"],[])
        source["knowledge"]=[r];source["overrides"]=[]
        view=compile_view(source,plan)
        self.assertEqual(len(view["rows"]),1)
        sem,c=view["rows"][0]
        self.assertEqual(sem["applicability"],"unknown")
        self.assertEqual(sem["slot"],original["slot"])
        self.assertEqual(view["diagnostics"],[{"kind":"unresolved_base_count","domain":r["domain"],"reasons":["provider"],"count":1}])
        with workspace() as w:
            w.load(view["rows"]);w.extract()
            directions=[x[0] for x in w.db.execute("SELECT dir FROM events WHERE root='object'")]
            self.assertNotIn("recipe_input",directions)
            self.assertIn("subject",directions)
            self.assertEqual(w.db.execute("SELECT count(*) FROM events WHERE root='identity'").fetchone()[0],2)
    def test_actual_jar_resource_reader_fixture(self):
        with TemporaryDirectory() as d:
            root=Path(d);mods=root/"mods";mods.mkdir()
            with ZipFile(mods/"fixture.jar","w") as z:
                z.writestr("assets/example/lang/en_us.json",json.dumps({"item.example.foo":"Foo"}))
                z.writestr("data/example/recipes/foo.json",json.dumps({"type":"minecraft:crafting_shapeless","ingredients":[{"item":"minecraft:stick"}],"result":{"item":"example:foo"}}))
                z.writestr("data/example/tags/items/foo.json",json.dumps({"values":["example:foo"]}))
                z.writestr("data/example/recipes/../../bad.json","{}")
                z.writestr("SomeClass.class",b"not executed")
            e=Installed("atm9",mods,"fixture").scan()
            self.assertEqual(e.counts["jars"],1)
            self.assertEqual(e.counts["rows_recipe_projection"],1)
            self.assertEqual(e.counts["rows_tag_projection"],1)
            self.assertEqual(e.counts["rows_names"],1)
            self.assertEqual(e.issues["jar_entry_rejected"],1)
            self.assertTrue(all(r["claim_kind"]=="declaration" for r,_ in e.records))
            self.assertTrue(all(r["evidence"][0]["source"].startswith("jar:sha256:") for r,_ in e.records))
    def test_export_words_bounds_and_case_identity(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"data.bin"
            p.write_bytes(gzip.compress(struct.pack("<10i",5,8,8,8,8,8,8,8,1,99)))
            w=Words(p,pinned=False)
            self.assertEqual(w.array(1),(99,))
            with self.assertRaises(ValueError):w.pointer(9)
            with self.assertRaises(ValueError):w.i(-1)
            with self.assertRaises(ValueError):Words(p)
        self.assertNotEqual(export_ref("item","i:IC2:item:0"),export_ref("item","i:ic2:item:0"))
        self.assertEqual(decimal(25,100),"0.25")

    def test_compact_source_identity_and_spool(self):
        cases=["i:IC2:itemCellEmpty:0","i:ic2:itemCellEmpty:0","i:ic2:item_celleMpty:0","i:_49:abc/def:0","f:测试:fluid"]
        ids=[source_id(x) for x in cases]
        self.assertEqual(len(set(ids)),len(cases))
        self.assertEqual([decode_source_id(x) for x in ids],cases)
        long="i:"+"A_"*200
        self.assertTrue(source_id(long).startswith("mpkb:h/"))
        self.assertLessEqual(len(source_id(long)),240)
        with self.assertRaises(ValueError):decode_source_id(source_id(long))
        with TemporaryDirectory() as d:
            records=DiskRecords(Path(d)/"records.sqlite")
            try:
                rows=[({"id":"a","payload":{"ordered":[1,2],"name":"中文"}},True),({"id":"b"},False)]
                for r in rows:records.append(r)
                self.assertEqual(len(records),2)
                self.assertEqual(list(records),rows)
                self.assertEqual(list(records),rows)
            finally:records.close()
