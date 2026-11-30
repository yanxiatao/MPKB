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
function unpack(page,encoded){
  if(!Array.isArray(encoded)||encoded.length!==2)fail("invalid packed hit");
  const r=at(page.rows,encoded[0]);
  if(!Array.isArray(r)||r.length!==5+SUMMARY_FIELDS.length)fail("invalid packed row");
  const [rh,ch,block,row,doc,...fields]=r;
  const row_hash="sha256:"+rh,content_hash="sha256:"+ch;
  if(!validHash(row_hash)||!validHash(content_hash)||!Number.isSafeInteger(row)||row<0)fail("invalid packed row identity");
  const documentPath=at(page.docs,doc);
  if(!pathOK(documentPath))fail("invalid document path");
  const summary={detail_available:true};
  SUMMARY_FIELDS.forEach((k,i)=>summary[k]=at(page.values,fields[i]));
  const matches=at(page.matches,encoded[1]);
  if(!Array.isArray(matches))fail("invalid packed relation matches");
  return {row_hash,summary,target:{block:at(page.blocks,block),row,row_hash,content_hash},
    document:{path:documentPath,anchor:"r-"+rh},matches}
}
function unpackRow(page,index){
  if(page.format==="mpkb-rows/1")return at(page.rows,index);
  format(page,"mpkb-rows/2");
  const entry=at(page.rows,index);
  if(!Array.isArray(entry)||entry.length!==5)fail("invalid packed effective row");
  const [rh,ch,block,row,fields]=entry;
  const row_hash="sha256:"+rh,content_hash="sha256:"+ch;
  if(!validHash(row_hash)||!validHash(content_hash)||!Number.isSafeInteger(row)||row<0||!Array.isArray(fields)||fields.length%2)fail("invalid packed row");
  const semantic=Object.create(null);
  for(let i=0;i<fields.length;i+=2){
    const k=at(page.fields,fields[i]);
    if(typeof k!=="string"||Object.hasOwn(semantic,k))fail("invalid packed semantic field");
    semantic[k]=at(page.values,fields[i+1])
  }
  return {row_hash,content_hash,semantic,content:{block:at(page.blocks,block),row,content_hash}}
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
    const m=format(await this.asset(v.manifest,b,{nodes}),"mpkb-view/1");
    if(m.view_id!==v.view_id||m.instance_id!==d.instance_id||!eq(m.metadata.target,v.target)||m.normalization!=="ascii-trim-lower/1")fail("view mismatch");
    return new Session(this,{nodes,release_id:current.release_id,instance_id:d.instance_id,view_id:v.view_id,manifest_hash:v.manifest.hash,manifest:m,open_metrics:stats(b)})
  }
}
class Session{
  constructor(client,context){this.client=client;Object.assign(this,context)}
  context(){return {instance_id:this.instance_id,release_id:this.release_id,view_id:this.view_id,manifest_hash:this.manifest_hash,target:this.manifest.metadata.target}}
  async lookup(kind,k,b){
    const root=this.manifest.indexes[kind];if(!root)fail("unknown index","invalid_request");
    let loc=root;const h=(await hash(enc.encode(canonicalize(k)))).slice(7);
    for(let depth=0;depth<=64;depth++){
      const page=await this.client.asset(loc,b,this);
      if(page.kind!==kind)fail("index kind mismatch");
      if(["mpkb-index-leaf/1","mpkb-index-leaf/2","mpkb-index-leaf/3"].includes(page.format)){
        if(!Array.isArray(page.entries))fail("invalid index entries");
        const entry=page.entries.find(e=>eq(e.key,k));
        return entry?(page.format!=="mpkb-index-leaf/1"?{...entry,packed:page}:entry):null
      }
      if(page.format==="mpkb-index-range/2"){
        if(!Array.isArray(page.children)||!page.children.length||page.children.length>128)fail("invalid range directory");
        let previous="";
        for(const c of page.children){
          if(typeof c.upper!=="string"||!/^[0-9a-f]{64}$/.test(c.upper)||c.upper<=previous)fail("invalid range order");
          previous=c.upper
        }
        const child=page.children.find(c=>h<=c.upper);
        if(!child)return null;
        loc=child.locator;continue
      }
      format(page,"mpkb-index-directory/1");
      if(page.depth!==depth)fail("index depth mismatch");
      loc=page.children[h[depth]];if(!loc)return null
    }
    fail("index depth limit")
  }
  async posting(entry,offset,limit,b){
    if(!entry)return [];
    if(!Number.isSafeInteger(entry.count)||entry.count<0)fail("invalid posting count");
    if(entry.refs){
      if(entry.count>4||!Array.isArray(entry.refs)||entry.refs.length!==entry.count||entry.packed?.format!=="mpkb-index-leaf/3")fail("invalid bounded summary refs");
      const hits=[],pages=new Map();
      for(const ref of entry.refs.slice(offset,offset+limit)){
        if(!Array.isArray(ref)||ref.length!==3)fail("invalid summary reference");
        const [block,row,match]=ref;
        let p=pages.get(block);
        if(!p){
          const loc=at(entry.packed.summaries,block);
          if(loc.bytes>96*1024)fail("summary block too large");
          p=format(await this.client.asset(loc,b,this),"mpkb-summary/1");pages.set(block,p)
        }
        const hit=unpack(p,[row,0]);
        hit.matches=at(entry.packed.matches,match);
        if(!Array.isArray(hit.matches))fail("invalid relation matches");
        hits.push(hit)
      }
      return hits
    }
    if(entry.hits){
      if(!Array.isArray(entry.hits)||entry.count!==entry.hits.length)fail("posting count");
      const selected=entry.hits.slice(offset,offset+limit);
      return entry.packed?selected.map(h=>unpack(entry.packed,h)):selected
    }
    const hits=[];
    const visit=async(loc,start,max,depth)=>{
      if(depth>12)fail("posting depth");
      const p=await this.client.asset(loc,b,this);
      if(p.format==="mpkb-posting/1"||p.format==="mpkb-posting/2"){
        if(!Array.isArray(p.hits)||p.hits.length!==max)fail("posting leaf count");
        const selected=p.hits.slice(start,start+(limit-hits.length));
        hits.push(...(p.format==="mpkb-posting/2"?selected.map(h=>unpack(p,h)):selected));return
      }
      format(p,"mpkb-posting-directory/1");
      if(p.children.reduce((a,c)=>a+c.count,0)!==max)fail("posting directory count");
      for(const child of p.children){
        if(!Number.isSafeInteger(child.count)||child.count<1)fail("posting count");
        if(start>=child.count){start-=child.count;continue}
        await visit(child.locator,start,child.count,depth+1);start=0;
        if(hits.length>=limit)break
      }
    };
    if(entry.posting.count!==entry.count)fail("posting root count");
    await visit(entry.posting.locator,offset,entry.count,0);
    return hits
  }
  async _search(kind,k,opts,b){
    const limit=opts.limit??20;
    if(!Number.isSafeInteger(limit)||limit<1||limit>100)fail("invalid page size","invalid_request");
    checkTree(k);
    if(kind==="name"){if(typeof k!=="string")fail("name key","invalid_request");k=norm(k)}
    const cursorKey=await digest("query",{...this.context(),kind,key:k,confirmed_only:!!opts.confirmedOnly});
    const offset=opts.cursor?.offset??0;
    if(opts.cursor&&opts.cursor.key!==cursorKey||!Number.isSafeInteger(offset)||offset<0)fail("cursor mismatch","invalid_request");
    const entry=await this.lookup(kind,k,b);
    if(!entry){if(offset)fail("cursor out of range","invalid_request");return {hits:[],total:0,next_cursor:null,completeness:"complete"}}
    if(offset>entry.count)fail("cursor out of range","invalid_request");
    // Filter within scanned results and advance even across filtered entries.
    const raw=await this.posting(entry,offset,limit,b);
    const hits=(opts.confirmedOnly?raw.filter(h=>h.summary.applicability==="confirmed"):raw).map(h=>({...h,context:this.context()}));
    const next=offset+raw.length;
    if(next<entry.count&&!raw.length)fail("posting cannot advance");
    return {hits,total:entry.count,next_cursor:next<entry.count?{key:cursorKey,offset:next}:null,completeness:next<entry.count?"partial":"complete"}
  }
  async search(kind,k,opts={}){
    const b=budget(opts);
    try{const r=await this._search(kind,k,opts,b);return result(b,{...this.context(),execution:"ok",existence:r.hits.length?"found":"unknown",coverage:"unknown",...r})}
    catch(e){if(!(e instanceof QueryError))throw e;return result(b,{...this.context(),execution:e.code==="limit"?"ok":e.code,existence:"unknown",coverage:"unknown",completeness:e.code==="limit"?"truncated":"partial",hits:[],next_cursor:null,reason:e.message})}
  }
  async recipesByOutput(ref,opts={}){return this.search("recipe_output",ref,opts)}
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
      const entry=await this.lookup("identity",row.semantic.id,b);
      let member=false;
      for(let pos=0;entry&&pos<entry.count;pos+=100){
        const items=await this.posting(entry,pos,100,b);
        if(items.some(x=>eq(x.target,t)&&x.row_hash===row.row_hash)){member=true;break}
      }
      if(!member)fail("row not in fixed view");
      const c=format(await this.client.asset(row.content.block,b,this),"mpkb-content/1");
      const body=c.rows[row.content.row];
      if(!body||body.content_hash!==row.content_hash||row.content.content_hash!==row.content_hash||await digest("content",body.content)!==row.content_hash)fail("content mismatch");
      return result(b,{...this.context(),execution:"ok",existence:"found",completeness:"complete",row:row.semantic,content:body.content})
    }catch(e){if(!(e instanceof QueryError))throw e;return result(b,{...this.context(),execution:e.code==="limit"?"ok":e.code,existence:"unknown",completeness:e.code==="limit"?"truncated":"partial",reason:e.message})}
  }
}
