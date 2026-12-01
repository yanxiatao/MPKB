"""Speed-only real comparison. Exact physical output is an invariant."""
import argparse,json
from pathlib import Path
from .compare_gtnh_compaction import compare

def compare_speed(a,b):
    report=compare(a,b)
    # This candidate changes validation/CPU work, never representation.
    report["gates"]={
        "baseline_query":report["gates"]["baseline_query"],
        "candidate_query":report["gates"]["candidate_query"],
        "same_query_row":report["gates"]["same_query_row"],
        "same_physical_assets":a["physical_assets"]==b["physical_assets"],
        "same_storage_breakdown":a["storage_breakdown"]==b["storage_breakdown"],
        "same_html":a["html_breakdown"]==b["html_breakdown"],
        "same_upload_bytes_and_files":all(a["upload_capacity"][k]==b["upload_capacity"][k] for k in ("bytes","files")),
    }
    report["timings"]={"old":a["stage_seconds"],"new":b["stage_seconds"]}
    # Time is reported, not used to hide results or change semantics.
    report["faster_total"]=report["metrics"]["total_seconds"]["new"]<report["metrics"]["total_seconds"]["old"]
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("old",type=Path);p.add_argument("new",type=Path)
    p.add_argument("--gate",action="store_true");p.add_argument("--output",type=Path);a=p.parse_args()
    report=compare_speed(json.loads(a.old.read_text()),json.loads(a.new.read_text()))
    if a.output:a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,sort_keys=True),flush=True)
    if a.gate and not all(report["gates"].values()):raise SystemExit("speed-only integrity or physical equivalence gate failed")
