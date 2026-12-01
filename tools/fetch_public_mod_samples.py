"""Resolve exact listed filenames using public Modrinth metadata, never guess CDN URLs.

Exact filename and MC/Forge matching is not proof of CurseForge byte identity.
The actual API version, URL, SHA512 and size are recorded. Unavailable entries
are reported, not silently replaced by a later release.
"""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request
from time import sleep

SAMPLES={
 "e6e":("1.16.5",[
    ("botania","Botania-1.16.5-420.3.jar"),
    ("create","create-mc1.16.5_v0.3.2g.jar"),
    ("farmers-delight","FarmersDelight-1.16.5-0.6.0.jar"),
    ("mekanism","Mekanism-1.16.5-10.1.2.457.jar")]),
 "atm9":("1.20.1",[
    ("ae2","appliedenergistics2-forge-15.4.9.jar"),
    ("botania","Botania-1.20.1-450-FORGE.jar"),
    ("create","create-1.20.1-6.0.6.jar"),
    ("farmers-delight","FarmersDelight-1.20.1-1.2.9.jar"),
    ("mekanism","Mekanism-1.20.1-10.4.15.75.jar")])
}
def request(url,max_bytes,host):
    u=urllib.parse.urlsplit(url)
    if u.scheme!="https" or u.hostname!=host or u.username or u.password:raise ValueError("unexpected download host")
    req=urllib.request.Request(url,headers={"User-Agent":"yanxiatao/MPKB real-file benchmark (github.com/yanxiatao/MPKB)"})
    with urllib.request.urlopen(req,timeout=60) as r:
        if urllib.parse.urlsplit(r.url).hostname!=host:raise ValueError("unexpected final download host")
        raw=r.read(max_bytes+1)
        if len(raw)>max_bytes:raise ValueError("download budget")
        return raw
def run(pack,root):
    root.mkdir(parents=True,exist_ok=True)
    mc,mods=SAMPLES[pack];results=[]
    for slug,name in mods:
        try:
            query=urllib.parse.urlencode({"loaders":json.dumps(["forge"]),"game_versions":json.dumps([mc])})
            versions=json.loads(request("https://api.modrinth.com/v2/project/"+slug+"/version?"+query,8*1024*1024,"api.modrinth.com"))
            matches=[(v["id"],x) for v in versions for x in v["files"] if x["filename"]==name]
            if len(matches)!=1:raise ValueError("no unique exact filename")
            vid,item=matches[0];size=item["size"]
            if type(size) is not int or not 1<=size<=128*1024*1024:raise ValueError("artifact size budget")
            data=request(item["url"],size,"cdn.modrinth.com")
            digest=hashlib.sha512(data).hexdigest()
            if len(data)!=size or digest!=item["hashes"]["sha512"]:raise ValueError("artifact integrity")
            (root/name).write_bytes(data)
            results.append({"name":name,"status":"fetched","version_id":vid,"url":item["url"],"sha512":digest,"bytes":size})
        except (OSError,ValueError,TypeError,KeyError) as err:results.append({"name":name,"status":"unavailable","reason":str(err)[:200]})
        sleep(.2)
    return {"pack":pack,"selection":"exact public filename and MC/Forge; not full installed artifact inventory","files":results}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--pack",choices=SAMPLES,required=True);p.add_argument("--mods",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=run(a.pack,a.mods);a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n");print(json.dumps(r),flush=True)
