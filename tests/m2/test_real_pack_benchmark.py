import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest
from tools.benchmark_real_packs import SNBT,recipe_projection,literal_recipe

class RealPackParserTests(unittest.TestCase):
    def test_ftb_optional_commas_and_nested_quest(self):
        q=SNBT('''{ title: "test" quests: [{id: "A" description: ["x { y" "z"] tasks: [{type: "item" item: {id: "example:a" Count: 1b}}]} {id: "B" dependencies: ["A"] rewards: [{table_id: 4196188979167302596L}]}] }''').quests()
        self.assertEqual([x[0]["id"] for x in q],["A","B"])
        self.assertEqual(q[0][0]["tasks"][0]["item"]["Count"],"1b")
        self.assertIn('4196188979167302596L',q[1][1])
    def test_partial_recipe_preserves_participants(self):
        r=recipe_projection({"type":"minecraft:crafting_shaped","pattern":["AA"," B"],
            "key":{"A":{"item":"example:a"},"B":[{"tag":"forge:b"},{"item":"example:c"}]},
            "result":{"item":"example:d","count":2}})
        self.assertEqual(len(r["inputs"]),4)
        self.assertEqual(r["inputs"][2]["alternative_group"],r["inputs"][3]["alternative_group"])
        self.assertTrue(all("provider" not in x["ref"] for x in r["inputs"]))
        self.assertEqual(r["outputs"][0]["amount"],"2")
    def test_dynamic_script_not_executed(self):
        probe=subprocess.run(["node","--input-type=module","-e","import 'acorn'"],capture_output=True)
        if probe.returncode:self.skipTest("optional acorn dependency not installed; real-pack workflow installs it")
        with TemporaryDirectory() as d:
            p=Path(d)/"test.js"
            p.write_text("ServerEvents.recipes(e=>{ e.shapeless('example:a',['example:b']); e.shaped('example:c', makePattern(), {}); throw Error('must not execute'); })")
            r=subprocess.run(["node","tools/real_pack_literals.mjs",d],input=json.dumps(["test.js"]),text=True,capture_output=True,check=True)
            v=json.loads(r.stdout)
            self.assertEqual(v["stats"]["literal_calls"],1)
            self.assertEqual(v["stats"]["unsupported_calls"],1)
            self.assertEqual(literal_recipe(v["rows"][0])["result"],"example:a")
