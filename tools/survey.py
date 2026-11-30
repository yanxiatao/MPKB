"""Offline, read-only inventory of local modpack files; no game/script execution.

Counts observations, NOT unique game items, recipes, or actual effective knowledge.
Does not fetch modpacks, extract archives, read credentials or upload any files.
"""
import argparse
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
import zipfile

SAMPLES={
    "e6e":{"name":"Enigmatica 6 - Expert","minecraft":"1.16.5"},
    "atm9":{"name":"All the Mods 9","minecraft":"1.20.1"},
    "gtnh":{"name":"GT New Horizons","minecraft":"1.7.10"},
}
MAX_ENTRIES=250000
MAX_FILE=16*1024*1024
MAX_JAR=1024*1024*1024

def category(path):
    p=path.lower().replace("\\","/")
    if re.search(r"(?:^|/)(?:recipes|recipe)/.+\.json$",p):return "recipe_json"
    if re.search(r"(?:^|/)(?:tags)/.+\.json$",p):return "tag_json"
    if re.search(r"(?:^|/)lang/[^/]+\.(?:lang|json)$",p):return "language"
    if p.endswith(".class"):return "class"
    if re.search(r"(?:^|/)(?:scripts|server_scripts|startup_scripts|client_scripts)/",p) and p.endswith((".zs",".js",".groovy",".lua")):return "script"
    if "quest" in p and p.endswith((".json",".snbt",".nbt",".txt",".cfg")):return "quest_file"
    if re.search(r"(?:^|/)(?:config|defaultconfigs|serverconfig)/",p):return "config"
    return None

def checksum(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def survey(root,sample,version):
    root=Path(root)
    if not root.is_dir() or root.is_symlink():raise ValueError("local pack directory required")
    if not version.strip():raise ValueError("explicit installed pack version required")
    counts=Counter();sizes=Counter();errors=Counter();jar_hashes=set();language_keys=Counter();scanned=0
    def observe(cat,size):
        counts[cat]+=1;sizes[cat]+=size
    def language(raw,cat,p):
        if cat!="language":return
        try:
            text=raw.decode("utf-8-sig")
            if p.lower().endswith(".json"):
                obj=json.loads(text)
                if not isinstance(obj,dict):raise ValueError("language object")
                n=sum(isinstance(v,str) for v in obj.values())
            else:n=sum("=" in l and not l.lstrip().startswith("#") for l in text.splitlines())
            language_keys[Path(p).name]+=n
        except (ValueError,UnicodeError,RecursionError):errors["invalid_language"]+=1
    def walk(folder):
        # Never follow symlinks, worlds, saves, logs, screenshots or launcher data.
        import os
        for directory,dirs,files in os.walk(folder,followlinks=False):
            dirs[:]=sorted(x for x in dirs if not (Path(directory)/x).is_symlink())
            for f in sorted(files):
                p=Path(directory)/f
                if p.is_file() and not p.is_symlink():yield p
    mods=root/"mods"
    if mods.is_symlink():raise ValueError("mods directory symlink forbidden")
    if mods.is_dir():
        for jar in walk(mods):
            if jar.suffix.lower()!=".jar":continue
            scanned+=1
            if scanned>MAX_ENTRIES:raise ValueError("inventory file limit")
            size=jar.stat().st_size
            observe("jar",size)
            if size>MAX_JAR:errors["oversize_jar"]+=1;continue
            try:
                digest=checksum(jar)
                if digest in jar_hashes:counts["duplicate_jar"]+=1;continue
                jar_hashes.add(digest)
                with zipfile.ZipFile(jar) as z:
                    entries=z.infolist()
                    if len(entries)>MAX_ENTRIES:errors["jar_entry_limit"]+=1;continue
                    for entry in entries:
                        if entry.is_dir():continue
                        cat=category(entry.filename)
                        if not cat:continue
                        observe(cat,entry.file_size)
                        if cat=="language" and entry.file_size<=MAX_FILE:
                            with z.open(entry) as f:
                                raw=f.read(MAX_FILE+1)
                            if len(raw)>MAX_FILE:errors["oversize_language"]+=1
                            else:language(raw,cat,entry.filename)
                        elif cat=="language":errors["oversize_language"]+=1
            except (OSError,zipfile.BadZipFile,RuntimeError,NotImplementedError):errors["unreadable_jar"]+=1
    else:errors["mods_directory_missing"]+=1
    for directory in ("config","defaultconfigs","scripts","kubejs","resourcepacks","datapacks","quests"):
        folder=root/directory
        if not folder.is_dir() or folder.is_symlink():continue
        for f in walk(folder):
            scanned+=1
            if scanned>MAX_ENTRIES:raise ValueError("inventory file limit")
            p=f.relative_to(root).as_posix()
            cat=category(p)
            if cat:
                size=f.stat().st_size;observe(cat,size)
                if cat=="language" and size<=MAX_FILE:
                    try:language(f.read_bytes(),cat,p)
                    except OSError:errors["unreadable_language"]+=1
            elif f.suffix.lower() in (".zip",".jar"):
                observe("uninspected_nested_archive",f.stat().st_size)
    return {"format":"mpkb-pack-survey/1","sample":sample,"name":SAMPLES[sample]["name"],
        "minecraft":SAMPLES[sample]["minecraft"],"pack_version":version,
        "observed_counts":dict(sorted(counts.items())),"observed_bytes":dict(sorted(sizes.items())),
        "unique_jar_hash_count":len(jar_hashes),"language_key_observations_by_file":dict(sorted(language_keys.items())),
        "errors":dict(sorted(errors.items())),"runtime_registration":"unknown",
        "coverage":"partial","notes":["counts are file and language-key observations, not unique items or effective recipes",
        "dynamic Java registration, script effects, NBT quests, nested resource archives and runtime data are not resolved",
        "duplicate JAR content is counted once for internal entries; no cross-pack semantic dedup claim",
        "only local installed pack files; no downloading, game execution or upload"]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sample",choices=SAMPLES,required=True);p.add_argument("--root",required=True,type=Path)
    p.add_argument("--version",required=True);p.add_argument("--output",type=Path)
    a=p.parse_args();result=survey(a.root,a.sample,a.version)
    raw=json.dumps(result,indent=2,ensure_ascii=False)+"\n"
    if a.output:a.output.write_text(raw,encoding="utf-8")
    print(raw,end="")
