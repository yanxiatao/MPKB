"""Local MPKB commands. No hosted deployment."""
import argparse
import sys
from contextlib import nullcontext
from .cache import BuildCache,disjoint_cache
from pathlib import Path
from protocol.strict import loads,canonical,ProtocolError,fail,sha256
from .source import open_source,propose,git,commit_id
from .build import build,join_partitions
from .publish import publish,rollback,verify
from .interop import refresh
from .capacity import pages_capacity
from .retention import prepare_pages

def main():
    p=argparse.ArgumentParser(description="MPKB M2 local static pipeline")
    sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("validate-source","build"):
        a=sub.add_parser(name);a.add_argument("--repo",default=".");a.add_argument("--commit",required=True);a.add_argument("--manifest",default="knowledge/manifest.json")
        if name=="build":
            a.add_argument("--output",required=True);a.add_argument("--instance");a.add_argument("--view",action="append")
            a.add_argument("--cache",help="private disposable local compiler cache (opt in)")
            a.add_argument("--cache-max-bytes",type=int,default=2*1024**3)
    a=sub.add_parser("propose");a.add_argument("--repo",default=".");a.add_argument("--base",required=True);a.add_argument("--batch",required=True);a.add_argument("--output",required=True)
    a=sub.add_parser("join");a.add_argument("--part",action="append",required=True);a.add_argument("--output",required=True)
    for name in ("publish","rollback"):
        a=sub.add_parser(name);a.add_argument("--root",required=True);a.add_argument("--archive",required=True);a.add_argument("--expected");a.add_argument("--max-files",type=int,default=16000);a.add_argument("--max-bytes",type=int,default=8*1024**3)
        a.add_argument("--stage" if name=="publish" else "--release",required=True)
    a=sub.add_parser("verify");a.add_argument("--root",required=True)
    a=sub.add_parser("pages-capacity");a.add_argument("--root",required=True);a.add_argument("--max-files",type=int,default=20000);a.add_argument("--reserve-files",type=int,default=4000);a.add_argument("--max-file-bytes",type=int,default=25*1024*1024)
    a=sub.add_parser("prepare-pages");a.add_argument("--root",required=True);a.add_argument("--archive",required=True);a.add_argument("--output",required=True);a.add_argument("--frontend");a.add_argument("--online-releases",type=int,default=2);a.add_argument("--protect-release",action="append",default=[]);a.add_argument("--expected");a.add_argument("--max-files",type=int,default=20000);a.add_argument("--reserve-files",type=int,default=4000);a.add_argument("--max-bytes",type=int,default=8*1024**3)
    a=sub.add_parser("refresh-peers");a.add_argument("--root",required=True);a.add_argument("--config",required=True);a.add_argument("--allow-loopback",action="store_true")
    args=p.parse_args()
    try:
        if args.cmd in ("validate-source","build"):
            # Bind actual trusted code bytes even for a distinct knowledge repo.
            code_root=Path(__file__).resolve().parents[1]
            code_commit=git(code_root,"rev-parse","HEAD").decode().strip()
            if git(code_root,"status","--porcelain","--","core","protocol","sdk"):
                fail("trusted compiler/protocol checkout must be clean")
            cache_path=getattr(args,"cache",None)
            if cache_path is not None:disjoint_cache(cache_path,args.output,args.repo,args.manifest)
            with (BuildCache(cache_path,max_bytes=args.cache_max_bytes) if cache_path is not None else nullcontext(None)) as cache:
                with open_source(args.repo,args.commit,args.manifest,cache=cache) as (source,plans,prov):
                    prov["code_commit"]=commit_id(code_root,code_commit)
                    if args.cmd=="validate-source":
                        result={**prov,"records":len(source["knowledge"]),"views":[v["id"] for v in plans]}
                    else:result=build(args.repo,args.commit,args.output,instance=args.instance,selected=args.view,source=source,plans=plans,provenance=prov,cache=cache)
                if cache is not None:print(canonical(cache.report()).decode(),file=sys.stderr)
        elif args.cmd=="propose":result=propose(args.repo,args.base,args.batch,args.output)
        elif args.cmd=="join":result=join_partitions(args.part,args.output)
        elif args.cmd in ("publish","rollback"):
            kw={"expected":args.expected,"max_files":args.max_files,"max_bytes":args.max_bytes}
            result=publish(args.stage,args.root,args.archive,**kw) if args.cmd=="publish" else rollback(args.root,args.archive,args.release,**kw)
        elif args.cmd=="prepare-pages":
            result=prepare_pages(args.root,args.archive,args.output,frontend=args.frontend,online_releases=args.online_releases,protected=args.protect_release,expected=args.expected,max_files=args.max_files,reserve_files=args.reserve_files,max_bytes=args.max_bytes)
        elif args.cmd=="pages-capacity":
            result=pages_capacity(args.root,max_files=args.max_files,reserve_files=args.reserve_files,max_file_bytes=args.max_file_bytes)
            sys.stdout.buffer.write(canonical(result)+b"\n")
            return 0 if result["fits_reserved_budget"] else 1
        elif args.cmd=="verify":
            r,a=verify(args.root);result={"instance":r["instance_id"],"views":len(r["views"]),"assets":len(a),"bytes":sum(x["bytes"] for x in a.values())}
        else:result=refresh(args.root,loads(Path(args.config).read_bytes()),allow_loopback=args.allow_loopback)
        sys.stdout.buffer.write(canonical(result)+b"\n")
    except (ProtocolError,OSError,ValueError,KeyError,TypeError) as e:
        print("MPKB: "+str(e)[:500],file=sys.stderr);return 1
    return 0

if __name__=="__main__":raise SystemExit(main())
