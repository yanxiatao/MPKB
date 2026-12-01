"""Executable M1 positive/negative cases mapped to architecture requirements."""
import copy
import json
import unittest
from pathlib import Path
from protocol.strict import loads,canonical,digest,sha256,ProtocolError
from protocol.schema import validate
from protocol.model import (normalize_record,content_hash,claim_fingerprint,
                            validate_catalog,validate_source,TypeRule)
from protocol.compose import (scope_match,cells,compose,prestate,resolution_map,
                              resolve_slot,evidence_state,override_fingerprint)
from protocol.reconcile import reconcile,part_hash

H=lambda s:sha256(s.encode())
MC={"kind":"exact","value":"1.12.2"}
NORMAL={"kind":"exact","axis":"mode","value":"normal"}
FAST={"kind":"exact","axis":"mode","value":"fast"}
ALL={"kind":"any","axis":"mode","reason":"declared closed domain"}
UNCOND={"kind":"unconditional"}
DOMAIN={"axis":"mode","values":["normal","fast"],"closed":True}
TARGET={"minecraft":"1.12.2","pack":"example:pack","version":"2.0"}
def exact(v):return {"kind":"exact","value":v}
def item(id="example:steel",provider="example:mod-forge"):
    out={"kind":"resource","registry":"minecraft:item","id":id}
    if provider is not None:out["provider"]=provider
    return out
def fact(value="80",suffix="base",condition=UNCOND,claim="effective_behavior",scope=None):
    return {"id":"mpkb:test/fact/"+suffix,"type":"mpkb:fact","type_version":"1.0.0",
            "claim_kind":claim,"polarity":"positive","domain":"example:energy",
            "scope":copy.deepcopy(scope if scope is not None else {"minecraft":MC}),
            "condition":copy.deepcopy(condition),"payload":{"subject":item("example:machine"),"predicate":"example:energy","value":{"amount":value,"unit":"FE/t"}},"evidence":[],"synthetic":True}
def evidence(r,method="static_model",scope=None,condition=None,relation="supports"):
    return {"method":method,"relation":relation,"claim_ref":claim_fingerprint(r),
            "observation_scope":{k:exact(v) for k,v in TARGET.items()} if scope is None else scope,
            "observation_condition":copy.deepcopy(r["condition"] if condition is None else condition),
            "source":"synthetic.cfg","input_hash":H("input"),"coverage":"complete"}
def recipe(identity=None):
    return {"id":"mpkb:test/recipe/steel","type":"minecraft:recipe","type_version":"1.0.0",
            "claim_kind":"effective_behavior","polarity":"positive","domain":"example:recipes",
            "scope":{"minecraft":MC},"condition":UNCOND,"evidence":[],
            "payload":{"identity":identity or {"kind":"native","registry":"example:pressing","id":"example:steel","provider":"example:mod-forge"},"recipe_type":"example:pressing","ordered":False,
                       "inputs":[{"ref":item("example:dust"),"role":"consumes","amount":"4","unit":"item"},
                                 {"ref":item("example:die"),"role":"catalyst","amount":"1","unit":"item"},
                                 {"ref":item("example:hammer"),"role":"tool","amount":"1","unit":"item"},
                                 {"ref":{"kind":"collection","registry":"forge:ore_dictionary","id":"example:dust","provider":"example:mod-forge"},"role":"requires","amount":"1","unit":"item"}],
                       "outputs":[{"ref":item(),"role":"produces","amount":"1","unit":"item","probability":"1"},
                                  {"ref":item("example:slag"),"role":"byproduct","amount":"1","unit":"item","probability":"0.1"}]}}
def ov(base,record=None,condition=FAST,op="replace",domain=DOMAIN):
    slot=normalize_record(base)["slot"]
    result={"id":"mpkb:test/override/test","op":op,"slot":slot,"claim_kind":base["claim_kind"],"domain":base["domain"],"target":{"pack":TARGET["pack"],"version":TARGET["version"]},"condition":condition,"reason":"synthetic explicit override","evidence":[],"expected":[]}
    for cell in cells(condition,domain):
        exp={"candidates":[] if op=="add" else [{"id":base["id"],"prestate":prestate(base,slot,cell)}]}
        if cell is not None:exp["cell"]=cell
        result["expected"].append(exp)
    if op!="mask":result["record"]=record
    return result

class StrictTests(unittest.TestCase):
    def test_golden_vectors(self):
        v=json.loads(Path(__file__).with_name("vectors.json").read_text(encoding="utf8"))
        for item in v["valid"]:
            with self.subTest(raw=item["raw"]):
                self.assertEqual(canonical(loads(item["raw"])).decode(),item["canonical"])
        for raw in v["invalid"]:
            with self.subTest(raw=raw),self.assertRaises(ProtocolError):
                loads(raw)
        for raw in [b"\xc0\xaf",b"\xef\xbb\xbf{}",b"\xff"]:
            with self.assertRaises(ProtocolError):loads(raw)
        self.assertEqual(sha256(b"abc"),"sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    def test_strict_python_objects(self):
        for x in [1.0,float("nan"),2**53,{"x":"\ud800"},{1:"v"}]:
            with self.assertRaises(ProtocolError):canonical(x)

class ModelTests(unittest.TestCase):
    def test_payload_vs_claim(self):
        a=fact()
        b=fact(suffix="other",condition=FAST)
        self.assertEqual(content_hash(a),content_hash(b))
        self.assertNotEqual(claim_fingerprint(a),claim_fingerprint(b))
        c=fact("120")
        self.assertNotEqual(content_hash(a),content_hash(c))
        self.assertNotEqual(claim_fingerprint(a),claim_fingerprint(c))
        a["evidence"]=[evidence(a)]
        self.assertEqual(content_hash(a),content_hash(fact()))
    def test_ordered_and_set_semantics(self):
        a=recipe();b=copy.deepcopy(a);b["payload"]["inputs"].reverse()
        self.assertEqual(content_hash(a),content_hash(b))
        a["payload"]["ordered"]=b["payload"]["ordered"]=True
        self.assertNotEqual(content_hash(a),content_hash(b))
        a["payload"]["ordered"]=False
        b=copy.deepcopy(a);b["payload"]["inputs"].append(b["payload"]["inputs"][0])
        self.assertNotEqual(content_hash(a),content_hash(b))
    def test_recipe_roles_probability(self):
        r=normalize_record(recipe())
        self.assertEqual({i["role"] for i in r["payload"]["inputs"]},{"consumes","catalyst","tool","requires"})
        self.assertIn("0.1",[i["probability"] for i in r["payload"]["outputs"]])
        for bad in ["1.1","-0.1","0.10","1e-1"]:
            r=recipe();r["payload"]["outputs"][1]["probability"]=bad
            with self.assertRaises(ProtocolError):normalize_record(r)
        r=recipe();r["payload"]["outputs"][0]["probability"]="0.2"
        with self.assertRaises(ProtocolError):normalize_record(r)
    def test_unknown_native_id_is_independent(self):
        a=recipe({"kind":"unknown"});b=copy.deepcopy(a);b["id"]="mpkb:test/recipe/other"
        self.assertNotEqual(normalize_record(a)["slot"],normalize_record(b)["slot"])
        a=recipe({"kind":"source","producer":"trusted","key":"registration-entry","provider":"example:mod-forge"})
        b=copy.deepcopy(a);b["payload"]["inputs"][0]["amount"]="5"
        self.assertEqual(normalize_record(a)["slot"],normalize_record(b)["slot"])
    def test_type_registry_and_slot_tampering(self):
        r=fact();r["slot"]=["forged"]
        with self.assertRaises(ProtocolError):normalize_record(r)
        r=fact();r["type_version"]="9.0.0"
        with self.assertRaises(ProtocolError):normalize_record(r)
        r=fact();r["type"]="example:extension";r["payload"]={"value":"a"}
        with self.assertRaises(ProtocolError):normalize_record(r)
        reg={"example:extension":TypeRule("1.0.0",lambda p:None,lambda p:p,lambda x:["id",x["id"]])}
        self.assertEqual(normalize_record(r,reg)["slot"],["id",r["id"]])
    def test_external_resource_global_and_unsafe(self):
        r=fact(claim="reference",scope={});r["type"]="mpkb:external_resource"
        r["payload"]={"url":"https://example.org/wiki?chapter=1#abc","kind":"wiki","title":"Guide","language":["en","zh-CN"],"subjects":[{"kind":"minecraft","id":"1.12.2","declared_scope":{"minecraft":MC}},{"kind":"minecraft","id":"1.16.5","declared_scope":{"minecraft":exact("1.16.5")}}]}
        self.assertEqual(normalize_record(r)["payload"]["url"],r["payload"]["url"])
        b=copy.deepcopy(r);b["payload"]["subjects"].reverse();b["payload"]["language"].reverse()
        self.assertEqual(content_hash(r),content_hash(b))
        for url in ["javascript:alert(1)","https://user:pass@example.org/","http://127.0.0.1/a","http://[::1]/","http://2130706433/","http://localhost/","https://example.org/?token=private"]:
            b=copy.deepcopy(r);b["payload"]["url"]=url
            with self.subTest(url=url),self.assertRaises(ProtocolError):normalize_record(b)

class IdentityTests(unittest.TestCase):
    def test_mod_artifacts_and_catalog(self):
        env={"minecraft":"1.12.2","loader":"forge","pack":"example:pack","version":"2.0","mods":[{"distribution":"example:forge","artifact":H("jar"),"version":"1"}],"inventory_complete":True}
        cat={"format":"mpks-catalog/1","instance_id":"example","families":[{"id":"example:family","name":"Same"}],"distributions":[{"id":"example:forge","family":"example:family","loader":"forge","mod_id":"same","origin":"official"},{"id":"example:fork","family":"example:family","loader":"forge","mod_id":"same","origin":"fork"}],"artifacts":[{"hash":H("jar"),"distribution":"example:forge","minecraft":"1.12.2","version":"1"},{"hash":H("other"),"distribution":"example:fork","minecraft":"1.12.2","version":"1"}],"packs":[{"id":"example:pack","name":"P","current_version":"2.0","environment":env}]}
        validate_catalog(cat)
        bad=copy.deepcopy(cat);bad["packs"][0]["environment"]["mods"][0]["artifact"]=H("other")
        with self.assertRaises(ProtocolError):validate_catalog(bad)
        source={"format":"mpks-source/1","catalog":cat,"knowledge":[fact()],"overrides":[],"coverage":[]}
        validate_source(source)
        source["knowledge"].append(fact())
        with self.assertRaises(ProtocolError):validate_source(source)
    def test_context_provider(self):
        symbol=item(provider=None);a=item(provider="example:a");b=item(provider="example:b")
        slot=["entity",symbol]
        self.assertIsNone(resolve_slot(slot,resolution_map([])))
        self.assertEqual(resolve_slot(slot,resolution_map([{"symbol":symbol,"target":a}])) ,["entity",a])
        self.assertIsNone(resolve_slot(slot,resolution_map([{"symbol":symbol,"target":a},{"symbol":symbol,"target":b}])))
    def test_scope(self):
        self.assertEqual(scope_match({"minecraft":MC},TARGET,["minecraft"]),"match")
        self.assertEqual(scope_match({"minecraft":MC},{"minecraft":"1.16.5"}),"no_match")
        self.assertEqual(scope_match({},TARGET,["minecraft"]),"indeterminate")
        self.assertEqual(scope_match({"minecraft":{"kind":"unknown"}},TARGET),"indeterminate")

class EvidenceTests(unittest.TestCase):
    def test_claim_change(self):
        a=fact();a["evidence"]=[evidence(a)]
        self.assertEqual(evidence_state(a,TARGET)["applicability"],"statically_resolved")
        b=copy.deepcopy(a);b["payload"]["value"]["amount"]="120"
        self.assertNotIn(evidence_state(b,TARGET)["applicability"],["confirmed","statically_resolved","inferred"])
    def test_proposition_separation(self):
        r=fact(claim="declaration");r["evidence"]=[evidence(r,"file_declaration")]
        self.assertEqual(evidence_state(r,TARGET)["applicability"],"confirmed")
        r=fact();r["evidence"]=[evidence(r,"file_declaration")]
        self.assertNotEqual(evidence_state(r,TARGET)["applicability"],"confirmed")
    def test_observed_condition(self):
        r=fact(condition=ALL);r["evidence"]=[evidence(r,"runtime_observation",condition=NORMAL)]
        self.assertEqual(evidence_state(r,TARGET,{"axis":"mode","value":"normal"},DOMAIN)["applicability"],"confirmed")
        self.assertNotEqual(evidence_state(r,TARGET,{"axis":"mode","value":"fast"},DOMAIN)["applicability"],"confirmed")
    def test_conflict_and_impact(self):
        r=fact();r["evidence"]=[evidence(r,"runtime_observation"),evidence(r,"runtime_observation",relation="refutes")]
        self.assertTrue(evidence_state(r,TARGET)["conflict"])
        r["evidence"]=r["evidence"][:1]
        self.assertEqual(evidence_state(r,TARGET,impact="potential")["applicability"],"unknown")

class ComposeTests(unittest.TestCase):
    def test_condition_split_and_prestate(self):
        base=fact(condition=ALL);base["evidence"]=[evidence(base)]
        new=fact("120","pack",FAST,scope={k:exact(v) for k,v in TARGET.items()});new["evidence"]=[evidence(new)]
        op=ov(base,new)
        view=compose([base],[op],TARGET,domain=DOMAIN)
        self.assertEqual(view["diagnostics"],[])
        values={r["cell"]["value"]:r["record"]["payload"]["value"]["amount"] for r in view["rows"]}
        self.assertEqual(values,{"fast":"120","normal":"80"})
        self.assertTrue(all(r["applicability"]=="statically_resolved" for r in view["rows"]))
        bad=copy.deepcopy(op);bad["expected"][0]["candidates"][0]["prestate"]=H("old")
        v=compose([base],[bad],TARGET,domain=DOMAIN)
        self.assertTrue(v["diagnostics"])
        self.assertTrue(all(r["record"]["payload"]["value"]["amount"]=="80" for r in v["rows"]))
    def test_mask_and_multicell(self):
        base=fact(condition=ALL)
        mask=ov(base,op="mask")
        v=compose([base],[mask],TARGET,domain=DOMAIN)
        self.assertEqual({r["cell"]["value"]:r["state"] for r in v["rows"]},{"fast":"masked","normal":"selected"})
        self.assertTrue(override_fingerprint(mask).startswith("sha256:"))
        new=fact("120","pack",ALL)
        op=ov(base,new,ALL)
        op["expected"][0]["candidates"][0]["prestate"]=H("wrong")
        v=compose([base],[op],TARGET,domain=DOMAIN)
        self.assertTrue(v["diagnostics"])
        self.assertEqual({r["record"]["payload"]["value"]["amount"] for r in v["rows"]},{"80"})
    def test_unknown_and_order(self):
        a=fact(condition=ALL);b=fact("120","b",ALL)
        self.assertEqual(compose([a,b],[],TARGET,domain=DOMAIN),compose([b,a],[],TARGET,domain=DOMAIN))
        self.assertTrue(all(r["state"]=="conflict" for r in compose([a,b],[],TARGET,domain=DOMAIN)["rows"]))
        v=compose([a],[],TARGET)
        self.assertEqual(len(v["rows"]),1);self.assertEqual(v["rows"][0]["state"],"unresolved");self.assertEqual(v["rows"][0]["resolution"],["condition"]);self.assertIn("example:energy",v["unknown_domains"])
    def test_same_slot_different_id_and_claim_kind(self):
        a=fact();b=fact("120","other");d=fact("80","declaration",claim="declaration")
        self.assertEqual(normalize_record(a)["slot"],normalize_record(b)["slot"])
        v=compose([a,b,d],[],TARGET)
        self.assertEqual(sum(r["state"]=="conflict" for r in v["rows"]),2)
        self.assertEqual(sum(r["claim_kind"]=="declaration" for r in v["rows"]),1)
    def test_overlapping_ops(self):
        a=fact(condition=ALL);b=fact("120","other",FAST)
        op=ov(a,b);second=copy.deepcopy(op);second["id"]="mpkb:test/override/second"
        v=compose([a],[op,second],TARGET,domain=DOMAIN)
        self.assertEqual(len(v["diagnostics"]),2)
        self.assertFalse(any(r.get("record",{}).get("id")==b["id"] for r in v["rows"]))

MGT={"producer":"adapter","target":"example:pack","domain":"example:energy","dataset":"machines"}
ENV={"minecraft":"1.12.2","loader":"forge","pack":"example:pack","version":"2.0","mods":[],"inventory_complete":True}
def contribution(k):
    return {"key":k,"kind":"knowledge","value":fact(suffix=k.lower())}
def previous(k,management=MGT):
    return {"management":management,"input_hash":H("old"),"ruleset_hash":H("oldrules"),"item":contribution(k)}
def report(keys,mode="full",status="ok",coverage="complete"):
    cv={"domain":MGT["domain"],"claim_kind":"effective_behavior","scope":{k:exact(ENV[k]) for k in ("minecraft","loader","pack","version")},"input_hash":H("current"),"ruleset_hash":H("rules"),"input_state":coverage,"parse_state":coverage,"semantic_state":coverage,"behavior_state":"unknown"}
    part={"format":"mpks-report-part/1","index":0,"management":MGT,"input_hash":H("current"),"ruleset_hash":H("rules"),"items":[contribution(k) for k in keys]}
    return {"format":"mpks-report/1","management":MGT,"producer_version":"2.0.0","input_hash":H("current"),"ruleset_hash":H("rules"),"environment":ENV,"mode":mode,"status":status,"output_coverage":coverage,"coverage":[cv],"baseline_refs":[],"impacts":[],"part_hashes":[part_hash(part)],"parts":[part],"withdraw":[]}
def plan(old,r):
    return reconcile(old,r,management=MGT,input_hash=H("current"),ruleset_hash=H("rules"),environment=ENV)

class ReconcileTests(unittest.TestCase):
    def test_full_complete_owned_only_and_idempotent(self):
        old=[previous("A"),previous("B"),previous("C"),previous("C",None),previous("D",{**MGT,"producer":"other"})]
        p=plan(old,report(["A","B"]))
        self.assertTrue(p["complete_output"])
        self.assertEqual([x["key"] for x in p["withdraw"]],["C"])
        self.assertEqual(len(p["keep"]),2)
        self.assertEqual(len(p["upsert"]),2)
        p2=plan(p["upsert"]+p["keep"],report(["A","B"]))
        self.assertEqual(p2["upsert"],[]);self.assertEqual(p2["withdraw"],[])
    def test_partial_failed_incremental(self):
        old=[previous("A"),previous("B")]
        for r in [report(["A"],status="partial",coverage="partial"),report([],status="failed",coverage="unknown"),report(["A"],mode="incremental")]:
            p=plan(old,r);self.assertFalse(p["complete_output"]);self.assertEqual(p["withdraw"],[]);self.assertTrue(p["stale"])
    def test_stale_and_tampered_report(self):
        r=report(["A"]);r["input_hash"]=H("old")
        with self.assertRaises(ProtocolError):plan([],r)
        r=report(["A"]);r["parts"]=[]
        with self.assertRaises(ProtocolError):plan([],r)
        r=report(["A"]);r["parts"][0]["items"][0]["key"]="tampered"
        with self.assertRaises(ProtocolError):plan([],r)
        r=report(["A"]);r["management"]={**MGT,"producer":"other"}
        with self.assertRaises(ProtocolError):plan([],r)
    def test_narrow_coverage_not_full(self):
        r=report([])
        r["coverage"][0]["scope"]={"minecraft":MC}
        p=plan([previous("A")],r)
        self.assertFalse(p["complete_output"])
        self.assertEqual(p["withdraw"],[])
        self.assertTrue(p["stale"])
    def test_full_empty_and_explicit_delta(self):
        self.assertEqual([x["key"] for x in plan([previous("A")],report([]))["withdraw"]],["A"])
        r=report([],mode="incremental");r["withdraw"]=["B"]
        with self.assertRaises(ProtocolError):plan([previous("B",None)],r)
        self.assertEqual([x["key"] for x in plan([previous("B")],r)["withdraw"]],["B"])


class FastValidationTests(unittest.TestCase):
    def test_disjoint_schema_acceptance_matches_reference(self):
        from protocol.schema import validator_for,_DISCRIMINATORS
        self.assertGreaterEqual(len(_DISCRIMINATORS),5)
        cases=[("selector",MC),("selector",{"kind":"one_of","values":["a","b"]}),
               ("condition",UNCOND),("condition",NORMAL),("game_ref",item()),
               ("game_ref",{"kind":"collection","registry":"minecraft:item_tag","id":"example:tag"}),
               ("recipe_identity",{"kind":"unknown"}),("knowledge",fact()),
               ("knowledge",recipe()),("recipe",recipe()["payload"])]
        def mutants(v):
            yield v
            if isinstance(v,dict):
                for k in v:
                    x=copy.deepcopy(v);del x[k];yield x
                    for wrong in (None,False,123,"not-a-valid-value",[],{}):
                        x=copy.deepcopy(v);x[k]=wrong;yield x
                    if isinstance(v[k],(list,dict)):
                        for sub in mutants(v[k]):
                            x=copy.deepcopy(v);x[k]=sub;yield x
                x=copy.deepcopy(v);x["unexpected"]=True;yield x
            elif isinstance(v,list):
                for i,x in enumerate(v):
                    for sub in mutants(x):
                        y=copy.deepcopy(v);y[i]=sub;yield y
        for kind,v in cases:
            fast=validator_for(kind);slow=validator_for(kind,reference=True)
            for x in mutants(v):
                self.assertEqual(fast.is_valid(x),slow.is_valid(x),(kind,x))
    def test_fast_schema_branch_is_exercised(self):
        from unittest.mock import patch
        from protocol.schema import validator_for
        with patch("protocol.schema._REFERENCE_ONE_OF",side_effect=AssertionError("unexpected fallback")):
            self.assertTrue(validator_for("selector").is_valid({"kind":"exact","value":"x"}))
            self.assertFalse(validator_for("selector").is_valid({"kind":"exact"}))

    def test_normalized_payload_still_runs_semantic_checks(self):
        r=recipe();r["payload"]["ordered"]=True
        r["payload"]["outputs"][0]["probability"]="0.5"
        with self.assertRaises(ProtocolError):normalize_record(r)
        r=recipe();r["payload"]["ordered"]=True
        self.assertEqual(normalize_record(r)["payload"],r["payload"])
        self.assertNotIn("slot",r)
    def test_strict_depth_strings_and_unicode(self):
        from protocol.strict import MAX_DEPTH
        self.assertEqual(loads(json.dumps({"s":'[]{}"\\\\'+chr(0x1f680)}))["s"],'[]{}"\\\\'+chr(0x1f680))
        self.assertEqual(loads("["*MAX_DEPTH+"]"*MAX_DEPTH),json.loads("["*MAX_DEPTH+"]"*MAX_DEPTH))
        with self.assertRaises(ProtocolError):loads("["*(MAX_DEPTH+1)+"]"*(MAX_DEPTH+1))
        for raw in ('"\\ud800"','"\\udfff"','{"\\ud800":1}','["\\",[]'):
            with self.assertRaises(ProtocolError):loads(raw)

if __name__=="__main__":unittest.main()
