"""Pure automatic-producer reconciliation; Git acceptance remains outside M1."""
from copy import deepcopy
from .strict import canonical,digest,fail
from .schema import validate
from .model import normalize_record,key
from .compose import validate_override,scope_match

def part_hash(part):
    validate("fragment",part)
    return digest("report-part",part)

def _item(item, extensions):
    validate("contribution",item)
    item=deepcopy(item)
    if item["kind"]=="knowledge":
        item["value"]=normalize_record(item["value"],extensions)
    elif item["kind"]=="override":
        item["value"]=validate_override(item["value"],extensions)
    return item

def reconcile(previous, report, *, management, input_hash, ruleset_hash, environment, extensions=None):
    """Return proposed upserts/withdrawals/stale/kept entries; never edit source.

    previous entries are trusted accepted contribution envelopes:
    {management: object or null, input_hash, ruleset_hash, item: contribution}.
    Distinct contributors may support identical logical knowledge.
    """
    validate("report",report)
    validate("management",management)
    validate("environment",environment)
    validate("hash",input_hash)
    validate("hash",ruleset_hash)
    if report["management"]!=management:
        fail("unapproved producer ownership")
    if report["input_hash"]!=input_hash or report["ruleset_hash"]!=ruleset_hash or key(report["environment"])!=key(environment):
        fail("stale or mismatched report input")
    expected=report["part_hashes"]
    if len(report["parts"])!=len(expected):
        fail("incomplete report parts")
    items={}
    indices=set()
    for part in report["parts"]:
        idx=part["index"]
        if idx>=len(expected) or idx in indices or part_hash(part)!=expected[idx]:
            fail("report part hash/index mismatch")
        indices.add(idx)
        if any(part[k]!=report[k] for k in ("management","input_hash","ruleset_hash")):
            fail("mixed report parts")
        for raw in part["items"]:
            item=_item(raw,extensions)
            if item["key"] in items:
                fail("duplicate contribution key")
            value=item["value"]
            if item["kind"] in ("knowledge","override","coverage") and value["domain"]!=management["domain"]:
                fail("contribution outside approved domain")
            if item["kind"]=="override" and (value["target"].get("pack")!=environment.get("pack") or value["target"].get("version")!=environment.get("version") or value["target"].get("profile")!=environment.get("profile")):
                fail("contribution outside target pack")
            if item["kind"]=="coverage" and (value["input_hash"]!=input_hash or value["ruleset_hash"]!=ruleset_hash):
                fail("coverage input mismatch")
            items[item["key"]]=item
    # Full output coverage must describe the actual managed environment, not
    # a smaller or unrelated pack/MC context. A standalone mod analysis uses
    # its single fixed distribution/artifact when the inventory has one.
    scope_target={k:environment[k] for k in ("minecraft","loader","pack","version","profile","config") if k in environment}
    if "pack" not in environment and len(environment["mods"])==1:
        scope_target.update({k:environment["mods"][0][k] for k in ("distribution","artifact")})
    def covers_target(c):
        return scope_match(c["scope"],scope_target,tuple(scope_target))=="match"
    for c in report["coverage"]:
        if c["domain"]!=management["domain"] or c["input_hash"]!=input_hash or c["ruleset_hash"]!=ruleset_hash:
            fail("coverage outside approved report scope")
    complete=report["mode"]=="full" and report["status"]=="ok" and report["output_coverage"]=="complete" and bool(report["coverage"]) and all(
        covers_target(c) and all(c[k]=="complete" for k in ("input_state","parse_state","semantic_state")) for c in report["coverage"]
    )
    owned={}
    kept=[]
    for entry in previous:
        item=_item(entry["item"],extensions)
        if entry.get("management")!=management:
            kept.append(entry)
            continue
        if item["key"] in owned:
            fail("duplicate accepted owned contribution")
        owned[item["key"]]=entry
    explicit=set(report["withdraw"])
    if explicit & set(items):
        fail("withdraw and upsert collide")
    if not explicit<=set(owned):
        fail("cannot withdraw another producer or unknown item")
    if explicit and (report["status"]!="ok" or report["mode"]=="full" and not complete):
        fail("withdrawal requires accepted complete or successful explicit delta")
    if report["status"]=="failed" and items:
        fail("failed report cannot supply upserts")
    withdrawal=(set(owned)-set(items) if complete else set())|explicit
    upsert=[]
    stale=[]
    for k,item in items.items():
        new={"management":deepcopy(management),"input_hash":input_hash,"ruleset_hash":ruleset_hash,"item":item}
        old=owned.get(k)
        if old is not None and key(old)==key(new):
            kept.append(old)
        else:
            upsert.append(new)
    for k,entry in owned.items():
        if k in items or k in withdrawal:
            continue
        kept.append(entry)
        if entry.get("input_hash")!=input_hash or entry.get("ruleset_hash")!=ruleset_hash or report["status"]!="ok" or report["output_coverage"]!="complete":
            stale.append({"management":management,"key":k,"reason":"recheck current applicability"})
    return {"complete_output":complete,"upsert":sorted(upsert,key=key),"withdraw":sorted([{"management":management,"key":k} for k in withdrawal],key=key),"stale":sorted(stale,key=key),"keep":sorted(kept,key=key)}
