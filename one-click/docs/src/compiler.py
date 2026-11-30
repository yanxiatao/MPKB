#!/usr/bin/env python3
"""MPKB preview compiler. Immutable files are hashed over exact UTF-8 bytes."""
import argparse
import hashlib
import html
import json
import re
import shutil
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODES = ('web', 'data', 'index', 'docs')
TARGET_BYTES = 512 * 1024
MAX_BYTES = 1024 * 1024
FILE_BUDGET = 16000
SAFE = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9._-]*$')
KINDS = {'item','block','fluid','chemical','recipe','machine','multiblock','tag','quest','mechanic','guide','diagnostic','relation','label','mod','source'}


def canonical(value):
    # MPKB preview profile: strings, safe integers, booleans, null, arrays,
    # objects with string keys. Not a full RFC 8785/JCS implementation.
    def check(v):
        if isinstance(v, bool) or v is None or isinstance(v, str):
            return
        if isinstance(v, int) and abs(v) <= 9007199254740991:
            return
        if isinstance(v, list):
            for e in v: check(e)
            return
        if isinstance(v, dict) and all(isinstance(k,str) for k in v):
            for e in v.values(): check(e)
            return
        raise ValueError('Unsupported JSON value: use safe integers or decimal strings')
    check(value)
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',', ':'),allow_nan=False).encode('utf-8')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() and path.read_bytes() == raw: return
    path.write_bytes(raw)


def write_json(path, obj):
    write(path,canonical(obj))


def put(root, family, obj):
    raw=canonical(obj)
    if len(raw)>MAX_BYTES: raise ValueError(f'{family} object exceeds 1 MiB: {len(raw)}')
    h=digest(raw)
    path=root/family/h[:2]/f'{h}.json'
    if path.exists() and path.read_bytes()!=raw: raise ValueError('Content-addressed collision')
    write(path,raw)
    return h


def norm(text):
    return ' '.join(unicodedata.normalize('NFKC',text).lower().split())


def terms(text):
    t=norm(text)
    words=re.findall(r'[a-z0-9_]+|[\u3400-\u9fff]+',t)
    out=set()
    for w in words:
        if re.fullmatch(r'[\u3400-\u9fff]+',w):
            out.update(w)
            out.update(w[i:i+2] for i in range(len(w)-1))
        else:
            out.add(w)
            out.update(w[:i] for i in range(2,min(len(w),16)+1))
    return sorted(out)


def index(root,name,mapping):
    buckets=defaultdict(dict)
    for key,value in sorted(mapping.items()):
        buckets[digest(key.encode('utf-8'))[:2]][key]=value
    def branch(entries,depth):
        obj={'schema':1,'kind':'index_leaf','index_type':name,'entries':entries}
        if len(canonical(obj))<=TARGET_BYTES:
            return put(root,'indexes',obj)
        if depth>=64 or len(entries)<=1:
            raise ValueError(f'oversized posting for {name}; pagination needed')
        groups=defaultdict(dict)
        for k,v in entries.items(): groups[digest(k.encode('utf-8'))[depth]][k]=v
        return put(root,'indexes',{'schema':1,'kind':'index_branch','index_type':name,'depth':depth,'width':1,'children':{p:branch(g,depth+1) for p,g in sorted(groups.items())}})
    return put(root,'indexes',{'schema':1,'kind':'index_branch','index_type':name,'depth':0,'width':2,'children':{p:branch(g,2) for p,g in sorted(buckets.items())}})


def safe(s):
    if not isinstance(s,str) or not SAFE.fullmatch(s) or s in ('.','..'): raise ValueError(f'unsafe path segment: {s!r}')
    return s


def validate_record(rec):
    if rec.get('kind') not in KINDS or not isinstance(rec.get('key'),str) or not rec['key'].startswith(rec['kind']+'|'):
        raise ValueError(f'invalid record identity: {rec}')
    d=rec.get('data')
    if not isinstance(d,dict) or not isinstance(d.get('title'),str) or not all(isinstance(a,str) for a in d.get('aliases',[])):
        raise ValueError(f'invalid data: {rec["key"]}')
    if rec['kind']=='recipe':
        for name in ('inputs','outputs'):
            if not isinstance(d.get(name),list) or not d[name]: raise ValueError(f'missing recipe {name}')
            for ingredient in d[name]:
                if not isinstance(ingredient.get('key'),str) or type(ingredient.get('amount')) is not int or ingredient['amount']<=0 or not isinstance(ingredient.get('unit'),str):
                    raise ValueError('invalid preview ingredient')
    return {'schema':1,**rec}


def doc_page(title,body,notice):
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><style>body{max-width:850px;margin:32px auto;padding:0 18px;font:16px/1.65 system-ui,sans-serif;color:#20302a}a{color:#086a52}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5f4;padding:14px;border-radius:8px}article{border-top:1px solid #d8e0da;padding:16px 0}small{color:#596c63}</style></head><body><main><h1>'+html.escape(title)+'</h1><p><strong>'+html.escape(notice)+'</strong></p>'+body+'</main></body></html>').encode('utf-8')


def render_docs(root,pack,version,snapshot_hash,records,notice):
    # Immutable revision path. Group by kind; bound by number AND UTF-8 bytes.
    rel=f'revisions/{snapshot_hash}/'
    groups=defaultdict(list)
    for rec in sorted(records,key=lambda r:r['key']): groups[rec['kind']].append(rec)
    links=[]; locations={}
    title=f'{pack["title"]} / {version["id"]} / r{version["revision"]}'
    for kind, rows in sorted(groups.items()):
        batches=[]; batch=[]; size=0
        for rec in rows:
            a=digest(rec['key'].encode())[:20]
            fields=html.escape(json.dumps(rec['data'],ensure_ascii=False,indent=2))
            snippet=f'<article id="{a}"><h2>{html.escape(rec["data"]["title"])}</h2><p><code>{html.escape(rec["key"])}</code></p><pre>{fields}</pre><p><small>来源：MPKB 演示 fixture；非真实游戏事实。</small></p></article>'
            n=len(snippet.encode())
            if batch and (len(batch)>=32 or size+n>24000): batches.append(batch);batch=[];size=0
            batch.append((rec,a,snippet));size+=n
        if batch: batches.append(batch)
        for i,b in enumerate(batches,1):
            name=f'{kind}-{i:03d}.html'
            write(root/rel/name,doc_page(f'{title} · {kind}', '<p><a href="index.html">版本索引</a></p>'+''.join(x[2] for x in b),notice))
            links.append(f'<li><a href="{name}">{html.escape(kind)} {i}: '+html.escape('、'.join(x[0]['data']['title'] for x in b))+'</a></li>')
            for rec,a,_ in b: locations[rec['key']]=rel+name+'#'+a
    write(root/rel/'index.html',doc_page(title,'<p>固定版本知识快照：<code>'+snapshot_hash+'</code></p><ul>'+''.join(links)+'</ul>',notice))
    return rel+'index.html',locations


def build(source,out,subdomain):
    src=json.loads(source.read_text(encoding='utf-8'))
    if src.get('schema')!=1: raise ValueError('fixture schema must be 1')
    notice=src['notice']
    # The input is a complete retained snapshot set. Fresh local output only.
    # Do not overwrite prior deployments that have additional retained snapshots.
    out=out.resolve()
    if out == ROOT or out in ROOT.parents: raise ValueError('unsafe build directory')
    if out.exists():
        if not (out/'.mpkb-build').is_file(): raise ValueError('refusing to erase an unmarked output directory')
        shutil.rmtree(out)
    out.mkdir(parents=True);(out/'.mpkb-build').write_text('MPKB preview build\n')
    for node in NODES: (out/node).mkdir()
    web,data,idx,docs=[out/n for n in NODES]
    for name in ('index.html','app.js','sdk.mjs','style.css'): shutil.copy2(ROOT/'web'/name,web/name)
    if subdomain:
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]*[a-z0-9])?',subdomain): raise ValueError('invalid workers.dev account subdomain')
        bases={n:f'https://mpkb-{n if n=="web" else n+"-00"}.{subdomain}.workers.dev/' for n in NODES}
    else: bases={n:f'../{n}/' for n in NODES}
    write_json(web/'storage-map.json',{'schema':1,'bases':bases})
    registry={name:validate_record(r) for name,r in src['records'].items()}
    unique={};logical=0;pack_ids=set()
    for pack in src['packs']:
        pid=safe(pack['id'])
        if pid in pack_ids: raise ValueError('duplicate pack ID')
        pack_ids.add(pid);version_ids=set()
        for version in pack['versions']:
            vid=safe(version['id']); rev=version['revision']
            if vid in version_ids or type(rev) is not int or rev<1: raise ValueError('invalid or duplicate version')
            version_ids.add(vid);seen=set()
            for name in version['records']:
                rec=registry[name]
                if rec['key'] in seen: raise ValueError('duplicate logical key within snapshot')
                seen.add(rec['key']);logical+=1;unique[digest(canonical(rec))]=rec
    # Global record dedup; group by hash prefix to bound update churn.
    bindings={};buckets=defaultdict(list)
    for h,r in sorted(unique.items()): buckets[h[:2]].append((h,r))
    for rows in buckets.values():
        batch=[]; size=64
        def flush():
            if not batch:return
            obj={'schema':1,'kind':'record_block','records':[{'hash':h,'record':r} for h,r in batch]}
            bh=put(data,'objects',obj)
            for i,(h,_) in enumerate(batch):bindings[h]={'record_hash':h,'block_hash':bh,'row':i}
        for h,r in rows:
            n=len(canonical({'hash':h,'record':r}))+1
            if batch and size+n>TARGET_BYTES:flush();batch=[];size=64
            batch.append((h,r));size+=n
        flush()
    catalog=[];all_doc_links=[]
    for pack in src['packs']:
        p=safe(pack['id']);versions=[]
        for v in pack['versions']:
            records=[registry[name] for name in v['records']]
            keys={r['key'] for r in records};ent={};aliases=defaultdict(set);search=defaultdict(set);inputs=defaultdict(set);outputs=defaultdict(set)
            for r in records:
                k=r['key'];d=r['data'];h=digest(canonical(r))
                ent[k]={**bindings[h],'key':k,'title':d['title'],'kind':r['kind'],'status':'synthetic_fixture','source':'fixture'}
                for label in set([k,d['title'],*d.get('aliases',[]),d.get('registry_id','')]):
                    if label: aliases[norm(label)].add(k)
                    for term in terms(label):search[term].add(k)
                if r['kind']=='recipe':
                    refs=[d.get('machine')]+[x['key'] for x in d['inputs']+d['outputs']]
                    if any(x and x not in keys for x in refs):raise ValueError(f'dangling recipe reference {k}')
                    for x in d['inputs']:inputs[x['key']].add(k)
                    for x in d['outputs']:outputs[x['key']].add(k)
                for field in ('entities','targets'):
                    if any(x not in keys for x in d.get(field,[])):raise ValueError(f'dangling {field} in {k}')
            lists=lambda m:{k:sorted(val) for k,val in m.items()}
            roots={n:index(idx,n,m) for n,m in [('entities',ent),('aliases',lists(aliases)),('search',lists(search)),('recipes_by_input',lists(inputs)),('recipes_by_output',lists(outputs))]}
            snap={'schema':1,'kind':'snapshot','pack':p,'pack_version':v['id'],'knowledge_revision':v['revision'],'mode':pack['mode'],'indexes':roots,'coverage':'synthetic_fixture','record_count':len(records),'sources':src['sources'],'notice':notice,'pack_title':pack['title'],'renderer_hash':digest(Path(__file__).read_bytes())}
            sh=put(idx,'snapshots',snap)
            entry,locations=render_docs(docs,pack,v,sh,records,notice)
            # Separate immutable document-location manifest; no circular snapshot hash.
            docmap=index(idx,'doc_locations',locations)
            version={'id':v['id'],'revision':v['revision'],'snapshot':sh,'docs_path':entry,'doc_map':docmap}
            versions.append(version)
            all_doc_links.append((f'{pack["title"]} {v["id"]}',entry))
        vp=f'packs/{p}/versions.json'
        write_json(web/vp,{'schema':1,'pack':p,'versions':versions,'latest':versions[-1]['id']})
        catalog.append({'id':p,'title':pack['title'],'mode':pack['mode'],'versions_path':vp})
    stats={'logical_records':logical,'unique_records':len(unique),'blocks':len(list((data/'objects').rglob('*.json'))),'snapshots':sum(len(p['versions']) for p in src['packs'])}
    write_json(web/'catalog.json',{'schema':1,'notice':notice,'packs':catalog,'stats':stats})
    llms='# MPKB Preview\n\n> '+notice+'\n\n## Versioned knowledge\n'+''.join(f'- [{title}]({entry})\n' for title,entry in all_doc_links)
    write(docs/'llms.txt',llms.encode())
    write(docs/'index.html',doc_page('MPKB · LLM 阅读入口','<p><a href="llms.txt">llms.txt</a></p><ul>'+''.join(f'<li><a href="{entry}">{html.escape(title)}</a></li>' for title,entry in all_doc_links)+'</ul>',notice))
    write(web/'llms.txt',('# MPKB Preview\n\n> '+notice+'\n\n- [LLM knowledge index]('+bases['docs']+'index.html)\n').encode())
    for n in NODES:
        root=out/n
        write_json(root/'health.json',{'schema':1,'node':n,'ok':True})
        write(root/'robots.txt',b'User-agent: *\nAllow: /\n')
        headers='/*\n  Access-Control-Allow-Origin: *\n  X-Content-Type-Options: nosniff\n'
        for family in ({'data':['objects'],'index':['indexes','snapshots'],'docs':['revisions']}.get(n,[])):
            headers+=f'\n/{family}/*\n  Cache-Control: public, max-age=31536000, immutable\n'
        write(root/'_headers',headers.encode())
    validate(out)
    print(json.dumps(stats,ensure_ascii=False))


def validate(out):
    for n in NODES:
        root=out/n;files=[p for p in root.rglob('*') if p.is_file()]
        if len(files)>FILE_BUDGET:raise ValueError(f'{n}: too many files')
        for p in files:
            if p.is_symlink() or p.stat().st_size>25*1024*1024:raise ValueError(f'invalid asset {p}')
            if p.relative_to(root).parts[0] in ('objects','indexes','snapshots'):
                if digest(p.read_bytes())!=p.stem:raise ValueError(f'bad content hash {p}')
    for name in NODES:
        cfg=json.loads((ROOT/'deploy'/f'{name}.json').read_text())
        if set(cfg)!={'name','compatibility_date','workers_dev','assets'} or cfg['assets']['run_worker_first'] is not False or cfg['assets']['not_found_handling']!='none':raise ValueError('not an assets-only config')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,default=ROOT/'fixtures/demo.json');ap.add_argument('--out',type=Path,default=ROOT/'dist');ap.add_argument('--subdomain',default='');a=ap.parse_args();build(a.source,a.out,a.subdomain)
