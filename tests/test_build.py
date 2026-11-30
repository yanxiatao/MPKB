import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('compiler',ROOT/'src/compiler.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
class BuildTests(unittest.TestCase):
    def test_hashes_and_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'dist';c.build(ROOT/'fixtures/demo.json',out,'');a={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()};c.build(ROOT/'fixtures/demo.json',out,'');b={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()};self.assertEqual(a,b)
            def cas(node,family,h):
                raw=(out/node/family/h[:2]/(h+'.json')).read_bytes();self.assertEqual(c.digest(raw),h);return json.loads(raw)
            def flatten(h):
                node=cas('index','indexes',h)
                if node['kind']=='index_leaf':return node['entries']
                result={}
                for child in node['children'].values():result.update(flatten(child))
                return result
            catalog=json.loads((out/'web/catalog.json').read_text());self.assertEqual(catalog['stats']['unique_records'],9)
            for pack in catalog['packs']:
                vlist=json.loads((out/'web'/pack['versions_path']).read_text())
                for v in vlist['versions']:
                    snap=cas('index','snapshots',v['snapshot']);entities=flatten(snap['indexes']['entities']);self.assertEqual(len(entities),snap['record_count']);docs=flatten(v['doc_map']);self.assertEqual(set(entities),set(docs))
                    for key,binding in entities.items():
                        block=cas('data','objects',binding['block_hash']);row=block['records'][binding['row']];self.assertEqual(row['record']['key'],key);self.assertEqual(c.digest(c.canonical(row['record'])),binding['record_hash']);self.assertEqual(row['hash'],binding['record_hash']);self.assertTrue((out/'docs'/docs[key].split('#')[0]).is_file())
                    for name in ('aliases','search','recipes_by_input','recipes_by_output'):
                        for postings in flatten(snap['indexes'][name]).values():self.assertTrue(set(postings)<=set(entities))
    def test_canonical(self):
        self.assertEqual(c.canonical({'a':1,'b':'钢'}),c.canonical({'b':'钢','a':1}))
        with self.assertRaises(ValueError):c.canonical({'invalid':0.5})
if __name__=='__main__':unittest.main()
