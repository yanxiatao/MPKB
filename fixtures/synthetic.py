"""Fake recipes/identities, no actual Minecraft knowledge."""
from pathlib import Path
from copy import deepcopy
from protocol.strict import canonical,sha256
from protocol.model import normalize_record,claim_fingerprint
from protocol.compose import prestate

def h(s):return sha256(s.encode())
def exact(s):return {"kind":"exact","value":s}
MC="1.12.2"
ART=h("synthetic-jar")
PROVIDER="example:forge"
PACK="example:pack-a"
DOMAIN="example:recipes"
def ref(id,kind="resource"):
    return {"kind":kind,"registry":"minecraft:item" if kind=="resource" else "forge:ore_dictionary","id":"example:"+id,"provider":PROVIDER}
def record(id,t,payload,scope,domain=DOMAIN):
    return {"id":"mpkb:synthetic/"+t.split(":")[-1]+"/"+id,"type":t,"type_version":"1.0.0","claim_kind":"effective_behavior","polarity":"positive","domain":domain,"scope":{k:exact(v) for k,v in scope.items()},"condition":{"kind":"unconditional"},"payload":payload,"evidence":[],"synthetic":True}
def with_evidence(r,target,method="static_model"):
    r["evidence"]=[{"method":method,"relation":"supports","claim_ref":claim_fingerprint(r),"observation_scope":{k:exact(v) for k,v in target.items()},"observation_condition":r["condition"],"source":"synthetic/recipes.json","input_hash":h("synthetic-input"),"coverage":"complete"}]
    return r
def recipe(id,count="2",input_ref=None):
    return {"identity":{"kind":"native","registry":"example:pressing","id":"example:"+id,"provider":PROVIDER},"recipe_type":"example:pressing","machine":ref("press"),"inputs":[{"ref":input_ref or ref("dust"),"role":"consumes","amount":count,"unit":"item"}],"outputs":[{"ref":ref("steel"),"role":"produces","amount":"1","unit":"item","probability":"1"}],"ordered":False,"processing_ticks":200}
def make(instance="synthetic-a",amount="4",version="2.0"):
    pack_scope={"minecraft":MC,"loader":"forge","pack":PACK,"version":version}
    mod_scope={"minecraft":MC,"loader":"forge","distribution":PROVIDER}
    mod_observation={**pack_scope,"family":"example:family","distribution":PROVIDER,"artifact":ART}
    baseline_obs={"minecraft":MC,"loader":"forge","family":"example:family","distribution":PROVIDER,"artifact":ART}
    catalog={"format":"mpks-catalog/1","instance_id":instance,"families":[{"id":"example:family","name":"Synthetic Mod"}],
        "distributions":[{"id":PROVIDER,"family":"example:family","loader":"forge","mod_id":"example","origin":"official"}],
        "artifacts":[{"hash":ART,"distribution":PROVIDER,"minecraft":MC,"version":"1.0"}],
        "packs":[{"id":PACK,"name":"虚构整合包 A","aliases":["EPA","Example Pack A"],"current_version":version,"environment":{**pack_scope,"mods":[{"distribution":PROVIDER,"artifact":ART,"version":"1.0"}],"inventory_complete":True}}]}
    records=[]
    base=with_evidence(record("steel","minecraft:recipe",recipe("steel"),mod_scope),baseline_obs)
    furnace=with_evidence(record("furnace","minecraft:recipe",recipe("furnace"),mod_scope),baseline_obs)
    records.extend([base,furnace])
    other=with_evidence(record("tag-route","minecraft:recipe",recipe("tag-route","1",ref("dusts","collection")),pack_scope),pack_scope)
    records.append(other)
    for n,label,aliases in [("steel","钢锭",["Steel Ingot"]),("dust","铁粉",["Iron Dust"]),("press","压制机",["Press"])]:
        records.append(with_evidence(record(n,"mpkb:entity",{"resource":ref(n),"name":label,"aliases":aliases},pack_scope),pack_scope))
    records.append(with_evidence(record("dusts","minecraft:membership",{"collection":ref("dusts","collection"),"member":ref("dust"),"match":"exact"},pack_scope),pack_scope))
    ext=record("wiki","mpkb:external_resource",{"url":"https://example.org/wiki","kind":"wiki","title":"虚构教程","language":["zh-CN"],"subjects":[{"kind":"pack","id":PACK,"declared_scope":{"minecraft":exact(MC)}}]}, {}, "example:resources")
    ext["claim_kind"]="reference";records.append(ext)
    new=with_evidence(record("steel-override","minecraft:recipe",recipe("steel",amount),pack_scope),pack_scope)
    overrides=[]
    for old,op,replacement in [(base,"replace",new),(furnace,"mask",None)]:
        slot=normalize_record(old)["slot"]
        ov={"id":"mpkb:synthetic/override/"+op,"op":op,"slot":slot,"claim_kind":"effective_behavior","domain":DOMAIN,"target":{"pack":PACK,"version":version},"condition":{"kind":"unconditional"},"expected":[{"candidates":[{"id":old["id"],"prestate":prestate(old,slot,None)}]}],"reason":"synthetic "+op,"evidence":[]}
        if replacement:ov["record"]=replacement
        overrides.append(ov)
    source={"format":"mpks-source/1","catalog":catalog,"knowledge":records,"overrides":overrides,"coverage":[]}
    plans=[{"id":"pack-a","kind":"pack","pack":PACK,"minecraft":MC,"mappings":[],"impacted_domains":[],"input_hash":h("synthetic-input")},
        {"id":"mod-1-12","kind":"mod","distribution":PROVIDER,"artifact":ART,"minecraft":MC,"mappings":[],"impacted_domains":[],"input_hash":h("synthetic-input")},
        {"id":"vanilla-1-12","kind":"vanilla","minecraft":MC,"mappings":[],"impacted_domains":[],"input_hash":h("synthetic-input")},
        {"id":"vanilla-1-16","kind":"vanilla","minecraft":"1.16.5","mappings":[],"impacted_domains":[],"input_hash":h("synthetic-input")}]
    return source,plans
def write(root,instance="synthetic-a",amount="4",version="2.0"):
    root=Path(root)/"knowledge";root.mkdir(parents=True,exist_ok=True)
    s,v=make(instance,amount,version)
    batch=canonical({k:s[k] for k in ("knowledge","overrides","coverage")})
    for name,data in [("catalog.json",canonical(s["catalog"])),("batch.json",batch),("views.json",canonical(v))]:
        (root/name).write_bytes(data)
    (root/"manifest.json").write_bytes(canonical({"format":"mpkb-source-manifest/1","catalog":"knowledge/catalog.json","batches":[{"path":"knowledge/batch.json","sha256":sha256(batch)}],"views":"knowledge/views.json"}))
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("root");p.add_argument("--instance",default="synthetic-a");p.add_argument("--amount",default="4");p.add_argument("--version",default="2.0");a=p.parse_args();write(a.root,a.instance,a.amount,a.version)
