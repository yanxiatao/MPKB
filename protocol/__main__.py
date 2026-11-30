"""Small local validation CLI; not M2 repository/publishing."""
import argparse
import sys
from pathlib import Path
from .strict import loads,canonical,ProtocolError
from .schema import validate
from .model import normalize_record,validate_catalog,validate_source,content_hash,claim_fingerprint
from .compose import validate_override

def main():
    p=argparse.ArgumentParser(description="MPKS M1 validation and canonicalization")
    p.add_argument("command",choices=("canonical","validate","hash"))
    p.add_argument("file",type=Path)
    p.add_argument("--kind",default="knowledge",choices=("knowledge","catalog","source","override","coverage","report"))
    a=p.parse_args()
    try:
        v=loads(a.file.read_bytes())
        if a.command=="canonical":
            result=v
        elif a.command=="hash":
            result={"content_hash":content_hash(v),"claim_ref":claim_fingerprint(v)}
        else:
            handlers={"knowledge":normalize_record,"catalog":validate_catalog,"source":validate_source,"override":validate_override}
            result=handlers[a.kind](v) if a.kind in handlers else validate(a.kind,v)
        sys.stdout.buffer.write(canonical(result)+b"\n")
    except (ProtocolError,OSError) as ex:
        print(f"MPKS: {ex}",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
