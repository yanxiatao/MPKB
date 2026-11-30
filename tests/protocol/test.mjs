import assert from "node:assert/strict";
import fs from "node:fs";
import { spawnSync } from "node:child_process";
import { loads, canonical, digest, sha256, ProtocolError } from "../../protocol/strict.mjs";
const vectors=JSON.parse(fs.readFileSync(new URL("./vectors.json",import.meta.url),"utf8"));
const data=[];
for(const v of vectors.valid){
  const value=loads(v.raw);
  assert.equal(canonical(value).toString("utf8"),v.canonical);
  data.push({canonical:v.canonical,hash:digest("vector",value)});
}
for(const raw of vectors.invalid)assert.throws(()=>loads(raw),ProtocolError,raw);
for(const raw of [new Uint8Array([0xc0,0xaf]),new Uint8Array([0xef,0xbb,0xbf,0x7b,0x7d])])assert.throws(()=>loads(raw),ProtocolError);
assert.throws(()=>canonical(-0),ProtocolError);
assert.throws(()=>canonical(1.5),ProtocolError);
assert.throws(()=>canonical("\ud800"),ProtocolError);
assert.equal(sha256(Buffer.from("abc")),"sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
const py=spawnSync(process.env.PYTHON||"python3",["tests/protocol/cross.py"],{encoding:"utf8"});
assert.equal(py.status,0,py.stderr||py.stdout);
assert.deepEqual(data,JSON.parse(py.stdout));
console.log("JS/Python canonical bytes and domain hashes agree: "+vectors.valid.length+" vectors; "+vectors.invalid.length+" negative tokens.");
