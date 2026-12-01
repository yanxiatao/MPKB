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
            self.assertTrue(all(p["locator"]["bytes"]<=256*1024 for pages in sm["buckets"].values() for p in pages))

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

    def test_relation_continuations_share_physical_page(self):
        from core.adjacency import RelationDocs
        from core.documents import visible_size,HTML_HARD,VISIBLE_HARD
        with tempfile.TemporaryDirectory() as tmp:
            st=Store(tmp)
            root="docs/test/"+"a"*64
            doc={"root":root,"index":root+"/index.html","current":"views-current/test/index.html","context":"Test"}
            rd=RelationDocs(st,doc)
            # Several unrelated objects share one file but retain distinct fixed anchors.
            addresses=[rd.add("o-"+str(i),"object "+str(i),["<li>entry</li>"]*20) for i in range(10)]
            rd.flush()
            self.assertEqual(len(set(p for p,_ in addresses)),1)
            self.assertEqual(len(set(a for _,a in addresses)),10)
            for path,anchor in addresses:
                body=(st.root/path).read_text()
                self.assertIn('id="'+anchor+'"',body)
                self.assertLessEqual(len(body.encode()),HTML_HARD)
                self.assertLessEqual(visible_size(body.split("<main>",1)[1].split("</main>",1)[0]),VISIBLE_HARD)
    def test_capacity_counts_complete_upload_tree(self):
        from core.capacity import pages_capacity
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"index.html").write_text("ok")
            (root/".hidden").write_text("metadata")
            (root/"data").mkdir()
            (root/"data"/"asset.json").write_text("{}")
            stats=pages_capacity(root,max_files=4,reserve_files=2)
            self.assertEqual(stats["files"],3)
            self.assertTrue(stats["within_platform_limits"])
            self.assertFalse(stats["fits_reserved_budget"])
            self.assertEqual(stats["remaining_files"],1)
            stats=pages_capacity(root,max_files=2,reserve_files=0)
            self.assertFalse(stats["within_platform_limits"])
            from protocol.strict import ProtocolError
            (root/"symlink").symlink_to(root/"index.html")
            with self.assertRaises(ProtocolError):pages_capacity(root)

    def test_evidence_reuse_and_navigation_remain_plain_html(self):
        from core.documents import documents,visible_size,HTML_HARD,VISIBLE_HARD,summary
        from protocol.strict import digest
        import re
        with tempfile.TemporaryDirectory() as tmp:
            st=Store(tmp)
            view=make_view(0,10)
            rows=[]
            for i,(s,c) in enumerate(view["rows"]):
                s["evidence"]=[{"method":"static_model","source":"source/"+"long-path/"*12+"data.json","relation":"supports"}]
                h=digest("effective-row",{"semantic":s,"content_hash":digest("content",c)})
                rows.append({"row_hash":h,"semantic":s,"content":c,"summary":summary(s,c)})
            doc=documents(st,view,rows,"a"*64,"test")
            self.assertEqual(len(doc["summary_pages"]),1)
            raw=(st.root/doc["summary_pages"][0]).read_text()
            self.assertEqual(raw.count("long-path/"),12)
            refs=re.findall(r'href="#(e-r-[^"]+)"',raw)
            self.assertEqual(len(refs),9)
            self.assertTrue(all('id="'+a+'"' in raw for a in refs))
            self.assertEqual(len(doc["targets"]),10)
            self.assertLessEqual(len(raw.encode()),HTML_HARD)
            self.assertLessEqual(visible_size(raw.split("<main>",1)[1].split("</main>",1)[0]),VISIBLE_HARD)

    def test_page_local_source_details_and_status(self):
        from core.documents import documents,summary,text_summary,visible_size,VISIBLE_HARD,HTML_HARD
        from protocol.strict import digest,canonical
        import re
        from html.parser import HTMLParser
        class Anchors(HTMLParser):
            def __init__(self):super().__init__();self.ids=[];self.links=[]
            def handle_starttag(self,tag,attrs):
                for k,v in attrs:
                    if k=="id":self.ids.append(v)
                    if k=="href" and v.startswith("#"):self.links.append(v[1:])
        with tempfile.TemporaryDirectory() as tmp:
            st=Store(tmp);view=make_view(0,120);rows=[]
            common={"name":"Machine Type "+"shared-description-"*20,"dimensions":[3,3],"label":"<not-markup>"}
            for i,(s,c) in enumerate(view["rows"]):
                if c["type"]!="minecraft:recipe":continue
                c["payload"]["source_details"]=canonical({"type":common,"export_id":"test-"+str(i),"slots":[[0,i,1,100]]}).decode()
                h=digest("effective-row",{"semantic":s,"content_hash":digest("content",c)})
                q=summary(s,c)
                self.assertNotIn("shared-description-",q["text"])
                self.assertIn("shared-description-",text_summary(s,c)[1])
                rows.append({"row_hash":h,"semantic":s,"content":c,"summary":q})
            doc=documents(st,view,rows,"a"*64,"test")
            count=0
            for path in doc["summary_pages"]:
                raw=(st.root/path).read_text();parser=Anchors();parser.feed(raw)
                self.assertEqual(len(parser.ids),len(set(parser.ids)))
                self.assertTrue(set(parser.links)<=set(parser.ids))
                self.assertNotIn("<not-markup>",raw)
                self.assertEqual(raw.count("shared-description-"),20)
                self.assertLessEqual(len(raw.encode()),HTML_HARD)
                self.assertLessEqual(visible_size(raw.split("<main>",1)[1].split("</main>",1)[0]),VISIBLE_HARD)
                count+=raw.count("<article ")
            self.assertEqual(count,len(rows))
