from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from protocol.strict import loads,canonical,digest
vectors=json.loads(Path(__file__).with_name("vectors.json").read_text(encoding="utf8"))
print(json.dumps([{"canonical":canonical(loads(v["raw"])).decode(),"hash":digest("vector",loads(v["raw"]))} for v in vectors["valid"]],ensure_ascii=True))
