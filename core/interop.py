"""M2 loopback-only peer directory acquisition.

Remote production refresh is intentionally not enabled until a DNS-pinned
HTTPS transport is implemented. Public static readers can use explicit
HTTPS roots in the browser SDK. No redirects, recursion, credentials or
network access during source build.
"""
import ipaddress
from urllib.parse import urlsplit,urljoin
from urllib.request import build_opener,HTTPRedirectHandler,ProxyHandler,Request
from datetime import datetime,timezone
import time
from protocol.strict import loads,fail,ProtocolError
from .publish import refresh_catalog,pointer

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        fail("redirect forbidden")

def approved(url,root=None):
    u=urlsplit(url)
    try:ip=ipaddress.ip_address(u.hostname or "")
    except ValueError:fail("M2 refresh requires explicit loopback IP")
    if u.scheme!="http" or not ip.is_loopback or u.username or u.password or u.query or u.fragment or "%" in u.path or "\\" in u.path or any(x in (".","..") for x in u.path.split("/")):
        fail("unapproved loopback peer URL")
    if root:
        r=urlsplit(root)
        if (u.scheme,u.netloc)!=(r.scheme,r.netloc) or not u.path.startswith(r.path):
            fail("peer URL escaped approved root")
    return url

def get_json(url,deadline,max_bytes=512*1024):
    approved(url)
    timeout=min(5,deadline-time.monotonic())
    if timeout<=0:fail("peer deadline")
    opener=build_opener(ProxyHandler({}),NoRedirect())
    with opener.open(Request(url,headers={"Accept":"application/json","Accept-Encoding":"identity"}),timeout=timeout) as r:
        if r.geturl()!=url or r.headers.get("Content-Encoding","identity")!="identity":
            fail("unsupported peer response")
        data=bytearray()
        while True:
            if time.monotonic()>=deadline:fail("peer deadline")
            chunk=r.read(min(16384,max_bytes+1-len(data)))
            if not chunk:break
            data.extend(chunk)
            if len(data)>max_bytes:fail("peer byte budget")
        return loads(bytes(data))

def collect(peers,local_id,*,allow_loopback=False):
    if not allow_loopback:fail("explicit --allow-loopback required for M2 peer refresh")
    if not isinstance(peers,list) or len(peers)>10:fail("peer count budget")
    entries=[];unavailable=[];identities={}
    deadline=time.monotonic()+15
    for p in peers:
        if not isinstance(p,dict) or set(p)!={"instance_id","endpoint"}:fail("peer config")
        endpoint=approved(p["endpoint"])
        if not endpoint.endswith("/mpkb.json"):fail("peer endpoint")
        root=urljoin(endpoint,"./")
        instance=p["instance_id"]
        if not isinstance(instance,str) or instance==local_id or instance in identities and identities[instance]!=endpoint:
            fail("peer instance identity collision")
        identities[instance]=endpoint
        try:
            desc=get_json(endpoint,deadline)
            if desc["format"]!="mpkb-instance/1" or desc["instance_id"]!=instance:fail("peer identity mismatch")
            catalog_url=approved(urljoin(endpoint,desc["local_catalog"]),root)
            catalog=get_json(catalog_url,deadline)
            if catalog["format"]!="mpkb-catalog/1" or catalog["instance_id"]!=instance or not isinstance(catalog["packs"],list) or len(catalog["packs"])>200:fail("peer local catalog")
            rows=[]
            for row in catalog["packs"]:
                if row["source"]!="local" or row["instance_id"]!=instance:fail("remote aggregate entry in local catalog")
                if not all(isinstance(row.get(k),str) for k in ("pack_id","name","minecraft","supported_version","entry","plan_id")) or not isinstance(row.get("aliases"),list) or any(not isinstance(x,str) for x in row["aliases"]):fail("peer row fields")
                entry=approved(urljoin(endpoint,row["entry"]),root)
                rows.append({**row,"entry":entry,"instance_endpoint":endpoint,"source":"peer","observed_at":datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
            entries.extend(rows)
        except (OSError,ValueError,KeyError,TypeError) as e:
            unavailable.append({"instance_id":instance,"reason":"unavailable or invalid catalog"})
    return entries,unavailable

def refresh(root,peers,*,allow_loopback=False):
    current=pointer(root)
    if not current:fail("no local release")
    rows,errors=collect(peers,current["instance_id"],allow_loopback=allow_loopback)
    return refresh_catalog(root,current["release_id"],rows,peers,errors)
