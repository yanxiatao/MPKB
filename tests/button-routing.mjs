import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const root=resolve(process.argv[2]||'one-click');
const names={'mpkb-web':'web','mpkb-data-00':'data','mpkb-index-00':'index','mpkb-docs-00':'docs'};
const calls=new Set();
// Simulate production hostnames with the assets from four isolated builds.
globalThis.fetch=async input=>{
  const u=new URL(input); const [name,account,...suffix]=u.hostname.split('.');
  assert.equal(u.protocol,'https:');assert.equal(account,'test-account');assert.equal(suffix.join('.'),'workers.dev');
  const node=names[name];assert.ok(node,`Unexpected host ${u.hostname}`);calls.add(node);
  const base=resolve(root,node,'dist',node);const file=resolve(base,'.'+u.pathname);
  assert.ok(file.startsWith(base+'/'));
  try{return new Response(await readFile(file));}catch(e){if(e.code==='ENOENT')return new Response('',{status:404});throw e;}
};
const {MPKB}=await import(pathToFileURL(resolve(root,'web/dist/web/sdk.mjs')).href);
const kb=new MPKB('https://mpkb-web.test-account.workers.dev/');
const c=await kb.init();assert.equal(c.stats.logical_records,21);
const v=await kb.open('demo-expert','1.1');const key='item|demo:steel_ingot';
assert.equal((await kb.search(v,'钢锭'))[0].key,key);
const item=await kb.get(v,key);assert.ok(item.url.startsWith('https://mpkb-docs-00.test-account.workers.dev/'));
assert.equal((await kb.recipes(v,key))[0].record.data.inputs[1].amount,1);
assert.ok((await (await fetch(item.url)).text()).includes('钢锭（演示）'));
assert.deepEqual([...calls].sort(),['data','docs','index','web']);
console.log('PASS: four-worker routing and knowledge lookup (simulated hosts)');
