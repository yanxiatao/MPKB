import json
import subprocess
import unittest
from protocol.strict import canonical,digest,ProtocolError,loads
from core.data_codec import encode_values,DataDecoder

class DataCodecTests(unittest.TestCase):
    def fixture(self):
        scope={"minecraft":{"kind":"exact","value":"1.7.10"},"pack":{"kind":"exact","value":"benchmark:gtnh"},
               "profile":{"kind":"exact","value":"shadowtheage-format5-export"}}
        text=canonical({"type":{"name":"Machine "+"shared-name-"*15,"dimensions":[3,3]},
                         "slots":[[0,1,-2,100]],"gt":{"voltage":32},"字":"中文"}).decode()
        loc={"node":"data","path":"data/example.json","hash":"sha256:"+"f"*64,"bytes":123}
        rows=[]
        for i in range(12):
            rows.append({"type":"minecraft:recipe","scope":scope,"payload":{"source_details":text,
                  "other":"noncanonical JSON: "+text,"ref":{"kind":"resource","provider":"example:provider",
                      "registry":"minecraft:item","id":"example:item-"+str(i%3)},
                  "hash":"sha256:"+format(i,"064x"),"values":[-1,-2,[-3,[-4]],[],True,False,None,0,"中文"]},
                  "locator":loc,"__proto__":{"constructor":i},"z":i})
        return rows
    def test_python_and_js_exact_roundtrip(self):
        rows=self.fixture();page,encoded=encode_values(rows)
        page=loads(canonical(page));encoded=loads(canonical(encoded))
        self.assertTrue(page["shapes"] and page["strings"] and page["shared"])
        decoder=DataDecoder(page)
        self.assertEqual([decoder.decode(x) for x in encoded],rows)
        self.assertLess(len(canonical({"page":page,"encoded":encoded})),len(canonical(rows)))
        self.assertEqual(digest("content",decoder.decode(encoded[1])),digest("content",rows[1]))
        code="""import fs from 'node:fs';
import {dataDecoder} from './sdk/read.mjs';
const x=JSON.parse(fs.readFileSync(0,'utf8'));
const decode=dataDecoder(x.page);
process.stdout.write(JSON.stringify(x.encoded.map(v=>decode([v])[0])));
"""
        # CI and real compression workflow install the actual JS SDK deps.
        result=subprocess.run(["node","--input-type=module","-e",code],input=canonical({"page":page,"encoded":encoded}),capture_output=True,check=True)
        self.assertEqual(json.loads(result.stdout),rows)

    def test_malformed_expansion_and_source_text_fallback(self):
        page={"shapes":[["x"]],"strings":["shared"],"shared":[[-5,0]]}
        bad=[[-1,2],[-2,1],[-3,"bad"],[-4,[]],[-5,0],[-6],[-7,0]]
        for x in bad:
            with self.subTest(x=x),self.assertRaises(ProtocolError):DataDecoder(page).decode(x)
        for p in ({"shapes":[["z","a"]],"strings":[],"shared":[]},
                  {"shapes":[],"strings":["x","x"],"shared":[]}):
            with self.assertRaises(ProtocolError):DataDecoder(p)
        # Literal text with a locator-shaped value must not become a strong locator.
        source=canonical({"node":"data","path":"not-an-asset","hash":"sha256:"+"a"*64,"bytes":10}).decode()
        rows=[{"source_details":source},{"source_details":'{"x": 1}'}]
        dictionaries,encoded=encode_values(rows)
        self.assertEqual([DataDecoder(dictionaries).decode(x) for x in encoded],rows)
        self.assertNotIn('"path"',json.dumps(dictionaries["shapes"]))
        # Many repeated references cannot exceed the per-record expanded budget.
        bomb={"shapes":[],"strings":["x"*8192],"shared":[]}
        with self.assertRaises(ProtocolError):DataDecoder(bomb).decode([[-1,0]]*1024)
