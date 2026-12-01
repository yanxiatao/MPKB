"""Bounded strict UTF-8 JSON; RFC 8785 safe-integer subset."""
import hashlib
import json
import re
import rfc8785

MAX_BYTES = 16 * 1024 * 1024
MAX_DEPTH = 64
MAX_NODES = 1_000_000
MAX_SAFE = 2**53 - 1
_SURROGATE = re.compile(r"[\ud800-\udfff]")
# Linear runs of ordinary string characters separated by single escapes.
# Valid JSON strings are consumed as units; malformed inputs still fail json.loads.
_STRUCTURE = re.compile(r'"[^"\\]*(?:\\[\s\S][^"\\]*)*"|[\[\]{}]')

class ProtocolError(ValueError):
    pass

def fail(message):
    raise ProtocolError(message)

def _integer(token):
    if token == "-0" or len(token) > 17:
        fail("invalid integer token")
    n = int(token)
    if abs(n) > MAX_SAFE:
        fail("unsafe integer")
    return n

def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate object key")
        result[key] = value
    return result

def check_tree(value):
    stack, count = [(value, 0)], 0
    while stack:
        v, depth = stack.pop()
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            fail("JSON tree budget")
        if type(v) is str:
            if not v.isascii() and _SURROGATE.search(v):
                fail("lone surrogate")
        elif v is None or type(v) is bool:
            pass
        elif type(v) is int:
            if abs(v) > MAX_SAFE:
                fail("unsafe integer")
        elif type(v) is list:
            stack.extend((x, depth + 1) for x in v)
        elif type(v) is dict:
            for k, x in v.items():
                if type(k) is not str:
                    fail("non-string key")
                stack.extend(((k, depth + 1), (x, depth + 1)))
        else:
            fail("not a safe JSON value")
    return value

def loads(raw):
    if isinstance(raw, str):
        try:
            raw = raw.encode("utf-8", "strict")
        except UnicodeError as e:
            raise ProtocolError("invalid Unicode") from e
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        fail("JSON byte budget")
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("BOM forbidden")
    try:
        s = raw.decode("utf-8", "strict")
        depth = 0
        for token in _STRUCTURE.finditer(s):
            ch = s[token.start()]
            if ch in "[{":
                depth += 1
                if depth > MAX_DEPTH:
                    fail("JSON depth budget")
            elif ch in "]}":
                depth -= 1
        v = json.loads(s, object_pairs_hook=_pairs, parse_int=_integer,
                       parse_float=lambda _: fail("fraction/exponent forbidden"),
                       parse_constant=lambda _: fail("nonfinite number"))
        return check_tree(v)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as e:
        raise ProtocolError("invalid JSON") from e

def canonical(value):
    check_tree(value)
    try:
        result = rfc8785.dumps(value)
    except (ValueError, TypeError, UnicodeError) as e:
        raise ProtocolError("canonicalization failed") from e
    if len(result) > MAX_BYTES:
        fail("canonical byte budget")
    return result

def sha256(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()

def digest(domain, value):
    return sha256(canonical({"format": "mpks/" + domain + "/1", "value": value}))
