"""Validate trusted bundled schema; no remote schema loading."""
from pathlib import Path
from jsonschema import Draft202012Validator
from .strict import loads, ProtocolError, check_tree

SCHEMA = loads(Path(__file__).with_name("mpks.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)

def validate(kind, value):
    check_tree(value)
    if kind not in SCHEMA["$defs"]:
        raise ProtocolError("unknown schema definition")
    # Use the full root schema so local references resolve deterministically.
    validator = Draft202012Validator({"$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"], "$ref": "#/$defs/" + kind})
    error = next(validator.iter_errors(value), None)
    if error:
        where = "/".join(map(str, error.absolute_path))
        raise ProtocolError(f"{kind}/{where}: {error.message[:300]}")
    return value
