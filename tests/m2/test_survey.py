import tempfile
import unittest
import zipfile
from pathlib import Path
from tools.survey import survey

class SurveyTests(unittest.TestCase):
    def test_local_counts_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);mods=root/"mods";mods.mkdir()
            with zipfile.ZipFile(mods/"example.jar","w") as z:
                z.writestr("assets/example/lang/en_us.json",'{"item.a":"A","item.b":"B"}')
                z.writestr("data/example/recipes/a.json","{}")
                z.writestr("data/example/tags/items/a.json","{}")
                z.writestr("Example.class",b"not executed")
            (mods/"duplicate.jar").write_bytes((mods/"example.jar").read_bytes())
            (root/"scripts").mkdir();(root/"scripts"/"a.zs").write_text("// no execution")
            (root/"config").mkdir();(root/"config"/"a.cfg").write_text("value=1")
            r=survey(root,"e6e","synthetic")
            self.assertEqual(r["observed_counts"]["jar"],2)
            self.assertEqual(r["observed_counts"]["duplicate_jar"],1)
            self.assertEqual(r["observed_counts"]["recipe_json"],1)
            self.assertEqual(r["observed_counts"]["tag_json"],1)
            self.assertEqual(r["observed_counts"]["class"],1)
            self.assertEqual(r["observed_counts"]["script"],1)
            self.assertEqual(r["language_key_observations_by_file"]["en_us.json"],2)
            self.assertEqual(r["runtime_registration"],"unknown")
            self.assertEqual(r["coverage"],"partial")
    def test_missing_mods_not_zero_game_knowledge(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=survey(tmp,"gtnh","synthetic")
            self.assertIn("mods_directory_missing",r["errors"])
            self.assertEqual(r["coverage"],"partial")
