import assert from "node:assert/strict";
import {Client} from "../../sdk/read.mjs";
const endpoint=process.argv[2],id=process.argv[3];
const client=new Client(endpoint,{allowLocal:true});
// The export is a specific pack profile, not the default (null) profile.
const view=await client.open({pack:"benchmark:gtnh",version:"2.8.0",profile:"shadowtheage-format5-export"});
assert.equal(view.context().target.profile,"shadowtheage-format5-export");
assert.equal(view.context().target.version,"2.8.0");
function cold(){client.cache.clear();client.cacheBytes=0}
cold();
const r=await view.searchKnowledge({id},{limit:1});
assert.equal(r.execution,"ok",r.reason);
assert.equal(r.hits.length,1,r.reason);
cold();
const d=await view.getKnowledge(r.hits[0]);
assert.equal(d.execution,"ok",d.reason);
assert.equal(d.existence,"found",d.reason);
assert.equal(d.row.id,id);
assert.equal(d.content.type,"minecraft:recipe");
assert.equal(typeof d.content.payload.source_details,"string");
for(const m of [r.metrics,d.metrics]){
  assert.ok(m.requests<=32);assert.ok(m.bytes<=4*1024*1024)
}
console.log(JSON.stringify({status:"success",search:r.metrics,detail:d.metrics,row_hash:r.hits[0].row_hash}));
