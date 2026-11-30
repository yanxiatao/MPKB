"""Reproduce public-repository file counts from a fixed local Git commit.

No checkout or execution of upstream code. Git tree metadata only; does not
inspect JAR contents, dynamic registration or actual effective knowledge.
"""
import argparse
import json
import re
import subprocess
from collections import defaultdict

def category(path):
    p=path.lower()
    if re.search(r"(?:^|/)(?:scripts|server_scripts|startup_scripts|client_scripts)/",p) and re.search(r"\.(js|zs|groovy|lua)$",p):return "script"
    if re.search(r"(?:^|/)(?:recipes|recipe)/.+\.json$",p):return "recipe_json"
    if re.search(r"(?:^|/)tags/.+\.json$",p):return "tag_json"
    if re.search(r"(?:^|/)lang/[^/]+\.(lang|json)$",p):return "language"
    if "quest" in p and re.search(r"\.(json|snbt|nbt|txt|cfg)$",p):return "quest_file"
    if re.search(r"(?:^|/)(?:config|defaultconfigs|serverconfig)/",p):return "config"
    if p.endswith(".jar"):return "jar"
    return "other"

PATHS={
    "kubejs_server_scripts":r"^kubejs/server_scripts/.+\.js$",
    "kubejs_client_scripts":r"^kubejs/client_scripts/.+\.js$",
    "kubejs_startup_scripts":r"^kubejs/startup_scripts/.+\.js$",
    "ftbquest_chapter_files":r"^config/ftbquests/quests/chapters/.+\.snbt$",
    "betterquesting_quest_definition_json":r"^config/betterquesting/DefaultQuests/Quests/.+\.json$",
    "betterquesting_questline_json":r"^config/betterquesting/DefaultQuests/QuestLines/.+\.json$",
}
def summarize(entries):
    groups=defaultdict(lambda:{"files":0,"bytes":0,"hashes":set()})
    counts={k:0 for k in PATHS};blobs=links=symlinks=0
    for e in entries:
        if e["type"]=="commit":links+=1;continue
        if e["type"]!="blob":continue
        blobs+=1
        if e["mode"]=="120000":symlinks+=1
        p=e["path"];v=groups[category(p)];v["files"]+=1;v["bytes"]+=e["size"];v["hashes"].add(e["sha"])
        for k,pattern in PATHS.items():
            if re.search(pattern,p):counts[k]+=1
    return {"tracked_blobs":blobs,"gitlinks":links,"symlink_blobs":symlinks,
        "categories":{k:{"files":v["files"],"bytes":v["bytes"],"unique_blobs":len(v["hashes"])} for k,v in sorted(groups.items())},
        "path_counts":counts,"coverage":"partial","runtime_registration":"unknown"}
def survey(repo,commit):
    if not re.fullmatch(r"[0-9a-f]{40}",commit):raise ValueError("fixed full commit required")
    raw=subprocess.check_output(["git","-C",repo,"ls-tree","-r","-l","-z",commit],timeout=60)
    if len(raw)>32*1024*1024:raise ValueError("tree metadata limit")
    entries=[]
    for item in raw.split(b"\0"):
        if not item:continue
        meta,path=item.split(b"\t",1);mode,typ,sha,size=meta.decode("ascii").split()
        entries.append({"mode":mode,"type":typ,"sha":sha,"size":0 if size=="-" else int(size),"path":path.decode("utf8",errors="surrogateescape")})
    return {"commit":commit,**summarize(entries)}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",required=True);p.add_argument("--commit",required=True);p.add_argument("--output")
    a=p.parse_args();out=json.dumps(survey(a.repo,a.commit),ensure_ascii=True,indent=2,sort_keys=True)+"\n"
    if a.output:
        with open(a.output,"x",encoding="utf8") as f:f.write(out)
    print(out,end="")
