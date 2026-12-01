"""Compile fixed source into target-scoped effective records, before storage."""
from protocol.compose import compose, _compose_normalized, scope_match, resolve_slot, resolution_map
from .source import ValidatedSource
from functools import lru_cache
import json
from collections import Counter
from protocol.model import key
from protocol.strict import digest,fail

MOD_KEYS={"family","distribution","artifact"}
POSITIVE={"confirmed","statically_resolved","inferred"}

def environment(source,plan):
    cat=source["catalog"]
    distributions={d["id"]:d for d in cat["distributions"]}
    if plan["kind"]=="pack":
        p=next(p for p in cat["packs"] if p["id"]==plan["pack"])
        env=p["environment"]
        target={k:env[k] for k in ("minecraft","loader","pack","version","profile","config") if k in env}
        mods=[{**m,"family":distributions[m["distribution"]]["family"]} for m in env["mods"]]
        return target,mods,env["inventory_complete"],p["name"],p
    if plan["kind"]=="mod":
        d=distributions[plan["distribution"]]
        target={"minecraft":plan["minecraft"],"loader":d["loader"]}
        mods=[{"distribution":d["id"],"family":d["family"],"artifact":plan["artifact"]}]
        return target,mods,True,d["id"],None
    return {"minecraft":plan["minecraft"]},[],True,"Minecraft "+plan["minecraft"],None

def prepare_view(source,plan):
    target,mods,complete,title,pack=environment(source,plan)
    @lru_cache(maxsize=2048)
    def match_context(raw,required):
        selectors=json.loads(raw)
        if not MOD_KEYS.intersection(selectors):
            return scope_match(selectors,target,required),target
        matches=[]
        unknown=False
        for mod in mods:
            ctx={**target,**{k:v for k,v in mod.items() if k in MOD_KEYS}}
            m=scope_match(selectors,ctx,required)
            if m=="match":matches.append(ctx)
            elif m=="indeterminate":unknown=True
        if len(matches)==1 and not unknown and complete:return "match",matches[0]
        if not matches and not unknown and complete:return "no_match",target
        return "indeterminate",target
    def context(record,required):
        return match_context(key(record["scope"]),tuple(required))
    def related_reference(r):
        if r["type"]!="mpkb:external_resource":return True
        return any(
            (s["kind"]=="pack" and s["id"]==target.get("pack")) or
            (s["kind"]=="minecraft" and s["id"]==target["minecraft"]) or
            (s["kind"]=="mod_distribution" and any(s["id"]==m["distribution"] for m in mods)) or
            (s["kind"]=="mod_family" and any(s["id"]==m["family"] for m in mods)) or
            s["kind"] in ("theme","knowledge")
            for s in r["payload"]["subjects"]
        )
    base=[r for r in source["knowledge"] if related_reference(r) and (plan["kind"]=="pack" or "pack" not in r["scope"])]
    impacted=set(plan["impacted_domains"])
    if plan["kind"]=="pack" and "input_hash" not in plan:
        impacted.update(r["domain"] for r in base if r["claim_kind"]=="effective_behavior")
    if plan["kind"]=="pack" and not complete:
        impacted.update(r["domain"] for r in base if r["claim_kind"]=="effective_behavior")
    selected_overrides=list(source["overrides"]) if pack else []
    # Only validated sources have already proved global ID uniqueness.
    # Derive impact using the ORIGINAL candidate set before pruning no_match.
    if isinstance(source,ValidatedSource):
        base=[r for r in base if context(r,("minecraft",) if r["claim_kind"]!="reference" else ())[0]!="no_match"]
        selected_overrides=[o for o in selected_overrides if all(target.get(k)==v for k,v in o["target"].items()) and o["target"].get("profile")==target.get("profile")]
    return {"target":target,"mods":mods,"complete":complete,"title":title,"pack":pack,"context":context,
            "base":base,"impacted":impacted,"selected_overrides":selected_overrides,"coverage":list(source["coverage"])}

def compile_view(source,plan,*,stream=False,content_hasher=None,prepared=None):
    p=prepare_view(source,plan) if prepared is None else prepared
    target,mods,complete,title,pack,context,base,impacted,selected_overrides=(p[k] for k in ("target","mods","complete","title","pack","context","base","impacted","selected_overrides"))
    table=resolution_map(plan["mappings"])
    if isinstance(source,ValidatedSource):
        result=_compose_normalized(base,selected_overrides,target,domain=plan.get("condition_domain"),
            impacted_domains=impacted,context_for=context,expected_input_hash=plan.get("input_hash"),
            table=table,sort_rows=not stream,content_hasher=content_hasher)
    else:
        result=compose(base,selected_overrides,target,domain=plan.get("condition_domain"),
            mappings=plan["mappings"],impacted_domains=impacted,context_for=context,expected_input_hash=plan.get("input_hash"))
    records={r["id"]:r for r in base} if any(r["state"]=="masked" for r in result["rows"]) else {}
    overrides={o["id"]:o for o in selected_overrides}
    del base,selected_overrides
    def effective_rows():
        for row in result["rows"]:
            if row["state"]=="masked":
                candidates=[records[rid] for rid in row["candidate_ids"]]
            else:candidates=[row["record"]]
            for record in candidates:
                resolved=resolve_slot(record["payload"],table)
                status=row["applicability"]
                if resolved is None and record["claim_kind"]!="reference":status="unknown"
                # Preserve the source payload for sharing; effective payload changes
                # only when symbolic references resolve to a provider.
                semantic={k:row[k] for k in ("slot","claim_kind","cell","state","domain")}
                semantic.update({"id":record["id"],"scope":record["scope"],"condition":record["condition"],
                    "polarity":record["polarity"],"applicability":status,"evidence":record["evidence"],
                    "target":context(record,())[1],"impact":"potential" if row["domain"] in result["unknown_domains"] or resolved is None else "changed" if "override" in row else "none_known"})
                if "resolution" in row:semantic["resolution"]=row["resolution"]
                if "override" in row:
                    ov=overrides[row["override"]]
                    semantic["override"]={"id":ov["id"],"op":ov["op"],"reason":ov["reason"],"evidence":ov["evidence"]}
                    if "claim_ref" in row:semantic["override"]["claim_ref"]=row["claim_ref"]
                content={k:record[k] for k in ("type","type_version","payload")}
                if resolved is not None and resolved!=content["payload"]:semantic["resolved_payload"]=resolved
                yield semantic,content
    # Per-row unresolved diagnostics are represented in the row itself. Keep
    # compact counts in the manifest rather than duplicating an unbounded ID list.
    counts=Counter((d["domain"],tuple(d["reasons"])) for d in result["diagnostics"] if d["kind"]=="unresolved_base")
    diagnostics=[d for d in result["diagnostics"] if d["kind"]!="unresolved_base"]
    diagnostics.extend({"kind":"unresolved_base_count","domain":d,"reasons":list(r),"count":n} for (d,r),n in sorted(counts.items()))
    return {"kind":plan["kind"],"plan_id":plan["id"],"title":title,"target":target,"mods":mods,"inventory_complete":complete,
        "pack":None if pack is None else {"id":pack["id"],"name":pack["name"],"aliases":pack.get("aliases",[]),"projects":pack.get("projects",[]),"version":pack["current_version"]},
        "coverage":p["coverage"],"input_hash":plan.get("input_hash"),"diagnostics":diagnostics,"unknown_domains":result["unknown_domains"],"rows":effective_rows() if stream else list(effective_rows())}
