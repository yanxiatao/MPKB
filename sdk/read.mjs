/** Browser/Node read-only SDK. Exact keys, fixed release, bounded static GETs. */
import canonicalize from "canonicalize";
import {loads,checkTree} from "../protocol/json.mjs";
const enc=new TextEncoder();
const eq=(a,b)=>canonicalize(a)===canonicalize(b);
const fail=(message,code="integrity_error")=>{throw new QueryError(code,message)};
export class QueryError extends Error{
  constructor(code,message){super(message);this.code=code}
}
const norm=s=>s.replace(/^[ \t\r\n]+|[ \t\r\n]+$/g,"").replace(/[A-Z]/g,x=>x.toLowerCase());
const validHash=s=>typeof s==="string"&&/^sha256:[0-9a-f]{64}$/.test(s);
const pathOK=s=>typeof s==="string"&&/^[A-Za-z0-9_.\/-]+$/.test(s)&&!s.startsWith("/")&&s.split("/").every(x=>x&&x!=="."&&x!=="..");
async function hash(bytes){return "sha256:"+Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,"0")).join("")}
async function digest(domain,value){checkTree(value);return hash(enc.encode(canonicalize({format:"mpks/"+domain+"/1",value})))}
function format(x,f){if(!x||x.format!==f)fail("unsupported format: "+f,"unsupported");return x}
const SUMMARY_FIELDS=["title","text","type","state","applicability","claim_kind","polarity","cell","impact","domain"];
function at(table,id){
  if(!Array.isArray(table)||!Number.isSafeInteger(id)||id<0||id>=table.length)fail("invalid packed table reference");
  return table[id]
}
/** Local index dictionary decoder. Each expanded record has a hard bound. */
function localDecoder(page){
  const shapes=page.shapes,strings=page.strings;
  if(!Array.isArray(shapes)||!Array.isArray(strings)||shapes.length>65536||strings.length>65536||
     strings.some(s=>typeof s!=="string"||[...s].length>256)||new Set(strings).size!==strings.length)fail("invalid local dictionaries");
  const seen=new Set();
  for(const keys of shapes){
    if(!Array.isArray(keys)||keys.length>256||keys.some(k=>typeof k!=="string"||[...k].length>256)||new Set(keys).size!==keys.length)fail("invalid shape");
    const raw=JSON.stringify(keys);
    if(seen.has(raw))fail("duplicate shape");seen.add(raw)
  }
  return function decode(value){
    let remaining=1024*1024;
    function spend(n){remaining-=n;if(remaining<0)fail("expanded index record budget")}
    function read(v,depth){
      if(depth>32)fail("packed index depth");spend(8);
      if(v!==null&&typeof v==="object"&&!Array.isArray(v)){
        if(Object.keys(v).sort().join(",")!=="bytes,hash,node,path")fail("unexpected unencoded object");
        spend(enc.encode(JSON.stringify(v)).length);return v
      }
      if(typeof v==="string"){spend(enc.encode(v).length);return v}
      if(!Array.isArray(v))return v;
      const tag=v[0];
      if(Number.isSafeInteger(tag)&&tag<0){
        if(tag===-1){
          if(v.length!==2)fail("string reference arity");
          const s=at(strings,v[1]);spend(enc.encode(s).length);return s
        }
        if(tag===-2){
          if(v.length<2||!Number.isSafeInteger(v[1])||v[1]>=0)fail("array escape");
          return v.slice(1).map(x=>read(x,depth+1))
        }
        const keys=at(shapes,-3-tag);
        if(keys.length!==v.length-1)fail("shape arity");
        const out=Object.create(null);
        keys.forEach((k,i)=>{spend(enc.encode(k).length);out[k]=read(v[i+1],depth+1)});
        return out
      }
      return v.map(x=>read(x,depth+1))
    }
    return read(value,0)
  }
}
function expandHash(s){
  if(typeof s!=="string"||!/^[A-Za-z0-9_-]{43}$/.test(s))fail("invalid compact hash");
  const bytes=atob(s.replace(/-/g,"+").replace(/_/g,"/")+"=");
  const canonical=btoa(bytes).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
  if(bytes.length!==32||canonical!==s)fail("noncanonical compact hash");
  return Array.from(bytes,c=>c.charCodeAt(0).toString(16).padStart(2,"0")).join("")
}
function unpack(page,index,manifest){
  const r=at(page.rows,index);
  if(!Array.isArray(r)||r.length!==5+SUMMARY_FIELDS.length)fail("invalid packed row");
  const [rh,ch,block,row,doc,...fields]=r;
  const row_hash="sha256:"+expandHash(rh),content_hash="sha256:"+expandHash(ch);
  if(!Number.isSafeInteger(row)||row<0||!Number.isSafeInteger(doc)||doc<0||doc>999999999)fail("invalid packed row position");
  const indexPath=manifest.document,revision=manifest.doc_revision;
  if(!pathOK(indexPath)||!indexPath.startsWith("docs/")||typeof revision!=="string"||
     !/^[0-9a-f]{64}$/.test(revision)||!indexPath.endsWith("/"+revision+"/index.html"))fail("invalid document template");
  const documentPath=indexPath.slice(0,-"index.html".length)+"summary/"+String(doc).padStart(5,"0")+".html";
  const summary={detail_available:true};
  SUMMARY_FIELDS.forEach((k,i)=>summary[k]=at(page.values,fields[i]));
  return {row_hash,summary,target:{block:at(page.blocks,block),row,row_hash,content_hash},
    document:{path:documentPath,anchor:"r-"+rh}}
}
/** Data-block dictionaries. Shared entries cannot refer to other shared entries. */
export function dataDecoder(page){
  const {shapes,strings,shared}=page;
  if([shapes,strings,shared].some(t=>!Array.isArray(t)||t.length>65536))fail("invalid data dictionaries");
  const seen=new Set();
  function codePointCompare(a,b){
    const x=[...a],y=[...b];for(let i=0;i<Math.min(x.length,y.length);i++){
      const d=x[i].codePointAt(0)-y[i].codePointAt(0);if(d)return d
    }return x.length-y.length
  }
  for(const shape of shapes){
    if(!Array.isArray(shape)||shape.length>256||shape.some(k=>typeof k!=="string"||[...k].length>256)||
       new Set(shape).size!==shape.length||shape.some((k,i)=>i>0&&codePointCompare(shape[i-1],k)>=0))fail("invalid data shape");
    const raw=JSON.stringify(shape);
    if(seen.has(raw))fail("duplicate data shape");seen.add(raw)
  }
  if(strings.some(x=>typeof x!=="string"||[...x].length>8192)||new Set(strings).size!==strings.length)fail("invalid data strings");
  const locator=x=>x!==null&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).sort().join(",")==="bytes,hash,node,path";
  function hasLocator(x){
    if(locator(x))return true;
    return x!==null&&typeof x==="object"&&Object.values(x).some(hasLocator)
  }
  return function decodeMany(values){
    let remaining=4*1024*1024;
    function spend(n){remaining-=n;if(remaining<0)fail("expanded data record budget")}
    function read(x,depth,allowShared=true){
      if(depth>48)fail("packed data depth");spend(8);
      if(x!==null&&typeof x==="object"&&!Array.isArray(x)){
        if(!locator(x))fail("unexpected unencoded data object");spend(enc.encode(JSON.stringify(x)).length);return x
      }
      if(typeof x==="string"){spend(enc.encode(x).length);return x}
      if(!Array.isArray(x))return x;
      const tag=x[0];
      if(Number.isSafeInteger(tag)&&tag<0){
        if(tag===-1){
          if(x.length!==2)fail("data string arity");
          const s=at(strings,x[1]);spend(enc.encode(s).length);return s
        }
        if(tag===-2){
          if(x.length<2||!Number.isSafeInteger(x[1])||x[1]>=0)fail("data array escape");
          return x.slice(1).map(y=>read(y,depth+1,allowShared))
        }
        if(tag===-3){
          if(x.length!==2)fail("data hash arity");spend(71);return "sha256:"+expandHash(x[1])
        }
        if(tag===-4){
          if(x.length!==2)fail("data JSON text arity");
          const obj=read(x[1],depth+1,allowShared);
          if(obj===null||typeof obj!=="object"||Array.isArray(obj)||hasLocator(obj))fail("data JSON text shape");
          checkTree(obj);const raw=canonicalize(obj);spend(enc.encode(raw).length);
          if([...raw].length>8192)fail("data JSON text budget");return raw
        }
        if(tag===-5){
          if(x.length!==2||!allowShared)fail("data shared reference cycle/arity");
          return read(at(shared,x[1]),depth+1,false)
        }
        const keys=at(shapes,-6-tag);
        if(keys.length!==x.length-1)fail("data shape arity");
        const out=Object.create(null);
        keys.forEach((k,i)=>{spend(enc.encode(k).length);out[k]=read(x[i+1],depth+1,allowShared)});
        return out
      }
      return x.map(y=>read(y,depth+1,allowShared))
    }
    return values.map(x=>read(x,0))
  }
}
function unpackRow(page,index){
  format(page,"mpkb-rows/3");
  const entry=at(page.rows,index);
  if(!Array.isArray(entry)||entry.length!==5)fail("invalid packed effective row");
  const [rh,ch,block,row,fields]=entry;
  const row_hash="sha256:"+expandHash(rh),content_hash="sha256:"+expandHash(ch);
  if(!Number.isSafeInteger(row)||row<0||!Array.isArray(fields)||fields.length%2||fields.length>256)fail("invalid packed row");
  const semantic=Object.create(null),names=[],encoded=[];
  for(let i=0;i<fields.length;i+=2){
    const k=at(page.fields,fields[i]);
    if(typeof k!=="string"||names.includes(k))fail("invalid packed semantic field");
    names.push(k);encoded.push(at(page.values,fields[i+1]))
  }
  const values=dataDecoder(page)(encoded);
  names.forEach((k,i)=>semantic[k]=values[i]);
  return {row_hash,content_hash,semantic,content:{block:at(page.blocks,block),row,content_hash}}
}
function unpackContent(page,index){
  format(page,"mpkb-content/2");
  const entry=at(page.rows,index);
  if(!Array.isArray(entry)||entry.length!==2)fail("invalid packed content row");
  return {content_hash:"sha256:"+expandHash(entry[0]),content:dataDecoder(page)([entry[1]])[0]}
}
function localURL(s){const u=new URL(s);return u.protocol==="http:"&&["localhost","127.0.0.1","[::1]"].includes(u.hostname)}
function validateURL(value,allowLocal=false){
  let u;try{u=new URL(value)}catch{fail("invalid URL","invalid_request")}
  if(u.username||u.password||u.hash||u.search||u.pathname.includes("%")||!(u.protocol==="https:"||allowLocal&&localURL(u.href)))fail("unapproved URL","invalid_request");
  return u
}
function budget(opts={}){
  const req=opts.requests??32, bytes=opts.bytes??4*1024*1024, ms=opts.ms??10000;
  if(!Number.isSafeInteger(req)||req<1||req>32||!Number.isSafeInteger(bytes)||bytes<1||bytes>4*1024*1024||!Number.isSafeInteger(ms)||ms<1||ms>10000)fail("invalid query budget","invalid_request");
  return {maxRequests:req,maxBytes:bytes,deadline:Date.now()+ms,requests:0,bytes:0,cache_hits:0}
}
function stats(b){return {requests:b.requests,bytes:b.bytes,cache_hits:b.cache_hits}}
function result(b,fields){return {...fields,metrics:stats(b)}}
export class Client{
  constructor(endpoint,{allowedRoots=[],allowLocal=false,fetcher=globalThis.fetch,expectedInstance=null}={}){
    this.endpoint=validateURL(endpoint,allowLocal);
    if(!this.endpoint.pathname.endsWith("/mpkb.json"))fail("instance endpoint must be mpkb.json","invalid_request");
    this.allowLocal=allowLocal;this.expectedInstance=expectedInstance;
    this.roots=[new URL("./",this.endpoint),...allowedRoots.map(s=>{const u=validateURL(s,allowLocal);if(!u.pathname.endsWith("/"))fail("allowed root must end in /","invalid_request");return u})];
    this.fetcher=fetcher;this.cache=new Map();this.cacheBytes=0;
  }
  approved(value,base=this.endpoint){
    const u=validateURL(new URL(value,base).href,this.allowLocal);
    if(!this.roots.some(r=>r.origin===u.origin&&u.pathname.startsWith(r.pathname)))fail("unapproved asset root","invalid_request");
    return u;
  }
  async bytes(url,b,expectedSize){
    if(b.requests>=b.maxRequests||Date.now()>=b.deadline)fail("request/time budget","limit");
    const remaining=b.maxBytes-b.bytes;
    if(remaining<1||expectedSize!==undefined&&expectedSize>remaining)fail("byte budget","limit");
    b.requests++;
    const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),Math.max(1,b.deadline-Date.now()));
    try{
      const r=await this.fetcher(url.href,{credentials:"omit",redirect:"error",signal:controller.signal,cache:"no-store"});
      if(!r.ok)fail("HTTP "+r.status,"unavailable");
      if(r.url&&new URL(r.url).href!==url.href)fail("redirect forbidden");
      const reader=r.body?.getReader();if(!reader)fail("stream unavailable","unavailable");
      const chunks=[];let total=0;
      try{
        while(true){
          const {value,done}=await reader.read();if(done)break;
          total+=value.length;b.bytes+=value.length;
          if(total>remaining||expectedSize!==undefined&&total>expectedSize){controller.abort();fail("response byte budget","limit")}
          chunks.push(value);
        }
      }finally{reader.releaseLock()}
      if(expectedSize!==undefined&&total!==expectedSize)fail("asset size mismatch");
      const out=new Uint8Array(total);let i=0;for(const c of chunks){out.set(c,i);i+=c.length}
      return out;
    }catch(e){if(e instanceof QueryError)throw e;fail("static fetch unavailable (network/CORS)","unavailable")}
    finally{clearTimeout(timer)}
  }
  async json(url,b){return loads(await this.bytes(this.approved(url),b))}
  async asset(loc,b,session){
    if(Date.now()>=b.deadline)fail("time budget","limit");
    if(!loc||!pathOK(loc.path)||!validHash(loc.hash)||!Number.isSafeInteger(loc.bytes)||loc.bytes<1||loc.bytes>1024*1024||!Object.hasOwn(session.nodes,loc.node))fail("invalid locator");
    const root=session.nodes[loc.node],url=this.approved(loc.path,root);
    if(url.origin!==root.origin||!url.pathname.startsWith(root.pathname))fail("asset escaped node");
    // Cache bytes only after integrity verification. Scope by verified hash.
    if(this.cache.has(loc.hash)){
      const cached=this.cache.get(loc.hash);
      if(cached.length!==loc.bytes)fail("cached size mismatch");b.cache_hits++;return loads(cached)
    }
    const raw=await this.bytes(url,b,loc.bytes);
    if(await hash(raw)!==loc.hash)fail("asset hash mismatch");
    this.cache.set(loc.hash,raw);this.cacheBytes+=raw.length;
    while(this.cacheBytes>16*1024*1024){const [k,v]=this.cache.entries().next().value;this.cache.delete(k);this.cacheBytes-=v.length}
    return loads(raw)
  }
  async descriptor(b){
    const d=format(await this.json(this.endpoint,b),"mpkb-instance/1");
    if(typeof d.instance_id!=="string"||this.expectedInstance&&d.instance_id!==this.expectedInstance)fail("instance identity mismatch");
    return d
  }
  async discover(query="",options={}){
    const b=budget(options),d=await this.descriptor(b);
    const c=format(await this.json(this.approved(d.catalog),b),"mpkb-catalog/1");
    if(c.instance_id!==d.instance_id||!Array.isArray(c.packs)||c.packs.length>2000)fail("catalog mismatch");
    const q=norm(query);
    const rows=c.packs.filter(p=>!q||[p.name,p.pack_id,...p.aliases,...(p.project_refs||[]).map(x=>x.platform+":"+x.id)].some(x=>norm(x)===q));
    // Catalog is untrusted discovery only. Opening a peer requires explicit
    // endpoint and roots from local configuration, never from its catalog.
    return result(b,{instance_id:d.instance_id,packs:rows,incomplete:c.incomplete,unavailable:c.unavailable})
  }
  async open({pack,version,profile=null,plan=null}={},options={}){
    const b=budget(options),d=await this.descriptor(b);
    const current=format(await this.json(this.approved(d.current),b),"mpkb-current/1");
    if(current.instance_id!==d.instance_id||current.release_id!==current.release.hash)fail("current mismatch");
    const initial={nodes:{web:new URL("./",this.endpoint)}};
    const r=format(await this.asset(current.release,b,initial),"mpkb-release/1");
    if(r.instance_id!==d.instance_id||!Array.isArray(r.views)||r.views.length>256)fail("release mismatch");
    const nodes=Object.create(null);
    for(const [id,v] of Object.entries(r.nodes)){const u=this.approved(v.root);if(!u.pathname.endsWith("/"))fail("node root");nodes[id]=u}
    const candidates=r.views.filter(v=>plan?v.plan_id===plan:v.kind==="pack"&&v.pack.id===pack&& (v.target.profile??null)===profile);
    if(candidates.length!==1)fail(candidates.length?"ambiguous target":"target unavailable","unavailable");
    const v=candidates[0];
    if(pack&&v.pack?.id!==pack)fail("target mismatch","invalid_request");
    if(version!==undefined&&v.target.version!==version)fail("explicit pack version retired or unsupported","retired");
    const m=format(await this.asset(v.manifest,b,{nodes}),"mpkb-view/4");
    if(m.view_id!==v.view_id||m.instance_id!==d.instance_id||!eq(m.metadata.target,v.target)||m.normalization!=="ascii-trim-lower/1")fail("view mismatch");
    return new Session(this,{nodes,release_id:current.release_id,instance_id:d.instance_id,view_id:v.view_id,manifest_hash:v.manifest.hash,manifest:m,open_metrics:stats(b)})
  }
}
class Session{
  constructor(client,context){this.client=client;Object.assign(this,context)}
  context(){return {instance_id:this.instance_id,release_id:this.release_id,view_id:this.view_id,manifest_hash:this.manifest_hash,target:this.manifest.metadata.target}}
  async lookup(kind,k,b){
    if(!["object","identity","name"].includes(kind))fail("unknown index","invalid_request");
    const root=this.manifest.indexes[kind];if(!root)fail("missing index");
    checkTree(k);
    let loc=root;const h=Array.from((await hash(enc.encode(canonicalize(k)))).slice(7),c=>parseInt(c,16).toString(4).padStart(2,"0")).join("");
    for(let depth=0;depth<=128;depth++){
      const page=await this.client.asset(loc,b,this);
      if(page.kind!==kind)fail("index kind mismatch");
      if(page.format==="mpkb-object-leaf/2"){
        if(!Array.isArray(page.entries))fail("invalid index entries");
        const decode=localDecoder(page),wanted=canonicalize(k);
        for(const e of page.entries){
          if(!Array.isArray(e)||e.length!==2)fail("invalid index entry");
          if(canonicalize(decode(e[0]))===wanted)return decode(e[1])
        }
        return null
      }
      format(page,"mpkb-object-directory/1");
      if(page.depth!==depth||!page.children||Object.keys(page.children).some(x=>!/^[0-3]$/.test(x)))fail("index directory");
      loc=page.children[h[depth]];if(!loc)return null
    }
    fail("index depth limit")
  }
  async summaryHit(ref,b){
    if(!Array.isArray(ref)||ref.length!==3)fail("invalid summary reference");
    const [bucket,offset,matches]=ref;
    if(!Number.isSafeInteger(bucket)||bucket<0||bucket>15||!Number.isSafeInteger(offset)||offset<0||!Array.isArray(matches))fail("invalid summary reference");
    // These parsed blocks live only for one bounded operation.
    b.summaryMap??=format(await this.client.asset(this.manifest.summary_map,b,this),"mpkb-summary-map/1");
    const pages=b.summaryMap.buckets[bucket.toString(16)];
    if(!Array.isArray(pages))fail("missing summary bucket");
    let row=offset;
    for(const p of pages){
      if(!Number.isSafeInteger(p.count)||p.count<1)fail("summary count");
      if(row>=p.count){row-=p.count;continue}
      if(p.locator.bytes>256*1024)fail("summary block too large");
      b.summaryPages??=new Map();
      let block=b.summaryPages.get(p.locator.hash);
      if(!block){
        block=format(await this.client.asset(p.locator,b,this),"mpkb-summary/2");
        if(!Array.isArray(block.rows)||block.rows.length!==p.count)fail("summary count mismatch");
        // Bound even warm-cache parsed pages.
        if(b.summaryPages.size>=32)b.summaryPages.clear();
        b.summaryPages.set(p.locator.hash,block)
      }
      const hit=unpack(block,row,this.manifest);hit.matches=matches;
      if(hit.row_hash.slice(7,8)!==bucket.toString(16))fail("summary bucket mismatch");
      return hit
    }
    fail("summary offset outside bucket")
  }
  async refs(entry,offset,limit,b){
    if(!Array.isArray(entry)||entry.length!==2||!Number.isSafeInteger(entry[0])||entry[0]<0)fail("invalid relation descriptor");
    const [count,data]=entry;
    if(offset>count)fail("cursor out of range","invalid_request");
    if(Array.isArray(data)){
      if(data.length!==count)fail("inline relation count");
      return data.slice(offset,offset+limit)
    }
    const hits=[];
    const visit=async(loc,start,max,depth)=>{
      if(depth>12)fail("relation depth");
      const p=await this.client.asset(loc,b,this);
      if(p.format==="mpkb-adjacency/2"){
        if(!Array.isArray(p.entries)||p.entries.length!==max)fail("relation leaf count");
        const decode=localDecoder(p);
        hits.push(...p.entries.slice(start,start+limit-hits.length).map(decode));return
      }
      format(p,"mpkb-adjacency-directory/1");
      if(!Array.isArray(p.children)||!p.children.length||p.children.length>128||
          p.children.some(c=>!Number.isSafeInteger(c.count)||c.count<1)||
          p.children.reduce((a,c)=>a+c.count,0)!==max)fail("relation directory count");
      for(const c of p.children){
        if(start>=c.count){start-=c.count;continue}
        await visit(c.locator,start,c.count,depth+1);start=0;
        if(hits.length>=limit)break
      }
    };
    // Fetch at most one relation window. If budget is exhausted while routing,
    // retain any already collected reference prefix for the next continuation.
    try{await visit(data,offset,count,0)}catch(e){
      if(!(e instanceof QueryError)||e.code!=="limit"||!hits.length)throw e
    }
    return hits
  }
  async posting(entry,offset,limit,b){
    const refs=await this.refs(entry,offset,limit,b),hits=[];
    for(const ref of refs){
      try{hits.push(await this.summaryHit(ref,b))}
      catch(e){if(!(e instanceof QueryError)||e.code!=="limit"||!hits.length)throw e;break}
    }
    return hits
  }
  async _search(kind,k,opts,b){
    const limit=opts.limit??20;
    if(!Number.isSafeInteger(limit)||limit<1||limit>100)fail("invalid page size","invalid_request");
    checkTree(k);
    const cursorKey=await digest("query",{...this.context(),kind,key:k,confirmed_only:!!opts.confirmedOnly});
    const offset=opts.cursor?.offset??0;
    if((opts.cursor&&opts.cursor.key!==cursorKey)||!Number.isSafeInteger(offset)||offset<0)fail("cursor mismatch","invalid_request");
    let entry=null;
    if(kind==="identity"){
      if(!Array.isArray(k)||!["id","slot"].includes(k[0])||k.length!==2)fail("typed identity key required","invalid_request");
      entry=await this.lookup("identity",k,b)
    }else{
      if(!["recipe_input","recipe_output","diagnostic_input","diagnostic_output","membership","diagnostic_membership","subject","external_resource"].includes(kind))fail("unknown relation direction","invalid_request");
      const object=await this.lookup("object",k,b);
      if(object!==null){
        if(!Array.isArray(object)||object.length!==2||!object[1]||typeof object[1]!=="object")fail("invalid object entry");
        entry=Object.hasOwn(object[1],kind)?object[1][kind]:null
      }
    }
    if(!entry){if(offset)fail("cursor out of range","invalid_request");return {hits:[],total:0,next_cursor:null,completeness:"complete"}}
    if(offset>entry[0])fail("cursor out of range","invalid_request");
    const raw=await this.posting(entry,offset,limit,b);
    const hits=(opts.confirmedOnly?raw.filter(h=>h.summary.applicability==="confirmed"):raw).map(h=>({...h,context:this.context()}));
    const next=offset+raw.length;
    if(next<entry[0]&&!raw.length)fail("relation cannot advance","limit");
    return {hits,total:entry[0],next_cursor:next<entry[0]?{key:cursorKey,offset:next}:null,completeness:next<entry[0]?"partial":"complete"}
  }
  async search(kind,k,opts={}){
    const b=budget(opts);
    try{const r=await this._search(kind,k,opts,b);return result(b,{...this.context(),execution:"ok",existence:r.hits.length?"found":"unknown",coverage:"unknown",...r})}
    catch(e){if(!(e instanceof QueryError))throw e;return result(b,{...this.context(),execution:e.code==="limit"?"ok":e.code,existence:"unknown",coverage:"unknown",completeness:e.code==="limit"?"truncated":"partial",hits:[],next_cursor:null,reason:e.message})}
  }
  async resolveObject(coordinate,opts={}){
    const b=budget(opts);
    try{
      const v=await this.lookup("object",coordinate,b);
      if(v===null)return result(b,{...this.context(),execution:"ok",existence:"unknown",object:null});
      if(!Array.isArray(v)||v.length!==2||!["registered","referenced","unresolved","candidate"].includes(v[0])||!v[1]||typeof v[1]!=="object")fail("invalid object");
      return result(b,{...this.context(),execution:"ok",existence:v[0]==="registered"?"found":"unknown",object:{coordinate,state:v[0],directions:Object.fromEntries(Object.entries(v[1]).map(([k,x])=>[k,x[0]])),context:this.context()}})
    }catch(e){if(!(e instanceof QueryError))throw e;return result(b,{...this.context(),execution:e.code==="limit"?"ok":e.code,existence:"unknown",object:null,completeness:"partial",reason:e.message})}
  }
  async resolveName(name,opts={}){
    const b=budget(opts);
    try{
      if(typeof name!=="string")fail("name key","invalid_request");
      const k=norm(name),limit=opts.limit??20;
      if(!Number.isSafeInteger(limit)||limit<1||limit>100)fail("invalid page size","invalid_request");
      const ck=await digest("query",{...this.context(),kind:"name",key:k});
      const offset=opts.cursor?.offset??0;
      if((opts.cursor&&opts.cursor.key!==ck)||!Number.isSafeInteger(offset)||offset<0)fail("cursor mismatch","invalid_request");
      const entry=await this.lookup("name",k,b);
      if(!entry){if(offset)fail("cursor out of range","invalid_request");return result(b,{...this.context(),execution:"ok",existence:"unknown",candidates:[],total:0,next_cursor:null,completeness:"complete"})}
      const refs=await this.refs(entry,offset,limit,b),candidates=[];
      for(const ref of refs){
        if(!Array.isArray(ref))fail("name reference");
        if(ref[0]===0&&ref.length===2)candidates.push({kind:"object",coordinate:ref[1],context:this.context()});
        else if(ref[0]===1&&ref.length===3){
          try{candidates.push({kind:"knowledge",hit:{...await this.summaryHit([ref[1],ref[2],[]],b),context:this.context()}})}
          catch(e){if(!(e instanceof QueryError)||e.code!=="limit"||!candidates.length)throw e;break}
        }else fail("name reference")
      }
      const next=offset+candidates.length;
      if(next<entry[0]&&!candidates.length)fail("candidate cannot advance","limit");
      return result(b,{...this.context(),execution:"ok",existence:candidates.length?"found":"unknown",candidates,total:entry[0],next_cursor:next<entry[0]?{key:ck,offset:next}:null,completeness:next<entry[0]?"partial":"complete"})
    }catch(e){if(!(e instanceof QueryError))throw e;return result(b,{...this.context(),execution:e.code==="limit"?"ok":e.code,existence:"unknown",candidates:[],next_cursor:null,completeness:e.code==="limit"?"truncated":"partial",reason:e.message})}
  }
  async getObjectRelations(object,kind,opts={}){
    if(object?.context&&!eq(object.context,this.context()))fail("object belongs to another fixed view","invalid_request");
    return this.search(kind,object?.coordinate??object,opts)
  }
  async searchKnowledge(query,opts={}){
    if(query?.id!==undefined)return this.search("identity",["id",query.id],opts);
    if(query?.slot!==undefined)return this.search("identity",["slot",query.slot],opts);
    if(query?.name!==undefined)return this.resolveName(query.name,opts);
    fail("explicit knowledge query required","invalid_request")
  }
  async getKnowledge(hit,opts={}){return this.get(hit,opts)}
  async recipesByOutput(ref,opts={}){return this.getObjectRelations(ref,"recipe_output",opts)}
  async recipesByInput(ref,opts={}){
    // Bounded exact collection joins. If fanout cannot be completed, return
    // explicitly separated groups or ask for narrower queries, never a false
    // globally sorted continuation. Direct input pagination is search().
    const b=budget(opts);
    try{
      if(opts.cursor)fail("use direct index search for group pagination","invalid_request");
      const direct=await this._search("recipe_input",ref,opts,b);
      const membership=await this._search("membership",ref,{limit:100},b);
      const collections=new Map();let uncertain=membership.next_cursor!==null;
      for(const h of membership.hits)for(const m of h.matches){
        if(m.collection&&m.match==="exact"&&m.cell===null)collections.set(canonicalize(m.collection),m.collection);
        else if(m.collection)uncertain=true
      }
      if(collections.size>8){uncertain=true}
      const groups=[{key:ref,...direct}];
      for(const c of [...collections.values()].slice(0,8)){
        try{groups.push({key:c,...await this._search("recipe_input",c,{...opts,cursor:null},b)})}
        catch(e){if(e instanceof QueryError&&e.code==="limit"){uncertain=true;break}throw e}
      }
      const merged=new Map();
      for(const g of groups)for(const hit of g.hits){
        if(!merged.has(hit.row_hash))merged.set(hit.row_hash,{...hit,matched_groups:[]});
        merged.get(hit.row_hash).matched_groups.push({key:g.key,matches:hit.matches})
      }
      const partial=uncertain||groups.some(g=>g.next_cursor);
      const ordered=[...merged.values()].sort((a,b)=>a.row_hash.localeCompare(b.row_hash));
      const max=opts.limit??20;
      return result(b,{...this.context(),execution:"ok",existence:ordered.length?"found":"unknown",coverage:"unknown",completeness:partial||ordered.length>max?"partial":"complete",hits:ordered.slice(0,max),groups,next_cursor:null,reason:partial||ordered.length>max?"Grouped bounded result; use direct or collection index with its cursor.":null})
    }catch(e){if(!(e instanceof QueryError))throw e;return result(b,{...this.context(),execution:e.code==="limit"?"ok":e.code,existence:"unknown",coverage:"unknown",completeness:"partial",hits:[],reason:e.message,next_cursor:null})}
  }
  async get(hit,opts={}){
    const b=budget(opts);
    try{
      // Only fixed locators in a verified index hit should be supplied. Hash
      // validation protects bytes, not a caller's arbitrary choice of a row.
      if(!hit||!eq(hit.context,this.context()))fail("hit belongs to another fixed view");
      const t=hit.target;
      if(hit.row_hash!==t.row_hash)fail("hit identity");
      const block=await this.client.asset(t.block,b,this);
      const row=unpackRow(block,t.row);
      if(!Number.isSafeInteger(t.row)||t.row<0||!row||row.row_hash!==t.row_hash||row.content_hash!==t.content_hash||
        await digest("effective-row",{semantic:row.semantic,content_hash:row.content_hash})!==row.row_hash)fail("effective row mismatch");
      // Ensure the caller-supplied row is in this pinned view, not simply a
      // valid old block from another pack/release.
      const entry=await this.lookup("identity",["id",row.semantic.id],b);
      let member=false;
      for(let pos=0;entry&&pos<entry[0];){
        const items=await this.posting(entry,pos,100,b);
        if(items.some(x=>eq(x.target,t)&&x.row_hash===row.row_hash)){member=true;break}
        if(!items.length)fail("membership cannot advance","limit");pos+=items.length
      }
      if(!member)fail("row not in fixed view");
      const c=await this.client.asset(row.content.block,b,this);
      const body=unpackContent(c,row.content.row);
      if(!body||body.content_hash!==row.content_hash||row.content.content_hash!==row.content_hash||await digest("content",body.content)!==row.content_hash)fail("content mismatch");
      return result(b,{...this.context(),execution:"ok",existence:"found",completeness:"complete",row:row.semantic,content:body.content})
    }catch(e){if(!(e instanceof QueryError))throw e;return result(b,{...this.context(),execution:e.code==="limit"?"ok":e.code,existence:"unknown",completeness:e.code==="limit"?"truncated":"partial",reason:e.message})}
  }
}
