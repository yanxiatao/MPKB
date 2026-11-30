// Real HTTP, cold cache per query; build timing excludes this probe.
import assert from "node:assert/strict";
import {Client} from "../../sdk/read.mjs";
const endpoint=process.argv[2];
const ref=id=>({kind:"resource",registry:"minecraft:item",id:"example:"+id,provider:"example:forge"});
const metrics=[];
const client=new Client(endpoint,{allowLocal:true});
const view=await client.open({pack:"synthetic:pack-0"});
const opts={requests:12,bytes:1024*1024,limit:20};
function cold(){client.cache.clear();client.cacheBytes=0}
async function query(kind,key,cursor=null){
  cold();
  const r=await view.search(kind,key,{...opts,cursor});
  assert.equal(r.execution,"ok",r.reason);
  assert.ok(r.hits.length>0,"empty benchmark result");
  assert.notEqual(r.completeness,"truncated",r.reason);
  assert.ok(r.metrics.requests<=12);
  assert.ok(r.metrics.bytes<=1024*1024);
  metrics.push(r.metrics);
  return r
}
for(let i=2,n=0;n<20;i++){
  if(i%10===0||i%17===0||i%23===0||i%20===1)continue;
  const r=await query("recipe_output",ref("item-"+i));
  assert.equal(r.hits.length,1);
  assert.ok(r.hits[0].summary.text.includes("item-"+i));
  n++;
}
const big=await query("subject",ref("press"));
assert.ok(big.next_cursor);
const next=await query("subject",ref("press"),big.next_cursor);
assert.equal(next.hits.length,20);
assert.ok(!next.hits.some(h=>big.hits.some(x=>x.row_hash===h.row_hash)));
const late=await query("subject",ref("press"),{...big.next_cursor,offset:Math.floor(big.total/2)});
assert.equal(late.hits.length,20);
const name=await query("name","example:press");
assert.ok(name.total>1000);
cold();
const detail=await view.get(big.hits[0]);
assert.equal(detail.execution,"ok",detail.reason);
assert.equal(detail.content.type,"minecraft:recipe");
console.log(JSON.stringify({searches:metrics.length,large_posting_pages:3,
  max_search_requests:Math.max(...metrics.map(x=>x.requests)),
  max_search_bytes:Math.max(...metrics.map(x=>x.bytes)),
  detail_requests:detail.metrics.requests,detail_bytes:detail.metrics.bytes}));
