// Real HTTP cold queries; soft read metrics are observations, not gates.
import assert from "node:assert/strict";
import {Client} from "../../sdk/read.mjs";
const client=new Client(process.argv[2],{allowLocal:true});
const view=await client.open({pack:"synthetic:pack-0"});
const ref=id=>({kind:"resource",registry:"minecraft:item",id:"example:"+id,provider:"example:forge"});
const metrics=[], opts={requests:32,bytes:4*1024*1024,limit:20};
function cold(){client.cache.clear();client.cacheBytes=0}
function measure(r){
  assert.equal(r.execution,"ok",r.reason);
  assert.ok(r.metrics.requests<=32);
  assert.ok(r.metrics.bytes<=4*1024*1024);
  metrics.push(r.metrics);
}
async function query(kind,key,cursor=null){
  cold();const r=await view.getObjectRelations(key,kind,{...opts,cursor});
  measure(r);assert.ok(r.hits.length>0,r.reason??"no useful page");return r
}
for(let i=2,n=0;n<20;i++){
  if(i%10===0||i%17===0||i%23===0||i%20===1)continue;
  const r=await query("recipe_output",ref("item-"+i));assert.equal(r.hits.length,1);
  assert.ok(r.hits[0].summary.text.includes("item-"+i));n++
}
const big=await query("subject",ref("press"));
assert.ok(big.next_cursor);
const next=await query("subject",ref("press"),big.next_cursor);
assert.ok(next.hits.length>=1);
assert.ok(!next.hits.some(h=>big.hits.some(x=>x.row_hash===h.row_hash)));
const late=await query("subject",ref("press"),{...big.next_cursor,offset:Math.floor(big.total/2)});
assert.ok(late.hits.length>=1);
cold();const name=await view.resolveName("example:press",opts);measure(name);
assert.equal(name.total,1);assert.equal(name.candidates[0].kind,"object");
cold();const detail=await view.getKnowledge(big.hits[0]);assert.equal(detail.execution,"ok",detail.reason);
assert.equal(detail.content.type,"minecraft:recipe");
console.log(JSON.stringify({searches:metrics.length,large_posting_pages:3,
  useful_page_sizes:[big.hits.length,next.hits.length,late.hits.length],
  max_search_requests:Math.max(...metrics.map(x=>x.requests)),max_search_bytes:Math.max(...metrics.map(x=>x.bytes)),
  detail_requests:detail.metrics.requests,detail_bytes:detail.metrics.bytes}));
