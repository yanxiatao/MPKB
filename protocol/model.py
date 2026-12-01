"""Trusted type registry and MPKS source semantics. No network or game execution."""
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal
import ipaddress
import re
from urllib.parse import urlsplit, parse_qsl
from .strict import canonical, digest, ProtocolError, fail
from .schema import validate

VERSION = "1.0.0"

def key(value):
    return canonical(value)

def sorted_set(values):
    return [v for _,v in sorted({key(v):v for v in values}.items())]

def normalize_selector(s):
    out = deepcopy(s)
    if s["kind"] == "one_of":
        out["values"] = sorted(set(s["values"]))
    return out

def normalize_scope(scope):
    return {k:normalize_selector(v) for k,v in scope.items()}

def normalize_condition(condition):
    return normalize_selector(condition)

def normalize_payload(type_id, payload):
    return _normalize_payload_inplace(type_id,deepcopy(payload))

def _normalize_payload_inplace(type_id,p):
    if type_id == "mpkb:entity" and "aliases" in p:
        p["aliases"] = sorted_set(p["aliases"])
    if type_id == "mpkb:external_resource":
        p["language"] = sorted_set(p["language"])
        for subject in p["subjects"]:
            subject["declared_scope"] = normalize_scope(subject["declared_scope"])
        p["subjects"] = sorted_set(p["subjects"])
    if type_id == "mpkb:document" and "references" in p:
        p["references"] = sorted_set(p["references"])
    # Recipe lists are NOT sets: duplicate inputs/outputs can be meaningful.
    # Only order-insensitive input/output lists are sorted, without deduplication.
    if type_id == "minecraft:recipe" and not p["ordered"]:
        for field in ("inputs", "outputs"):
            p[field] = sorted(p[field], key=key)
    return p

def checked_url(url):
    if not url.isascii() and any(ord(c)<32 for c in url):
        fail("unsafe URL")
    if any(c.isspace() or ord(c)<32 or ord(c)==127 for c in url) or "\\" in url:
        fail("unsafe URL whitespace")
    try:
        u = urlsplit(url)
        host = u.hostname
        _ = u.port
    except ValueError:
        fail("invalid URL")
    if u.scheme not in ("http","https") or not host or u.username is not None or u.password is not None:
        fail("public HTTP(S) URL required")
    if "%" in u.netloc or host.lower().rstrip(".") == "localhost" or host.lower().rstrip(".").endswith((".localhost",".local",".internal")):
        fail("unsafe host")
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        # Reject ambiguous numeric IP spellings and single-label intranet names.
        if "." not in host or re.fullmatch(r"[0-9.xXa-fA-F]+",host):
            fail("unqualified or ambiguous host")
        try:
            ascii_host=host.encode("idna").decode("ascii").rstrip(".")
        except UnicodeError:
            fail("invalid hostname")
        if any(not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?",label) for label in ascii_host.split(".")):
            fail("invalid hostname")
    else:
        if not addr.is_global or addr.is_multicast:
            fail("non-public IP")
    for k,_ in parse_qsl(u.query, keep_blank_values=True, max_num_fields=128):
        if k.lower().replace("-","_") in {"token","access_token","auth","authorization","password","secret","signature","sig","api_key","apikey","key","x_amz_signature","x_amz_credential"}:
            fail("possible credential in URL")
    return url  # Do not remove meaningful query or fragment.

def _quantity(amount, *, positive=False):
    if amount=="unknown":
        return
    v=Decimal(amount)
    if v<0 or (positive and v==0):
        fail("invalid quantity")

def _recipe(p):
    for item in p["inputs"]+p["outputs"]:
        _quantity(item["amount"], positive=True)
    for out in p["outputs"]:
        prob=out["probability"]
        if prob!="unknown" and not Decimal("0")<=Decimal(prob)<=Decimal("1"):
            fail("probability outside [0,1]")
        if out["role"]=="produces" and prob!="1":
            fail("deterministic product must have probability 1")
        if out["role"]=="chance_output" and prob=="1":
            fail("chance output cannot be marked certain")
    if not p["inputs"] and not p["outputs"]:
        fail("empty recipe")

def _external(p):
    checked_url(p["url"])
    for lang in p["language"]:
        if lang!="unknown" and not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*",lang):
            fail("invalid language tag")

def _slot(record):
    t,p=record["type"],record["payload"]
    if t=="minecraft:recipe":
        identity=p["identity"]
        if identity["kind"]=="unknown":
            return ["id",record["id"]]
        return ["recipe",p["recipe_type"],identity]
    if t=="mpkb:entity":
        return ["entity",p["resource"]]
    if t=="mpkb:fact":
        return ["fact",p["subject"],p["predicate"]]+([p["member"]] if "member" in p else [])
    if t=="mpkb:relation":
        return ["relation",p["subject"],p["predicate"],p["object"]]+([p["member"]] if "member" in p else [])
    if t=="minecraft:membership":
        return ["membership",p["collection"],p["member"]]
    return ["id",record["id"]]

@dataclass(frozen=True)
class TypeRule:
    version: str
    check: object
    normalize: object
    slot: object

def _builtin(schema, t, check=lambda p:None):
    def valid(p):
        validate(schema,p)
        check(p)
    return TypeRule(VERSION,valid,lambda p:normalize_payload(t,p),_slot)

BUILTINS={
    "mpkb:entity":_builtin("entity","mpkb:entity"),
    "mpkb:fact":_builtin("fact","mpkb:fact"),
    "mpkb:relation":_builtin("relation","mpkb:relation"),
    "mpkb:document":_builtin("document","mpkb:document"),
    "minecraft:recipe":_builtin("recipe","minecraft:recipe",_recipe),
    "minecraft:membership":_builtin("membership","minecraft:membership"),
    "mpkb:external_resource":_builtin("external","mpkb:external_resource",_external),
}

def rule_for(record, extensions=None):
    t=record["type"]
    rule=BUILTINS.get(t)
    if rule is None:
        rule=(extensions or {}).get(t)
    if not isinstance(rule,TypeRule) or record["type_version"]!=rule.version:
        fail("unregistered type/version")
    return rule

def normalize_record(record, extensions=None):
    validate("knowledge",record)
    rule=rule_for(record,extensions)
    out=deepcopy(record)
    # Built-in payloads already passed the knowledge schema above; extension
    # checks are not represented by that schema and must still run before normalization.
    if rule is BUILTINS.get(out["type"]):
        # Knowledge schema validated the original built-in payload. The known
        # normalizers only reorder/deduplicate; revalidate changed values to
        # retain all constraints, and always run the semantic type check.
        original=record["payload"]
        out["payload"]=_normalize_payload_inplace(out["type"],out["payload"])
        if out["payload"]!=original:
            rule.check(out["payload"])
        elif out["type"]=="minecraft:recipe":
            _recipe(out["payload"])
        elif out["type"]=="mpkb:external_resource":
            _external(out["payload"])
    else:
        rule.check(out["payload"])
        out["payload"]=rule.normalize(out["payload"])
        rule.check(out["payload"])
    out["scope"]=normalize_scope(out["scope"])
    out["condition"]=normalize_condition(out["condition"])
    if out["claim_kind"]!="reference" and "minecraft" not in out["scope"]:
        fail("game claim requires explicit MC selector")
    if out["type"]=="mpkb:external_resource" and out["claim_kind"]!="reference":
        fail("external resource is reference knowledge")
    for ev in out["evidence"]:
        ev["observation_scope"]=normalize_scope(ev["observation_scope"])
        ev["observation_condition"]=normalize_condition(ev["observation_condition"])
    out["evidence"]=sorted_set(out["evidence"])
    slot=rule.slot(out)
    validate("slot",slot)
    if "slot" in out and key(out["slot"])!=key(slot):
        fail("provided slot differs from trusted type rule")
    out["slot"]=slot
    return out

def _content_hash_normalized(r):
    return digest("content",{k:r[k] for k in ("type","type_version","payload")})

def content_hash(record, extensions=None):
    return _content_hash_normalized(normalize_record(record,extensions))

def _claim_fingerprint_normalized(r,content=None):
    return digest("claim",{
        "type":r["type"],"type_version":r["type_version"],"slot":r["slot"],
        "claim_kind":r["claim_kind"],"polarity":r["polarity"],
        "scope":r["scope"],"condition":r["condition"],"domain":r["domain"],
        "content_hash":_content_hash_normalized(r) if content is None else content,
    })

def claim_fingerprint(record, extensions=None):
    return _claim_fingerprint_normalized(normalize_record(record,extensions))

def validate_catalog(catalog):
    validate("catalog",catalog)
    def by_id(items, fn):
        result={}
        for v in items:
            k=fn(v)
            if k in result:
                fail("duplicate catalog identity")
            result[k]=v
        return result
    families=by_id(catalog["families"],lambda v:v["id"])
    distributions=by_id(catalog["distributions"],lambda v:v["id"])
    artifacts=by_id(catalog["artifacts"],lambda v:(v["distribution"],v["hash"]))
    packs=by_id(catalog["packs"],lambda v:v["id"])
    for d in distributions.values():
        if d["family"] not in families:
            fail("unknown Mod family")
    for a in artifacts.values():
        if a["distribution"] not in distributions or any(d not in distributions for d in a.get("dependencies",[])):
            fail("unknown artifact distribution/dependency")
    for p in packs.values():
        env=p["environment"]
        if env.get("pack")!=p["id"] or env.get("version")!=p["current_version"]:
            fail("pack environment/version mismatch")
        mods=by_id(env["mods"],lambda v:v["distribution"])
        for mod in mods.values():
            a=artifacts.get((mod["distribution"],mod["artifact"]))
            if not a or a["version"]!=mod["version"] or a["minecraft"]!=env["minecraft"] or distributions[mod["distribution"]]["loader"]!=env["loader"]:
                fail("pack artifact/loader/version mismatch")
            if env["inventory_complete"] and any(dep not in mods for dep in a.get("dependencies",[])):
                fail("missing dependency in complete inventory")
    return catalog

def validate_source(source, extensions=None):
    validate("source",source)
    catalog=validate_catalog(source["catalog"])
    records={}
    overrides=set()
    for raw in source["knowledge"]:
        rec=normalize_record(raw,extensions)
        if rec["id"] in records:
            fail("duplicate knowledge ID")
        records[rec["id"]]=rec
    # Pack target and replacement records are validated; all slot/prestate checks
    # belong to the pure composition helper for the fixed target context.
    pack_versions={p["id"]:p["current_version"] for p in catalog["packs"]}
    from .compose import validate_override
    for raw in source["overrides"]:
        ov=validate_override(raw,extensions)
        if ov["id"] in overrides or ov["id"] in records:
            fail("duplicate source ID")
        overrides.add(ov["id"])
        if pack_versions.get(ov["target"]["pack"])!=ov["target"]["version"]:
            fail("override target not current supported pack")
        if "record" in ov:
            rec=ov["record"]
            if rec["id"] in records and key(records[rec["id"]])!=key(rec):
                fail("replacement record ID collision")
            records[rec["id"]]=rec
    catalogs={
        "mod_family":{x["id"] for x in catalog["families"]},
        "mod_distribution":{x["id"] for x in catalog["distributions"]},
        "pack":set(pack_versions),
        "knowledge":set(records),
    }
    for rec in records.values():
        p=rec["payload"]
        if rec["type"]=="mpkb:document":
            for ref in p.get("references",[]):
                target=records.get(ref["id"])
                if target is None or ref["kind"]=="pinned" and content_hash(target,extensions)!=ref["content_hash"]:
                    fail("missing or mismatched required reference")
        if rec["type"]=="mpkb:external_resource":
            for subject in p["subjects"]:
                if subject["kind"] in catalogs and subject["id"] not in catalogs[subject["kind"]] and not subject.get("unresolved",False):
                    fail("unknown external resource subject")
    return source
