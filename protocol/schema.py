"""Validate trusted bundled schema; no remote schema loading.

Optimize only proven disjoint required-string-const object unions. Everything
else uses the original Draft202012 keyword implementation. Never skip payload
or tree checks for untrusted values.
"""
from pathlib import Path
from functools import lru_cache
from jsonschema import Draft202012Validator, validators
from .strict import loads, ProtocolError, check_tree

SCHEMA = loads(Path(__file__).with_name("mpks.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)

def discriminator(options):
    if not isinstance(options,list) or not options:return None
    candidates=None;branches=[]
    for branch in options:
        if not isinstance(branch,dict):return None
        if set(branch)=={"$ref"}:
            ref=branch["$ref"]
            if not isinstance(ref,str) or not ref.startswith("#/$defs/"):return None
            branch=SCHEMA["$defs"].get(ref[len("#/$defs/"):])
        if not isinstance(branch,dict) or branch.get("type")!="object":return None
        props=branch.get("properties",{})
        constants={k:v["const"] for k,v in props.items() if k in branch.get("required",[]) and
                   isinstance(v,dict) and isinstance(v.get("const"),str)}
        if not constants:return None
        candidates=set(constants) if candidates is None else candidates&set(constants)
        branches.append(constants)
    for key in sorted(candidates or ()):
        values=[b[key] for b in branches]
        if len(values)==len(set(values)):return key,{v:i for i,v in enumerate(values)}
    return None

# Only lists belonging to the immutable bundled schema are cached. Keep the
# original objects alive to avoid identity reuse. Unknown schema nodes fall back.
_DISCRIMINATORS={}
def discover(node):
    if isinstance(node,dict):
        if "oneOf" in node:
            options=node["oneOf"];d=discriminator(options)
            if d is not None:_DISCRIMINATORS[id(options)]=(options,d)
        for value in node.values():discover(value)
    elif isinstance(node,list):
        for value in node:discover(value)
discover(SCHEMA)
_REFERENCE_ONE_OF=Draft202012Validator.VALIDATORS["oneOf"]

def fast_one_of(validator,options,instance,schema):
    entry=_DISCRIMINATORS.get(id(options))
    if entry is not None and entry[0] is options and type(instance) is dict:
        key,branches=entry[1];value=instance.get(key)
        if type(value) is str and value in branches:
            i=branches[value]
            # Required const rules out every other branch, even if this one
            # fails other constraints. Descend with normal reference resolver.
            yield from validator.descend(instance,options[i],schema_path=i)
            return
    yield from _REFERENCE_ONE_OF(validator,options,instance,schema)

FastValidator=validators.extend(Draft202012Validator,{"oneOf":fast_one_of})

@lru_cache(maxsize=128)
def validator_for(kind,*,reference=False):
    if kind not in SCHEMA["$defs"]:
        raise ProtocolError("unknown schema definition")
    cls=Draft202012Validator if reference else FastValidator
    return cls({"$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"], "$ref": "#/$defs/" + kind})

def validate(kind,value):
    check_tree(value)
    error=next(validator_for(kind).iter_errors(value),None)
    if error:
        where="/".join(map(str,error.absolute_path))
        raise ProtocolError(f"{kind}/{where}: {error.message[:300]}")
    return value
