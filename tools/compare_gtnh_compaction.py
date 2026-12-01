"""Compare fixed real input, logical output, storage and local publish metrics."""
import argparse,json
from pathlib import Path

def compare(a,b):
    assert a["phase"]==b["phase"]=="complete"
    assert a["verified_release"] and b["verified_release"]
    for key in ("source_sha256","sampled_recipes","rows","view_id","counts","unmodeled","inventory","index_counts","benchmark_harness_sha256"):
        assert a[key]==b[key],key+" changed"
    values={}
    for k in ("extraction_seconds","build_seconds","publish_verify_seconds","snapshot_seconds","peak_rss_kib_linux"):
        values[k]=(a[k],b[k])
    for role in ("data","docs","index"):
        values[role+"_bytes"]=(a["physical_assets"]["bytes_by_role"][role],b["physical_assets"]["bytes_by_role"][role])
        values[role+"_files"]=(a["physical_assets"]["files_by_role"][role],b["physical_assets"]["files_by_role"][role])
    for k in ("bytes","files"):values["upload_"+k]=(a["upload_capacity"][k],b["upload_capacity"][k])
    values["total_seconds"]=tuple(sum(x[k] for k in ("scan_seconds","extraction_seconds","build_seconds","publish_verify_seconds","snapshot_seconds")) for x in (a,b))
    out={"sampled_recipes":a["sampled_recipes"],"rows":a["rows"],"view_id":a["view_id"],
         "metrics":{k:{"old":x,"new":y,"change_pct":round((y/x-1)*100,2) if x else None} for k,(x,y) in values.items()},
         "old_breakdown":a["storage_breakdown"],"new_breakdown":b["storage_breakdown"],
         "old_html":a["html_breakdown"],"new_html":b["html_breakdown"],
         "old_query":a.get("query_probe"),"new_query":b.get("query_probe"),
         "capacity":{"old":a["upload_capacity"],"new":b["upload_capacity"]},
         "targets":{"one_gb":b["upload_capacity"]["bytes"]<=1000000000,
                    "ten_thousand_files":b["upload_capacity"]["files"]<=10000,
                    "fifteen_minutes":values["total_seconds"][1]<=900},
         "gates":{"smaller_data":values["data_bytes"][1]<values["data_bytes"][0],
                  "fewer_html":values["docs_files"][1]<values["docs_files"][0],
                  "smaller_upload":values["upload_bytes"][1]<values["upload_bytes"][0],
                  "fewer_upload_files":values["upload_files"][1]<values["upload_files"][0],
                  "baseline_query":a.get("query_probe",{}).get("status")=="success",
                  "candidate_query":b.get("query_probe",{}).get("status")=="success",
                  "same_query_row":bool(a.get("query_probe",{}).get("row_hash")) and a["query_probe"]["row_hash"]==b.get("query_probe",{}).get("row_hash")}}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("old",type=Path);p.add_argument("new",type=Path)
    p.add_argument("--gate",action="store_true");p.add_argument("--output",type=Path);a=p.parse_args()
    report=compare(json.loads(a.old.read_text()),json.loads(a.new.read_text()))
    if a.output:a.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,sort_keys=True),flush=True)
    if a.gate and not all(report["gates"].values()):raise SystemExit("real compaction gate failed")
