// All HTTP requests go directly to static nodes. No remote query API.
const enc = new TextEncoder();
export async function sha256(bytes) {
  if (!globalThis.crypto?.subtle) throw new Error('Use HTTPS or localhost for hash verification');
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(n=>n.toString(16).padStart(2,'0')).join('');
}
const norm = s => s.normalize('NFKC').toLowerCase().trim().replace(/\s+/gu,' ');
function terms(s) {
  const out = new Set();
  for (const w of norm(s).match(/[a-z0-9_]+|[\u3400-\u9fff]+/gu) || []) {
    if (/^[\u3400-\u9fff]+$/u.test(w)) {
      for (let i=0;i<w.length;i++) {out.add(w[i]);if(i+1<w.length)out.add(w.slice(i,i+2));}
    } else out.add(w);
  }
  return [...out];
}
export class MPKB {
  constructor(webBase) {this.webBase=new URL('./',webBase);this.cache=new Map();}
  async load(path,base=this.webBase,hash=null) {
    const url=new URL(path,base).href;
    if (hash && this.cache.has(url)) return this.cache.get(url);
    const job=(async()=>{
      const r=await fetch(url,{credentials:'omit'});
      if(!r.ok)throw new Error(`${r.status} ${url}`);
      const bytes=await r.arrayBuffer();
      if(hash && await sha256(bytes)!==hash)throw new Error(`Hash mismatch: ${url}`);
      return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
    })();
    if(hash){this.cache.set(url,job);if(this.cache.size>128)this.cache.delete(this.cache.keys().next().value);}
    try{return await job;}catch(e){if(hash)this.cache.delete(url);throw e;}
  }
  async init() {
    const [catalog,map]=await Promise.all([this.load('catalog.json'),this.load('storage-map.json')]);
    this.catalog=catalog;this.bases=Object.fromEntries(Object.entries(map.bases).map(([k,v])=>[k,new URL(v,this.webBase)]));return catalog;
  }
  cas(node,family,hash) {
    if(!/^[a-f0-9]{64}$/.test(hash))throw new Error('Invalid content hash');
    return this.load(`${family}/${hash.slice(0,2)}/${hash}.json`,this.bases[node],hash);
  }
  async versions(packId) {
    const pack=this.catalog.packs.find(p=>p.id===packId);if(!pack)throw new Error('Unknown pack');return this.load(pack.versions_path);
  }
  async open(packId,versionId) {
    const list=await this.versions(packId);const ver=list.versions.find(v=>v.id===(versionId||list.latest));if(!ver)throw new Error('Unknown version');
    const snapshot=await this.cas('index','snapshots',ver.snapshot);
    if(snapshot.pack!==packId||snapshot.pack_version!==ver.id||snapshot.knowledge_revision!==ver.revision)throw new Error('Snapshot mismatch');
    return {snapshot,version:ver};
  }
  async lookup(root,key) {
    const hash=await sha256(enc.encode(key));let pointer=root;let prev=-1;
    while(pointer){
      const node=await this.cas('index','indexes',pointer);
      if(node.kind==='index_leaf')return Object.hasOwn(node.entries,key)?node.entries[key]:null;
      if(node.kind!=='index_branch'||node.depth<=prev||node.depth+node.width>64)throw new Error('Invalid index branch');
      prev=node.depth;pointer=node.children[hash.slice(node.depth,node.depth+node.width)];
    }return null;
  }
  async get(view,key) {
    const binding=await this.lookup(view.snapshot.indexes.entities,key);if(!binding)return null;
    const block=await this.cas('data','objects',binding.block_hash);const row=block.records[binding.row];
    if(!row||row.hash!==binding.record_hash||row.record.key!==key)throw new Error('Invalid record binding');
    // Whole block bytes have already been integrity-checked. Individual record
    // hashes are validated at build time by the Python test suite.
    const location=await this.lookup(view.version.doc_map,key);
    return {record:row.record,binding,source:view.snapshot.sources[binding.source],url:location?new URL(location,this.bases.docs).href:null};
  }
  async search(view,query,limit=30) {
    const q=norm(query);if(!q)return [];
    const roots=view.snapshot.indexes;const exact=await this.lookup(roots.aliases,q)||[];
    const score=new Map(exact.map(k=>[k,1000]));
    const tokens=terms(q).slice(0,24);
    const lists=await Promise.all(tokens.map(t=>this.lookup(roots.search,t)));
    for(let i=0;i<tokens.length;i++) for(const k of lists[i]||[]) score.set(k,(score.get(k)||0)+tokens[i].length);
    const keys=[...score].sort((a,b)=>b[1]-a[1]||(a[0]<b[0]?-1:1)).slice(0,limit).map(x=>x[0]);
    return (await Promise.all(keys.map(k=>this.lookup(roots.entities,k)))).filter(Boolean);
  }
  async recipes(view,key,direction='output') {
    if(!['input','output'].includes(direction))throw new Error('Invalid direction');
    const keys=await this.lookup(view.snapshot.indexes[`recipes_by_${direction}`],key)||[];
    return Promise.all(keys.slice(0,50).map(k=>this.get(view,k)));
  }
  docs(view){return new URL(view.version.docs_path,this.bases.docs).href;}
}
