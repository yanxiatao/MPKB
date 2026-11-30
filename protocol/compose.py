"""Pure, bounded M1 condition/slot/evidence evaluation; no game execution."""
from copy import deepcopy
from .strict import canonical, digest, fail, ProtocolError
from .schema import validate
from .model import normalize_record, normalize_condition, content_hash, claim_fingerprint, key

MAX_CELLS = 256

def scope_match(scope, target, required=()):
    uncertain=False
    for k in set(scope)|set(required):
        s=scope.get(k)
        if s is None or s["kind"]=="unknown":
            uncertain=True
            continue
        if s["kind"]=="any":
            continue
        actual=target.get(k)
        if actual is None:
            uncertain=True
        elif s["kind"]=="exact" and s["value"]!=actual:
            return "no_match"
        elif s["kind"]=="one_of" and actual not in s["values"]:
            return "no_match"
    return "indeterminate" if uncertain else "match"

def cells(condition, domain=None):
    validate("condition",condition)
    if domain is not None:
        validate("condition_domain",domain)
        if len(domain["values"])>MAX_CELLS:
            return None
    kind=condition["kind"]
    if kind=="unknown":
        return None
    if domain is None:
        return [None] if kind=="unconditional" else None
    axis=domain["axis"]
    available=set(domain["values"])
    if kind=="unconditional":
        selected=available
    elif condition["axis"]!=axis:
        return None
    elif kind=="any":
        selected=available
    elif kind=="exact":
        selected={condition["value"]}
    else:
        selected=set(condition["values"])
    if not selected or not selected<=available:
        return None
    return [{"axis":axis,"value":v} for v in sorted(selected)]

def resolution_map(mappings):
    table={}
    for m in mappings:
        validate("mapping",m)
        symbol,target=m["symbol"],m["target"]
        if symbol["kind"]!=target["kind"] or symbol["registry"]!=target["registry"] or symbol["id"]!=target["id"] or "provider" not in target:
            fail("mapping requires fixed provider of same coordinate")
        k=key(symbol)
        bucket=table.setdefault(k,{})
        bucket[key(target)]=target
    return table

def resolve_slot(slot, table):
    """Return fixed slot or None for unresolved/ambiguous contextual identity."""
    def visit(x):
        if isinstance(x,list):
            return [visit(v) for v in x]
        if not isinstance(x,dict):
            return x
        if x.get("kind") in ("resource","collection"):
            candidates=table.get(key(x))
            if candidates is not None:
                if len(candidates)!=1:
                    raise ProtocolError("ambiguous provider")
                return deepcopy(next(iter(candidates.values())))
            if "provider" not in x:
                raise ProtocolError("unresolved provider")
        return {k:visit(v) for k,v in x.items()}
    try:
        return visit(slot)
    except ProtocolError:
        return None

def condition_covers(observed, cell, domain):
    covered=cells(observed,domain)
    return covered is not None and cell in covered

def evidence_state(record,target,cell=None,domain=None,*,impact="none_known",required=(),extensions=None,expected_input_hash=None):
    r=normalize_record(record,extensions)
    match=scope_match(r["scope"],target,required)
    if match=="no_match":
        return {"applicability":"not_applicable","conflict":False}
    if match!="match":
        return {"applicability":"unknown","conflict":False}
    if not condition_covers(r["condition"],cell,domain):
        return {"applicability":"unknown","conflict":False}
    fingerprint=claim_fingerprint(r,extensions)
    support=[]
    refute=False
    # Explicit relevant dimensions only: a missing observation of a required
    # dimension is not equivalent to any. Runtime confirmation also pins all
    # supplied relevant target dimensions.
    for ev in r["evidence"]:
        if ev["claim_ref"]!=fingerprint or ev["relation"]=="background" or ev["method"]=="llm_summary" or expected_input_hash is not None and ev["input_hash"]!=expected_input_hash:
            continue
        needed=set(required)|set(r["scope"])
        if ev["method"] in ("runtime_observation","manual_observation","static_model"):
            needed|=set(target)
        if scope_match(ev["observation_scope"],target,needed)!="match" or not condition_covers(ev["observation_condition"],cell,domain):
            continue
        if ev["method"] in ("runtime_observation","manual_observation"):
            # An observation in one actual environment cannot establish an
            # arbitrary selector's full scope. Only explicit exact observed
            # dimensions can confirm the concrete target.
            if any(ev["observation_scope"].get(k,{}).get("kind")!="exact" for k in needed):
                continue
        if ev["coverage"]!="complete":
            continue
        method=ev["method"]
        kind=r["claim_kind"]
        status=None
        if kind=="declaration" and method=="file_declaration":
            status="confirmed"
        elif kind=="effective_behavior":
            if method in ("runtime_observation","manual_observation"):
                status="confirmed"
            elif method=="static_model":
                status="statically_resolved"
            elif method=="inheritance":
                status="inferred"
        elif kind=="reference" and method in ("document","manual_observation"):
            status="confirmed"
        if status is None:
            continue
        if ev["relation"]=="refutes":
            refute=True
        else:
            support.append(status)
    if refute and support:
        return {"applicability":"unknown","conflict":True}
    if refute or impact=="potential":
        return {"applicability":"unknown","conflict":False}
    for status in ("confirmed","statically_resolved","inferred"):
        if status in support:
            return {"applicability":status,"conflict":False}
    return {"applicability":"baseline_only" if r["claim_kind"]=="effective_behavior" and "pack" not in r["scope"] and "pack" in target else "unknown","conflict":False}

def prestate(record, resolved_slot, cell, extensions=None):
    r=normalize_record(record,extensions)
    return digest("prestate",{"claim":claim_fingerprint(r,extensions),"resolved_slot":resolved_slot,"cell":cell})

def _compare(slot,claim_kind,cell):
    return key([slot,claim_kind,cell])

def validate_override(raw,extensions=None):
    validate("override",raw)
    ov=deepcopy(raw)
    ov["condition"]=normalize_condition(ov["condition"])
    seen=set()
    for exp in ov["expected"]:
        k=key(exp.get("cell"))
        if k in seen:
            fail("duplicate expectation cell")
        seen.add(k)
        ids=[c["id"] for c in exp["candidates"]]
        if len(set(ids))!=len(ids):
            fail("duplicate expected candidate")
    if ov["op"]=="add" and any(x["candidates"] for x in ov["expected"]):
        fail("add expects empty candidates")
    if ov["op"]!="add" and any(not x["candidates"] for x in ov["expected"]):
        fail("replace/mask needs candidates")
    if "record" in ov:
        rec=normalize_record(ov["record"],extensions)
        if rec["claim_kind"]!=ov["claim_kind"] or rec["domain"]!=ov["domain"]:
            fail("replacement changes claim kind/domain")
        # The replacement may have a different ID but must describe the same slot.
        # Contextual resolution is checked again before applying.
        ov["record"]=rec
    return ov

def override_fingerprint(override,extensions=None):
    ov=validate_override(override,extensions)
    v={k:ov[k] for k in ("target","domain","op","slot","claim_kind","condition")}
    v["expected"]=sorted([{"cell":e.get("cell"),"candidates":sorted(e["candidates"],key=key)} for e in ov["expected"]],key=key)
    if "record" in ov:
        v["claim"]=claim_fingerprint(ov["record"],extensions)
    return digest("override-claim",v)

def compose(base,overrides,target,*,domain=None,mappings=(),required=("minecraft",),impacted_domains=(),extensions=None,context_for=None,expected_input_hash=None):
    """Deterministic one-axis composition. Returns rows and explicit diagnostics.

    Invalid/overlapping operations are not applied, including all cells of a
    failed multi-cell operation. This is a pure proposal evaluator, not acceptance.
    """
    if domain is not None:
        validate("condition_domain",domain)
    table=resolution_map(mappings)
    def context(record):
        req=required if record["claim_kind"]!="reference" else ()
        if context_for is not None:
            return context_for(record,req)
        return scope_match(record["scope"],target,req),target
    buckets={}
    diagnostics=[]
    uncertain=set()
    all_ids=set()
    for raw in base:
        r=normalize_record(raw,extensions)
        if r["id"] in all_ids:
            fail("duplicate base record ID")
        all_ids.add(r["id"])
        match,_=context(r)
        if match=="no_match":
            continue
        slot=resolve_slot(r["slot"],table)
        cs=cells(r["condition"],domain)
        if match!="match" or slot is None or cs is None:
            diagnostics.append({"kind":"unresolved_base","id":r["id"],"domain":r["domain"]})
            uncertain.add(r["domain"])
            continue
        for cell in cs:
            k=_compare(slot,r["claim_kind"],cell)
            buckets.setdefault(k,{"slot":slot,"claim_kind":r["claim_kind"],"cell":cell,"base":[]})["base"].append(r)
    plans=[]
    bad=set()
    op_ids=set()
    for raw in overrides:
        ov=validate_override(raw,extensions)
        if ov["id"] in op_ids:
            fail("duplicate override ID")
        op_ids.add(ov["id"])
        if any(target.get(k)!=v for k,v in ov["target"].items()) or ov["target"].get("profile")!=target.get("profile"):
            continue
        slot=resolve_slot(ov["slot"],table)
        cs=cells(ov["condition"],domain)
        if slot is None or cs is None:
            diagnostics.append({"kind":"unresolved_override","id":ov["id"],"domain":ov["domain"]})
            uncertain.add(ov["domain"])
            continue
        keys=[_compare(slot,ov["claim_kind"],cell) for cell in cs]
        expected={key(e.get("cell")):sorted(e["candidates"],key=key) for e in ov["expected"]}
        if set(expected)!={key(c) for c in cs}:
            bad.add(ov["id"])
        for k,cell in zip(keys,cs):
            bucket=buckets.get(k,{"base":[]})
            candidates=bucket["base"]
            actual=sorted([{"id":r["id"],"prestate":prestate(r,slot,cell,extensions)} for r in candidates],key=key)
            if actual!=expected.get(key(cell)) or any(r["domain"]!=ov["domain"] for r in candidates):
                bad.add(ov["id"])
            if "record" in ov:
                r=ov["record"]
                if resolve_slot(r["slot"],table)!=slot or not condition_covers(r["condition"],cell,domain) or context(r)[0]!="match":
                    bad.add(ov["id"])
        plans.append((ov,slot,cs,keys))
    owners={}
    for ov,slot,cs,keys in plans:
        for k in keys:
            owners.setdefault(k,[]).append(ov["id"])
    for ids in owners.values():
        if len(ids)>1:
            bad.update(ids)
    # Unknown domains are gathered before applying any operation, so file
    # order cannot change whether a seemingly valid operation is applied.
    for ov,slot,cs,keys in plans:
        if ov["domain"] in uncertain:
            bad.add(ov["id"])
    rows=[]
    touched=set()
    for ov,slot,cs,keys in sorted(plans,key=lambda x:x[0]["id"]):
        if ov["id"] in bad:
            diagnostics.append({"kind":"override_conflict","id":ov["id"],"domain":ov["domain"]})
            uncertain.add(ov["domain"])
            continue
        for cell,k in zip(cs,keys):
            touched.add(k)
            if ov["op"]=="mask":
                rows.append({"slot":slot,"claim_kind":ov["claim_kind"],"cell":cell,"state":"masked","applicability":"unknown","override":ov["id"],"domain":ov["domain"],"candidate_ids":sorted(r["id"] for r in buckets[k]["base"]),"claim_ref":override_fingerprint(ov,extensions)})
            else:
                r=ov["record"]
                status=evidence_state(r,context(r)[1],cell,domain,impact="potential" if r["domain"] in uncertain or r["domain"] in impacted_domains else "none_known",required=required,extensions=extensions,expected_input_hash=expected_input_hash)
                rows.append({"slot":slot,"claim_kind":ov["claim_kind"],"cell":cell,"state":"conflict" if status["conflict"] else "selected","applicability":status["applicability"],"record":r,"domain":r["domain"],"override":ov["id"]})
    for k,bucket in sorted(buckets.items()):
        if k in touched:
            continue
        candidates=sorted(bucket["base"],key=lambda r:r["id"])
        distinct={(content_hash(r,extensions),r["polarity"]) for r in candidates}
        conflict=len(distinct)>1 or any(oid in bad for oid in owners.get(k,[]))
        for r in candidates:
            status=evidence_state(r,context(r)[1],bucket["cell"],domain,impact="potential" if r["domain"] in uncertain or r["domain"] in impacted_domains else "none_known",required=required if r["claim_kind"]!="reference" else (),extensions=extensions,expected_input_hash=expected_input_hash)
            rows.append({"slot":bucket["slot"],"claim_kind":r["claim_kind"],"cell":bucket["cell"],"state":"conflict" if conflict or status["conflict"] else "reference" if r["claim_kind"]=="reference" else "selected","applicability":"unknown" if conflict else status["applicability"],"record":r,"domain":r["domain"]})
    # Late diagnostics may affect earlier rows; no confirmed conclusion survives
    # an unresolved domain in this conservative M1 evaluator.
    for row in rows:
        if row["domain"] in uncertain or row["domain"] in impacted_domains:
            row["applicability"]="unknown"
    return {"rows":sorted(rows,key=key),"diagnostics":sorted(diagnostics,key=key),"unknown_domains":sorted(uncertain|set(impacted_domains))}
