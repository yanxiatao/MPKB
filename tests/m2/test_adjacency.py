import tempfile
import unittest
from pathlib import Path
from core.adjacency import workspace, logical_view, merkle
from core.build import build_view, RULES
from core.storage import Store, ContentWriter
from fixtures.synthetic import ref
from tools.benchmark import make_view
from protocol.strict import loads

class ObjectIndexTests(unittest.TestCase):
    def test_logical_hash_boundary(self):
        hashes=["sha256:"+format(i,"064x") for i in range(1025)]
        root=merkle(iter(hashes),"view-rows")
        self.assertEqual(root["count"],1025)
        self.assertNotEqual(root["hash"],merkle(hashes[:-1],"view-rows")["hash"])
        self.assertEqual(merkle([],"view-rows")["count"],0)
        self.assertEqual(logical_view({"title":"x"},hashes,RULES),logical_view({"title":"x"},iter(hashes),RULES))
    def test_factorized_names_and_positions(self):
        v=make_view(0,30)
        pairs=list(v["rows"])
        s,c=pairs[2]
        p=c["payload"]
        p["inputs"].append(dict(p["inputs"][0]))
        with workspace() as w:
            w.load(pairs);w.extract()
            rows=list(w.db.execute("SELECT dir,target,m FROM events WHERE root='object' AND dir='recipe_input'"))
            import json
            # Repeated input references still preserve both participant positions.
            groups={}
            for _,target,m in rows:
                if m!=b"null":groups.setdefault(target,[]).append(json.loads(m))
            self.assertTrue(any({x["position"] for x in m}>={0,1} for m in groups.values()))
            n=w.db.execute("SELECT count(*) FROM events WHERE root='name' AND dir='object'").fetchone()[0]
            self.assertLess(n,100)
    def test_sparse_object_and_buckets(self):
        with tempfile.TemporaryDirectory() as tmp:
            st=Store(tmp)
            v=build_view(st,ContentWriter(st),make_view(0,30),"benchmark")
            m=loads((Path(tmp)/v["manifest"]["path"]).read_bytes())
            self.assertEqual(set(m["indexes"]),{"object","name","identity"})
            sm=loads((Path(tmp)/m["summary_map"]["path"]).read_bytes())
            self.assertEqual(sum(p["count"] for pages in sm["buckets"].values() for p in pages),30)
            self.assertTrue(all(p["locator"]["bytes"]<=96*1024 for pages in sm["buckets"].values() for p in pages))

    def test_semantic_readback_rejects_validly_hashed_missing_key(self):
        from core.index_verify import verify_view
        from core.publish import checked
        from protocol.strict import ProtocolError
        with tempfile.TemporaryDirectory() as tmp:
            st=Store(tmp)
            view=build_view(st,ContentWriter(st),make_view(0,30),"benchmark")
            m=loads((Path(tmp)/view["manifest"]["path"]).read_bytes())
            self.assertTrue(verify_view(Path(tmp),m,st.assets,checked,RULES))
            leaf=loads((Path(tmp)/m["indexes"]["object"]["path"]).read_bytes())
            self.assertEqual(leaf["format"],"mpkb-object-leaf/2")
            leaf["entries"].pop()
            m["indexes"]["object"]=st.block("index/object",leaf,"index",512*1024)
            with self.assertRaises(ProtocolError):
                verify_view(Path(tmp),m,st.assets,checked,RULES)

    def test_local_dictionary_roundtrip_and_corruption(self):
        from core.packing import packed_entries,Decoder
        from core.storage import wire
        from protocol.strict import ProtocolError
        sample=[[ref("steel"),{"role":"consumes","amount":"2","position":0}],
                [-1,-2,-3],[-2,[0,1]],{},[True,False,None,1,-4],
                {"__proto__":{"registry":"minecraft:item"},"kind":"resource"}]
        p=loads(wire(packed_entries("test",sample)))
        d=Decoder(p)
        self.assertEqual([d.decode(e) for e in p["entries"]],sample)
        for bad in [[-1,10000],[-2,1],[-3],[-999999,0]]:
            with self.assertRaises(ProtocolError):d.decode(bad)
        from core.documents import anchor_id
        self.assertEqual(len(anchor_id("r","a"*64)),45)
        self.assertNotEqual(anchor_id("r","a"*64),anchor_id("r","a"*63+"b"))

    def test_compact_summary_hash_and_position(self):
        from core.documents import compact_hash,expand_hash,summary_document
        from protocol.strict import ProtocolError
        for h in ("0"*64,"a"*64,"f"*64):
            self.assertEqual(expand_hash(compact_hash(h)),h)
        with self.assertRaises(ProtocolError):expand_hash("A"*42+"B")
        with self.assertRaises(ProtocolError):summary_document("docs/x/"+"a"*64+"/index.html","b"*64,0)
        with self.assertRaises(ProtocolError):summary_document("docs/x/"+"a"*64+"/index.html","a"*64,-1)
        self.assertEqual(summary_document("docs/x/"+"a"*64+"/index.html","a"*64,2),"docs/x/"+"a"*64+"/summary/00002.html")
    def test_content_hash_cache_does_not_skip_type_validation(self):
        from core.storage import wire
        from protocol.strict import ProtocolError,digest
        with tempfile.TemporaryDirectory() as tmp:
            writer=ContentWriter(Store(tmp))
            value={"values":[1,2,3]}
            self.assertEqual(writer.content_hash(value,wire(value)),digest("content",value))
            self.assertEqual(writer.content_hash(value,wire(value)),digest("content",value))
            self.assertEqual(writer.hash_hits,1)
            invalid={"values":(1,2,3)}
            with self.assertRaises(ProtocolError):writer.content_hash(invalid,wire(invalid))
